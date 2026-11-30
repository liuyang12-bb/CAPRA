import itertools
import json
from fractions import Fraction as F
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from capra.copack_unified.models import (
    GpuContract, NodeCapacity, PhysicalOwner, Placement, Release, Versions, Witness, digest,
)
from capra.copack_unified.profiles import Anchor, ExactProfile, ProfileContext
from capra.copack_unified.witness import quota_at, verify_plan, verify_witness


MICRO = 1_000_000
SCORE = 1_000_000_000
HORIZON = 180


def caps(name, gpu, cpu, ram):
    return NodeCapacity(name, 'gpu', gpu, cpu * MICRO, ram * MICRO)


def make_fixture(nodes, jobs, profile, migration_seconds):
    """Job rows contain name, app, width, W node, lock quota, and legal nodes."""
    nodes = {node.id: node for node in nodes}
    versions = Versions('topo', 'cap', 'devices', 'exec', 'locks', profile.version, 'fees', 'sim', 'leases')
    contracts, placements, references, physical, releases = {}, {}, {}, {}, {}
    locked = set()
    for name, app, width, node, lock_quota, allowed in jobs:
        contracts[name] = GpuContract(app, 'gpu', 1, (width,), width, 4, 0, frozenset(allowed))
        if lock_quota is None:
            cpu, ram = quota_at(nodes[node], width)
        else:
            locked.add(name)
            cpu, ram = (coordinate * MICRO for coordinate in lock_quota)
        rho = profile.rho(app, width, cpu, ram)
        references[name] = rho
        allocation = Placement(node, 'gpu', width, cpu, ram, rho)
        placements[name] = allocation
        physical[name] = PhysicalOwner(allocation, 4, 0, F(int(name in locked)))
        if name not in locked:
            releases[name] = Release(allocation, versions.execution, 'transfer')
    witness = Witness(0, F(0), versions, 'fixture-smart', digest(contracts), nodes, contracts,
                      physical, releases, frozenset(), frozenset(locked), placements, references)
    costs = {app: {'gpu': migration_seconds} for _, app, *_ in jobs}
    return witness, costs


def n1(profile):
    return make_fixture((caps('A', 8, 32, 320), caps('B', 8, 32, 320)), (
        ('X', 'sensitive', 4, 'A', None, ('A', 'B')),
        ('LA', 'neutral', 4, 'A', (16, 96), ('A',)),
        ('LB', 'neutral', 4, 'B', (4, 160), ('B',)),
        ('R2', 'neutral', 2, 'B', None, ('A', 'B')),
        ('R1a', 'neutral', 1, 'B', None, ('A', 'B')),
        ('R1b', 'neutral', 1, 'B', None, ('A', 'B')),
    ), profile, 30)


def ring(profile, length):
    nodes = tuple(caps(f'N{i}', 1, 2 if i == 1 else 1, 64) for i in range(length))
    jobs = tuple((f'J{i}', 'sensitive' if i == 0 else 'neutral', 1, node.id, None,
                  (node.id, nodes[(i + 1) % length].id)) for i, node in enumerate(nodes))
    return make_fixture(nodes, jobs, profile, 1)


def objective(witness, plan, costs):
    """Independent reconstruction of the integer and secondary business terms."""
    per_job = {}
    total_delay = moves = 0
    for name, placement in plan.items():
        old = witness.placements[name]
        moved = placement.node != old.node
        seconds = 1 if name in witness.locked else costs[witness.contracts[name].app]['gpu'] * moved
        ratio = placement.rho / witness.reference[name]
        per_job[name] = int(SCORE * ratio * max(0, HORIZON - seconds) / HORIZON)
        total_delay += seconds * MICRO
        moves += moved
    return (-sum(per_job.values()), total_delay, moves)


def exhaustive(witness, profile, costs, *, raw):
    """No beam or move limit. Compare every capacity-feasible finite-domain layout."""
    contexts = {}
    choices = {}
    for name, contract in witness.contracts.items():
        original = witness.placements[name]
        choices[name] = ((original.node,) if name in witness.locked
                         else tuple(sorted(contract.allowed_nodes)))
        for node_id in choices[name]:
            node = witness.nodes[node_id]
            if name in witness.locked:
                contexts[name, node_id] = (original,)
                continue
            moved = node_id != original.node
            anchors = [] if moved else [Anchor(original.cpu, original.ram, 'witness'),
                                        Anchor(original.cpu, original.ram, 'current')]
            anchors.append(Anchor(*quota_at(node, original.gpus), 'proportional'))
            seconds = costs[contract.app]['gpu'] * moved
            context = ProfileContext(contract.app, original.gpus, node.cpu, node.ram,
                                     witness.reference[name], seconds * MICRO, tuple(anchors))
            candidates = profile.candidates(context, include_raw=raw)
            points = candidates.raw if raw else candidates.kept
            contexts[name, node_id] = tuple(Placement(node_id, 'gpu', original.gpus,
                                                       point.cpu, point.ram, point.rho) for point in points)

    best_key = None
    best_layouts = set()
    layouts = quota_vectors = 0
    jobs = tuple(sorted(witness.contracts))
    for placement in itertools.product(*(choices[name] for name in jobs)):
        assigned = dict(zip(jobs, placement))
        per_node = {node: tuple(name for name, target in assigned.items() if target == node)
                    for node in witness.nodes}
        if any(sum(witness.contracts[name].replicas for name in members) > witness.nodes[node].gpus
               for node, members in per_node.items()):
            continue
        layouts += 1
        for vector in itertools.product(*(contexts[name, assigned[name]] for name in jobs)):
            candidate = dict(zip(jobs, vector))
            if any(sum(candidate[name].cpu for name in members) > witness.nodes[node].cpu
                   or sum(candidate[name].ram for name in members) > witness.nodes[node].ram
                   for node, members in per_node.items()):
                continue
            quota_vectors += 1
            key = objective(witness, candidate, costs)
            if best_key is None or key < best_key:
                best_key = key
                best_layouts = {placement}
            elif key == best_key:
                best_layouts.add(placement)
    return best_key, best_layouts, layouts, quota_vectors


class GroupMechanismTests(unittest.TestCase):
    def make_profile(self, cpu, ram, table):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        path = Path(directory.name) / 'profile.json'
        profile = {
            'cpu_axis': cpu, 'ram_axis': ram,
            'profiles': {
                'sensitive': {'reference': 1, 'table': table},
                'neutral': {'reference': 1, 'table': [[1] * len(ram) for _ in cpu]},
            },
        }
        path.write_text(json.dumps(profile), encoding='utf-8')
        return ExactProfile(path)

    def choose(self, witness, profile, costs, method='CAPRA-CoPack', prior=None):
        from capra.copack_unified.scheduler import choose

        verify_witness(witness, profile)
        apps = {name: contract.app for name, contract in witness.contracts.items()}
        plan, record = choose(witness, profile, costs=costs, apps=apps, started=set(apps),
                              method=method, deadline=10, prior=prior)
        verify_plan(witness, profile, plan)
        return plan, record

    def assert_oracle(self, witness, profile, costs, delta):
        optimum_q, q_layouts, layout_count, q_vectors = exhaustive(witness, profile, costs, raw=False)
        optimum_Q, Q_layouts, raw_layout_count, Q_vectors = exhaustive(witness, profile, costs, raw=True)
        self.assertEqual(optimum_Q, optimum_q)
        self.assertEqual(Q_layouts, q_layouts)
        self.assertEqual((layout_count, raw_layout_count), (2, 2))
        self.assertGreaterEqual(Q_vectors, q_vectors)
        self.assertEqual(objective(witness, witness.placements, costs)[0] - optimum_q[0], delta)
        return optimum_q

    def test_n1_moves_all_three_ordinary_residents_of_one_node(self):
        profile = self.make_profile([1, 4, 5], [20, 40], [[1, 1], [1, 1], [1, 2]])
        witness, costs = n1(profile)
        optimum = self.assert_oracle(witness, profile, costs, 166_666_665)
        plan, record = self.choose(witness, profile, costs, prior={'witness': witness})
        self.assertEqual(plan['X'].node, 'B')
        self.assertEqual((plan['X'].cpu, plan['X'].ram), (20 * MICRO, 160 * MICRO))
        self.assertEqual({plan[name].node for name in ('R2', 'R1a', 'R1b')}, {'A'})
        self.assertEqual(plan['LA'], witness.placements['LA'])
        self.assertEqual(plan['LB'], witness.placements['LB'])
        self.assertEqual(objective(witness, plan, costs), optimum)
        # Stable node A seeds X as its only movable pivot, so all three B residents
        # must have been considered within the same opened placement region.
        first = record['groups'][0]
        self.assertEqual((first['scope'], first['status'], first['gap']), (['A', 'B'], 'COMPLETE', 0))

    def test_n2_finds_the_four_node_ring_with_pivot_ineligible_auxiliaries(self):
        profile = self.make_profile([1, 2], [32, 64], [[1, 1], [2, 2]])
        witness, costs = ring(profile, 4)
        optimum = self.assert_oracle(witness, profile, costs, 972_222_220)
        plan, record = self.choose(witness, profile, costs)
        self.assertEqual(tuple(plan[f'J{i}'].node for i in range(4)), ('N1', 'N2', 'N3', 'N0'))
        self.assertEqual(objective(witness, plan, costs), optimum)
        first = record['groups'][0]
        self.assertEqual((first['scope'], first['status'], first['gap']),
                         (['N0', 'N1', 'N2', 'N3'], 'COMPLETE', 0))

    def test_five_node_ring_has_strict_oracle_gain_outside_frozen_region(self):
        profile = self.make_profile([1, 2], [32, 64], [[1, 1], [2, 2]])
        witness, costs = ring(profile, 5)
        optimum = self.assert_oracle(witness, profile, costs, 966_666_664)
        plan, record = self.choose(witness, profile, costs)
        self.assertEqual(tuple(plan[f'J{i}'].node for i in range(5)), ('N0', 'N1', 'N2', 'N3', 'N4'))
        self.assertGreater(objective(witness, plan, costs), optimum)
        self.assertTrue(record['used_witness'])
        self.assertTrue(record['groups'])
        self.assertEqual(record['counts']['group_leaves'], 0)
        self.assertTrue(all(len(region['scope']) == 4 for region in record['groups']))

    def test_three_node_eight_job_quota_cpu_ram_joint_and_neutral(self):
        nodes = (caps('N0', 4, 8, 16), caps('N1', 2, 4, 8), caps('N2', 2, 4, 8))
        ordinary = (('ask', 'sensitive', 1, 'N0', None, ('N0',)),
                    ('give', 'neutral', 1, 'N0', None, ('N0',)))
        locks = tuple((node.id + str(i), 'neutral', 1, node.id, (2, 4), (node.id,))
                      for node in nodes for i in range(2))
        examples = (
            ('CPU', [[1, 1, 1], [1, 1, 1], [2, 2, 2]], 3, 2),
            ('RAM', [[1, 1, 2], [1, 1, 2], [1, 1, 2]], 1, 6),
            ('CPU+RAM', [[1, 1, 1], [1, 1, 1], [1, 1, 2]], 3, 6),
            ('neutral', [[1, 1, 1], [1, 1, 1], [1, 1, 1]], 2, 4),
        )
        for case, table, cpu, ram in examples:
            with self.subTest(case=case):
                profile = self.make_profile([1, 2, 3], [2, 4, 6], table)
                witness, costs = make_fixture(nodes, (*ordinary, *locks), profile, 30)
                plan, record = self.choose(witness, profile, costs)
                self.assertEqual((plan['ask'].cpu, plan['ask'].ram), (cpu * MICRO, ram * MICRO))
                self.assertEqual({name: item.node for name, item in plan.items()},
                                 {name: item.node for name, item in witness.placements.items()})
                self.assertEqual(objective(witness, plan, costs), exhaustive(witness, profile, costs, raw=True)[0])
                self.assertEqual(objective(witness, plan, costs), exhaustive(witness, profile, costs, raw=False)[0])
                self.assertEqual(record['improved'], case != 'neutral')

    def test_deadline_and_certificate_backpressure_leave_a_complete_incumbent(self):
        from capra.copack_unified.scheduler import choose
        from capra.copack_unified.scoring import SearchCutoff
        from capra.copack_unified.witness import verify_plan

        profile = self.make_profile([1, 2], [32, 64], [[1, 1], [2, 2]])
        witness, costs = ring(profile, 4)
        kwargs = dict(costs=costs, apps={name: c.app for name, c in witness.contracts.items()},
                      started=set(witness.contracts))
        with self.assertRaisesRegex(SearchCutoff, 'ENTRY_CUTOFF'):
            choose(witness, profile, deadline=1e-8, **kwargs)

        def full(_):
            raise SearchCutoff('AUDIT_CUTOFF')

        plan, record = choose(witness, profile, deadline=10, audit=full, **kwargs)
        self.assertIn('AUDIT_CUTOFF', record['cutoffs'])
        verify_plan(witness, profile, plan)
        self.assertTrue(record['used_witness'])
        self.assertTrue(all(item.get('gap') is None for item in record['groups']))

        class FailingFlush:
            def __call__(self, _):
                return None

            def flush(self):
                raise OSError('simulated audit sink error')

        plan, record = choose(witness, profile, deadline=10, audit=FailingFlush(), **kwargs)
        verify_plan(witness, profile, plan)
        self.assertIn('AUDIT_CUTOFF', record['cutoffs'])
        self.assertTrue(record['improved'])
        self.assertTrue(all(item.get('gap') is None for item in record['groups'] + record['quotas']))


if __name__ == '__main__':
    unittest.main()
