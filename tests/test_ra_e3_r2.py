from unittest import TestCase

from capra.contracts import JobGpuPlan, Node, validate
from capra.placement_fk_ra import PlacementFKRA
from capra.resource_aware_placement import RAInfeasible
from capra.resource_reference import ReferenceResponses
from capra.tune import proportional
from capra.upstream import ROOT


class WholeNodeGoodputPlacement(TestCase):
    def setUp(self):
        self.nodes = [Node("rtx:0", "rtx", 8, 24., 400.), Node("rtx:1", "rtx", 8, 24., 400.)]
        self.response = ReferenceResponses(ROOT / "data/responses.json")

    def plan(self, key, gpus, node):
        return JobGpuPlan(name=key, gpu_type="rtx", gpus=gpus, node=node, atomic_bsz=64, accum_steps=0)

    def select(self, plan, apps, current, method, locks=None):
        locks = locks or {}
        costs = {app: {"rtx": 25.} for app in apps.values()}
        placement = PlacementFKRA(plan, self.nodes, apps, self.response, current, locks,
                                  dict.fromkeys(locks, 10.), costs, set(current),
                                  placement_rates={j: 1. if j == "new" else 3. for j in plan})
        return placement.select(method)

    def test_whole_node_trials_share_the_allocator_and_preserve_current_nodes(self):
        plan = {"a": self.plan("a", 2, "rtx:0"), "b": self.plan("b", 2, "rtx:1"),
                "new": self.plan("new", 2, "rtx:0")}
        apps = {"a": "cifar10", "b": "bert", "new": "cifar10"}
        current = {j: proportional(plan[j], node, self.response, apps[j])
                   for j, node in zip(("a", "b"), self.nodes)}
        for variant, label in (("CAPRA-RA", "RA"), ("CAPRA-RA-R2", "RA2")):
            allocation, decision = self.select(plan, apps, current, variant)
            self.assertEqual(decision["selected"], label)
            self.assertEqual({j: allocation[j].node for j in current}, {j: a.node for j, a in current.items()})
            validate(plan, allocation, self.nodes)
            meta = decision["candidates"][0]["ra"]
            if variant == "CAPRA-RA-R2":
                self.assertGreater(meta["allocator_calls_during_placement"], 0)
                options = [o for o in meta["jobs"][0]["candidates"] if o["legal"]]
                self.assertEqual(len(options), 2)
                for option in options:
                    self.assertEqual(len(option["trial_before"]["allocations"]), 1)
                    self.assertEqual(len(option["trial_after"]["allocations"]), 2)
                    self.assertAlmostEqual(option["delta_goodput"], option["trial_after"]["goodput"]
                                           - option["trial_before"]["goodput"])
                self.assertEqual(allocation["new"].node, min(options, key=lambda o: o["rank"])["node"])
            else:
                self.assertEqual(meta["allocator_calls_during_placement"], 0)

    def test_fixed_four_gpu_jobs_cannot_admit_an_eight_gpu_job(self):
        old = {"a": self.plan("a", 4, "rtx:0"), "b": self.plan("b", 4, "rtx:1")}
        plan = {"a": old["a"], "b": self.plan("b", 4, "rtx:0"), "new": self.plan("new", 8, "rtx:1")}
        apps = dict.fromkeys(plan, "bert")
        current = {j: proportional(old[j], n, self.response, "bert") for j, n in zip(old, self.nodes)}
        for method in ("CAPRA-RA", "CAPRA-RA-R2"):
            with self.assertRaisesRegex(RAInfeasible, "PROTECTED_CURRENT_GPU_FRAGMENTATION"):
                self.select(plan, apps, current, method)
