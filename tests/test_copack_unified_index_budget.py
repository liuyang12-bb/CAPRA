from dataclasses import replace
from fractions import Fraction as F
import unittest

from capra.copack_unified.budget import (
    DeadlineClock, Limits, RegionSweep, RoundBudget, Seed, SeedKind, node_pivot, seed_roster,
)
from capra.copack_unified.node_index import (
    IndexStale, NodeIndex, NodeSummary, Occupancy, Pivot, QuotaSample, SupplyDemand,
    compatibility, summarize_job, summarize_node,
)


def node(name, free=1, optimistic=8, *, demand=SupplyDemand(), gpu_type='gpu'):
    return NodeSummary(name, gpu_type, free, optimistic, demand, F(0), F(0), F(0), (name, 1))


def pivot(name, count=1, demand=SupplyDemand()):
    return Pivot('job', 'gpu', count, name, name, name, demand)


class NodeIndexTests(unittest.TestCase):
    def test_job_and_projected_ledger_summaries(self):
        joint = (
            QuotaSample(4, 8, F(3), 10), QuotaSample(6, 4, F(4), 11),
            QuotaSample(2, 16, F(2), 9), QuotaSample(4, 12, F(4), 11),
        )
        demand = summarize_job(joint, (4, 8), 8, 20)
        self.assertEqual(demand, SupplyDemand(F(1, 4), F(1, 5), F(1, 4), F(1, 5)))
        fallback = summarize_job(joint, (10, 10), 8, 20)
        self.assertEqual(fallback.cpu_supply, F(1, 4))
        record = summarize_node('n', 'gpu', 8, 8, 20, (
            Occupancy(2, 2, 4, True), Occupancy(4, 4, 8, False, demand),
        ), 'fingerprint')
        self.assertEqual((record.gpu_free, record.gpu_opt), (2, 6))
        self.assertEqual((record.cpu_slack, record.ram_slack, record.fixed_ratio), (F(1, 4), F(2, 5), F(1, 4)))
        self.assertEqual(compatibility(demand, record.demand, record.cpu_slack, record.ram_slack), F(9, 10))
        with self.assertRaises(ValueError):
            summarize_node('n', 'gpu', 8, 8, 20, (Occupancy(1, 9, 4, False),), 'fingerprint')

    def test_successors_keep_pivot_ineligible_auxiliaries_and_consume_duplicate_slots(self):
        records = [node(f'n{i}', 0, 8) for i in range(4)]
        index = NodeIndex.build(records, 'epoch')
        selection = index.query(pivot('n3'), expected_epoch='epoch', hard_eligible=lambda n: n.node_id == 'n0')
        self.assertEqual(selection.slots, 8)
        self.assertEqual(selection.tree_queries, 6)
        self.assertEqual(selection.duplicates, 3)
        self.assertEqual(selection.empty, 1)
        self.assertEqual(tuple(item.nodes for item in selection.descriptors), (('n3', 'n0', 'n1', 'n2'),))

    def test_empty_successor_and_resource_queries_count(self):
        index = NodeIndex.build((node('n0', 0, 0), node('x', gpu_type='other')), 0)
        selection = index.query(pivot('n0'), expected_epoch=0, hard_eligible=lambda n: True)
        self.assertEqual((selection.slots, selection.tree_queries, selection.empty), (6, 4, 4))
        self.assertEqual(selection.duplicates, 1)
        self.assertEqual(selection.descriptors, ())

    def test_optimistic_filters_index_without_scanning_all_nodes(self):
        records = [node(f'n{i:04d}', 0, 0, demand=SupplyDemand(cpu_supply=F(1))) for i in range(1_280)]
        records[-1] = replace(records[-1], gpu_opt=4, demand=SupplyDemand(cpu_supply=F(1, 4)))
        index = NodeIndex.build(records, 0)
        request = pivot('n0000', 4, SupplyDemand(cpu_demand=F(1)))
        selection = index.query(request, expected_epoch=0, hard_eligible=lambda n: True)
        self.assertEqual([item.target for item in selection.descriptors], ['n1279'])
        self.assertLessEqual(selection.slots, 8)
        self.assertLess(selection.internal_visits, 90)
        with self.assertRaises(IndexStale):
            index.query(request, expected_epoch=1, hard_eligible=lambda n: True)
        with self.assertRaises(IndexStale):
            index.query(request, expected_epoch=0, hard_eligible=lambda n: True, fingerprint=lambda name: (name, 2))

    def test_insert_delete_and_replace_preserve_frozen_roots(self):
        index = NodeIndex.build((node('x', 0, 1), node('y', 0, 4)), 1)
        changed = index.replace(node('y', 0, 0), expected_epoch=1, next_epoch=2)
        removed = changed.remove('y', expected_epoch=2, next_epoch=3)
        self.assertEqual(index.get('y', expected_epoch=1).gpu_opt, 4)
        self.assertEqual(changed.get('y', expected_epoch=2).gpu_opt, 0)
        with self.assertRaises(IndexStale):
            changed.get('x', expected_epoch=1)
        with self.assertRaises(IndexStale):
            removed.get('y', expected_epoch=3)
        for view, expected in ((index, ('y',)), (changed, ()), (removed, ())):
            results = view.query(pivot('x'), expected_epoch=view.epoch, hard_eligible=lambda n: True)
            self.assertEqual(tuple(item.target for item in results.descriptors), expected)


class BudgetTests(unittest.TestCase):
    def test_all_scale_budgets(self):
        for active, nodes, fixed, region, seeds, descriptors, opens in (
            (40, 6, 8, 16, 8, 40, 16),
            (128, 16, 22, 42, 22, 154, 42),
            (256, 32, 43, 85, 43, 301, 85),
            (512, 64, 86, 170, 86, 602, 170),
            (1024, 128, 86, 170, 86, 602, 170),
            (2048, 256, 86, 170, 86, 602, 170),
        ):
            with self.subTest(active=active):
                limits = Limits.for_size(active, nodes)
                self.assertEqual((limits.fixed, limits.region, limits.seeds, limits.descriptors, limits.opens),
                                 (fixed, region, seeds, descriptors, opens))
                self.assertEqual(limits.quota_expansion_limit(8), (fixed + 4 * region) * 1360)
                self.assertEqual(limits.context_limit, active + 37 * opens)
                self.assertEqual(limits.group_expansion_limit, 181 * opens)
                self.assertEqual(limits.resident_edge_limit(8), opens * 4 * 8 * 3)
        self.assertEqual(Limits.for_size(0, 1).opens, 0)

    def test_escrow_and_unused_pool_are_independent(self):
        budget = RoundBudget(Limits.for_size(12, 3))
        self.assertTrue(budget.try_fixed('complete semantic key'))
        self.assertFalse(budget.try_fixed('complete semantic key'))
        tickets = [budget.try_open() for _ in range(budget.limits.opens)]
        self.assertEqual(budget.region_available, 0)
        self.assertFalse(budget.try_open())
        budget.empty_region(tickets[0])
        self.assertEqual(budget.region_available, 1)
        self.assertFalse(budget.try_open())
        self.assertTrue(budget.try_leaf(tickets[1]))
        self.assertTrue(budget.try_leaf(tickets[1]))
        self.assertFalse(budget.try_leaf(tickets[1]))
        with self.assertRaises(ValueError):
            budget.empty_region(tickets[1])
        self.assertEqual(budget.fixed_used, 1)
        self.assertEqual(budget.open_used, budget.limits.opens)

    def test_per_region_leaf_limit(self):
        budget = RoundBudget(Limits.for_size(40, 6))
        ticket = budget.try_open()
        self.assertTrue(all(budget.try_leaf(ticket) for _ in range(16)))
        self.assertFalse(budget.try_leaf(ticket))
        self.assertEqual(budget.region_used, 16)

    def test_roster_dedup_event_priority_and_stable_rotation(self):
        events = [Seed(SeedKind.JOB, f'j{i}', 1) for i in range(5)]
        events.extend((Seed(SeedKind.JOB, 'j4', 0), Seed(SeedKind.NODE, 'n1', 1)))
        stable = [('t1', 'n0'), ('t1', 'n1'), ('t2', 'n2')]
        first = seed_roster(events, stable, 4)
        second = seed_roster(events, stable, 4, stable_cursor=first.stable_cursor)
        self.assertEqual([seed.identity for seed in first.seeds], ['j4', 'j0', 'j1', 'n0'])
        self.assertEqual([seed.identity for seed in second.seeds], ['j4', 'j0', 'j1', 'n2'])
        self.assertEqual(node_pivot((('a', F(2), 1), ('b', F(2), 2), ('c', F(1), 8))), 'b')

    def test_sweep_gates_second_evaluation_until_remaining_first_eval(self):
        sweep = RegionSweep(('A', 'B', 'C'))
        passes = iter(sweep)
        self.assertEqual(next(passes), ('A', 'B', 'C'))
        sweep.evaluated('A')
        sweep.exhausted('C')
        self.assertEqual(next(passes), ('B',))
        sweep.evaluated('B')
        self.assertEqual(next(passes), ('A', 'B'))
        sweep.exhausted('A')
        sweep.exhausted('B')
        self.assertRaises(StopIteration, next, passes)

    def test_deadline_partition_starts_after_w_validation(self):
        times = DeadlineClock(17, 1_000)
        self.assertEqual((times.entry_cut, times.search_cut, times.absolute), (217, 817, 1017))
        self.assertEqual(times.fixed_cut(100), 339)
        self.assertRaises(ValueError, times.fixed_cut, 218)


if __name__ == '__main__':
    unittest.main()
