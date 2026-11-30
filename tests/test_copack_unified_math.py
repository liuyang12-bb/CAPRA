import itertools
import json
import random
import tempfile
import unittest
from dataclasses import replace
from fractions import Fraction
from pathlib import Path

from capra.contracts import Allocation
from capra.copack_unified.profiles import Anchor, CandidateSet, ExactProfile, ProfileContext, ProfileError, QuotaPoint
from capra.copack_unified.quota_beam import QuotaMember, solve_quota
from capra.copack_unified.scoring import (
    HORIZON_US, SCORE_SCALE, SearchCutoff, contribution, delay_us, proportional_units,
    resource_units, round_transition, score_key,
)
from capra.response_v2 import V2Responses


U = 1_000_000


def candidates(cpu, ram, raw, kept=None):
    kept = tuple(raw if kept is None else kept)
    return CandidateSet(kept, len(raw), len(raw), 0, len(raw) - len(kept), (),
                        max(point.score for point in raw),
                        max(point.score * cpu * ram - SCORE_SCALE * (point.cpu * ram + point.ram * cpu)
                            for point in raw), tuple(raw))


def exhaustive(point_lists, cpu, ram):
    scores = [sum(p.score for p in leaf) for leaf in itertools.product(*point_lists)
              if sum(p.cpu for p in leaf) <= cpu and sum(p.ram for p in leaf) <= ram]
    return max(scores, default=None)


class ExactObjective(unittest.TestCase):
    def test_decimal_quantization_and_integer_floor(self):
        self.assertEqual(delay_us("1.0000005"), 1_000_000)
        self.assertEqual(delay_us("1.0000015"), 1_000_002)
        self.assertEqual(delay_us("0.0000005"), 0)
        self.assertEqual(resource_units("62.500000"), 62_500_000)
        self.assertEqual(proportional_units(10, 1, 3), 3)
        with self.assertRaisesRegex(ValueError, "UNREPRESENTABLE_RESOURCE"):
            resource_units("0.0000001")
        self.assertEqual(contribution(Fraction(2), Fraction(1), 90_000_000), SCORE_SCALE)
        self.assertEqual(contribution(Fraction(2), Fraction(1), HORIZON_US), 0)
        self.assertEqual(contribution(Fraction(10**9 - 1, 10**9), Fraction(1), 1), 999_999_993)
        self.assertLess(score_key(8, 100, 12), score_key(7, 0, 0))
        self.assertLess(score_key(8, 90, 12), score_key(8, 100, 0))
        self.assertLess(score_key(8, 100, 0), score_key(8, 100, 12))

    def test_real_cost_classifier_once(self):
        old = Allocation("rtx:0", "rtx", 1, 3, 62.5, 1)
        moved = replace(old, node="aws:1", gpu_type="aws", gpus=2)
        scenarios = [
            (None, old, False, "start", 30, 0),
            (None, old, True, "resume", 30, 0),
            (old, replace(old, node="rtx:1"), True, "migration", 30, 1),
            (old, moved, True, "migration", 70, 1),
            (old, replace(old, gpus=2), True, "reconfigure", 30, 0),
            (old, replace(old, cpu=4), True, "aux_update", 0, 0),
        ]
        for previous, new, started, kind, seconds, migration in scenarios:
            with self.subTest(kind=kind, new=new):
                result = round_transition("j", new, current={} if previous is None else {"j": previous},
                                          locks={}, remaining={}, apps={"j": "app"},
                                          costs={"app": {"rtx": 30, "aws": 70}}, started={"j"} if started else set())
                self.assertEqual((result.kind, result.delay, result.migration), (kind, seconds * U, migration))
        locked = round_transition("j", old, current={"j": old}, locks={"j": old}, remaining={"j": "6.0000005"},
                                  apps={}, costs={}, started={"j"})
        self.assertEqual((locked.kind, locked.delay, locked.details["new_cost"]), ("locked", 6 * U, 0))


class ProfilePointGeneration(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        path = self.path = Path(scratch.name) / "profiles.json"
        axis = list(range(1, 13))
        path.write_text(json.dumps(dict(cpu_axis=axis, ram_axis=axis,
                                        profiles={"app": {"reference": 1,
                                                          "table": [[i * j for j in axis] for i in axis]}})),
                        encoding="utf8")
        self.profiles = ExactProfile(path)

    def test_bilinear_ratio_and_exact_domain(self):
        self.assertEqual(self.profiles.rho("app", 2, 3 * U, 5 * U), Fraction(15, 4))
        self.assertEqual(self.profiles.cross_difference("app", 2, 2 * U, 2 * U, U, U), Fraction(1, 4))
        self.assertFalse(self.profiles.legal(2, 2 * U - 1, 3 * U, 10 * U, 10 * U))
        ref = self.profiles.rho("app", 1, 4 * U, 4 * U)
        context = ProfileContext("app", 1, 12 * U, 12 * U, ref, 0,
                                 (Anchor(3 * U, 3 * U, "proportional"),))
        points = self.profiles.candidates(context, include_raw=True)
        self.assertTrue(all(p.rho >= ref for p in points.raw))
        self.assertNotIn((3 * U, 3 * U), {(p.cpu, p.ram) for p in points.raw})
        self.assertGreater(dict(points.rejected)["performance_protection"], 0)

    def test_cross_check_legacy_float_at_random_points_and_boundaries(self):
        previous = V2Responses(self.path)
        rng = random.Random(8191)
        for gpus in (1, 2, 4, 8):
            lo, hi = gpus * U, 12 * gpus * U
            points = [(lo, lo), (lo, hi), (hi, lo), (hi, hi), (lo + 1, hi - 1)]
            points += [(rng.randint(lo, hi), rng.randint(lo, hi)) for _ in range(30)]
            for cpu, ram in points:
                actual = self.profiles.rho("app", gpus, cpu, ram)
                self.assertAlmostEqual(float(actual), previous.rho("app", gpus, cpu / U, ram / U), places=11)

    def test_anchor_grid_priority_parity_and_limit(self):
        context = ProfileContext("app", 1, 12 * U, 12 * U, Fraction(1), 0,
                                 (Anchor(U, U, "witness"), Anchor(U, U, "current"),
                                  Anchor(2 * U, 2 * U, "proportional")))
        points = self.profiles.candidates(context, include_raw=True)
        self.assertEqual(points, self.profiles.candidates(context, include_raw=True))
        self.assertEqual(points.attempts, 64)
        self.assertEqual(len(points.kept), 16)
        self.assertEqual([(p.cpu, p.ram) for p in points.kept[:2]], [(U, U), (2 * U, 2 * U)])
        self.assertGreaterEqual(dict(points.rejected)["duplicate"], 2)
        self.assertEqual(self.profiles.candidates(context).raw, None)
        with self.assertRaisesRegex(ProfileError, "ANCHOR_OVERFLOW"):
            self.profiles.candidates(replace(context, anchors=(*context.anchors, context.anchors[0])))
        with self.assertRaisesRegex(ProfileError, "INVALID_WITNESS_ANCHOR"):
            self.profiles.candidates(replace(context, reference=Fraction(2)))

    def test_dominated_fixed_unknown_and_cache_keys(self):
        context = ProfileContext("app", 1, 2 * U, 2 * U, Fraction(1), HORIZON_US,
                                 (Anchor(U, U, "witness"), Anchor(2 * U, 2 * U, "proportional")))
        points = self.profiles.candidates(context, include_raw=True)
        self.assertEqual(points.dominated, 2)
        self.assertEqual(len(points.kept), 2)
        fixed = replace(context, app="unknown", fixed=True, anchors=(context.anchors[0],))
        result = self.profiles.candidates(fixed)
        self.assertEqual((result.attempts, result.kept[0].rho), (1, Fraction(1)))
        first = self.profiles.rho("app", 1, U, U)
        second = self.profiles.rho("app", 1, U + 1, U)
        self.assertEqual(second - first, Fraction(1, U))


class QuotaCertificate(unittest.TestCase):
    def test_beam_and_compression_bounds_cover_exhaustive_optima(self):
        rng = random.Random(40)
        cap_cpu, cap_ram = 23, 23
        width_cutoffs = 0
        for _ in range(20):
            point_sets = []
            for _ in range(4):
                coords = rng.sample(list(itertools.product(range(1, 8), repeat=2)), 8)
                raw = [QuotaPoint(c, m, rng.randrange(SCORE_SCALE), Fraction(1)) for c, m in coords]
                point_sets.append(candidates(cap_cpu, cap_ram, raw, raw[:6]))
            members = [QuotaMember(str(i), 1, points) for i, points in enumerate(point_sets)]
            evidence = []
            answer = solve_quota(members, cpu=cap_cpu, ram=cap_ram, record=evidence.append)
            true_q = exhaustive([x.kept for x in point_sets], cap_cpu, cap_ram)
            true_Q = exhaustive([x.raw for x in point_sets], cap_cpu, cap_ram)
            self.assertEqual(answer.status, "COMPLETE")
            self.assertLessEqual(answer.score, true_q)
            self.assertLessEqual(true_q, answer.upper)
            self.assertLessEqual(true_Q, answer.raw_upper)
            self.assertLessEqual(true_Q - true_q, answer.compression_interval[1])
            self.assertEqual(answer.gap, answer.upper - answer.score)
            self.assertEqual(len(evidence), answer.width_pruned + answer.hard_pruned)
            self.assertLessEqual(answer.peak_states, 12)
            self.assertLessEqual(answer.expansions, 16 * (1 + (len(members) - 1) * 12))
            width = [item["upper"] for item in evidence if item["reason"] == "WIDTH"]
            self.assertEqual(answer.discarded_upper, max(width, default=None))
            width_cutoffs += answer.width_pruned
        self.assertGreater(width_cutoffs, 0)

    def test_whole_group_anchor_and_cutoff_status(self):
        small = QuotaPoint(1, 1, 30, Fraction(1))
        current = {"a": QuotaPoint(2, 2, 30, Fraction(1)), "b": small}
        members = [QuotaMember(key, 1, candidates(4, 4, [small])) for key in current]
        answer = solve_quota(members, cpu=4, ram=4, fixed_score=3, current=current)
        self.assertEqual((answer.allocation, answer.score, answer.gap), (current, 63, 0))

        def expired():
            raise SearchCutoff("DEADLINE")

        result = solve_quota(members, cpu=4, ram=4, current=current, checkpoint=expired)
        self.assertEqual((result.status, result.cutoff, result.gap), ("QUOTA_UNCERTIFIED", "DEADLINE", None))
        self.assertEqual(result.allocation, current)

    def test_no_feasible_retained_domain_without_width_cutoff(self):
        point = QuotaPoint(2, 2, 1, Fraction(1))
        members = [QuotaMember(str(i), 1, candidates(3, 3, [point])) for i in range(2)]
        result = solve_quota(members, cpu=3, ram=3)
        self.assertEqual((result.status, result.score, result.gap), ("RETAINED_DOMAIN_INFEASIBLE", None, None))

    def test_no_retained_leaf_after_width_cutoff_is_not_infeasibility(self):
        first = [QuotaPoint(cpu, 18, 10 * SCORE_SCALE, Fraction(1)) for cpu in range(4, 16)]
        first += [QuotaPoint(1, 1, 0, Fraction(1))]
        second = [QuotaPoint(cpu, 9, 0, Fraction(1)) for cpu in range(1, 8)]
        second += [QuotaPoint(18, ram, 0, Fraction(1)) for ram in range(1, 7)]
        members = [QuotaMember("a", 2, candidates(20, 20, first)),
                   QuotaMember("b", 1, candidates(20, 20, second))]
        result = solve_quota(members, cpu=20, ram=20)
        self.assertEqual(exhaustive((first, second), 20, 20), 0)
        self.assertEqual(result.status, "SEARCH_INCOMPLETE_NO_FEASIBLE")
        self.assertEqual((result.score, result.gap, result.width_pruned), (None, None, 1))
        self.assertGreaterEqual(result.upper, 0)


if __name__ == "__main__":
    unittest.main()
