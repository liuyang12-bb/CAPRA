from dataclasses import replace
from itertools import product
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import json

from capra.contracts import Allocation, JobGpuPlan, Node, validate
from capra.costs import evaluate
from capra.gpu_packing import GpuPacking, can_pack
from capra.identity import reference
from capra.identity_multi import stabilize_multi
from capra.placement import Placement
from capra.placement_fk_ra import PlacementFKRA
from capra.quota_lock_fallback import retained_lock_conflict_quotas
from capra.resource_aware_placement import RAInfeasible, ResourceAwarePlacement
from capra.resource_pressure import ResourcePressureState
from capra.resource_reference import ReferenceResponses, ResourceReferences
from test_contracts import linear_job

ROOT = Path(__file__).resolve().parents[1]


def plan(name, gpus=1, node="aws:1", gpu_type="aws", batch=16):
    return JobGpuPlan(name, gpu_type, gpus, node, batch, 0)


class ResourceTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        cpu, ram = [1, 2, 4, 8, 16], [20, 40, 80, 160]
        models = {"C": lambda c, m: c, "M": lambda c, m: m, "D": lambda c, m: c * m,
                  "N": lambda c, m: 1}
        profiles = {app: {"reference": 1, "table": [[fn(c, m) for m in ram] for c in cpu]}
                    for app, fn in models.items()}
        f = Path(tmp.name) / "profiles.json"
        f.write_text(json.dumps(dict(cpu_axis=cpu, ram_axis=ram, profiles=profiles)), encoding="utf8")
        self.response = ReferenceResponses(f)
        self.nodes = [Node("aws:0", "aws", 4, 12, 400), Node("aws:1", "aws", 4, 24, 200)]
        self.refs = ResourceReferences(self.response, self.nodes)
        self.costs = {k: {"aws": 50., "rtx": 50.} for k in (*models, "unknown")}

    def place(self, specs, current=None, locks=None, nodes=None):
        nodes = nodes or self.nodes
        plans = {k: p for k, (p, _) in specs.items()}
        apps = {k: app for k, (_, app) in specs.items()}
        locks = locks or {}
        current = current or {}
        return ResourceAwarePlacement(plans, nodes, apps, ResourceReferences(self.response, nodes),
                                      current, locks, {k: 22. for k in locks}, self.costs, set(current))

    def test_cpu_prefers_low_cpu_pressure(self):
        result = self.place({"j": (plan("j"), "C")}).build()
        self.assertEqual(result.layout["j"], "aws:1")
        self.assertEqual(result.diagnostics["jobs"][0]["sensitivity"], "cpu")

    def test_ram_prefers_low_ram_pressure(self):
        result = self.place({"j": (plan("j"), "M")}).build()
        self.assertEqual(result.layout["j"], "aws:0")
        self.assertEqual(result.diagnostics["jobs"][0]["sensitivity"], "ram")

    def test_dual_uses_joint_interaction_and_worst_dimension(self):
        result = self.place({"j": (plan("j"), "D")}).build()
        log = result.diagnostics["jobs"][0]
        r = log["reference"]
        self.assertEqual(log["sensitivity"], "dual")
        self.assertGreater(r["dual_resource_gain"], 0)
        for option in log["candidates"]:
            cpu, ram = option["after"]
            c, m, d = (r[k] for k in ("cpu_marginal_gain", "ram_marginal_gain", "dual_resource_gain"))
            self.assertAlmostEqual(option["pressure_score"], (c * cpu + m * ram + d * max(cpu, ram)) / (c + m + d))

    def test_insensitive_fills_a_partially_used_bin(self):
        current = {"old": Allocation("aws:0", "aws", 2, 6, 200, 1)}
        specs = {"old": (plan("old", 2), "N"), "job": (plan("job"), "N")}
        self.assertEqual(self.place(specs, current).build().layout, {"old": "aws:0", "job": "aws:0"})

    def test_unknown_has_separate_status_and_proportional_quota(self):
        p = {"j": plan("j")}
        allocation, log = PlacementFKRA(p, self.nodes, {"j": "unknown"}, self.response,
                                         {}, {}, {}, self.costs, set()).select("CAPRA-RA")
        a = allocation["j"]
        n = next(n for n in self.nodes if n.id == a.node)
        self.assertEqual((a.cpu, a.ram, a.rho), (n.cpu / 4, n.ram / 4, 1.))
        self.assertEqual(log["candidates"][0]["ra"]["jobs"][0]["sensitivity"], "unknown")

    def test_gpu_type_and_size_filter(self):
        nodes = [*self.nodes, Node("rtx:0", "rtx", 8, 24, 500)]
        result = self.place({"job": (plan("job", 4), "M")}, nodes=nodes).build()
        log = result.diagnostics["jobs"][0]
        self.assertFalse(next(n for n in log["candidates"] if n["node"] == "rtx:0")["legal"])
        with self.assertRaises(RAInfeasible):
            self.place({"job": (plan("job", 5), "M")}, nodes=nodes).build()

    def test_cpu_and_ram_minimum_filter_independently(self):
        nodes = [Node("aws:0", "aws", 4, 3, 400), self.nodes[1], Node("aws:2", "aws", 4, 24, 72)]
        log = self.place({"j": (plan("j"), "D")}, nodes=nodes).build().diagnostics["jobs"][0]
        self.assertEqual(log["legal_candidates"], 1)
        self.assertEqual(log["selected_node"], "aws:1")

    def test_pressure_keeps_overload_and_deducts_reservations(self):
        s = ResourcePressureState(self.nodes[0], reserved_cpu=2, reserved_ram=50)
        ref = self.refs.get_resource_reference("C", plan("j"))
        s.add(1, ref)
        s.add(1, ref)
        d = s.snapshot()
        self.assertEqual(d["total_cpu"], 14)
        self.assertEqual(d["available_ram"], 400)
        self.assertEqual(d["free_gpu"], 2)
        self.assertGreater(d["projected_cpu_pressure"], 1.)

    def test_order_is_deterministic_and_pressure_updates_after_each_job(self):
        specs = {k: (plan(k), "C") for k in ("c", "a", "b")}
        a = self.place(specs).build()
        b = self.place(dict(reversed(list(specs.items())))).build()
        self.assertEqual(a, b)
        logs = a.diagnostics["jobs"]
        self.assertEqual([r["job_id"] for r in logs], ["a", "b", "c"])
        for left, right in zip(logs, logs[1:]):
            pick = next(x for x in left["candidates"] if x["node"] == left["selected_node"])
            updated = next(x for x in right["candidates"] if x["node"] == pick["node"])
            self.assertEqual(updated["before"], pick["after"])

    def test_current_unchanged_and_lock_remain_fixed(self):
        now = {"held": Allocation("aws:0", "aws", 1, 4, 110, 1.),
               "old": Allocation("aws:1", "aws", 1, 6, 50, 1.)}
        p = {k: plan(k) for k in (*now, "new")}
        apps = {"held": "N", "old": "M", "new": "C"}
        a, log = PlacementFKRA(p, self.nodes, apps, self.response, now, {"held": now["held"]},
                               {"held": 22.}, self.costs, set(now)).select("CAPRA-RA")
        self.assertEqual(a["held"], now["held"])
        self.assertEqual(a["old"].node, now["old"].node)
        validate(p, a, self.nodes, {"held": now["held"]})
        self.assertEqual(log["candidates"][0]["ra"]["allocator_calls_during_placement"], 0)
        self.assertIn(a["new"].node, {"aws:0", "aws:1"})

    def test_resizing_stays_in_place_when_possible(self):
        cur = {"old": Allocation("aws:0", "aws", 1, 3, 100, 1.)}
        result = self.place({"old": (plan("old", 2), "C")}, cur).build()
        self.assertEqual(result.layout["old"], "aws:0")
        self.assertEqual(result.diagnostics["counts"]["reconfigured_in_place"], 1)

    def test_only_necessary_replacement_moves_old_job(self):
        cur = {"held": Allocation("aws:0", "aws", 2, 6, 200, 1.),
               "old": Allocation("aws:0", "aws", 1, 3, 100, 1.)}
        specs = {"held": (plan("held", 2, "aws:0"), "N"), "old": (plan("old", 4), "C")}
        result = self.place(specs, cur, {"held": cur["held"]}).build()
        self.assertEqual(result.layout["old"], "aws:1")
        self.assertEqual(result.diagnostics["counts"]["required_replacements"], 1)
        self.assertIn("original_node_failure", result.diagnostics["jobs"][0])

    def test_fallback_is_complete_without_mutating_current(self):
        cur = {"old": Allocation("aws:1", "aws", 1, 6, 50, 1.)}
        p = {k: plan(k) for k in ("old", "j")}
        entry = PlacementFKRA(p, self.nodes, {"old": "N", "j": "C"}, self.response, cur,
                              {}, {}, self.costs, set(cur))
        original = ResourceAwarePlacement.build
        def simulated_failure(obj, *, fallback=False):
            if not fallback:
                raise RAInfeasible("fixture failure", {"partial": {"j": "aws:0"}})
            return original(obj, fallback=True)
        with patch.object(ResourceAwarePlacement, "build", simulated_failure):
            a, log = entry.select("CAPRA-RA")
        self.assertEqual(set(a), set(p))
        self.assertEqual(a["old"].node, cur["old"].node)
        self.assertEqual(log["candidates"][0]["ra"]["counts"]["fallback"], 1)

    def test_fk_ra_discards_failed_ra_and_never_builds_old_r(self):
        p = {"j": plan("j")}
        entry = PlacementFKRA(p, self.nodes, {"j": "C"}, self.response, {}, {}, {}, self.costs, set())
        with patch.object(entry, "reordered", side_effect=AssertionError), patch.object(
                ResourceAwarePlacement, "build", side_effect=RAInfeasible("fixture failure", {})):
            a, log = entry.select("CAPRA-FK-RA")
        self.assertEqual([c["label"] for c in log["candidates"]], ["F", "K", "RA"])
        self.assertFalse(log["candidates"][-1]["feasible"])
        self.assertGreaterEqual(log["relative_to_F"], -1e-9)
        self.assertEqual(set(a), set(p))

    def test_unknown_lower_priority_than_known_sensitive_for_equal_scarcity(self):
        specs = {"a": (plan("a"), "unknown"), "z": (plan("z"), "C")}
        self.assertEqual(self.place(specs).build().diagnostics["jobs"][0]["job_id"], "z")

    def test_aux_minimum_and_joint_floor_for_third_party(self):
        plans = {k: plan(k, 2) for k in ("j", "peer")}
        apps = {"j": "D", "peer": "M"}
        a, _ = PlacementFKRA(plans, self.nodes, apps, self.response, {}, {}, {},
                             self.costs, set()).select("CAPRA-FK-RA")
        for k, v in a.items():
            n = next(n for n in self.nodes if n.id == v.node)
            self.assertTrue(self.response.legal(v.gpus, v.cpu, v.ram, n))
            self.assertGreaterEqual(v.rho + 1e-9, self.response.rho(apps[k], 2, n.cpu / 2, n.ram / 2))


    def test_lock_conflict_does_not_accept_rho_below_proportional(self):
        node = self.nodes[0]
        held = Allocation(node.id, "aws", 2, 10, 200, 1.)
        below_floor = Allocation(node.id, "aws", 2, 2, 200, 1.)
        plans = {k: plan(k, 2, node.id) for k in ("hold", "old")}
        apps = {"hold": "N", "old": "C"}
        current = {"hold": held, "old": below_floor}
        chooser = PlacementFKRA(plans, [node], apps, self.response, current,
                                {"hold": held}, {"hold": 30.}, self.costs, set(current))
        with self.assertRaisesRegex(RAInfeasible, "PROTECTED_CURRENT_PROPORTIONAL_RESERVATION"):
            chooser.select("CAPRA-RA")

    def test_gpu_fragmentation_alone_does_not_enable_quota_exception(self):
        locks = {"hold": Allocation("aws:0", "aws", 1, 6, 100, 1.)}
        current = {**locks, "old": Allocation("aws:1", "aws", 1, 1, 20, 1.)}
        plans = {"hold": plan("hold", node="aws:0"), "old": plan("old"), "waiting": plan("waiting", 4)}
        fixed = {k: a.node for k, a in current.items()}
        self.assertEqual(retained_lock_conflict_quotas(plans, self.nodes, dict.fromkeys(plans, "N"),
                                                     self.response, current, locks, fixed), {})

    def test_ram_lock_can_retain_an_eligible_current_quota(self):
        node = self.nodes[0]
        held = Allocation(node.id, "aws", 2, 6, 300, 1.)
        old = Allocation(node.id, "aws", 2, 6, 80, 1.)
        plans = {k: plan(k, 2, node.id) for k in ("hold", "old")}
        current = {"hold": held, "old": old}
        chooser = PlacementFKRA(plans, [node], dict.fromkeys(plans, "N"), self.response, current,
                                {"hold": held}, {"hold": 25.}, self.costs, set(current))
        allocation, choice = chooser.select("CAPRA-RA")
        self.assertEqual(allocation, current)
        pins = choice["candidates"][0]["ra"]["retained_quota_fallback"]["allocations"]
        self.assertEqual(set(pins), {"old"})

    def test_a_second_old_quota_is_pinned_only_if_needed(self):
        node = self.nodes[0]
        held = Allocation(node.id, "aws", 2, 8, 200, 1.)
        a = Allocation(node.id, "aws", 1, 1, 100, 1.)
        plans = {"hold": plan("hold", 2, node.id), "a": plan("a", node=node.id),
                 "b": plan("b", node=node.id)}
        roles = dict.fromkeys(plans, "N")
        fixed = dict.fromkeys(plans, node.id)
        current = {"hold": held, "a": a, "b": a}
        pins = retained_lock_conflict_quotas(plans, [node], roles, self.response,
                                             current, {"hold": held}, fixed)
        self.assertEqual(pins, {"a": a})
        more_cpu = replace(held, cpu=10.)
        pins = retained_lock_conflict_quotas(plans, [node], roles, self.response,
                                             current, {"hold": more_cpu}, fixed)
        self.assertEqual(pins, {"a": a, "b": a})


class LockQuotaIncident(TestCase):
    def setUp(self):
        study = ROOT / "experiments/capra_fk_ra_mixed64"
        proof = json.loads((study / "runs/diagnostic/85-6401-CAPRA-RA/uncommitted_contract.json").read_bytes())
        cluster = json.loads((study / "inputs/cluster-85.json").read_bytes())
        self.nodes = [Node(**node) for node in cluster["nodes"]]
        self.plan = {k: JobGpuPlan(**v) for k, v in proof["plan"].items()}
        self.apps = {k: k.split("-", 1)[0] for k in self.plan}
        self.current = {k: Allocation(**v) for k, v in proof["current"].items()}
        self.locks = {k: Allocation(**v) for k, v in proof["locks"].items()}
        self.remaining = proof["lock_remaining"]
        self.response = ReferenceResponses(ROOT / "data/responses.json")
        self.costs = {app: dict.fromkeys({n.gpu_type for n in self.nodes}, c)
                      for app, c in (("bert", 120.), ("deepspeech2", 25.), ("imagenet", 250.))}
        self.job = "bert-6401-0012"

    def chooser(self, locks=None):
        locks = self.locks if locks is None else locks
        remaining = {k: self.remaining[k] for k in locks}
        return PlacementFKRA(self.plan, self.nodes, self.apps, self.response, self.current,
                            locks, remaining, self.costs, set(self.current))

    def test_retains_exact_bert_and_the_real_recovery_lock(self):
        allocation, decision = self.chooser().select("CAPRA-RA")
        self.assertEqual(allocation[self.job], self.current[self.job])
        self.assertEqual({k: allocation[k] for k in self.locks}, self.locks)
        self.assertEqual(decision["candidates"][0]["score"]["jobs"][self.job]["kind"], "unchanged")
        exception = decision["candidates"][0]["ra"]["retained_quota_fallback"]
        self.assertEqual(set(exception["allocations"]), {self.job})
        self.assertEqual(exception["reason"], "EXACT_RECOVERY_LOCK_CONFLICT")
        validate(self.plan, allocation, self.nodes, self.locks)

    def test_other_modes_remain_on_the_original_path(self):
        _, decision = self.chooser().select("CAPRA-FK-RA")
        self.assertFalse(decision["candidates"][-1]["feasible"])
        self.assertNotIn("retained_quota_fallback", decision["candidates"][-1]["ra"])
        _, decision = self.chooser(locks={}).select("CAPRA-RA")
        self.assertNotIn("retained_quota_fallback", decision["candidates"][0]["ra"])


class PublicProfilesAndRegressions(TestCase):
    def setUp(self):
        self.response = ReferenceResponses(ROOT / "data/responses.json")
        self.nodes = [Node(f"rtx:{i}", "rtx", 8, 24, 500) for i in range(3)]
        self.refs = ResourceReferences(self.response, self.nodes)

    def test_four_public_profiles_batch_invariance_and_per_gpu_dimensions(self):
        for app in ("cifar10", "deepspeech2", "imagenet", "bert"):
            for g in (1, 2, 4, 8):
                with self.subTest(application=app, gpus=g):
                    p = plan("p", g, "rtx:0", "rtx")
                    r = self.refs.get_resource_reference(app, p)
                    self.assertEqual(r, self.refs.get_resource_reference(app, replace(p, atomic_bsz=128)))
                    point = self.response.preferred(app, g, self.nodes[0])
                    self.assertEqual((r.cpu_reference_total, r.ram_reference_total), point)
                    self.assertAlmostEqual(r.cpu_reference_per_gpu * g, point[0])
                    self.assertAlmostEqual(r.ram_reference_per_gpu * g, point[1])
                    self.assertEqual(r.profile_confidence, "mapped_public")

    def test_split_query_uses_a_single_shard_and_bounds_are_legal(self):
        p = replace(plan("p", 8, "rtx:0", "rtx"), nodes=2)
        with self.assertRaises(ValueError):
            self.refs.get_resource_reference("imagenet", p)
        r = self.refs.get_resource_reference("imagenet", p, gpus_on_node=4)
        self.assertTrue(self.response.legal(4, r.cpu_reference_total, r.ram_reference_total, self.nodes[0]))
        self.assertEqual(r, self.refs.get_resource_reference("imagenet", replace(p, gpus=4, nodes=1)))

    def test_exact_dp_matches_small_exhaustive_placements(self):
        rng = Random(615)
        for _ in range(150):
            bins = tuple(sorted((rng.randint(0, 8) for _ in range(4)), reverse=True))
            jobs = tuple(sorted((rng.choice([1, 2, 4, 8]) for _ in range(5)), reverse=True))
            exact = any(all(sum(g for g, k in zip(jobs, mapping) if k == i) <= cap
                            for i, cap in enumerate(bins)) for mapping in product(range(4), repeat=5))
            self.assertEqual(can_pack(bins, jobs), exact, (bins, jobs))

    def test_multinode_dp_accounts_for_locked_aux_and_fragmentation(self):
        p = {"lock": plan("lock", 2, "rtx:0", "rtx"), "big": plan("big", 8, "rtx:1", "rtx"),
             "a": plan("a", 4, "rtx:1", "rtx"), "b": plan("b", 4, "rtx:2", "rtx")}
        lock = {"lock": Allocation("rtx:0", "rtx", 2, 10, 250, 1.)}
        dp = GpuPacking(p, self.nodes, lock, self.response)
        self.assertTrue(dp.feasible({"lock": "rtx:0", "a": "rtx:0", "b": "rtx:1"}, ["big"]))
        self.assertFalse(dp.feasible({"lock": "rtx:0", "a": "rtx:1", "b": "rtx:2"}, ["big"]))

    def test_three_equivalent_identities_and_recovery_lock(self):
        current = {str(i): Allocation(f"rtx:{i}", "rtx", 2, 6, 125, 1.) for i in range(3)}
        rotated = {k: replace(a, node=f"rtx:{(i + 1) % 3}") for i, (k, a) in enumerate(current.items())}
        apps = dict.fromkeys(current, "bert")
        amounts = {"bert": {"rtx": 120.}}
        stable, _ = stabilize_multi(rotated, self.nodes, current, {}, {}, apps, amounts, set(current))
        self.assertEqual(stable, current)
        locks = {"0": current["0"]}
        partial = dict(current, **{"1": replace(current["1"], node="rtx:2"), "2": replace(current["2"], node="rtx:1")})
        stable, _ = stabilize_multi(partial, self.nodes, current, locks, {"0": 15.}, apps, amounts, set(current))
        self.assertEqual(stable, current)

    def test_reference_f_k_phi_and_historical_fkr_are_identical(self):
        nodes = self.nodes[:2]
        p = {k: plan(k, 2, f"rtx:{i % 2}", "rtx") for i, k in enumerate("abcd")}
        apps = dict(zip(p, ("bert", "cifar10", "imagenet", "deepspeech2")))
        costs = {a: {"rtx": 30.} for a in apps.values()}
        p, _ = reference(p, nodes, {}, {}, {}, apps, costs, set(), self.response)
        args = (p, nodes, apps, self.response, {}, {}, {}, costs, set())
        original, extended = Placement(*args), PlacementFKRA(*args)
        self.assertEqual(original.fixed()["allocations"], extended.fixed()["allocations"])
        self.assertEqual(original.retained()["score"], extended.retained()["score"])
        old, log = original.select("CAPRA")
        new, other = extended.select("CAPRA")
        self.assertEqual(old, new)
        self.assertEqual(log["phi"], other["phi"])
        self.assertEqual(evaluate(new, {}, {}, {}, apps, costs, set())["phi"], log["phi"])
        self.assertEqual(set(p), set(new))

    def test_gpu_seconds_stop_on_27_seconds_of_actual_training(self):
        job = linear_job("cifar10-1", "rtx:0")
        job.capra_rho = 20 / 9
        job.rescale_time = 10
        job.step(60)
        self.assertEqual(job.completion_time, 37)
        self.assertEqual(job.execution_time, 27)
        self.assertEqual(job.used_gpu_seconds, 54)
        self.assertEqual(job.wasted_gpu_seconds, 20)
