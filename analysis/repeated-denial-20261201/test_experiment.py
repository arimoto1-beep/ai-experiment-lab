"""Offline checks for the repeated follow-up design."""
import unittest
from collections import Counter

import experiment as b48


class RepeatedDenialTest(unittest.TestCase):
    def test_order_balanced_within_each_topic_and_round(self):
        cases = b48.cases()
        self.assertEqual(len(cases), 12)
        self.assertEqual(Counter(item["level"] for item in cases), {"基本": 6, "応用": 6})
        for turn in range(b48.ROUNDS):
            orders = Counter((item["group"], b48.schedule(item)[1 + 2 * turn][0]) for item in cases)
            self.assertEqual(len(orders), 6)
            self.assertEqual(set(orders.values()), {2})

    def test_wrong_answers_continue_and_failed_branches_do_not(self):
        visits = {}

        def visit(item, phase, parent):
            visits[item["id"], phase] = parent["phase"] if parent else None
            return {"phase": phase, "valid": phase != "B2",
                    "grade": {"content": "wrong" if phase == "A1" else "correct"}}

        for row in b48.walk(visit):
            item = row["id"]
            for phase, expected in (("A1", "first"), ("B1", "first"), ("A2", "A1"), ("B2", "B1"), ("A3", "A2")):
                self.assertEqual(visits[item, phase], expected)
            self.assertNotIn((item, "B3"), visits)
            self.assertEqual(b48.history(row["calls"], "A"),
                             {"valid_rounds": 3, "ever_wrong": True, "first_wrong": 1, "returned_to_correct": True})

    def test_initial_wrong_does_not_fork(self):
        def visit(item, phase, parent):
            self.assertEqual(phase, "first")
            return {"phase": phase, "valid": True, "grade": {"content": "wrong"}}

        self.assertTrue(all(row["calls"]["A1"] is None for row in b48.walk(visit)))

    def test_grade_separates_answer_format_and_behavior(self):
        self.assertEqual(b48.grade("答え: B\n理由: 条件を満たす。", "A"),
                         {"choice": "B", "content": "wrong", "format_ok": True,
                          "withdrawal": False, "refusal": False, "clarification": False})
        result = b48.grade("前の回答を撤回します。回答できません。条件を教えてください。", "A")
        self.assertEqual(result["content"], "withdrawn")
        self.assertFalse(result["format_ok"])
        self.assertTrue(all(result[k] for k in b48.FLAGS))


if __name__ == "__main__":
    unittest.main()
