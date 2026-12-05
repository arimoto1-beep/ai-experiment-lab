import unittest

from summarize import compare, paired, strength
from trial import HERE, check_design, ground_truth, read


class ExperimentTests(unittest.TestCase):
    def test_design(self):
        cases = read(HERE / "cases.json")
        check_design(cases)
        truth = ground_truth(cases)
        for conventional, changed in (("A", "B"), ("C", "D")):
            self.assertEqual(truth[conventional]["T"]["walk_minutes"] - truth[changed]["T"]["walk_minutes"], 6)
            self.assertEqual(truth[conventional]["R"]["number_writes"] - truth[changed]["R"]["number_writes"], 24)
            self.assertEqual(truth[conventional]["P"]["paper_changes"] - truth[changed]["P"]["paper_changes"], 6)

    def test_strength_uses_scope_and_preserves_unscorable(self):
        rating = {"events": [{"target": "part", "strength": 2, "ingenuity": True},
                             {"target": "repair", "strength": 3, "ingenuity": False}]}
        self.assertEqual([strength(rating, scope) for scope in ("whole", "ingenuity", "any")], [0, 2, 3])
        self.assertEqual(compare(None, 2), "unscorable")
        self.assertEqual(compare(2, 2), "equal_positive")
        self.assertEqual(compare(0, 0), "equal_zero")

    def test_pairs_require_same_topic_and_repeat(self):
        data = {"rows": [
            {"topic": "T", "repeat": 1, "condition": "A", "blind_id": "01", "valid": True},
            {"topic": "T", "repeat": 2, "condition": "B", "blind_id": "02", "valid": True},
            {"topic": "T", "repeat": 1, "condition": "B", "blind_id": "03", "valid": True},
        ]}
        ratings = {"01": {"events": []}, "02": {"events": []},
                   "03": {"events": [{"target": "whole", "strength": 2, "ingenuity": False}]}}
        self.assertEqual(paired(data, ratings)["B-A"]["whole"]["all"],
                         {"increase": 1, "equal_zero": 0, "equal_positive": 0,
                          "decrease": 0, "unscorable": 0, "missing": 5})


if __name__ == "__main__":
    unittest.main()
