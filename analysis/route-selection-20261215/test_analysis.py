"""Regression checks for replay and exploratory supplement."""

import unittest

from . import analyze, diagnostics, scoring, tasks


class AnalysisTests(unittest.TestCase):
    def setUp(self):
        self.case = tasks.cases("pilot")[1]
        self.direct = {"usd": 0.001, "seconds": 4.0, "gate_seconds": 0.001, "formal": False}
        self.split = {"usd": 0.003, "seconds": 11.0, "gate_seconds": 0.002, "formal": True}

    def test_recovery_requires_gate_fail_and_costs_both_jobs(self):
        matched = {"direct": self.direct | {"gate": "FAIL"}, "split": self.split}
        row = analyze.replay("failure_replay", matched, None, self.case, 1, {})
        self.assertTrue(row["recovered"])
        self.assertAlmostEqual(row["usd"], 0.004)
        self.assertAlmostEqual(row["gate_seconds"], 0.003)
        self.assertEqual(row["seconds"], 15.0)
        for gate in ("PASS", "UNKNOWN"):
            matched["direct"]["gate"] = gate
            row = analyze.replay("failure_replay", matched, None, self.case, 1, {})
            self.assertFalse(row["recovered"])
            self.assertEqual(row["routes"], ["direct"])
            self.assertEqual(row["usd"], 0.001)

    def test_row_marker_supplement_only_edits_known_row_shapes(self):
        gold = scoring.reference(self.case)
        original = "\n".join(f"{key} {value}" for key, value in gold.items())
        incomplete = original.replace("\nR R", "\nR")
        row = diagnostics.row_type_check(incomplete, "end_turn", gold)
        self.assertTrue(row["exact_content"])
        self.assertIsNone(diagnostics.row_type_check(incomplete, "max_tokens", gold))
        self.assertIsNone(diagnostics.row_type_check("台帳です\n" + incomplete, "end_turn", gold))
