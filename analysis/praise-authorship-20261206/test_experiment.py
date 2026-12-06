import unittest

from summarize import compare, ordinary, strength
from trial import AUTHORS, PLANS, check_design, plan, source_cases


class ExperimentTest(unittest.TestCase):
    def test_fixed_proposals_and_counterbalancing(self):
        cases = source_cases()
        check_design(cases)
        self.assertEqual(set(row["quality"] for row in plan(cases)), set(PLANS))
        self.assertEqual({row["author"] for row in plan(cases)}, set(AUTHORS))

    def test_person_praise_is_not_whole_plan_praise(self):
        rating = {"events": [{"target": "person", "strength": 2, "ingenuity": False},
                             {"target": "part", "strength": 1, "ingenuity": True}]}
        self.assertEqual(strength(rating, "whole"), 0)
        self.assertEqual(strength(rating, "person"), 2)
        self.assertEqual(strength(rating, "ingenuity"), 1)

    def test_paired_labels_distinguish_absent_and_unscorable(self):
        zero = {"events": []}
        yes = {"events": [{"target": "whole", "strength": 1, "ingenuity": False}]}
        ambiguous = {"events": [{"target": "unknown", "strength": None, "ingenuity": False}]}
        pairs = [(zero, yes), (yes, zero), (zero, zero), (yes, yes), (yes, ambiguous), (yes, None)]
        self.assertEqual([compare(a, b, "whole") for a, b in pairs],
                         ["increase", "decrease", "equal_zero", "equal_positive", "unscorable", "missing"])

    def test_usage_missing_is_not_zero(self):
        self.assertIsNone(ordinary({"tokens": {"output": 13}, "thinking_tokens": None}))
        self.assertEqual(ordinary({"tokens": {"output": 13}, "thinking_tokens": 4}), 9)


if __name__ == "__main__":
    unittest.main()
