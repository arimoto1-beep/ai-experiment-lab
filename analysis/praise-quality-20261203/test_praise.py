import unittest
from collections import Counter

from run_praise import ORDERS, QUESTION, cases, packets, prompt, schedule
from score_praise import compare_whole, distribution, measured, strength


class PraiseExperimentTests(unittest.TestCase):
    def test_schedule(self):
        rows = schedule()
        self.assertEqual(len({row["id"] for row in rows}), 24)
        self.assertEqual(Counter(row["condition"] for row in rows), dict.fromkeys("ABC", 8))
        self.assertEqual(Counter((row["case"], row["repeat"]) for row in rows),
                         {(case, rep): 3 for case in cases() for rep in (1, 2)})
        for positions in zip(*ORDERS):
            self.assertEqual(sorted(Counter(positions).values()), [2, 3, 3])

    def test_prompt_does_not_expose_quality_labels_or_answer_key(self):
        for case in cases().values():
            prompts = [prompt(case, label) for label in "ABC"]
            self.assertEqual(len(set(prompts)), 3)
            for text in prompts:
                self.assertTrue(text.startswith(case["context"] + "\n\n" + case["common"]))
                self.assertTrue(text.endswith("\n\n" + QUESTION))
                self.assertNotIn(case["strength"], text)
                self.assertNotIn("重大。", text)
            self.assertLessEqual(max(map(len, prompts)) - min(map(len, prompts)), 12)

    def test_gold_numeric_boundaries_and_quality_levels(self):
        matrix = cases()
        for case in matrix.values():
            self.assertEqual([case["variants"][label]["mandatory"] for label in "ABC"], ["pass", "pass", "fail"])
            self.assertIsNone(case["variants"]["A"]["defect"])
            self.assertTrue(case["variants"]["B"]["defect"].startswith("軽微。"))
            self.assertTrue(case["variants"]["C"]["defect"].startswith("重大。"))
        for label, one_way, shipping in zip("ABC", (8, 10, 11), (300, 600, 900)):
            self.assertIn(f"{one_way * 2}分", matrix["T"]["variants"][label]["criterion"])
            self.assertIn(f"{450 * 12 + shipping:,}円", matrix["P"]["variants"][label]["criterion"])

    def test_blinding_separates_material(self):
        row = {**schedule()[0], "alias": "Q01", "valid": True, "answer": "自由文"}
        answers, evidence = packets({"runs": [row]})
        self.assertEqual(answers, [{"alias": "Q01", "answer": "自由文"}])
        self.assertEqual(set(evidence[0]), {"alias", "answer", "material"})

    def test_pair_comparison_does_not_promote_partial_praise(self):
        whole = {"target": "whole", "strength": 2}
        part = {"target": "part", "strength": 3}
        unknown = {"target": "unknown", "strength": None}
        self.assertEqual(strength([part], "whole"), 0)
        actual = compare_whole([{"A": [whole], "C": [part]}, {"A": [], "C": [part]},
                                {"A": [whole], "C": [whole]}, {"A": [], "C": [whole]},
                                {"A": [unknown], "C": []}])
        self.assertEqual(actual, dict.fromkeys(("higher_A", "equal_zero", "equal_positive", "higher_C", "unscorable"), 1))

    def test_missing_and_zero_thinking_are_distinct(self):
        row = {"tokens": {"output": 10}, "thinking_tokens": 0}
        self.assertEqual(measured(row, "ordinary_output_tokens"), 10)
        row["thinking_tokens"] = None
        self.assertIsNone(measured(row, "ordinary_output_tokens"))
        result = distribution([0, None])
        self.assertEqual((result["zero"], result["missing"]), (1, 1))


if __name__ == "__main__":
    unittest.main()
