"""Scalability snapshot construction and controlled stage/CoPack measurements."""

from collections import Counter
from fractions import Fraction
import random
import time

from .experiments import COPACK, ROOT, read_json, hash_file, SNAPSHOT_DEADLINES
from .models import GpuContract, NodeCapacity, PhysicalOwner, Placement, Release, Versions, Witness, digest
from .scoring import RESOURCE_SCALE, SearchCutoff
from .witness import quota_at, verify_witness


REAL_TYPES = ('rtx', 'dgx-ext', 'azure', 'dgx')
FIXTURE_TYPES = (*REAL_TYPES, 'fixture-type-4', 'fixture-type-5', 'fixture-type-6', 'fixture-type-7')
APPS = ('cifar10', 'bert', 'deepspeech2', 'imagenet')
PROFILES = {
    'original': 'data/scenarios_r1/responses_original.json',
    'cm': 'data/scenarios_r1/responses_cm.json',
}
SCENARIOS = ('complementary', 'similar', 'mixed')


def experiment_plan():
    """Fully cross queue length with profile mix; rotate other frozen stress axes."""
    r10_cluster = 'configs/copack_opportunity_r10/cluster_E1.json'
    cases = []
    for gpus in SNAPSHOT_DEADLINES:
        for queue_scale in (1, 2, 8):
            for mix_index, mix in enumerate(SCENARIOS):
                ordinal = len(cases) % 9
                workload = {
                    'gpus': gpus, 'arrived_unfinished': gpus * queue_scale,
                    'mix': mix, 'profile': PROFILES['cm' if mix_index == 0 else 'original'],
                    'cold_cache': ordinal % 2 == 0, 'high_lock': ordinal % 3 == 0,
                    'member_churn': 'all_nodes' if ordinal % 3 == 2 else 'stable',
                    'type_skew': ordinal % 3 == 1, 'repeats': 30,
                    'decision_budget_seconds': SNAPSHOT_DEADLINES[gpus],
                }
                workload['profile_sha256'] = hash_file(ROOT / workload['profile'])
                if gpus == 40:
                    workload['cluster'] = {'file': r10_cluster, 'sha256': hash_file(ROOT / r10_cluster)}
                    workload['types'] = 3
                else:
                    workload['types'] = (3, 4, 8)[(ordinal // 3 + ordinal % 3) % 3]
                workload['upstream_supported'] = workload['types'] < 8
                cases.append({'case': len(cases) + 1, **workload})
    return cases


def physical_nodes(case):
    if 'cluster' in case:
        source = case['cluster']
        if hash_file(ROOT / source['file']) != source['sha256']:
            raise ValueError('SNAPSHOT_CLUSTER_SOURCE_CHANGED')
        return read_json(ROOT / source['file'])
    count = case['gpus'] // 8
    labels = FIXTURE_TYPES[:case['types']]
    pos = Counter()
    nodes = []
    for index in range(count):
        if case['type_skew'] and len(labels) <= index < count // 2:
            kind = labels[0]
        else:
            kind = labels[index % len(labels)]
        nodes.append({
            'id': f'{kind}:{pos[kind]}', 'gpu_type': kind, 'gpus': 8,
            'cpu': (24, 28, 32)[index % 3], 'ram': (375.0, 500.0, 625.0)[(index // 3) % 3],
        })
        pos[kind] += 1
    return nodes


def application(mix, index, rng):
    if mix == 'complementary':
        return APPS[(0, 0, 1, 2)[index % 4]]
    if mix == 'similar':
        return APPS[0]
    return rng.choice(APPS)


def fixture(case, profile, repeat, *, predecessor=False):
    """Construct and independently validate a synthetic stage-equivalent handoff.

    The fixture bypasses Sia, uses one slot per active job, and separates
    actual/projected jobs from the remainder of the arrived queue.
    """
    index = repeat * 2 + (0 if predecessor else 1)
    rng = random.Random(130_000 + case['case'] * 1_000 + repeat)
    nodes = {row['id']: NodeCapacity(row['id'], row['gpu_type'], row['gpus'],
                                   int(row['cpu'] * RESOURCE_SCALE), int(row['ram'] * RESOURCE_SCALE))
             for row in physical_nodes(case)}
    contracts, physical, placements, refs, releases = {}, {}, {}, {}, {}
    version = f'fixture-execution-{case["case"]}-{index}'
    locked = set()
    for nid, node in enumerate(nodes.values()):
        cpu, ram = quota_at(node, 1)
        for ordinal in range(node.gpus):
            k = len(placements)
            shift = node.gpus // 2 if (case['member_churn'] == 'all_nodes' and
                                      not predecessor and ordinal >= node.gpus // 2) else 0
            name = f'fixture-{k:05d}-{shift}'
            app = application(case['mix'], nid + ordinal, rng)
            contract = GpuContract(app, node.gpu_type, 1, (1,), 1, 16, 0)
            rho = profile.rho(app, 1, cpu, ram)
            allocation = Placement(node.id, node.gpu_type, 1, cpu, ram, rho)
            contracts[name], placements[name], refs[name] = contract, allocation, rho
            lock = ordinal < (node.gpus // 2 if case['high_lock'] else 1)
            physical[name] = PhysicalOwner(allocation, 16, 0, Fraction(30 if lock else 0))
            if lock:
                locked.add(name)
            else:
                releases[name] = Release(allocation, version, 'transfer')
    capacities = digest(nodes)
    witness = Witness(
        index, Fraction(index * 60),
        Versions(capacities, capacities, capacities, version, digest(locked), profile.version,
                 'fixture-costs-30s', 'synthetic-slot-fixture', version),
        'verified-snapshot-fixture-bypasses-sia', digest(contracts),
        nodes, contracts, physical, releases, frozenset(), frozenset(locked), placements, refs,
    )
    verify_witness(witness, profile)
    return witness


def measure_fixture(case, repeat, profile, audit=None):
    from .scheduler import choose

    before = {'witness': fixture(case, profile, repeat, predecessor=True)} if not case['cold_cache'] else None
    current = fixture(case, profile, repeat)
    apps = {name: contract.app for name, contract in current.contracts.items()}
    costs = {app: {node.gpu_type: 30 for node in current.nodes.values()} for app in APPS}
    if case['cold_cache']:
        profile.cache.clear()
    start, cpu0 = time.perf_counter(), time.process_time()
    try:
        decision, record = choose(current, profile, costs=costs, apps=apps, started=set(apps),
                                  method=COPACK, audit=audit, deadline=case['decision_budget_seconds'],
                                  prior=before)
        record['status'] = 'SNAPSHOT_VERIFIED'
    except SearchCutoff as error:
        decision, record = current.placements, {'status': str(error), 'used_witness': True}
    measured_wall = time.perf_counter() - start
    return {
        'measurement_scope': 'COPACK_ONLY_VERIFIED_SYNTHETIC_W', 'selected': len(current.contracts),
        'physically_occupied': len(current.physical), 'locks': len(current.locked),
        'waiting': case['arrived_unfinished'] - len(current.contracts),
        'copack_seconds': measured_wall, 'gpu_stage_seconds': None, 'controller_seconds': None,
        'cpu_core_seconds': time.process_time() - cpu0, 'fixture_sha256': digest(current),
        'output_sha256': digest(decision), 'record': record,
    }


def measure_upstream(case, repeat, profile, audit=None):
    """Measure one full decision with real Sia profiles for supported type keys."""
    from capra.contracts import Node
    from capra.gpu_stage_r3 import SmartGpuStage
    from capra.r10.common import make_jobs
    from .runtime import UnifiedController
    import numpy as np

    if not case['upstream_supported']:
        raise ValueError('SNAPSHOT_GPU_PROFILES_DO_NOT_COVER_FIXTURE_TYPES')
    random.seed(repeat)
    np.random.seed(repeat)
    rng = random.Random(130_000 + case['case'] * 1_000 + repeat)
    nodes = [Node(**row) for row in physical_nodes(case)]
    rows = []
    prescribed_batch = {'cifar10': 2048, 'bert': 384, 'deepspeech2': 320, 'imagenet': 128}
    for index in range(case['arrived_unfinished']):
        app = application(case['mix'], index, rng)
        rows.append({'name': f'{app}-{index}', 'application': app, 'time': 0,
                     'num_replicas': 1, 'batch_size': prescribed_batch[app]})
    jobs = make_jobs(rows, nodes)
    controller = UnifiedController(SmartGpuStage(nodes, 60, uniform_costs=True), nodes, profile)
    if case['cold_cache']:
        profile.cache.clear()
    current = {}
    start, cpu0 = time.perf_counter(), time.process_time()
    allocation, record = controller.decide(jobs, 0, current, method=COPACK, round_id=repeat, audit=audit)
    return {
        'measurement_scope': 'SIA_SMART_AND_COPACK_SIMULATOR', 'selected': record['selected_count'],
        'physically_occupied': 0, 'locks': 0,
        'waiting': case['arrived_unfinished'] - record['selected_count'],
        'copack_seconds': record['copack_seconds'], 'gpu_stage_seconds': record['gpu_stage_seconds'],
        'controller_seconds': time.perf_counter() - start,
        'cpu_core_seconds': time.process_time() - cpu0, 'output_sha256': digest(allocation),
        'record': record,
    }
