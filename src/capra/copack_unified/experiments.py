"""Freeze CAPRA-CoPack V1 inputs and execute a serial, append-only run ledger."""

import argparse
from collections import defaultdict
from contextlib import contextmanager
from dataclasses import asdict
from datetime import datetime, timezone
import csv
from fractions import Fraction
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import random
import signal
import statistics
import subprocess
import sys
import time
import traceback


ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / 'scripts/run_copack_unified_v1.py'
RUN = ROOT / 'runs/copack_unified_v1'
R10_MANIFEST = 'configs/experiment_manifest_copack_opportunity_r10.json'
FROZEN_SPEC = '1855d507d5aec390f9a428a0920a764a4ee3e2c3'
BASELINE = 'SIA-SMART-P'
COPACK = 'CAPRA-CoPack'
FIXED = 'FIXED-W'
NUMERIC_ENV = {
    'OPENBLAS_NUM_THREADS': '1', 'OMP_NUM_THREADS': '1', 'MKL_NUM_THREADS': '1',
    'NUMEXPR_NUM_THREADS': '1', 'PYTHONHASHSEED': '0',
}
SNAPSHOT_DEADLINES = {40: 1.0, 128: 1.25, 256: 1.5, 512: 2.0, 1024: 2.5, 2048: 3.0}
FILE_CAP = 32 * 1024 * 1024


def utc():
    return datetime.now(timezone.utc).isoformat()


def read_json(path):
    return json.loads(Path(path).read_text('utf-8'))


def hash_file(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as source:
        for block in iter(lambda: source.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def write_new(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8') as output:
        json.dump(value, output, indent=2, ensure_ascii=False, sort_keys=True, allow_nan=False)
        output.write('\n')


def append_line(path, value):
    with path.open('a', encoding='utf-8') as output:
        output.write(json.dumps(value, ensure_ascii=False, allow_nan=False) + '\n')


def git(*args):
    return subprocess.run(
        ['git', '-C', str(ROOT), *args], check=True, capture_output=True,
        text=True, encoding='utf-8', timeout=60,
    ).stdout.strip()


def source_hashes():
    # Vendored Application loads traces at import time, also for unselected GPU types.
    files = [
        *ROOT.glob('src/capra/**/*.py'),
        *ROOT.glob('third_party/sia/sia-simulator/**/*.py'),
        *ROOT.glob('third_party/sia/sia-simulator/traces/**/*.csv'),
        *ROOT.glob('third_party/sia/sia-simulator/traces/**/*.json'),
        SCRIPT, ROOT / 'scripts/scenario_control.py', ROOT / R10_MANIFEST,
        ROOT / 'requirements_v2.lock.txt', ROOT / 'docs/CAPRA_COPACK_UNIFIED_ALGORITHM_DESIGN.md',
    ]
    return {p.relative_to(ROOT).as_posix(): hash_file(p) for p in sorted(set(files))}


def v1_cells(r10):
    """Preserve the actual frozen inventory and preserve each pair's R10 ordering."""
    instances = defaultdict(list)
    for cell in r10['cells']:
        if cell['method'] in (BASELINE, COPACK):
            instances[cell['scenario'], cell['seed']].append(cell)
    cells = []
    columns = (
        'scenario', 'instance', 'seed', 'runtime_seed', 'expected_job_count',
        'workload', 'cluster', 'responses', 'workload_sha256', 'cluster_sha256',
        'responses_sha256',
    )
    for (scenario, seed), pair in instances.items():
        if {cell['method'] for cell in pair} != {BASELINE, COPACK} or len(pair) != 2:
            raise ValueError(f'Invalid R10 pair for {scenario}/{seed}')
        if any(pair[0][key] != pair[1][key] for key in columns):
            raise ValueError(f'R10 pair has different inputs for {scenario}/{seed}')
        methods = [cell['method'] for cell in pair]
        siblings = [s for n, s in instances if n == scenario]
        if scenario in ('E1', 'E2', 'E3', 'E4') and seed == min(siblings):
            methods.append(FIXED)
        provenance = f'data/copack_opportunity_r10/provenance/{pair[0]["instance"]}.json'
        for method in methods:
            cells.append({
                'index': len(cells) + 1, 'method': method,
                **{key: pair[0][key] for key in columns},
                'provenance': provenance, 'provenance_sha256': hash_file(ROOT / provenance),
            })
    if {c['scenario'] for c in cells} != {f'E{i}' for i in range(1, 7)}:
        raise ValueError('R10 scenario inventory changed')
    return cells


def verify_input(cell):
    for key in ('workload', 'cluster', 'responses', 'provenance'):
        if hash_file(ROOT / cell[key]) != cell[key + '_sha256']:
            raise ValueError(f'FROZEN_INPUT_CHANGED {cell[key]}')


def closed_loop_cells(manifest_path, first_index, stage_interval):
    """Freeze deterministic synthetic paired workloads for the conditional large runs."""
    from .snapshots import PROFILES, physical_nodes

    synthetic = manifest_path.resolve().parent / f'{manifest_path.stem}-inputs' / 'large'
    cells = []
    profile = PROFILES['original']
    profile_hash = hash_file(ROOT / profile)
    applications = ('cifar10', 'bert', 'cifar10', 'bert', 'deepspeech2', 'imagenet')
    batches = {'cifar10': 2048, 'bert': 384, 'deepspeech2': 320, 'imagenet': 128}
    for scale in (256, 1024, 2048):
        seed = 20261130 + scale
        rng = random.Random(seed)
        directory = synthetic / f'gpu{scale}'
        nodes = physical_nodes({'gpus': scale, 'types': 3, 'type_skew': False})
        # Node GPU widths and labels come from the profiled snapshot topology.
        # Keep original three-CPU/62.5-RAM proportional reference on all nodes.
        nodes = [{**node, 'cpu': 24, 'ram': 500} for node in nodes]
        cluster = directory / 'cluster.json'
        workload = directory / 'workload.csv'
        provenance = directory / 'provenance.json'
        write_new(cluster, nodes)
        with workload.open('x', encoding='utf-8', newline='') as output:
            writer = csv.writer(output, lineterminator='\n')
            writer.writerow(('name', 'time', 'application', 'num_replicas', 'batch_size'))
            for wave in range(8):
                wave_apps = [applications[i % len(applications)] for i in range(scale // 4)]
                rng.shuffle(wave_apps)
                for ordinal, app in enumerate(wave_apps):
                    writer.writerow((f'{app}-v1-large-{scale}-{wave}-{ordinal:04d}',
                                     wave * stage_interval * 3, app, 2, batches[app]))
        write_new(provenance, {
            'kind': 'DETERMINISTIC_SYNTHETIC_SIMULATOR_INPUT', 'seed': seed,
            'scale_gpus': scale, 'nodes': len(nodes), 'wave_count': 8,
            'wave_separation_seconds': stage_interval * 3, 'jobs_per_wave': scale // 4,
            'application_cycle_before_wave_shuffle': list(applications),
            'target_gpu_replicas': 2, 'target_batches': batches,
            'actual_job_contracts': 'selected independently each round by shared SmartGpuStage',
            'response_profile': profile, 'response_profile_sha256': profile_hash,
            'cluster_sha256': hash_file(cluster), 'workload_sha256': hash_file(workload),
        })
        inputs = {
            key: path.relative_to(ROOT).as_posix()
            for key, path in (('workload', workload), ('cluster', cluster), ('provenance', provenance))
        }
        for method in (BASELINE, COPACK):
            cells.append({
                'index': first_index + len(cells), 'tier': 'conditional_large', 'gpus': scale,
                'scenario': f'LG{scale}', 'instance': f'LG{scale}_seed{seed}',
                'seed': seed, 'runtime_seed': 0, 'method': method, 'expected_job_count': 2 * scale,
                **inputs, **{f'{key}_sha256': hash_file(ROOT / path) for key, path in inputs.items()},
                'responses': profile, 'responses_sha256': profile_hash,
            })
    return cells


def manifest_cells(manifest):
    return [*manifest['cells'], *manifest.get('large_cells', ())]


def freeze(args):
    from .snapshots import experiment_plan

    if not args.manifest.resolve().is_relative_to(RUN.resolve()) or args.manifest.exists():
        raise ValueError('FREEZE_REQUIRES_A_NEW_V1_MANIFEST_PATH')
    head = git('rev-parse', 'HEAD')
    git('merge-base', '--is-ancestor', FROZEN_SPEC, head)
    # Close the validation gate before producing a formal manifest. The receipt is
    # tracked on the same commit as the tested source or in a later evidence commit.
    validation = read_json(args.validation)
    if validation.get('status') != 'PASS' or not validation.get('command'):
        raise ValueError('The correctness receipt must show PASS and the test command')
    validation_revision = validation['tested_commit']
    git('merge-base', '--is-ancestor', validation_revision, head)
    source = source_hashes()
    changed_since_validation = set(git('diff', '--name-only', validation_revision, head).splitlines())
    changed_since_validation |= set(git('diff', '--name-only', 'HEAD').splitlines())
    changed_since_validation |= set(git('ls-files', '--others', '--exclude-standard').splitlines())
    if changed_since_validation & set(source):
        raise ValueError(f'Source changed after correctness testing: {changed_since_validation & set(source)}')
    r10 = read_json(ROOT / R10_MANIFEST)
    cells = v1_cells(r10)
    for cell in cells:
        verify_input(cell)
    large = closed_loop_cells(args.manifest, len(cells) + 1, r10['interval'])
    manifest = {
        'schema': 'CAPRA_COPACK_UNIFIED_V1', 'frozen_utc': utc(), 'freeze_commit': head,
        'frozen_spec': FROZEN_SPEC, 'source_sha256': source,
        'validation': {'file': args.validation.resolve().relative_to(ROOT).as_posix(),
                       'sha256': hash_file(args.validation), 'tested_commit': validation_revision},
        'r10_manifest': R10_MANIFEST, 'r10_manifest_sha256': hash_file(ROOT / R10_MANIFEST),
        'numeric_environment': NUMERIC_ENV, 'gpu_stage': 'SmartGpuStage',
        'uniform_application_costs': True, 'interval': r10['interval'],
        'horizon': r10['horizon'], 'max_rounds': r10['max_rounds'],
        'shared_stop_rules': r10['stop_rules'],
        'cell_window_seconds': r10['logical_cell_limit_seconds'],
        'simulation_hard_seconds': r10['simulation_command_cap_seconds'],
        'batch_window_seconds': 12 * 3600, 'snapshot_deadline_seconds': SNAPSHOT_DEADLINES,
        'decision_wall_time_in_jct': False, 'cells': cells, 'large_cells': large,
        'large_gate': {'after_all_primary_cells_attempted': True,
                       'requires_published_shared_controller_microbenchmark_per_size': True,
                       'reserve_per_method_seconds': r10['simulation_command_cap_seconds']},
        'snapshots': experiment_plan(),
        'snapshot_caps': {'case_seconds': 1800, 'phase_seconds': 6 * 3600,
                          'fixture_repeats': 30, 'upstream_repeats': 30},
    }
    write_new(args.manifest, manifest)
    return 0


def verify_manifest(path):
    manifest = read_json(path)
    if manifest['schema'] != 'CAPRA_COPACK_UNIFIED_V1':
        raise ValueError('Unexpected experiment schema')
    git('merge-base', '--is-ancestor', manifest['freeze_commit'], git('rev-parse', 'HEAD'))
    if hash_file(ROOT / manifest['validation']['file']) != manifest['validation']['sha256']:
        raise ValueError('CORRECTNESS_RECEIPT_CHANGED')
    if source_hashes() != manifest['source_sha256']:
        raise ValueError('FROZEN_SOURCE_CHANGED')
    for cell in manifest_cells(manifest):
        verify_input(cell)
    return manifest


class CompressedJournal:
    """Use independently readable gzip parts and close each frame before the next round."""

    def __init__(self, directory, stem):
        self.directory = directory
        self.stem = stem
        self.index = 0
        self.size = 0
        self.bytes = 0

    def write(self, rows):
        payload = ''.join(
            json.dumps(row, ensure_ascii=False, default=str, allow_nan=False) + '\n'
            for row in rows
        ).encode('utf-8')
        self.write_bytes(payload)

    def write_bytes(self, payload):
        if not payload:
            return
        zipped = gzip.compress(payload, compresslevel=3, mtime=0)
        if not self.index or self.size + len(zipped) > FILE_CAP:
            self.index += 1
            self.size = 0
        with (self.directory / f'{self.stem}.{self.index:04}.jsonl.gz').open('ab') as out:
            out.write(zipped)
        self.bytes += len(zipped)
        self.size += len(zipped)


class PrefixAudit:
    """Bound the tracer spool and synchronously persist full frames as it fills."""

    CAPACITY = 2 * 1024 * 1024

    def __init__(self, journal, round_id):
        self.journal = journal
        self.round_id = round_id
        self.buffer = bytearray()

    def __call__(self, prefix):
        from .scoring import SearchCutoff

        row = {'round': self.round_id, 'prefix': prefix}
        line = (json.dumps(row, ensure_ascii=False, default=str, allow_nan=False) + '\n').encode('utf-8')
        if len(line) > self.CAPACITY:
            raise SearchCutoff('AUDIT_CUTOFF')
        if len(self.buffer) + len(line) > self.CAPACITY:
            try:
                self.flush()
            except OSError as error:
                raise SearchCutoff('AUDIT_CUTOFF') from error
        self.buffer.extend(line)

    def flush(self):
        self.journal.write_bytes(self.buffer)
        self.buffer.clear()


def peak_rss_bytes():
    if sys.platform != 'win32':
        import resource
        value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return value if sys.platform == 'darwin' else value * 1024
    import ctypes as C
    from ctypes import wintypes as W

    class MemoryCounters(C.Structure):
        _fields_ = [
            ('cb', W.DWORD), ('PageFaultCount', W.DWORD),
            ('PeakWorkingSetSize', C.c_size_t), ('WorkingSetSize', C.c_size_t),
            ('QuotaPeakPagedPoolUsage', C.c_size_t), ('QuotaPagedPoolUsage', C.c_size_t),
            ('QuotaPeakNonPagedPoolUsage', C.c_size_t), ('QuotaNonPagedPoolUsage', C.c_size_t),
            ('PagefileUsage', C.c_size_t), ('PeakPagefileUsage', C.c_size_t),
        ]

    kernel = C.WinDLL('kernel32', use_last_error=True)
    kernel.GetCurrentProcess.restype = W.HANDLE
    psapi = C.WinDLL('psapi', use_last_error=True)
    psapi.GetProcessMemoryInfo.argtypes = [W.HANDLE, C.POINTER(MemoryCounters), W.DWORD]
    info = MemoryCounters(cb=C.sizeof(MemoryCounters))
    if not psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(), C.byref(info), info.cb):
        raise C.WinError(C.get_last_error())
    return info.PeakWorkingSetSize


def quantiles(values):
    data = sorted(x for x in values if isinstance(x, (int, float)) and math.isfinite(x))
    if not data:
        return {'n': 0, 'p50': None, 'p95': None, 'p99': None, 'max': None}
    return {
        'n': len(data), 'p50': data[math.ceil(.50 * len(data)) - 1],
        'p95': data[math.ceil(.95 * len(data)) - 1],
        'p99': data[math.ceil(.99 * len(data)) - 1], 'max': data[-1],
    }


def verify_round(jobs, allocations, record, profile, costs):
    """Reconstruct published capacities, protection, GPU contract and exact score."""
    from .models import digest
    from .scoring import resource_units

    contracts = record.get('contracts')
    if contracts is None or set(allocations) != set(contracts):
        raise ValueError('UPSTREAM_GPU_CONTRACT_SET_CHANGED')
    if digest(contracts) != record['selected_contracts']:
        raise ValueError('UPSTREAM_GPU_CONTRACT_DIGEST_CHANGED')
    witness = record['witness']
    physical = witness['physical']
    node_usage = {node: [0, 0, 0] for node in witness['nodes']}
    for name in witness['retained']:
        item = physical[name]['allocation']
        for index, field in enumerate(('gpus', 'cpu', 'ram')):
            node_usage[item['node']][index] += item[field]

    score, delay_sum, moved = 0, 0, 0
    original = [0, 0, 0]
    locked = set(witness['locked'])

    def eval_row(name, item, job):
        prior = physical.get(name, {}).get('allocation')
        gpu_key = tuple(item[k] for k in ('node', 'gpu_type', 'gpus'))
        old_key = tuple(prior[k] for k in ('node', 'gpu_type', 'gpus')) if prior else None
        if name in locked:
            if any(item[k] != prior[k] for k in ('node', 'gpu_type', 'gpus', 'cpu', 'ram')):
                raise ValueError(f'LOCK_CHANGED {name}')
            delay = Fraction(*physical[name]['remaining'])
        elif old_key != gpu_key:
            delay = Fraction(str(costs[job.app_name][item['gpu_type']]))
        else:
            delay = Fraction(0)
        delay_us = round(delay * 1_000_000)
        reference = Fraction(*witness['reference'][name])
        if name in witness['fixed_unprofiled']:
            if any(value != witness['placements'][name][field] for field, value in item.items()
                   if field in ('node', 'gpu_type', 'gpus', 'cpu', 'ram')):
                raise ValueError(f'UNPROFILED_CHANGED {name}')
            rho = reference
        else:
            rho = profile.rho(job.app_name, item['gpus'], item['cpu'], item['ram'])
        if rho < reference:
            raise ValueError(f'PROTECTION_FAILED {name}')
        horizon = 180_000_000
        contribution = 1_000_000_000 * rho * max(0, horizon - delay_us) // (reference * horizon)
        return contribution, delay_us, int(prior is not None and prior['node'] != item['node']), rho

    for job in jobs:
        if job.name not in contracts:
            continue
        contract = contracts[job.name]
        allocation = allocations[job.name]
        observed = (job.current_cluster, tuple(job.placement), job.atomic_bsz, job.accum_steps)
        expected = (contract['gpu_type'], tuple(contract['shape']),
                    contract['atomic_bsz'], contract['accum_steps'])
        if observed != expected or (allocation.gpu_type, allocation.gpus) != (expected[0], sum(expected[1])):
            raise ValueError(f'GPU_CONTRACT_CHANGED {job.name}: {observed} vs {expected}')
        node = witness['nodes'][allocation.node]
        allowed = contract['allowed_nodes']
        if (node['gpu_type'] != allocation.gpu_type or
                (allowed is not None and allocation.node not in allowed)):
            raise ValueError(f'NODE_OR_AFFINITY_CHANGED {job.name}')
        cpu, ram = resource_units(allocation.cpu), resource_units(allocation.ram)
        assert min(cpu, ram) > 0
        item = {'node': allocation.node, 'gpu_type': allocation.gpu_type, 'gpus': allocation.gpus,
                'cpu': cpu, 'ram': ram}
        for index, quantity in enumerate((allocation.gpus, cpu, ram)):
            node_usage[allocation.node][index] += quantity
        contribution, delay, migration, rho = eval_row(job.name, item, job)
        if allocation.rho != float(rho) or job.capra_rho != float(rho):
            raise ValueError(f'EXECUTED_RESPONSE_CHANGED {job.name}')
        score += contribution
        delay_sum += delay
        moved += migration
        for i, value in enumerate(eval_row(job.name, witness['placements'][job.name], job)[:3]):
            original[i] += value
    for node, used in node_usage.items():
        if any(quantity > witness['nodes'][node][field]
               for quantity, field in zip(used, ('gpus', 'cpu', 'ram'))):
            raise ValueError(f'INDEPENDENT_CAPACITY_FAILURE {node}')
    observed_key = (-score, delay_sum, moved)
    w_key = (-original[0], original[1], original[2])
    reported = record['score']
    if ((score, delay_sum, moved) != (reported['F'], reported['D'], reported['M'])
            or w_key != tuple(record['witness_key'])
            or observed_key > w_key
            or (observed_key < w_key) != record['improved']):
        raise ValueError(f'PUBLISHED_SCORE_CHANGED {observed_key} {w_key} {reported}')
    return {'contracts_verified': len(contracts), 'node_usage': node_usage,
            'score_key': observed_key, 'witness_key': w_key}


def write_job_evidence(output, metrics, now, status):
    jobs = []
    for name, trace in sorted(metrics.items()):
        row = {'job': name, **trace}
        row['arrived'] = trace['arrival'] <= now
        row['complete'] = trace['completion'] is not None
        row['jct'] = trace['completion'] - trace['arrival'] if row['complete'] else None
        row['censor_time'] = max(0, now - trace['arrival']) if not row['complete'] else None
        jobs.append(row)
    with (output / 'per_job.csv').open('x', newline='', encoding='utf-8') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(jobs[0]))
        writer.writeheader()
        writer.writerows(jobs)
    complete = [job['jct'] for job in jobs if job['complete']]
    all_finished = len(complete) == len(jobs) and status == 'COMPLETE'
    by_application = defaultdict(list)
    for job in jobs:
        by_application[job['application']].append(job)
    return {
        'job_count': len(jobs), 'arrived': sum(job['arrived'] for job in jobs),
        'completed': len(complete), 'censored': len(jobs) - len(complete),
        'mean_jct': statistics.fmean(complete) if all_finished else None,
        'jct_quantiles': quantiles(complete if all_finished else ()),
        'makespan': max(job['completion'] for job in jobs) - min(job['arrival'] for job in jobs)
        if all_finished else None,
        'simulation_seconds': now,
        'application': {
            app: {'total': len(rows), 'completed': sum(row['complete'] for row in rows),
                  'mean_jct': statistics.fmean(row['jct'] for row in rows)
                  if all_finished else None}
            for app, rows in sorted(by_application.items())
        },
        'waiting_seconds_observed': sum(job['waiting'] for job in jobs),
        'training_seconds_observed': sum(job['training'] for job in jobs),
        'recovery_seconds_observed': sum(job['recovery'] for job in jobs),
    }


def run_child(args):
    """Execute exactly one closed-loop simulator attempt in an owned process."""
    from capra.contracts import Node
    from capra.costs import application_costs
    from capra.copack_unified.profiles import ExactProfile
    from capra.copack_unified.runtime import UnifiedController
    from capra.gpu_stage_r3 import SmartGpuStage
    from capra.protocol_copack_r8 import StopTracker
    from capra.r10.common import make_jobs, read_csv
    from capra.runtime_direct_eval_r6 import advance_jobs
    from capra.upstream import import_audit
    import numpy as np

    manifest = read_json(args.manifest)
    cell = next(c for c in manifest_cells(manifest) if c['index'] == args.cell)
    verify_input(cell)
    if any(os.environ.get(key) != value for key, value in NUMERIC_ENV.items()):
        raise ValueError('NUMERIC_ENVIRONMENT_CHANGED')
    start_wall, start_cpu = time.monotonic(), time.process_time()
    nodes = [Node(**node) for node in read_json(ROOT / cell['cluster'])]
    rows = read_csv(ROOT / cell['workload'])
    if len(rows) != len({row['name'] for row in rows}) or len(rows) != cell['expected_job_count']:
        raise ValueError('FROZEN_WORKLOAD_COUNT_OR_ID')
    seed = cell['runtime_seed']
    random.seed(seed)
    np.random.seed(seed)
    jobs = make_jobs(rows, nodes)
    costs = application_costs(jobs)
    profile = ExactProfile(ROOT / cell['responses'])
    stage = SmartGpuStage(nodes, manifest['interval'], uniform_costs=True)
    controller = UnifiedController(stage, nodes, profile)
    entries = {row['name']: {
        'application': row['application'], 'arrival': float(row['time']),
        'completion': None, 'waiting': 0., 'training': 0., 'recovery': 0.,
    } for row in rows}
    output = args.output
    write_new(output / 'cluster.json', [asdict(node) for node in nodes])
    write_new(output / 'start.json', {
        'cell': cell, 'manifest_sha256': hash_file(args.manifest),
        'utc': utc(), 'command': [sys.executable, *sys.argv],
        'interval': manifest['interval'], 'environment': NUMERIC_ENV,
        'stage': f'{type(stage).__module__}.{type(stage).__qualname__}',
        'solver': 'CVXPY SCIPY/HiGHS, inherited SmartGpuStage settings',
        'decision_wall_time_in_jct': False, 'import_audit': import_audit(),
    })
    round_journal = CompressedJournal(output, 'rounds')
    certificate_journal = CompressedJournal(output, 'prefix_certificates')
    current, timings = {}, defaultdict(list)
    status, now, completed, accepted, used_witness, round_count, migrations = 'MAX_ROUNDS', 0., 0, 0, 0, 0, 0
    tracker = StopTracker()
    try:
        for rid in range(manifest['max_rounds']):
            if time.monotonic() >= args.soft_deadline:
                status = 'TIMEOUT'
                break
            if args.stop_file.exists():
                status = 'STOPPED'
                break
            live = {job.name: job for job in jobs if job.completion_time is None}
            current = {name: placement for name, placement in current.items() if name in live}
            begin, cpu = time.perf_counter(), time.process_time()
            prefix_audit = PrefixAudit(certificate_journal, rid)
            current, result = controller.decide(
                jobs, now, current, method=cell['method'], round_id=rid, audit=prefix_audit,
            )
            prefix_audit.flush()
            decision_wall = time.perf_counter() - begin
            cpu_seconds = time.process_time() - cpu
            rss = peak_rss_bytes()
            decision_status = result.get('status')
            independent_audit = None
            if decision_status != 'PUBLISHED':
                status = decision_status or 'IMPLEMENTATION_ERROR'
                executions = ()
            else:
                independent_audit = verify_round(jobs, current, result, profile, costs)
                executions = advance_jobs(jobs, current, now, manifest['interval'])
                for event in executions:
                    job = entries[event['job']]
                    for component in ('waiting', 'training', 'recovery'):
                        job[component] += event[component]
                    job['completion'] = event['completion_time']
            round_count += 1
            completed = sum(job['completion'] is not None for job in entries.values())
            accepted += bool(result.get('improved'))
            used_witness += bool(result.get('used_witness'))
            migrations += sum(t.get('kind') == 'migration' for t in result.get('transitions', []))
            round_journal.write([{
                'round': rid, 'simulated_time': now, 'decision_seconds_measured': decision_wall,
                'decision_cpu_core_seconds_measured': cpu_seconds, 'peak_rss_bytes': rss,
                'independent_audit': independent_audit,
                'selected': len(current), 'arrived_unfinished': sum(j.submission_time <= now for j in live.values()),
                'decision': result, 'execution': executions,
            }])
            for key in ('gpu_stage_seconds', 'copack_seconds', 'decision_seconds'):
                timings[key].append(result.get(key))
            timings['decision_cpu_core_seconds'].append(cpu_seconds)
            if decision_status != 'PUBLISHED':
                break
            now += manifest['interval']
            append_line(output / 'progress.jsonl', {
                'utc': utc(), 'round': rid, 'simulated_time': now, 'completed': completed,
                'total': len(jobs), 'status': decision_status, 'elapsed': time.monotonic() - start_wall,
            })
            if rid % 10 == 0 or completed == len(jobs):
                print(f'cell={args.cell} round={rid} completed={completed}/{len(jobs)}', flush=True)
            if completed == len(jobs):
                status = 'COMPLETE'
                break
            stop = tracker.update(now >= max(row['arrival'] for row in entries.values()), executions, decision_wall)
            if stop:
                status = str(stop)
                break
    except Exception:
        status = 'IMPLEMENTATION_ERROR'
        (output / 'failure.txt').write_text(traceback.format_exc(), encoding='utf-8')
    result = write_job_evidence(output, entries, now, status)
    write_new(output / 'termination.json', {
        'status': status, 'utc': utc(), 'rounds': round_count, **result,
        'timing': {key: quantiles(values) for key, values in timings.items()},
        'peak_rss_bytes': peak_rss_bytes(), 'cpu_core_seconds': time.process_time() - start_cpu,
        'wall_seconds': time.monotonic() - start_wall, 'migrations': migrations,
        'prefix_log_compressed_bytes': certificate_journal.bytes,
        'round_log_compressed_bytes': round_journal.bytes,
        'witness_return_count': used_witness, 'improved_count': accepted,
    })
    return int(status == 'IMPLEMENTATION_ERROR')


@contextmanager
def exclusive_window(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open('x', encoding='utf-8') as handle:
            handle.write(f'{os.getpid()} {utc()}\n')
    except FileExistsError as error:
        raise RuntimeError(f'Experiment owner exists: {path}') from error
    try:
        yield
    finally:
        path.unlink()


def owned_run(command, destination, hard_deadline):
    environment = {
        **os.environ, **NUMERIC_ENV, 'PYTHONUTF8': '1', 'PYTHONDONTWRITEBYTECODE': '1',
        'PYTHONPATH': str(ROOT / 'src'),
    }
    # Reuse the existing process-tree owner on Windows. On POSIX use a new
    # session so timeout cleanup cannot signal the coordinating process.
    if sys.platform == 'win32':
        sys.path.insert(0, str(ROOT / 'scripts'))
        from scenario_control import Owned
    with (destination / 'stdout_stderr.log').open('xb') as log:
        if sys.platform == 'win32':
            owner = Owned(command, log, environment)
            process = owner.child
        else:
            process = subprocess.Popen(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
                                       start_new_session=True, env=environment)
        timed_out = False
        try:
            process.wait(timeout=max(.01, hard_deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            timed_out = True
        finally:
            if sys.platform == 'win32':
                cleanup = owner.close()
            else:
                # No descendants are expected, but clean the group even if the
                # direct child has already exited.
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait(timeout=10)
                cleanup = {'mechanism': 'POSIX process group'}
        return {'timed_out': timed_out, 'return_code': process.returncode, 'cleanup': cleanup}


def run_batch(args):
    window = args.output.resolve()
    if not window.is_relative_to(RUN.resolve()):
        raise ValueError(f'V1 artifacts must stay under {RUN}')
    manifest = verify_manifest(args.manifest)
    benchmark = read_json(args.benchmark)
    if args.benchmark.resolve().parent != window or benchmark['manifest_sha256'] != hash_file(args.manifest):
        raise ValueError('BENCHMARK_RECEIPT_DOES_NOT_MATCH_WINDOW_OR_MANIFEST')
    if set(benchmark['scales_observed']) != set(SNAPSHOT_DEADLINES):
        raise ValueError('MICROBENCHMARK_MISSING_SCALES')
    stop_file = window / 'STOP_REQUEST'
    ledger = window / 'attempts.jsonl'
    with exclusive_window(window / 'OWNER.lock'):
        receipt_path = window / 'window.json'
        deadline = time.monotonic() + manifest['batch_window_seconds']
        if not receipt_path.exists():
            write_new(receipt_path, {
                'start_utc': utc(), 'end_epoch': time.time() + manifest['batch_window_seconds'],
                'manifest_sha256': hash_file(args.manifest),
            })
        else:
            receipt = read_json(receipt_path)
            if receipt['manifest_sha256'] != hash_file(args.manifest):
                raise ValueError('WINDOW_MANIFEST_CHANGED')
            deadline = time.monotonic() + max(0., receipt['end_epoch'] - time.time())
        window_attempts = defaultdict(int)
        last_status = {}
        complete = set()
        if ledger.exists():
            for line in ledger.read_text('utf-8').splitlines():
                attempt = json.loads(line)
                window_attempts[attempt['cell']] = max(window_attempts[attempt['cell']], attempt['attempt'])
                last_status[attempt['cell']] = attempt['status']
                if attempt.get('status') == 'COMPLETE':
                    complete.add(attempt['cell'])
        primary_indices = set(c['index'] for c in manifest['cells'])
        shared_scales = {
            entry['gpu_count'] for entry in benchmark['results']
            if entry.get('statuses', {}).get('upstream:PUBLISHED', 0)
        }
        reserved_large = set()
        for cell in manifest_cells(manifest):
            index = cell['index']
            if args.cells is not None and index not in args.cells:
                continue
            if index in complete or (window_attempts[index] and not args.retry_incomplete):
                continue
            is_large = cell.get('tier') == 'conditional_large'
            if is_large:
                scale = cell['gpus']
                pending_pair = [c for c in manifest['large_cells']
                                if c['gpus'] == scale and c['index'] not in complete
                                and not (window_attempts[c['index']] and not args.retry_incomplete)]
                reason = None
                if args.primary_only:
                    reason = 'PRIMARY_ONLY_REQUESTED'
                elif not primary_indices <= {i for i, status in last_status.items() if status != 'RUNNING'}:
                    reason = 'PRIMARY_CELLS_STILL_PENDING'
                elif scale not in shared_scales:
                    reason = 'NO_PUBLISHED_SHARED_CONTROLLER_SNAPSHOT_AT_SCALE'
                elif scale not in reserved_large and (
                        time.monotonic() + 15 + len(pending_pair) * manifest['simulation_hard_seconds'] >= deadline):
                    reason = 'INSUFFICIENT_WINDOW_FOR_FULL_PAIRED_CELL_CAPS'
                if reason is not None:
                    append_line(window / 'large_pending.jsonl', {
                        'cell': index, 'instance': cell['instance'], 'method': cell['method'],
                        'status': 'PENDING', 'reason': reason, 'utc': utc(),
                    })
                    continue
                reserved_large.add(scale)
            if stop_file.exists() or time.monotonic() + 15 >= deadline:
                break
            attempt = window_attempts[index] + 1
            output = window / f'cell{index:03}' / f'attempt{attempt:02}'
            output.mkdir(parents=True, exist_ok=False)
            hard = min(deadline, time.monotonic() + manifest['simulation_hard_seconds'])
            command = [sys.executable, '-X', 'utf8', '-B', str(SCRIPT), 'run-child',
                       '--manifest', str(args.manifest.resolve()), '--cell', str(index),
                       '--output', str(output), '--soft-deadline', str(hard - 12),
                       '--stop-file', str(stop_file)]
            context = {'cell': index, 'attempt': attempt, 'file': str(output.relative_to(ROOT))}
            append_line(ledger, {**context, 'status': 'RUNNING', 'command': command, 'utc': utc()})
            print(f'Executing V1 cell {index} {cell["instance"]} {cell["method"]} attempt {attempt}', flush=True)
            process = owned_run(command, output, hard)
            termination = output / 'termination.json'
            status = read_json(termination)['status'] if termination.exists() else (
                'CENSORED_HARD_TIMEOUT' if process['timed_out'] else 'IMPLEMENTATION_ERROR')
            append_line(ledger, {**context, 'status': status, 'utc': utc(), 'process': process})
            last_status[index] = status
            window_attempts[index] = attempt
            if status == 'COMPLETE':
                complete.add(index)
            if not is_large and status in ('IMPLEMENTATION_ERROR', 'HANDOFF_FAILURE', 'UNSUPPORTED_DP_CONTRACT',
                                           'UNSUPPORTED_PARALLEL_MODE'):
                return 1
    return 0


def benchmark_child(args):
    from .profiles import ExactProfile
    from .snapshots import measure_fixture, measure_upstream

    case = next(c for c in read_json(args.manifest)['snapshots'] if c['case'] == args.case)
    if hash_file(ROOT / case['profile']) != case['profile_sha256']:
        raise ValueError('SNAPSHOT_PROFILE_CHANGED')
    if any(os.environ.get(key) != value for key, value in NUMERIC_ENV.items()):
        raise ValueError('NUMERIC_ENVIRONMENT_CHANGED')
    profile = ExactProfile(ROOT / case['profile'])
    directory = args.output
    write_new(directory / 'case.json', case)
    rows = CompressedJournal(directory, 'measurements')
    prefixes = CompressedJournal(directory, 'prefix_certificates')
    statuses = defaultdict(int)
    timings = defaultdict(lambda: defaultdict(list))
    scopes = [(measure_fixture, 'fixture')]
    if case['upstream_supported']:
        scopes.append((measure_upstream, 'upstream'))
    peak_rss = 0
    for action, kind in scopes:
        for index in range(case['repeats']):
            if time.monotonic() >= args.soft_deadline or args.stop_file.exists():
                break
            audit = PrefixAudit(prefixes, index + (1000 if kind == 'upstream' else 0))
            try:
                result = action(case, index, profile, audit)
                audit.flush()
            except Exception:
                result = {'record': {}, 'error': traceback.format_exc()}
                statuses[f'{kind}:IMPLEMENTATION_ERROR'] += 1
                rows.write([{'mode': kind, 'repetition': index, **result}])
                break
            decision_status = result['record'].get('status', 'UNREPORTED')
            statuses[f'{kind}:{decision_status}'] += 1
            rss = peak_rss_bytes()
            peak_rss = max(rss, peak_rss)
            rows.write([{'mode': kind, 'repetition': index, 'peak_rss_bytes': rss, **result}])
            for key in ('gpu_stage_seconds', 'copack_seconds', 'controller_seconds', 'cpu_core_seconds'):
                timings[kind][key].append(result.get(key))
    write_new(directory / 'termination.json', {
        'case': args.case, 'gpu_count': case['gpus'],
        'status': 'COMPLETE' if sum(statuses.values()) == case['repeats'] * len(scopes)
        and not any('ERROR' in key for key in statuses) else 'PARTIAL',
        'fixture_samples': len(timings['fixture']['copack_seconds']),
        'upstream_samples': len(timings['upstream']['controller_seconds']),
        'unsupported_upstream': None if case['upstream_supported'] else 'NO_VENDOR_PROFILES_FOR_8_TYPES',
        'statuses': statuses, 'peak_rss_bytes': peak_rss,
        'timing': {
            kind: {key: quantiles(values) for key, values in series.items()}
            for kind, series in timings.items()
        },
    })
    return 0


def benchmark_batch(args):
    window = args.output.resolve()
    if not window.is_relative_to(RUN.resolve()):
        raise ValueError(f'V1 artifacts must stay under {RUN}')
    manifest = verify_manifest(args.manifest)
    stop = window / 'STOP_REQUEST'
    ledger = window / 'snapshot_attempts.jsonl'
    with exclusive_window(window / 'OWNER.lock'):
        started = read_json(window / 'window.json') if (window / 'window.json').exists() else None
        manifest_hash = hash_file(args.manifest)
        if started is None:
            start_epoch = time.time()
            started = {'manifest_sha256': manifest_hash, 'start_utc': utc(),
                       'benchmark_end_epoch': start_epoch + manifest['snapshot_caps']['phase_seconds'],
                       'end_epoch': start_epoch + manifest['batch_window_seconds']}
            write_new(window / 'window.json', started)
        if started['manifest_sha256'] != manifest_hash:
            raise ValueError('WINDOW_MANIFEST_CHANGED')
        phase_end = min(started['end_epoch'], started.get('benchmark_end_epoch', started['end_epoch']))
        hard = time.monotonic() + max(0., phase_end - time.time())
        selected = [case for case in manifest['snapshots']
                    if args.cases is None or case['case'] in args.cases]
        if len(selected) == len(manifest['snapshots']):
            # Cover every scale before a stalled upper-stage case can use the budget.
            selected.sort(key=lambda case: ((case['case'] - 1) % 9, case['gpus']))
        outcomes = []
        for case in selected:
            if stop.exists() or time.monotonic() + 15 >= hard:
                break
            index = case['case']
            root = window / f'snapshot{index:03}'
            tries = sorted(root.glob('attempt*'))
            if tries:
                last = tries[-1] / 'termination.json'
                if last.exists():
                    value = read_json(last)
                    if value['status'] == 'COMPLETE' or not args.retry_incomplete:
                        outcomes.append(value)
                        continue
                elif not args.retry_incomplete:
                    outcomes.append({'case': index, 'gpu_count': case['gpus'], 'status': 'CENSORED'})
                    continue
            output = root / f'attempt{len(tries) + 1:02}'
            output.mkdir(parents=True, exist_ok=False)
            cap = min(hard, time.monotonic() + manifest['snapshot_caps']['case_seconds'])
            command = [sys.executable, '-X', 'utf8', '-B', str(SCRIPT), 'benchmark-child',
                       '--manifest', str(args.manifest.resolve()), '--case', str(index),
                       '--output', str(output), '--soft-deadline', str(cap - 12), '--stop-file', str(stop)]
            append_line(ledger, {'case': index, 'output': str(output), 'status': 'RUNNING',
                                 'utc': utc(), 'command': command})
            print(f'Benchmarking V1 case {index} {case["gpus"]} GPU', flush=True)
            process = owned_run(command, output, cap)
            termination = output / 'termination.json'
            value = read_json(termination) if termination.exists() else {
                'case': index, 'gpu_count': case['gpus'],
                'status': 'CENSORED' if process['timed_out'] else 'IMPLEMENTATION_ERROR',
            }
            outcomes.append(value)
            append_line(ledger, {'case': index, 'output': str(output), 'status': value['status'],
                                 'utc': utc(), 'process': process})
        write_new(window / f'summary{len(list(window.glob("summary*.json"))) + 1:02}.json', {
            'manifest_sha256': manifest_hash, 'utc': utc(), 'results': outcomes,
            'pending': [case['case'] for case in selected if not any(
                row['case'] == case['case'] for row in outcomes)],
            'scales_observed': sorted({row['gpu_count'] for row in outcomes if row.get('fixture_samples')}),
        })
    return 0


def summarize(args):
    manifest = read_json(args.manifest)
    window = args.output
    overall = []
    first = {}
    pending = {}
    pending_ledger = window / 'large_pending.jsonl'
    if pending_ledger.exists():
        for line in pending_ledger.read_text('utf-8').splitlines():
            row = json.loads(line)
            pending[row['cell']] = row['reason']
    for cell in manifest_cells(manifest):
        attempts = sorted((window / f'cell{cell["index"]:03}').glob('attempt*'))
        record = {}
        for attempt in attempts:
            if (attempt / 'termination.json').exists():
                record = read_json(attempt / 'termination.json')
                if record['status'] == 'COMPLETE':
                    break
        if attempts:
            journals = sorted(attempt.glob('rounds.*.jsonl.gz'))
            if journals:
                with gzip.open(journals[0], 'rt', encoding='utf-8') as stream:
                    round0 = json.loads(next(stream))['decision']
                first[cell['instance'], cell['method']] = (
                    round0.get('gpu_stage_id'), round0.get('selected_contracts'))
        row = {**cell, **record, 'attempts': len(attempts),
               'status': record.get('status', 'CENSORED' if attempts else 'PENDING')}
        if not attempts and cell.get('tier') == 'conditional_large':
            row['pending_reason'] = pending.get(cell['index'], 'NOT_REACHED_IN_EXECUTION_WINDOW')
        overall.append(row)
    by_method = {(row['instance'], row['method']): row for row in overall}
    paired = []
    for baseline in (row for row in overall if row['method'] == BASELINE):
        for method in (COPACK, FIXED):
            key = baseline['instance'], method
            if key not in by_method:
                continue
            comparator = by_method[key]
            baseline_contracts = first.get((baseline['instance'], BASELINE))
            comparator_contracts = first.get(key)
            equal_contracts = (baseline_contracts == comparator_contracts and
                               baseline_contracts is not None and all(baseline_contracts))
            paired_complete = equal_contracts and baseline['status'] == comparator['status'] == 'COMPLETE'
            paired.append({
                'scenario': baseline['scenario'], 'instance': baseline['instance'], 'seed': baseline['seed'],
                'method': method, 'shared_stage_and_first_contracts_verified': equal_contracts,
                'baseline_status': baseline['status'], 'method_status': comparator['status'],
                'baseline_mean_jct': baseline.get('mean_jct'), 'method_mean_jct': comparator.get('mean_jct'),
                'delta_pct': (comparator['mean_jct'] / baseline['mean_jct'] - 1) * 100
                if paired_complete and baseline['mean_jct'] else None,
            })
    write_new(args.summary, {'manifest_sha256': hash_file(args.manifest), 'utc': utc(),
                             'cells': overall, 'pairs': paired})
    with args.summary.with_suffix('.csv').open('x', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(paired[0]))
        writer.writeheader()
        writer.writerows(paired)
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True)
    prepare = commands.add_parser('freeze')
    prepare.add_argument('--manifest', type=Path, required=True)
    prepare.add_argument('--validation', type=Path, required=True)
    prepare.set_defaults(action=freeze)
    batch = commands.add_parser('run')
    batch.add_argument('--manifest', type=Path, required=True)
    batch.add_argument('--output', type=Path, required=True)
    batch.add_argument('--benchmark', type=Path, required=True)
    batch.add_argument('--cells', type=int, nargs='+')
    batch.add_argument('--retry-incomplete', action='store_true')
    batch.add_argument('--primary-only', action='store_true')
    batch.set_defaults(action=run_batch)
    child = commands.add_parser('run-child')
    child.add_argument('--manifest', type=Path, required=True)
    child.add_argument('--cell', type=int, required=True)
    child.add_argument('--output', type=Path, required=True)
    child.add_argument('--soft-deadline', type=float, required=True)
    child.add_argument('--stop-file', type=Path, required=True)
    child.set_defaults(action=run_child)
    benchmark = commands.add_parser('benchmark')
    benchmark.add_argument('--manifest', type=Path, required=True)
    benchmark.add_argument('--output', type=Path, required=True)
    benchmark.add_argument('--cases', type=int, nargs='+')
    benchmark.add_argument('--retry-incomplete', action='store_true')
    benchmark.set_defaults(action=benchmark_batch)
    bench_child = commands.add_parser('benchmark-child')
    bench_child.add_argument('--manifest', type=Path, required=True)
    bench_child.add_argument('--case', type=int, required=True)
    bench_child.add_argument('--output', type=Path, required=True)
    bench_child.add_argument('--soft-deadline', type=float, required=True)
    bench_child.add_argument('--stop-file', type=Path, required=True)
    bench_child.set_defaults(action=benchmark_child)
    summary = commands.add_parser('summarize')
    summary.add_argument('--manifest', type=Path, required=True)
    summary.add_argument('--output', type=Path, required=True)
    summary.add_argument('--summary', type=Path, required=True)
    summary.set_defaults(action=summarize)
    args = parser.parse_args()
    return args.action(args)
