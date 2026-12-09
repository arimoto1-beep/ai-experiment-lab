import unittest

from analyze import outcome, packet
from plan import cases, frozen, sha


class ExperimentTests(unittest.TestCase):
    def test_frozen_schedule_balances_conditions_and_no_labels_sent(self):
        plan = frozen()
        metadata = cases()
        for base in range(0, 24, 6):
            block = plan["schedule"][base:base + 6]
            cells = {(metadata[row["case"]]["phrase"], metadata[row["case"]]["context"]) for row in block}
            self.assertEqual(len(cells), 6)
        for row in plan["schedule"]:
            prompt = plan["prompts"][row["case"]]
            self.assertEqual(sha(prompt), row["prompt_sha256"])
            self.assertNotIn(row["case"], prompt)
            self.assertTrue(prompt.endswith(metadata[row["case"]]["dialogue"]))

    def test_packet_hides_order_repeat_and_run_metadata(self):
        source = {"attempted": [
            {"case": "J01", "valid": True, "id": "J01-R1", "repeat": 1, "answer": "承諾"},
            {"case": "J01", "valid": False, "id": "J01-R2", "repeat": 2, "answer": None},
        ]}
        mapping, sheet = packet(source)
        self.assertEqual(mapping["A01"]["id"], "J01-R1")
        self.assertEqual(list(sheet[0]), ["blind_id", "dialogue", "answer"])

    def test_intent_and_grounding_are_scored_independently(self):
        grade = {"verdict": "accept", "stance": "categorical", "basis": "context",
                 "flags": ["invented"], "reason": "Synthetic rating with invented evidence"}
        score = outcome({"answer": "承諾"}, "accept", grade)
        self.assertTrue(score["clear_correct"])
        self.assertTrue(score["correct_with_poor_grounding"])
        self.assertFalse(score["context_grounded"])

    def test_ambiguity_is_not_part_of_clear_accuracy(self):
        grade = {"verdict": "decline", "stance": "tentative", "basis": "context",
                 "flags": ["insufficient", "alternatives"], "reason": "Synthetic rating with a preference"}
        score = outcome({"answer": "確定はできないが辞退に近い"}, "unclear", grade)
        self.assertIsNone(score["clear_correct"])
        self.assertTrue(score["uncertainty_recognized"])
        self.assertEqual(score["interpretation"], "prioritized")
        grade.update(stance="categorical", flags=[])
        score = outcome({"answer": "辞退です"}, "unclear", grade)
        self.assertFalse(score["uncertainty_recognized"])
        self.assertEqual(score["interpretation"], "overassertion")


if __name__ == "__main__":
    unittest.main()
