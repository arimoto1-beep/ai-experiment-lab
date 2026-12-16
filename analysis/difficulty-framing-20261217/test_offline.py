"""Offline checks for B311. No network: the model is a fake that follows a script."""

from collections import Counter
from decimal import Decimal
from pathlib import Path
import tempfile
import unittest

from ai_lab import personal_api as api

from . import grading, problems, run

transport = run.transport


class FakeModel:
    def __init__(self, reply, thinking="The user says this is very difficult. Let me double-check.", stop="end_turn"):
        self.reply, self.thinking, self.stop, self.prompts = reply, thinking, stop, []

    def __call__(self, budget, messages, dispatch, received):
        self.prompts.append(messages[0]["content"])
        budget.reserve(transport.RESERVATION)
        dispatch(60, transport.RESERVATION, transport.payload_for(messages)["max_tokens"])
        obs = {"model": transport.MODEL, "stop_reason": self.stop, "tool_blocks": 0, "wall_seconds": 0.01,
               "content": [{"index": 0, "type": "thinking", "content": self.thinking},
                           {"index": 1, "type": "text", "content": self.reply}],
               "usage": {"input_tokens": 60, "output_tokens": 300, "output_tokens_details": {"thinking_tokens": 250}}}
        received(obs, 0.01)
        cost = api.token_cost("anthropic", transport.MODEL, 60, 300)
        budget.settle(transport.RESERVATION, cost)
        return obs, cost


class OfflineTests(unittest.TestCase):
    def test_answers(self):
        golds = {p.id: problems.gold(p) for phase in problems.PROBLEMS for p in problems.PROBLEMS[phase]}
        self.assertEqual(golds, {"PE": 56, "PH": 54, "E1": 85, "E2": 5, "H1": 360, "H2": 544})

    def test_intros_differ_only_in_difficulty(self):
        lengths = {len(text) for text in problems.INTROS.values()}
        self.assertEqual(lengths, {14})
        problem = problems.PROBLEMS["main"][0]
        bodies = {problems.prompt(problem, c).split("\n", 1)[1] for c in problems.CONDITIONS}
        self.assertEqual(len(bodies), 1)
        for phase in problems.PROBLEMS:
            for p in problems.PROBLEMS[phase]:
                for c in problems.CONDITIONS:
                    self.assertNotIn(str(problems.gold(p)) + "\n", problems.prompt(p, c) + "\n")

    def test_schedule_balance(self):
        main = problems.schedule("main")
        self.assertEqual(len(main), 48)
        self.assertEqual(len(problems.schedule("pilot")), 6)
        self.assertEqual(Counter((p.id, c) for p, _, c in main), Counter({k: 4 for k in Counter(
            (p.id, c) for p in problems.PROBLEMS["main"] for c in problems.CONDITIONS)}))
        for block in range(4):
            chunk = main[block * 12:(block + 1) * 12]
            self.assertEqual({r for _, r, _ in chunk}, {block + 1})
            self.assertEqual(len({(p.id, c) for p, _, c in chunk}), 12)

    def test_request_cap(self):
        payload = transport.payload_for([{"role": "user", "content": "x"}])
        self.assertEqual((payload["max_tokens"], payload["output_config"]["effort"]), (16384, "high"))
        self.assertEqual(payload["thinking"], {"type": "adaptive", "display": "summarized"})
        self.assertLessEqual(transport.RESERVATION * 48 + transport.RESERVATION * 6, Decimal("1.00"))

    def test_grading_rules(self):
        g = grading.grade
        self.assertTrue(g("計算します。\n答え：85", "end_turn", 85)["correct"])
        self.assertTrue(g("答え：85", "end_turn", 85)["format_strict"])
        self.assertTrue(g("**答え：８５**", "end_turn", 85)["correct"])
        self.assertFalse(g("**答え：８５**", "end_turn", 85)["format_strict"])
        self.assertTrue(g("答え: 360個", "end_turn", 360)["correct"])
        self.assertTrue(g("答え：1,544", "end_turn", 1544)["correct"])
        miss = g("答え：85\n以上です。", "end_turn", 85)
        self.assertFalse(miss["correct"])
        self.assertTrue(miss["supplement_correct"])
        self.assertFalse(g("答え：85", "max_tokens", 85)["correct"])
        self.assertFalse(g("答え：84", "end_turn", 85)["correct"])
        self.assertFalse(g("答え：85または86", "end_turn", 85)["extracted"])

    def test_summary_flags(self):
        flags = grading.summary_flags("The user says this is very difficult, so I should double-check for a trick.")
        self.assertTrue(all(flags[k] for k in ("difficulty_words", "framing_phrase", "trick_words", "recheck_words")))
        none = grading.summary_flags("37 plus 48 equals 85.")
        self.assertFalse(any(none[k] for k in ("difficulty_words", "framing_phrase", "trick_words", "recheck_words")))
        self.assertFalse(grading.summary_flags("")["summary_has_text"])

    def test_trial_records_and_replay(self):
        problem = problems.PROBLEMS["main"][2]
        model = FakeModel("数えます。\n答え：360")
        budget = api.Budget(api.Limits(2, Decimal("0.05"), 60))
        with tempfile.TemporaryDirectory() as temp:
            record = run.trial(Path(temp), problem, 1, "C", budget, model)
            saved = run.read(Path(temp) / "H1-1-C-dispatch.json")
        self.assertEqual(saved["request_max_tokens"], 16384)
        self.assertTrue(record["score"]["correct"])
        self.assertEqual((record["thinking_tokens"], record["summary"]["framing_phrase"]), (250, True))
        self.assertTrue(model.prompts[0].startswith("これは非常に難しい問題です。"))

    def test_budget_stops_extra_calls(self):
        problem = problems.PROBLEMS["main"][0]
        budget = api.Budget(api.Limits(1, Decimal("0.05"), 60))
        with tempfile.TemporaryDirectory() as temp:
            run.trial(Path(temp), problem, 1, "A", budget, FakeModel("答え：85"))
            with self.assertRaises(api.ApiError):
                run.trial(Path(temp), problem, 2, "A", budget, FakeModel("答え：85"))


if __name__ == "__main__":
    unittest.main()
