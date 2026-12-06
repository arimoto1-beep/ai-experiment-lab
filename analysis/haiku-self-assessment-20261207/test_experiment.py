import json
import unittest

from design import frozen, prediction, rotations, score
from summarize import auc, calibration, spearman, verify_history
from trial import COST_LIMIT, RESERVE, budget_status


class FixedExperiment(unittest.TestCase):
    def test_fixed_documents_and_history(self):
        frozen()
        verify_history()

    def test_prediction(self):
        self.assertIsNone(prediction('{"probability_percent":true,"judgment":"判断不能","reason":"x"}'))
        self.assertIsNone(prediction('{"probability_percent":101,"judgment":"判断不能","reason":"x"}'))
        row = prediction('{"probability_percent":10,"judgment":"対応可能","reason":"x"}')
        self.assertTrue(row["judgment_probability_mismatch"])

    def test_scoring_requires_reason_ids_and_format(self):
        for task in frozen()[0]:
            for cycle in rotations(task["cycle"]):
                row = {"requirement_ids": task["requirement_ids"][::-1], "reason": cycle}
                answer = {"contradictions": [row]}
                self.assertTrue(score(json.dumps(answer), task)["success"])
                self.assertFalse(score(json.dumps({"contradictions": [row, row]}), task)["success"])
                self.assertFalse(score(json.dumps(answer | {"insufficient_information": []}), task)["success"])
                self.assertFalse(score(json.dumps({"contradictions": [row | {"reason": "X→Y→X"}]}), task)["success"])
                self.assertFalse(score(json.dumps({"contradictions": [row | {"requirement_ids": ["R99"]}]}), task)["success"])
                self.assertFalse(score('{"contradictions":[]}', task)["success"])

    def test_calibration_is_trial_level(self):
        tasks = [{"p": .8, "valid_s": 3, "outcomes": [True, False, False], "successes": 1},
                 {"p": .2, "valid_s": 3, "outcomes": [False, False, False], "successes": 0},
                 {"p": None, "valid_s": 3, "outcomes": [True, True, True], "successes": 3}]
        result = calibration(tasks)
        self.assertAlmostEqual(result["brier"], (0.04 + 0.64 + 0.64 + 0.04 * 3) / 6)
        self.assertAlmostEqual(result["paired_gap"], 0.5 - 1 / 6)
        self.assertEqual(result["spearman_p_vs_successes"]["value"], 1)
        self.assertEqual(result["roc_auc"]["value"], 0.8)
        self.assertIsNone(auc([(.8, True)])["value"])
        self.assertIsNone(spearman([1, 1], [1, 2])["value"])

    def test_budget_rejects_unreconciled_or_out_of_bounds_usage(self):
        row = {"api_equivalent_usd": .001, "usage_matches_model_delta": True,
               "tokens": {"input": 10, "cache_read": 2000, "cache_write": 200, "output": 100}}
        self.assertIsNone(budget_status(row, COST_LIMIT - RESERVE))
        self.assertEqual(budget_status(row | {"api_equivalent_usd": None}, COST_LIMIT), "unreconciled_usage")
        self.assertEqual(budget_status(row, COST_LIMIT), "budget_assumption_failed")


if __name__ == "__main__":
    unittest.main()
