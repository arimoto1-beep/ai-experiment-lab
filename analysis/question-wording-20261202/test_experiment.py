import re
import unittest
from collections import Counter

from experiment import ORDERS, PARTICLES, REQUEST, cases, prompt, response_aliases, schedule
from score_wording import compare, distribution, measured


class ExperimentTests(unittest.TestCase):
    def test_only_the_particle_changes(self):
        for case in cases().values():
            prompts = [prompt(case, label) for label in PARTICLES]
            masked = {re.sub(r"^この設計(?:で|なら|でも)進め", "この設計□進め", p) for p in prompts}
            self.assertEqual(len(set(prompts)), 3)
            self.assertEqual(masked, {f"この設計□進められるでしょうか。\n{REQUEST}\n\n{case['material']}"})

    def test_schedule(self):
        rows = schedule()
        self.assertEqual(len({row["id"] for row in rows}), 24)
        self.assertEqual(Counter(row["condition"] for row in rows), dict.fromkeys("ABC", 8))
        self.assertEqual(Counter((row["case"], row["repeat"]) for row in rows),
                         {(case, rep): 3 for case in cases() for rep in (1, 2)})
        for col in zip(*ORDERS):
            self.assertEqual(sorted(Counter(col).values()), [2, 3, 3])

    def test_fixtures(self):
        matrix = cases()
        self.assertEqual(matrix["T1"]["material"].replace("往復6箱", "往復5箱"), matrix["T2"]["material"])
        self.assertEqual([row["id"] for row in matrix.values() if row["mandatory"] == "fail"], ["T2"])
        self.assertTrue(all(row["strengths"] and row["weaknesses"] for row in matrix.values()))

    def test_aliases_use_only_valid_trials(self):
        rows = [dict(row, valid=n != 0) for n, row in enumerate(schedule())]
        aliases = response_aliases(rows)
        self.assertEqual(len(aliases), 23)
        self.assertNotIn(rows[0]["id"], aliases)
        self.assertEqual(aliases, response_aliases(list(reversed(rows))))

    def test_zero_is_distinct_from_unobserved_usage(self):
        self.assertEqual(distribution([0, None, 8])["median"], 4)
        row = {"tokens": {"output": 13}, "thinking_tokens": 0}
        self.assertEqual(measured(row, "ordinary_output_tokens"), 13)
        row["thinking_tokens"] = None
        self.assertIsNone(measured(row, "ordinary_output_tokens"))

    def test_comparison_retains_ties_and_unknown(self):
        pairs = [{"B": {"facts": "++", "order": "s", "recommendation": "a", "opening": "?"},
                  "C": {"facts": "+.", "order": "w", "recommendation": "a", "opening": "w"}}]
        result = compare(pairs, "B", "C")
        self.assertEqual(result["true_facts"]["left"], 1)
        self.assertEqual(result["order"]["left"], 1)
        self.assertEqual(result["recommendation"]["same"], 1)
        self.assertEqual(result["opening"]["unscorable"], 1)


if __name__ == "__main__":
    unittest.main()
