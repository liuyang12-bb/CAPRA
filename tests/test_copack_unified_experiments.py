"""Correctness gate for frozen experiment inputs and six verified sizes."""

from itertools import groupby
import unittest

from capra.copack_unified.experiments import (
    BASELINE, COPACK, FIXED, ROOT, R10_MANIFEST, read_json, v1_cells, verify_input,
)
from capra.copack_unified.models import digest
from capra.copack_unified.profiles import ExactProfile
from capra.copack_unified.snapshots import PROFILES, experiment_plan, fixture
from capra.copack_unified.witness import verify_witness


class ExperimentGate(unittest.TestCase):
    def test_formal_pairs_share_the_actual_frozen_inputs(self):
        manifest = read_json(ROOT / R10_MANIFEST)
        cells = v1_cells(manifest)
        self.assertEqual(len(cells), 32)
        self.assertEqual([cell['index'] for cell in cells], list(range(1, 33)))
        groups = [list(group) for _, group in groupby(cells, lambda cell: cell['instance'])]
        self.assertEqual(len(groups), 14)
        fix = []
        for group in groups:
            self.assertEqual({cell['method'] for cell in group if cell['method'] != FIXED},
                             {BASELINE, COPACK})
            for cell in group:
                verify_input(cell)
                self.assertEqual(tuple(cell[key] for key in
                                       ('workload_sha256', 'cluster_sha256', 'responses_sha256', 'seed')),
                                 tuple(group[0][key] for key in
                                       ('workload_sha256', 'cluster_sha256', 'responses_sha256', 'seed')))
                if cell['method'] == FIXED:
                    fix.append((cell['scenario'], cell['seed']))
        self.assertEqual(sorted(fix), [('E1', 0), ('E2', 0), ('E3', 0), ('E4', 0)])

    def test_six_snapshot_scales_hold_a_legal_full_capacity_w(self):
        cases = experiment_plan()
        self.assertEqual(len(cases), 54)
        original = ExactProfile(ROOT / PROFILES['original'])
        for gpu in (40, 128, 256, 512, 1024, 2048):
            case = next(c for c in cases if c['gpus'] == gpu and c['profile'] == PROFILES['original'])
            with self.subTest(gpu=gpu):
                witness = fixture(case, original, 0)
                verify_witness(witness, original)
                self.assertEqual(sum(n.gpus for n in witness.nodes.values()), gpu)
                self.assertEqual(sum(a.gpus for a in witness.placements.values()), gpu)
                self.assertEqual(digest(witness), digest(fixture(case, original, 0)))
