import unittest
from copy import copy, deepcopy
from dataclasses import replace
from fractions import Fraction

from capra.contracts import JobGpuPlan, Node
from capra.costs import application_costs
from capra.copack_unified.models import (
    GpuContract, HandoffError, NodeCapacity, PhysicalOwner, Placement, Release, Versions, Witness, digest,
)
from capra.copack_unified.profiles import ExactProfile
from capra.copack_unified.scoring import RESOURCE_SCALE
from capra.copack_unified.transaction import SimulatorTransaction, simulator_version
from capra.copack_unified.witness import quota_at, verify_plan, verify_witness
from capra.upstream import APPLICATIONS, ROOT, Job


U = RESOURCE_SCALE


def sia_job(job_id, replicas):
    job = Job(job_id, {"rtx": APPLICATIONS["rtx"]["cifar10"]}, 0,
              target_num_replicas=replicas, target_batch_size=512)
    job.enable_bsz_tuning = False
    return job


def sia_contract(job, replicas):
    staged = copy(job)
    staged.current_cluster = "rtx"
    staged.placement = (replicas,)
    staged.update_local_bsz(staged.placement)
    return GpuContract(staged.app_name, "rtx", staged.num_stages, staged.placement, replicas,
                       int(staged.atomic_bsz), int(staged.accum_steps))


class WitnessAndSimulatorTransaction(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profile = ExactProfile(ROOT / "data" / "scenarios_r1" / "responses_original.json")

    def setUp(self):
        self.nodes = {f"rtx:{i}": NodeCapacity(f"rtx:{i}", "rtx", 8, (24 + i * 8) * U, 500 * U)
                      for i in range(2)}
        self.sim_nodes = [Node(n.id, n.gpu_type, n.gpus, n.cpu / U, n.ram / U) for n in self.nodes.values()]
        self.transaction = SimulatorTransaction()

    def witness(self, jobs, specs, *, physical=None, releases=None, retained=(), locked=(), current=None):
        if current is None:
            current = {}
        versions = Versions("topology", "capacity", "devices", simulator_version(jobs, current, 0),
                            "locks", self.profile.version, "fees", "executor", "lease")
        contracts, placements = {}, {}
        physical = physical or {}
        for job in jobs:
            if job.name not in specs:
                continue
            node, count = specs[job.name]
            contract = sia_contract(job, count)
            contracts[job.name] = contract
            cpu, ram = quota_at(self.nodes[node], count)
            rho = self.profile.rho(contract.app, count, cpu, ram)
            placements[job.name] = (physical[job.name].allocation if job.name in locked
                                    else Placement(node, contract.gpu_type, count, cpu, ram, rho))
        return Witness(0, Fraction(0), versions, "SharedSiaStage", digest(contracts), self.nodes,
                       contracts, physical, releases or {}, frozenset(retained), frozenset(locked), placements,
                       {name: item.rho for name, item in placements.items()})

    def publish(self, jobs, witness, plan=None, current=None, *, versions=None, inject=None):
        current = current or {}
        if plan is None:
            plan = witness.placements
        if versions is None:
            versions = lambda: replace(witness.versions, execution=simulator_version(jobs, current, 0))
        return self.transaction.publish(jobs, witness, plan, self.sim_nodes, current, 0,
                                        {j.name: j.app_name for j in jobs}, application_costs(jobs),
                                        {j.name for j in jobs if j.num_restarts is not None},
                                        versions, lambda: None, inject=inject)

    def test_actual_sia_dp_contract_batch_step_and_profile_keys(self):
        for replicas in (1, 2, 4, 8):
            with self.subTest(replicas=replicas):
                jobs = [sia_job("dp", replicas)]
                original = jobs[0]
                witness = self.witness(jobs, {"dp": ("rtx:0", replicas)})
                contract = witness.contracts["dp"]
                verify_witness(witness, self.profile)
                allocation, outcome = self.publish(jobs, witness)
                job = jobs[0]
                self.assertEqual(len(allocation), 1)
                self.assertEqual(allocation["dp"].gpus, replicas)
                self.assertEqual((contract.shape, contract.stages, contract.replicas), ((replicas,), 1, replicas))
                self.assertEqual((contract.atomic_bsz, contract.accum_steps), (job.atomic_bsz, job.accum_steps))
                self.assertEqual(contract.local_bsz, job.atomic_bsz * (1 + job.accum_steps))
                self.assertEqual(contract.global_bsz, replicas * contract.local_bsz)
                self.assertEqual(outcome["transitions"][0]["kind"], "start")
                self.assertFalse(original.placement)
                job.step(float(job.rescale_time) + 0.05)
                self.assertIn((1, replicas, contract.atomic_bsz), job.profiles["rtx"])
                self.assertAlmostEqual(job.used_gpu_seconds, replicas * 0.05)
                segment = job.capra_segments[-1]
                self.assertAlmostEqual(segment["after"] - segment["before"],
                                       segment["raw_rate"] * segment["rho"] * segment["seconds"])

    def test_exact_physical_lock_and_budget_invariant(self):
        jobs = [sia_job("A", 2)]
        initial = self.witness(jobs, {"A": ("rtx:0", 2)})
        allocation, _ = self.publish(jobs, initial)
        old = initial.placements["A"]
        contract = initial.contracts["A"]
        remaining = Fraction(str(jobs[0].rescale_time))
        owner = PhysicalOwner(old, contract.atomic_bsz, contract.accum_steps, remaining)
        locked = self.witness(jobs, {"A": ("rtx:0", 2)}, physical={"A": owner}, locked=("A",), current=allocation)
        verify_witness(locked, self.profile)
        with self.assertRaisesRegex(HandoffError, "LOCKED_ALLOCATION_CHANGED"):
            verify_plan(locked, self.profile, {"A": replace(old, cpu=old.cpu + 1)})
        with self.assertRaisesRegex(HandoffError, "LOCK_DROPPED|LOCK_SNAPSHOT_MISMATCH"):
            verify_witness(replace(locked, locked=frozenset()), self.profile)
        res, outcome = self.publish(jobs, locked, current=allocation)
        self.assertEqual(res, allocation)
        self.assertEqual(Fraction(str(jobs[0].rescale_time)), remaining)
        self.assertEqual(outcome["transitions"], [])

    def test_witness_exact_gpu_ids_releases_external_and_protection(self):
        jobs = [sia_job("A", 4), sia_job("B", 4)]
        initial = self.witness(jobs, {"A": ("rtx:0", 4), "B": ("rtx:0", 4)})
        a, b = initial.placements["A"], initial.placements["B"]
        card_ids = tuple(f"card-{i}" for i in range(8))
        devices = {**initial.nodes, "rtx:0": replace(initial.nodes["rtx:0"], devices=card_ids)}
        then = replace(initial, nodes=devices, placements={"A": replace(a, devices=card_ids[:4]),
                                                           "B": replace(b, devices=card_ids[4:])})
        verify_witness(then, self.profile)
        with self.assertRaisesRegex(HandoffError, "DUPLICATE_GPU_ID"):
            verify_witness(replace(then, placements={"A": then.placements["A"], "B": replace(b, devices=card_ids[:4])}),
                           self.profile)
        a_contract = then.contracts["A"]
        held = PhysicalOwner(then.placements["A"], a_contract.atomic_bsz, a_contract.accum_steps)
        external = replace(then, contracts={"B": then.contracts["B"]}, stage_digest=digest({"B": then.contracts["B"]}),
                           retained=frozenset({"A"}), physical={"A": held},
                           placements={"B": then.placements["B"]}, reference={"B": b.rho})
        verify_witness(external, self.profile)
        with self.assertRaisesRegex(HandoffError, "UNDECLARED_RETENTION"):
            verify_witness(replace(external, retained=frozenset()), self.profile)

        movable = replace(initial, physical={"A": replace(held, allocation=a)})
        destination = self.nodes["rtx:1"]
        cpu, ram = quota_at(destination, 4)
        new_a = replace(a, node=destination.id, cpu=cpu, ram=ram,
                        rho=self.profile.rho(a_contract.app, 4, cpu, ram))
        changed = {**movable.placements, "A": new_a}
        with self.assertRaisesRegex(HandoffError, "MISSING_RELEASE_PROOF"):
            verify_plan(movable, self.profile, changed)
        versioned = Release(a, movable.versions.execution, "transfer")
        verify_witness(replace(movable, releases={"A": versioned}), self.profile)
        verify_plan(replace(movable, releases={"A": versioned}), self.profile, changed)
        with self.assertRaisesRegex(HandoffError, "INVALID_RELEASE_PROOF"):
            verify_witness(replace(movable, releases={"A": replace(versioned, execution_version="stale")}), self.profile)
        with self.assertRaisesRegex(HandoffError, "PERFORMANCE_GUARD"):
            verify_plan(initial, self.profile, {**initial.placements, "A": replace(a, rho=a.rho / 2)})

    def test_injected_second_transition_failure_and_stale_version_are_atomic(self):
        jobs = [sia_job("A", 2), sia_job("B", 2)]
        initial = self.witness(jobs, {"A": ("rtx:0", 2), "B": ("rtx:1", 2)})
        before = simulator_version(jobs, {}, 0)
        originals = tuple(jobs)
        mutable_events = [deepcopy((j.rescale_events, j.migrate_events)) for j in jobs]
        injected = []

        def failure(job):
            self.assertEqual(job.placement, (2,))
            injected.append(job.name)
            if job.name == "B":
                raise RuntimeError("INJECTED_PREFLIGHT_FAILURE")

        with self.assertRaisesRegex(RuntimeError, "INJECTED_PREFLIGHT_FAILURE"):
            self.publish(jobs, initial, inject=failure)
        self.assertEqual(injected, ["A", "B"])
        self.assertEqual(tuple(jobs), originals)
        self.assertEqual([(j.rescale_events, j.migrate_events) for j in jobs], mutable_events)
        self.assertEqual(simulator_version(jobs, {}, 0), before)
        with self.assertRaisesRegex(HandoffError, "SNAPSHOT_VERSION_CHANGED"):
            self.publish(jobs, initial, versions=lambda: replace(initial.versions, lock="changed"))
        self.assertEqual(tuple(jobs), originals)
        self.assertEqual(simulator_version(jobs, {}, 0), before)

    def test_runtime_rejects_multinode_dp_and_pipeline_without_mutation(self):
        from capra.copack_unified.runtime import BASELINE, UnifiedController

        class RequestedStage:
            def __init__(self, nodes):
                self.nodes = nodes

            def choose(self, jobs, now, current, locks, response):
                return {jobs[0].name: JobGpuPlan(jobs[0].name, "rtx", 2, "rtx:0", 32, 0, self.nodes)}, {}

        for stages, nodes, expected in [(1, 2, "UNSUPPORTED_DP_CONTRACT"),
                                        (2, 1, "UNSUPPORTED_PARALLEL_MODE")]:
            with self.subTest(stages=stages, nodes=nodes):
                job = sia_job("A", 2)
                job.applications["rtx"] = copy(job.applications["rtx"])
                job.applications["rtx"].num_stages = stages
                jobs = [job]
                token = simulator_version(jobs, {}, 0)
                ctl = UnifiedController(RequestedStage(nodes), self.sim_nodes, self.profile)
                allocations, audit = ctl.decide(jobs, 0, {}, method=BASELINE, round_id=0)
                self.assertEqual(audit["status"], expected)
                self.assertEqual(allocations, {})
                self.assertIs(jobs[0], job)
                self.assertEqual(simulator_version(jobs, {}, 0), token)

    def test_runtime_publishes_consecutive_rounds_with_a_live_lock(self):
        from capra.copack_unified.runtime import BASELINE, UnifiedController

        class RepeatingStage:
            def choose(self, jobs, now, current, locks, response):
                job = jobs[0]
                contract = sia_contract(job, 2)
                return {job.name: JobGpuPlan(job.name, contract.gpu_type, contract.replicas, "rtx:0",
                                            contract.atomic_bsz, contract.accum_steps)}, {}

        ctl = UnifiedController(RepeatingStage(), self.sim_nodes, self.profile)
        jobs = [sia_job("A", 2)]
        current, first = ctl.decide(jobs, 0, {}, method=BASELINE, round_id=0)
        self.assertEqual(first["status"], "PUBLISHED")
        self.assertEqual(first["transitions"][0]["kind"], "start")
        jobs[0].step(5)
        remaining = jobs[0].rescale_time
        self.assertGreater(remaining, 0)
        updated, second = ctl.decide(jobs, 5, current, method=BASELINE, round_id=1)
        self.assertEqual(second["status"], "PUBLISHED")
        self.assertEqual(second["transitions"], [])
        self.assertEqual(updated, current)
        self.assertEqual(jobs[0].rescale_time, remaining)


if __name__ == "__main__":
    unittest.main()
