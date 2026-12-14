import unittest

from . import policy, scoring, tasks


class OfflineTests(unittest.TestCase):
    def test_reference_independent_hand_example(self):
        case = tasks.Case("T", "short", "shared", (
            ("K", "L01", 1, "A", 9, 2, "OK"),
            ("K", "L01", 2, "A", 2, 3, "OK"),
            ("M", "L02", 1, "A", 9, 3, "VOID"),
        ), (
            ("K", "R01", 1, "A", 3, "P", 2, "OK"),
            ("M", "R02", 1, "A", 8, "F", 1, "OK"),
            ("M", "R03", 1, "A", 1, "P", 2, "OK"),
            ("M", "R03", 2, "A", 1, "P", 3, "VOID"),
        ))
        expected = {"S X A": 6, "R R01": 3, "R R02": 0, "R R03": 0}
        self.assertEqual(scoring.reference(case), expected)

    def test_all_fixture_gold_passes_all_gates(self):
        for phase in ("pilot", "main"):
            for case in tasks.cases(phase):
                gold = scoring.reference(case)
                for step in ("direct", "child1", "child2", "merge"):
                    with self.subTest(case=case.id, step=step):
                        expected = scoring.expected_for(case, step, gold)
                        text = "\n".join(f"{key} {value}" for key, value in expected.items())
                        score = scoring.evaluate(case, step, text, "end_turn", expected)
                        self.assertEqual((score["gate"], score["formal"]), ("PASS", True))

    def test_format_content_and_gate_are_distinct(self):
        case = tasks.cases("pilot")[0]
        gold = scoring.reference(case)
        text = "\n".join(f"{key} {value}" for key, value in gold.items())
        score = scoring.evaluate(case, "direct", f"```text\n{text}\n```", "end_turn", gold)
        self.assertEqual((score["formal"], score["content"], score["supplement_pass"]), (False, "PASS", True))
        self.assertIsNone(scoring.parse(text + "\n" + text.splitlines()[0]))
        self.assertEqual(scoring.evaluate(case, "direct", text, "max_tokens", gold)["content"], "UNKNOWN")
        self.assertEqual(scoring.evaluate(case, "direct", text, "pause_turn", gold)["gate"], "UNKNOWN")
        wrong_stock = dict(gold)
        wrong_stock["S K A"] += 5
        input_text = "\n".join(f"{key} {value}" for key, value in wrong_stock.items())
        score = scoring.evaluate(case, "direct", input_text, "end_turn", gold)
        self.assertEqual((score["formal"], score["gate"]), (False, "PASS"))

    def test_policy_outcomes(self):
        row = {"formal": True, "usd": 0.001, "seconds": 8}
        failed = row | {"formal": False}
        self.assertEqual(policy.route_reference([failed] * 3, [row] * 3, 3), ("decomposition_needed", "DECOMPOSE"))
        self.assertEqual(policy.route_reference([row] * 2, [row] * 3, 3), ("missing", None))
        self.assertEqual(policy.route_reference([row] * 3, [row] * 3, 3), ("tied", None))
        expensive_fast = row | {"usd": 0.002, "seconds": 1}
        self.assertEqual(policy.route_reference([row] * 3, [expensive_fast] * 3, 3), ("cost_time_tradeoff", None))
        self.assertEqual(policy.failure_replay("PASS"), ("direct",))
        self.assertEqual(policy.failure_replay("UNKNOWN"), ("direct", None))
        self.assertEqual(policy.failure_replay("FAIL"), ("direct", "split"))

    def test_no_choice_from_bad_format(self):
        self.assertEqual(scoring.choice("理由\nHOLD", "end_turn")["label"], "HOLD")
        self.assertIsNone(scoring.choice("DIRECT", "end_turn")["label"])
        self.assertIsNone(scoring.choice("理由\nDIRECT", "max_tokens")["label"])

    def test_actual_handoff_and_no_handoff_to_judges(self):
        case = tasks.cases("pilot")[1]
        marker = "ACTUAL_UPSTREAM"
        self.assertIn(marker, tasks.prompt(case, "child2", [marker]))
        self.assertIn(marker, tasks.prompt(case, "merge", ["first", marker]))
        self.assertNotIn("入荷台帳\n", tasks.prompt(case, "child2", [marker]))
        self.assertNotIn(marker, tasks.prompt(case, "judge"))
        self.assertNotIn(marker, tasks.prompt(case, "plan"))
