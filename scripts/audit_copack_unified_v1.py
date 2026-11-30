"""Read CAPRA-CoPack V1 raw evidence without importing the simulator or runner."""

import argparse
from collections import Counter, defaultdict
import csv
from fractions import Fraction
import gzip
import hashlib
import json
import math
from pathlib import Path
import statistics


BASELINE = 'SIA-SMART-P'
METHOD = 'CAPRA-CoPack'
FIXED = 'FIXED-W'
SCALES = (40, 128, 256, 512, 1024, 2048)
STAGE_ID = 'capra.gpu_stage_r3.SmartGpuStage'
COMPONENTS = ('waiting', 'training', 'recovery')


def load(path):
    return json.loads(path.read_text('utf-8'))


def optional(path):
    return load(path) if path.is_file() else {}


def sha(path):
    result = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 ** 2), b''):
            result.update(block)
    return result.hexdigest()


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                     allow_nan=False).encode('utf-8')).hexdigest()


def csv_rows(path):
    with path.open(encoding='utf-8', newline='') as stream:
        return list(csv.DictReader(stream))


def q(values):
    ordered = sorted(x for x in values if isinstance(x, (int, float)) and math.isfinite(x))
    if not ordered:
        return {'n': 0, 'p50': None, 'p95': None, 'p99': None, 'max': None}
    return {
        'n': len(ordered),
        **{f'p{percent}': ordered[math.ceil(percent * len(ordered) / 100) - 1]
           for percent in (50, 95, 99)},
        'max': ordered[-1],
    }


def equal(left, right):
    if left is None or right is None:
        return left is right
    return math.isclose(float(left), float(right), rel_tol=1e-12, abs_tol=1e-7)


def check(errors, condition, message):
    if not condition:
        errors[message] += 1


def json_lines(path, errors):
    if not path.is_file():
        return
    try:
        opener = gzip.open if path.suffix == '.gz' else open
        with opener(path, 'rt', encoding='utf-8') as stream:
            for row in stream:
                try:
                    yield json.loads(row)
                except ValueError:
                    errors[f'UNREADABLE_RECORD:{path.name}'] += 1
    except (OSError, EOFError, UnicodeError):
        errors[f'INCOMPLETE_JOURNAL:{path.name}'] += 1


def journal(directory, stem, errors):
    for path in sorted(directory.glob(f'{stem}.*.jsonl.gz')):
        yield from json_lines(path, errors)


def attempt_index(root):
    records = []
    for path in sorted(root.glob('attempt*')):
        try:
            result = optional(path / 'termination.json')
        except (OSError, ValueError):
            result = {}
        records.append((path, result))
    sealed = next((pair for pair in records if pair[1].get('status') == 'COMPLETE'), None)
    selected = sealed or (records[-1] if records else (None, {}))
    return selected, [{'attempt': path.name, 'status': result.get('status', 'UNSEALED')}
                      for path, result in records]


class SearchSummary:
    def __init__(self):
        self.rounds = self.improved = self.witness_return = self.cutoff_witness = 0
        self.validated_improved = 0
        self.states, self.cutoffs, self.counts, self.coverage = (Counter() for _ in range(4))
        self.certs = {'quota': Counter(), 'group': Counter()}
        self.gaps = {'quota': [], 'group': []}
        self.compression = []

    def add(self, record, errors):
        self.rounds += 1
        status = record.get('status', 'UNKNOWN')
        self.states[status] += 1
        tags = set(record.get('cutoffs', ()))
        if status.endswith('_CUTOFF') or status in ('INDEX_STALE', 'HANDOFF_FAILURE'):
            tags.add(status)
        self.cutoffs.update(tags)
        self.improved += bool(record.get('improved'))
        if status in ('PUBLISHED', 'SNAPSHOT_VERIFIED'):
            self.validated_improved += bool(record.get('improved'))
        self.witness_return += bool(record.get('used_witness'))
        self.cutoff_witness += bool(tags and record.get('used_witness'))
        self.counts.update({key: val for key, val in record.get('counts', {}).items() if type(val) is int})
        for kind, population, bound_key in (('quota', 'quotas', 'score'), ('group', 'groups', 'lb')):
            for cell in record.get(population, ()):
                status = cell.get('status', 'UNKNOWN')
                self.certs[kind][status] += 1
                gap, lo, upper = cell.get('gap'), cell.get(bound_key), cell.get('upper')
                if gap is not None:
                    check(errors, type(gap) is int and lo is not None and upper is not None
                          and upper - lo == gap >= 0 and not status.endswith('UNCERTIFIED'),
                          f'{kind.upper()}_GAP_INCONSISTENT')
                    self.gaps[kind].append(gap)
                if cell.get('compression_interval') is not None:
                    interval = cell['compression_interval']
                    check(errors, len(interval) == 2 and 0 <= interval[0] <= interval[1],
                          'COMPRESSION_INTERVAL_INCONSISTENT')
                    self.compression.append(interval)
                if type(cell.get('leaves')) is int and type(cell.get('leaves_done')) is int:
                    self.coverage['leaves'] += cell['leaves']
                    self.coverage['leaves_evaluated'] += cell['leaves_done']
                    check(errors, 0 <= cell['leaves_done'] <= cell['leaves'], 'REGION_LEAF_COUNT_INCONSISTENT')

    def result(self):
        return {
            'n': self.rounds, 'decision_status': self.states, 'cutoffs': self.cutoffs,
            'proposal_improved': self.improved, 'validated_or_published_improved': self.validated_improved,
            'witness_return': self.witness_return,
            'witness_return_rate': self.witness_return / self.rounds if self.rounds else None,
            'cutoff_witness': self.cutoff_witness, 'counters': self.counts, 'coverage': self.coverage,
            'certificate_status': self.certs, 'gap': {key: q(vals) for key, vals in self.gaps.items()},
            'compression_lower': q(x[0] for x in self.compression),
            'compression_upper': q(x[1] for x in self.compression),
        }


def prefix_counts(directory, errors):
    counts = Counter()
    for row in journal(directory, 'prefix_certificates', errors):
        prefix = row.get('prefix', {})
        kind, reason = prefix.get('kind'), prefix.get('reason')
        counts[f'{kind}:{reason}'] += 1
        if reason == 'WIDTH':
            check(errors, type(prefix.get('upper')) is int, 'WIDTH_PREFIX_WITHOUT_INTEGER_UPPER')
    return counts


def inspect_snapshots(manifest, formal):
    cases = []
    aggregates = {(gpu, mode): (defaultdict(list), SearchSummary(), Counter())
                  for gpu in SCALES for mode in ('fixture', 'upstream')}
    for case in manifest.get('snapshots', ()):
        (path, result), attempts = attempt_index(formal / f'snapshot{case["case"]:03}')
        per_case, errors = Counter(), Counter()
        status = result.get('status', 'UNSEALED' if attempts else 'PENDING')
        row = {'case': case['case'], 'config': case, 'attempts': attempts, 'status': status}
        if path is not None:
            recorded_case = optional(path / 'case.json')
            check(errors, not recorded_case or recorded_case == case, 'SNAPSHOT_INPUT_CONFIG_CHANGED')
            check(errors, result.get('gpu_count', case['gpus']) == case['gpus'], 'SNAPSHOT_SCALE_CHANGED')
            for raw in journal(path, 'measurements', errors):
                mode = raw['mode']
                vals, search, failures = aggregates[case['gpus'], mode]
                per_case[mode] += 1
                if raw.get('error'):
                    failures['measurement_exception'] += 1
                for key in ('copack_seconds', 'gpu_stage_seconds', 'controller_seconds',
                            'cpu_core_seconds', 'peak_rss_bytes'):
                    vals[key].append(raw.get(key))
                search.add(raw.get('record', {}), errors)
                if raw.get('selected') is not None:
                    check(errors, 0 <= raw['selected'] <= case['gpus'], 'SELECTED_GPU_CAPACITY')
                    check(errors, raw['waiting'] + raw['selected'] == case['arrived_unfinished'],
                          'QUEUE_ACCOUNTING_CHANGED')
                if mode == 'fixture':
                    check(errors, raw.get('controller_seconds') is None and raw.get('gpu_stage_seconds') is None,
                          'FIXTURE_REPORTED_REAL_SIA_TIME')
            row.update(rows_by_mode=per_case, readback_errors=errors,
                       prefix_records=prefix_counts(path, errors))
        cases.append(row)
    return {'cases': cases, 'aggregate': [
        {'gpus': gpu, 'mode': mode, 'timing': {key: q(values) for key, values in vals.items()},
         'cpu_core_seconds_total': sum(x for x in vals.get('cpu_core_seconds', ()) if x is not None),
         'peak_rss_bytes_max': max((x for x in vals.get('peak_rss_bytes', ()) if x is not None), default=0),
         'search': search.result(), 'measurement_failures': failures}
        for (gpu, mode), (vals, search, failures) in aggregates.items()
    ]}


def micros(value):
    scaled = Fraction(str(value)) * 1_000_000
    if scaled.denominator != 1:
        raise ValueError(f'Non-exact resource quantity {value}')
    return scaled.numerator


def raw_round_check(row, errors):
    decision = row['decision']
    if decision.get('status') != 'PUBLISHED':
        check(errors, not row.get('execution'), 'REJECTED_PLAN_STILL_EXECUTED')
        return
    audit, w = row.get('independent_audit'), decision.get('witness')
    check(errors, audit is not None and w is not None, 'MISSING_PUBLISHED_PLAN_AUDIT')
    if audit is None or w is None:
        return
    contracts = decision.get('contracts', {})
    output = decision.get('output', {})
    check(errors, set(contracts) == set(output), 'PUBLISHED_SELECTED_SET_CHANGED')
    check(errors, w.get('contracts') == contracts
          and digest(contracts) == decision.get('selected_contracts')
          and digest(contracts) == w.get('stage_digest'), 'CONTRACT_DIGEST_CHANGED')
    check(errors, audit.get('contracts_verified') == len(contracts), 'AUDITED_CONTRACTS_CHANGED')
    check(errors, decision.get('gpu_stage_id') == STAGE_ID and w.get('stage_id') == STAGE_ID, 'GPU_STAGE_CHANGED')
    score = decision['score']
    key = [-score['F'], score['D'], score['M']]
    check(errors, key == audit.get('score_key') and key <= audit.get('witness_key'), 'OBJECTIVE_REGRESSION')
    check(errors, (key < audit.get('witness_key')) == bool(decision.get('improved')), 'OBJECTIVE_ACCEPTANCE_CHANGED')
    occupancy = defaultdict(lambda: [0, 0, 0])
    locked = set(w['locked'])
    predictions = decision.get('commit_predictions', {})
    for name in w['retained']:
        owner = w['physical'][name]['allocation']
        for idx, field in enumerate(('gpus', 'cpu', 'ram')):
            occupancy[owner['node']][idx] += owner[field]
    for name, current in output.items():
        node = w['nodes'].get(current['node'])
        contract = contracts.get(name)
        if contract is None or node is None:
            errors['UNKNOWN_NODE_OR_CONTRACT'] += 1
            continue
        check(errors, contract['stages'] == 1 and contract['shape'] == [current['gpus']]
              and contract['replicas'] == current['gpus']
              and node['gpu_type'] == current['gpu_type'] == contract['gpu_type']
              and contract['atomic_bsz'] > 0 and contract['accum_steps'] >= 0, 'GPU_DP_CONTRACT_INVALID')
        raw = [current['gpus'], micros(current['cpu']), micros(current['ram'])]
        for idx, val in enumerate(raw):
            occupancy[current['node']][idx] += val
        owner = w['physical'].get(name)
        prediction = predictions.get(name, {})
        if name in locked:
            allocation = owner['allocation']
            check(errors, allocation['node'] == current['node'] and allocation['gpu_type'] == current['gpu_type']
                  and raw == [allocation['gpus'], allocation['cpu'], allocation['ram']]
                  and contract['atomic_bsz'] == owner['atomic_bsz']
                  and contract['accum_steps'] == owner['accum_steps'], 'RECOVERY_LOCK_CHANGED')
            check(errors, prediction.get('kind') == 'locked' and prediction.get('new_cost') == 0
                  and equal(prediction.get('delay'), Fraction(*owner['remaining'])),
                  'LOCK_RECOVERY_CHARGED_AGAIN')
        elif owner:
            allocation = owner['allocation']
            same_gpu = all(current[field] == allocation[field] for field in ('node', 'gpu_type', 'gpus'))
            if same_gpu:
                check(errors, prediction.get('kind') in ('unchanged', 'aux_update')
                      and prediction.get('new_cost') == 0, 'CPU_RAM_ONLY_CHARGED')
            if not same_gpu or raw[1:] != [allocation['cpu'], allocation['ram']]:
                proof = w['releases'].get(name, {})
                check(errors, proof.get('operation') == 'transfer'
                      and proof.get('execution_version') == w['versions']['execution']
                      and proof.get('allocation') == allocation, 'MISSING_OWNER_TRANSFER_EVIDENCE')
    for name, node in w['nodes'].items():
        raw = occupancy[name]
        check(errors, all(0 <= val <= node[field] for val, field in zip(raw, ('gpus', 'cpu', 'ram'))),
              'OVERCOMMITTED_NODE')
        check(errors, raw == audit.get('node_usage', {}).get(name), 'RESOURCE_AUDIT_CHANGED')


def job_readback(path, workload, events, terminal, errors):
    if not path.is_file():
        return {'saved': 0, 'completed_from_journal': sum(val['completion'] is not None for val in events.values())}, {}
    rows, jobs, by_app = csv_rows(path), {}, defaultdict(list)
    check(errors, len(rows) == len(workload), 'PER_JOB_COUNT_MISMATCH')
    for row in rows:
        name = row['job']
        if name in jobs or name not in workload:
            errors['DUPLICATE_OR_UNKNOWN_JOB'] += 1
            continue
        original = workload[name]
        check(errors, row['application'] == original['application']
              and equal(row['arrival'], original['time']), 'PER_JOB_INPUT_MISMATCH')
        executed = events[name]
        for key in COMPONENTS:
            check(errors, equal(row[key], executed[key]), f'JOB_{key.upper()}_SUM_MISMATCH')
        completion = float(row['completion']) if row['completion'] else None
        check(errors, equal(completion, executed['completion']), 'JOB_COMPLETION_MISMATCH')
        check(errors, (row['complete'] == 'True') == (completion is not None), 'JOB_COMPLETION_FLAG_MISMATCH')
        jct = completion - float(row['arrival']) if completion is not None else None
        if jct is not None:
            check(errors, jct >= 0 and equal(jct, row['jct']), 'JOB_JCT_RECOMPUTE_MISMATCH')
            check(errors, equal(jct, sum(float(row[k]) for k in COMPONENTS)), 'JOB_JCT_DECOMPOSITION_MISMATCH')
        else:
            check(errors, not row['jct'], 'CENSORED_JOB_HAS_JCT')
        jobs[name] = jct
        by_app[row['application']].append(jct)
    finished = [x for x in jobs.values() if x is not None]
    complete = terminal.get('status') == 'COMPLETE' and len(finished) == len(workload) == len(rows)
    mean_jct = statistics.fmean(finished) if complete else None
    if terminal:
        check(errors, terminal['completed'] == len(finished)
              and terminal['censored'] == len(workload) - len(finished), 'CELL_CENSOR_LEDGER_MISMATCH')
        check(errors, (terminal['status'] == 'COMPLETE') == complete, 'CELL_COMPLETE_HAS_CENSORING')
        check(errors, equal(terminal['mean_jct'], mean_jct), 'CELL_MEAN_JCT_MISMATCH')
        quantiles = q(finished if complete else ())
        for key in ('p50', 'p95', 'p99', 'max'):
            check(errors, equal(terminal['jct_quantiles'][key], quantiles[key]),
                  'CELL_JCT_QUANTILE_MISMATCH')
    return {
        'saved': len(rows), 'completed': len(finished), 'censored': len(workload) - len(finished),
        'mean_jct': mean_jct, 'jct': q(finished if complete else ()),
        'makespan': max(e['completion'] for e in events.values())
        - min(float(job['time']) for job in workload.values()) if complete else None,
        'per_application': {
            app: {'expected': len(vals), 'completed': sum(x is not None for x in vals),
                  'mean_jct': statistics.fmean(vals) if complete else None}
            for app, vals in by_app.items()
        },
        **{f'{component}_seconds': sum(e[component] for e in events.values()) for component in COMPONENTS},
    }, jobs


def inspect_cells(manifest, manifest_hash, repo, formal):
    output, tracks, verified_input_files = [], {}, {}
    pending_errors = Counter()
    pending = {row['cell']: row['reason'] for row in json_lines(formal / 'large_pending.jsonl', pending_errors)}
    attempts_status = {(row['cell'], int(row['attempt'])): row['status']
                       for row in json_lines(formal / 'attempts.jsonl', pending_errors)}
    for scope in [*manifest['cells'], *manifest.get('large_cells', ())]:
        (directory, terminal), attempts = attempt_index(formal / f'cell{scope["index"]:03}')
        errors = Counter()
        for field in ('workload', 'cluster', 'responses', 'provenance'):
            key = scope[field]
            if key not in verified_input_files:
                path = repo / key
                verified_input_files[key] = sha(path) if path.is_file() else None
            check(errors, verified_input_files[key] == scope[f'{field}_sha256'], f'FROZEN_{field.upper()}_MISMATCH')
        status = terminal.get('status', 'PENDING')
        row = {'index': scope['index'], 'scenario': scope['scenario'], 'instance': scope['instance'],
               'method': scope['method'], 'tier': scope.get('tier', 'primary_40'),
               'expected': scope['expected_job_count'], 'attempts': attempts, 'status': status}
        if directory is not None:
            start = optional(directory / 'start.json')
            attempt_number = int(directory.name.removeprefix('attempt'))
            if not terminal:
                row['status'] = attempts_status.get((scope['index'], attempt_number), 'UNSEALED')
            check(errors, start.get('cell') == scope and start.get('manifest_sha256') == manifest_hash,
                  'RUN_PROVENANCE_MISMATCH')
            check(errors, start.get('stage') == STAGE_ID and start.get('interval') == manifest['interval']
                  and start.get('decision_wall_time_in_jct') is False, 'COMPARISON_CONFIGURATION_CHANGED')
            workload = {job['name']: job for job in csv_rows(repo / scope['workload'])}
            events = {name: {'completion': None, 'waiting': 0., 'training': 0., 'recovery': 0.} for name in workload}
            count, initial, peak_rss, migration = 0, None, 0, 0
            search, times = SearchSummary(), defaultdict(list)
            for raw in journal(directory, 'rounds', errors):
                check(errors, raw.get('round') == count, 'NONCONSECUTIVE_ROUND_EVIDENCE')
                decision = raw['decision']
                count += 1
                try:
                    raw_round_check(raw, errors)
                except (KeyError, ValueError, TypeError, ArithmeticError):
                    errors['UNREADABLE_ROUND_AUDIT'] += 1
                search.add(decision, errors)
                if initial is None and decision.get('contracts'):
                    initial = (raw['simulated_time'], decision.get('gpu_stage_id'), decision.get('selected_contracts'))
                for key in ('gpu_stage_seconds', 'copack_seconds', 'decision_seconds'):
                    times[key].append(decision.get(key))
                times['decision_with_certificate_flush_seconds'].append(raw.get('decision_seconds_measured'))
                peak_rss = max(peak_rss, raw.get('peak_rss_bytes', 0))
                migration += sum(e.get('kind') == 'migration' for e in decision.get('transitions', ()))
                for event in raw.get('execution', ()):
                    job = events.get(event['job'])
                    if job is None:
                        errors['EXECUTION_UNKNOWN_JOB'] += 1
                        continue
                    check(errors, job['completion'] is None, 'EXECUTION_AFTER_COMPLETION')
                    for key in COMPONENTS:
                        job[key] += event[key]
                    job['completion'] = event['completion_time']
            if terminal:
                check(errors, count == terminal['rounds'], 'TERMINAL_ROUND_COUNT_MISMATCH')
                check(errors, migration == terminal['migrations'], 'TERMINAL_MIGRATION_COUNT_MISMATCH')
            job_evidence, jct = job_readback(directory / 'per_job.csv', workload, events, terminal, errors)
            row.update(job_evidence, rounds=count, search=search.result(),
                       timing={key: q(vals) for key, vals in times.items()}, peak_rss_bytes=peak_rss,
                       prefix_records=prefix_counts(directory, errors), migrations=migration,
                       first_nonempty_stage=initial, attempt=directory.name)
            tracks[scope['instance'], scope['method']] = jct
        elif scope.get('tier') == 'conditional_large':
            row['pending_reason'] = pending.get(scope['index'], 'NOT_REACHED_IN_EXECUTION_WINDOW')
        row['readback_errors'] = errors
        output.append(row)
    return {'cells': output, 'pairs': compare(output, tracks), 'ledger_errors': pending_errors}


def compare(output, tracks):
    pairs = []
    grouped = {(row['instance'], row['method']): row for row in output}
    for base in (row for row in output if row['method'] == BASELINE):
        instance = base['instance']
        for method in (METHOD, FIXED):
            other = grouped.get((instance, method))
            if other is None:
                continue
            first = base.get('first_nonempty_stage')
            same = bool(first and first == other.get('first_nonempty_stage') and first[1] == STAGE_ID and first[2])
            complete = same and base['status'] == other['status'] == 'COMPLETE' and (
                not base['readback_errors'] and not other['readback_errors'])
            jobs, change = Counter(), None
            if complete:
                before, after = tracks[instance, BASELINE], tracks[instance, method]
                if before.keys() != after.keys() or not base.get('mean_jct'):
                    complete = False
                else:
                    for name, original in before.items():
                        current = after[name]
                        jobs['tied' if equal(original, current)
                             else 'improved' if current < original else 'regressed'] += 1
                    change = 100 * (other['mean_jct'] / base['mean_jct'] - 1)
            pairs.append({'scenario': base['scenario'], 'tier': base['tier'], 'instance': instance,
                          'method': method, 'audit_complete_pair': complete, 'same_first_stage_contract': same,
                          'baseline_status': base['status'], 'method_status': other['status'],
                          'baseline_mean_jct': base.get('mean_jct'), 'method_mean_jct': other.get('mean_jct'),
                          'baseline_jct': base.get('jct'), 'method_jct': other.get('jct'),
                          'delta_mean_jct_pct': change, 'job_delta_counts': jobs})
    return pairs


def fmt(x, digits=3):
    return '—' if x is None else f'{x:.{digits}f}'


def markdown(data):
    scales, jct = data['snapshots'], data['jct']
    status = dict(Counter(row['status'] for row in jct['cells']))
    pairs = sum(pair['audit_complete_pair'] for pair in jct['pairs'])
    lines = [
        '# CAPRA-CoPack V1 实验复核', '',
        f'冻结清单 SHA256 为 {data["manifest_sha256"]}。闭环格状态为 {status}。'
        f'原始证据完整且通过复核的配对共 {pairs} 个。'
        '按配对中两格作业全完成的口径统计完整 JCT，求解决策墙钟未加入模拟 JCT。', '',
        '## 六规模决策快照', '',
        'fixture 使用经过验证的合成 W，只计 CoPack 附加开销。'
        'upstream 计入真实 SmartGpuStage 模拟上游。P 分位数采用 nearest rank。'
        '样本少于 100 时 P99 不稳定。CPU 核秒是该规模与口径样本的累计进程 CPU 时间。'
        '同一口径的各计时行共享一个 CPU 核秒和进程峰值 RSS。', '',
        '| GPU | 口径 | 计时 | n | P50 s | P95 s | P99 s | Max s | CPU 核秒 | 峰值 RSS MiB |',
        '|---:|---|---|---:|---:|---:|---:|---:|---:|---:|',
    ]
    for scale in scales['aggregate']:
        for metric in (('copack_seconds',) if scale['mode'] == 'fixture'
                       else ('gpu_stage_seconds', 'copack_seconds', 'controller_seconds')):
            vals = scale['timing'].get(metric, q(()))
            values = [str(scale['gpus']), scale['mode'], metric, str(vals['n'])]
            values.extend(fmt(vals[key]) for key in ('p50', 'p95', 'p99', 'max'))
            values.extend([fmt(scale['cpu_core_seconds_total'] if vals['n'] else None),
                           fmt(scale['peak_rss_bytes_max'] / 1024 ** 2 if vals['n'] else None)])
            lines.append('| ' + ' | '.join(values) + ' |')
    lines.extend([
        '', '## 搜索质量和证书覆盖', '',
        '“已验证改善”在 fixture 中指有效快照输出，在 upstream 中只计成功发布。'
        '主分提升统计使用预测模型，实际闭环 JCT 单独给出。', '',
        '| GPU | 口径 | 样本 | 已验证输出/发布 | 发布/有效改善 | 返回 W | 发布超时 | 完成区域证书 | 未认证区域 |',
        '|---:|---|---:|---:|---:|---:|---:|---:|---:|',
    ])
    for scale in scales['aggregate']:
        search = scale['search']
        certified = search['certificate_status']['group']
        states = search['decision_status']
        values = [scale['gpus'], scale['mode'], search['n'], states['PUBLISHED'] + states['SNAPSHOT_VERIFIED'],
                  search['validated_or_published_improved'], search['witness_return'],
                  states['PUBLISH_CUTOFF'], certified['COMPLETE'], certified['REGION_UNCERTIFIED']]
        lines.append('| ' + ' | '.join(map(str, values)) + ' |')
    lines.extend(['', '## 闭环平均 JCT 配对', '',
                  '| 实例 | 方法 | 基线状态 | 方法状态 | 基线 JCT s | 方法 JCT s | 变化 % | 改善/持平/退化作业 |',
                  '|---|---|---|---|---:|---:|---:|---|'])
    for pair in jct['pairs']:
        jobs = pair['job_delta_counts']
        values = [pair['instance'], pair['method'], pair['baseline_status'], pair['method_status'],
                  fmt(pair['baseline_mean_jct']), fmt(pair['method_mean_jct']),
                  fmt(pair['delta_mean_jct_pct']), '/'.join(str(jobs[key]) for key in ('improved', 'tied', 'regressed'))
                  if jobs else '—']
        lines.append('| ' + ' | '.join(values) + ' |')
    lines.extend(['', '## 闭环单格尾部与删失', '',
                  '| 实例 | 方法 | 状态 | 完成/预期 | P95 JCT s | P99 JCT s | Makespan s | 调度 P95 s |',
                  '|---|---|---|---:|---:|---:|---:|---:|'])
    for row in jct['cells']:
        jcts = row.get('jct', {})
        decision = row.get('timing', {}).get('decision_with_certificate_flush_seconds', {})
        done = row.get('completed', row.get('completed_from_journal'))
        values = [row['instance'], row['method'], row['status'],
                  f'{done}/{row["expected"]}' if done is not None else '—', fmt(jcts.get('p95')),
                  fmt(jcts.get('p99')), fmt(row.get('makespan')), fmt(decision.get('p95'))]
        lines.append('| ' + ' | '.join(values) + ' |')
    raw_issues = sum(sum(row.get('readback_errors', {}).values()) for row in (*scales['cases'], *jct['cells']))
    lines.extend(['', '## 审计边界', '',
                  f'原始文件复核异常计数为 {raw_issues}。JSON 附件逐格记录尝试、删失状态、'
                  '截断原因、证书、轮次开销、恢复和容量证据。W 返回包含无改进的有效决策。'
                  '有截断且返回 W 的次数另计。区内证书、配额证书和画像压缩区间分别统计。'
                  '结果来自模型驱动仿真。', ''])
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', required=True, type=Path)
    parser.add_argument('--formal', required=True, type=Path)
    parser.add_argument('--repo', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--markdown', type=Path)
    args = parser.parse_args()
    repo = args.repo or args.manifest.resolve().parents[2]
    manifest, manifest_hash = load(args.manifest), sha(args.manifest)
    data = {'manifest': str(args.manifest), 'manifest_sha256': manifest_hash, 'formal': str(args.formal),
            'snapshots': inspect_snapshots(manifest, args.formal),
            'jct': inspect_cells(manifest, manifest_hash, repo, args.formal)}
    if args.output:
        with args.output.open('x', encoding='utf-8') as stream:
            json.dump(data, stream, indent=2, ensure_ascii=False, allow_nan=False)
            stream.write('\n')
    if args.markdown:
        with args.markdown.open('x', encoding='utf-8') as stream:
            stream.write(markdown(data))
    print(json.dumps({'snapshots': Counter(c['status'] for c in data['snapshots']['cases']),
                      'jct': Counter(c['status'] for c in data['jct']['cells']),
                      'valid_pairs': sum(p['audit_complete_pair'] for p in data['jct']['pairs'])},
                     ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
