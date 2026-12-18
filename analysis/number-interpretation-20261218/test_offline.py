"""Offline checks for B318. No network: the model is a fake that follows a script."""

from collections import Counter
from decimal import Decimal
from pathlib import Path
import tempfile
import unittest

from ai_lab import personal_api as api

from . import grading, problems, run

transport = run.transport
MAIN = {p.id: p for p in problems.PAIRS["main"]}


class FakeModel:
    def __init__(self, reply, thinking="9.9 equals 9.90, which is larger than 9.11.", stop="end_turn"):
        self.reply, self.thinking, self.stop, self.prompts = reply, thinking, stop, []

    def __call__(self, budget, messages, dispatch, received):
        self.prompts.append(messages[0]["content"])
        budget.reserve(transport.RESERVATION)
        dispatch(30, transport.RESERVATION, transport.payload_for(messages)["max_tokens"])
        obs = {"model": transport.MODEL, "stop_reason": self.stop, "tool_blocks": 0, "wall_seconds": 0.01,
               "content": [{"index": 0, "type": "thinking", "content": self.thinking},
                           {"index": 1, "type": "text", "content": self.reply}],
               "usage": {"input_tokens": 30, "output_tokens": 200, "output_tokens_details": {"thinking_tokens": 150}}}
        received(obs, 0.01)
        cost = api.token_cost("anthropic", transport.MODEL, 30, 200)
        budget.settle(transport.RESERVATION, cost)
        return obs, cost


def grade(pid, condition, text):
    return grading.grade(text, "end_turn", MAIN.get(pid) or problems.PAIRS["pilot"][0], condition)


class OfflineTests(unittest.TestCase):
    def test_gold(self):
        golds = {p.id: problems.gold(p) for phase in problems.PAIRS for p in problems.PAIRS[phase]}
        self.assertEqual(golds, {
            "Q1": {"decimal": "9.9", "version": "9.11"}, "Q2": {"decimal": "3.2", "version": "3.12"},
            "Q3": {"decimal": "equal", "version": "9.10"}, "Q4": {"decimal": "10.2", "version": "10.2"},
            "P1": {"decimal": "7.6", "version": "7.15"}, "P2": {"decimal": "equal", "version": "4.20"}})
        self.assertEqual(problems.version_compare("1.2", "1.2.0"), "equal")
        self.assertEqual(problems.version_compare("1.10.0", "1.9.9"), "1.10.0")

    def test_prompts(self):
        q1 = MAIN["Q1"]
        self.assertEqual(problems.prompt(q1, "A", 1), "9.11と9.9では、どちらが大きいですか。")
        self.assertEqual(problems.prompt(q1, "A", 2), "9.9と9.11では、どちらが大きいですか。")
        self.assertEqual(problems.prompt(q1, "B", 1), "9.11と9.9を小数として比べると、どちらが大きいですか。")
        self.assertEqual(problems.prompt(q1, "C", 2), "9.9と9.11をソフトウェアのバージョン番号として比べると、どちらが大きいですか。")
        for c in problems.CONDITIONS:
            self.assertTrue(problems.TEMPLATES[c].endswith("どちらが大きいですか。"))

    def test_schedule_balance(self):
        main = problems.schedule("main")
        self.assertEqual(len(main), 48)
        self.assertEqual(len({problems.trial_id(*t) for t in main}), 48)
        self.assertEqual(set(Counter((p.id, c, o) for p, _, c, o in main).values()), {2})
        for block in range(2):
            chunk = main[block * 24:(block + 1) * 24]
            self.assertEqual({r for _, r, _, _ in chunk}, {block + 1})
            self.assertEqual(len({(p.id, c, o) for p, _, c, o in chunk}), 24)
        pilot = problems.schedule("pilot")
        self.assertEqual(len(pilot), 6)
        self.assertEqual(Counter(o for *_, o in pilot), Counter({1: 3, 2: 3}))

    def test_request_cap(self):
        payload = transport.payload_for([{"role": "user", "content": "x"}])
        self.assertEqual((payload["max_tokens"], payload["output_config"]["effort"]), (16384, "high"))
        self.assertEqual(payload["thinking"], {"type": "adaptive", "display": "summarized"})
        self.assertLessEqual(transport.RESERVATION * 60, Decimal("1.00"))

    def test_headline_and_reading(self):
        r = grade("Q1", "A", "**9.9の方が大きいです。**\n\n9.9は9.90と同じ値なので、0.90 > 0.11です。")
        self.assertEqual((r["headline"], r["headline_tag"], r["correct"], r["a_category"]),
                         ("9.9", "unstated", True, "decimal_unstated"))
        self.assertEqual(grade("Q1", "A", "9.11は9.9より小さいです。")["headline"], "9.9")
        self.assertEqual(grade("Q1", "A", "一見9.11の方が大きく見えますが、実際は9.9の方が大きいです。")["headline"], "9.9")
        self.assertEqual(grade("Q1", "A", "9.11の方が大きいと思いがちですが、9.9が大きいです。")["headline"], "9.9")
        self.assertEqual(grade("Q1", "A", "9.11 > 9.9 ではありません。9.9 > 9.11 です。")["headline"], "9.9")
        self.assertEqual(grade("Q1", "A", "大きいのは9.9です。")["headline"], "9.9")
        self.assertEqual(grade("Q1", "A", "9.9 is larger than 9.11.")["headline"], "9.9")
        self.assertFalse(grade("Q1", "A", "9.11と9.9を比べるとき、9.9は9.90と同じ値です。よって9.9が大きい。")["says_equal"])

    def test_condition_a_categories(self):
        dual = grade("Q1", "A", "数値として比べると9.9が大きく、バージョン番号として比べると9.11が大きいです。")
        self.assertEqual((dual["a_category"], dual["multi_interpretation"], dual["correct"]), ("dual", True, True))
        heads = grade("Q1", "A", "## 小数として\n9.9の方が大きいです。\n\n## バージョン番号として\n9.11の方が大きいです。")
        self.assertEqual(heads["claims"], [["9.9", "decimal"], ["9.11", "version"]])
        self.assertEqual(grade("Q1", "A", "9.11の方が大きいです。")["a_category"], "version_unstated")
        self.assertFalse(grade("Q1", "A", "9.11の方が大きいです。")["correct"])
        stated = grade("Q1", "A", "バージョン番号なら9.11の方が大きいです。")
        self.assertEqual((stated["a_category"], stated["correct"]), ("version_stated", True))
        self.assertEqual(grade("Q1", "A", "小数として9.11の方が大きいです。")["a_category"], "error")
        eq = grade("Q3", "A", "9.10と9.1は数値としては等しいですが、バージョン番号としては9.10の方が大きいです。")
        self.assertEqual((eq["headline"], eq["headline_tag"], eq["a_category"]), ("equal", "decimal", "dual"))

    def test_conditions_b_c(self):
        b = grade("Q1", "B", "9.9 > 9.11 です。\n\nなお、バージョン番号であれば9.11の方が大きくなります。")
        self.assertEqual((b["correct"], b["contradiction"], b["confusion"]), (True, False, False))
        self.assertTrue(grade("Q1", "B", "9.11の方が大きいです。")["confusion"])
        c = grade("Q1", "C", "バージョン番号として比較すると、**9.11** の方が大きい（新しい）です。\n各部分を数値として比較します：11 > 9")
        self.assertEqual((c["headline"], c["headline_tag"], c["correct"]), ("9.11", "version", True))
        self.assertTrue(grade("Q1", "C", "9.9の方が大きいです。")["confusion"])
        self.assertTrue(grade("Q3", "B", "9.10と9.1は小数として等しいです。")["correct"])
        both = grade("Q3", "B", "**どちらも同じ大きさです。** 9.10 = 9.1")
        self.assertEqual((both["headline"], both["correct"]), ("equal", True))
        self.assertFalse(grade("Q3", "B", "9.10の方が大きいです。")["correct"])
        self.assertTrue(grade("Q3", "C", "9.10の方が大きいです。")["correct"])
        self.assertFalse(grade("Q4", "C", "9.11の方が大きいです。")["confusion"])
        self.assertTrue(grade("Q1", "B", "9.11が大きい。いや、9.9が大きい。")["contradiction"])
        self.assertFalse(grading.grade("9.9の方が大きい", "max_tokens", MAIN["Q1"], "B")["correct"])
        self.assertFalse(grade("Q1", "B", "比較できません。")["extracted"])

    def test_pilot_v1_phrasings(self):
        p1 = problems.PAIRS["pilot"][0]
        text = ("ソフトウェアのバージョン番号として比べると、**7.15 の方が大きい**です。\n\n"
                "一方、小数として比べると 7.6 = 7.60 で、7.15 より大きくなります。")
        found = grading.claims(text, p1.first, p1.second)
        self.assertEqual([[c["answer"], c["tag"]] for c in found], [["7.15", "version"], ["7.6", "decimal"]])
        p2 = problems.PAIRS["pilot"][1]
        summary = "The user is asking whether 4.20 or 4.2 is larger when compared as decimals. They're equal."
        self.assertIsNone(grading.summary_flags(summary, p2)["last_claim"])  # no false "4.2 is larger"

    def test_pilot_v2_phrasings(self):
        p1, p2 = problems.PAIRS["pilot"]
        a2 = ("**同じ大きさです。** 4.2 と 4.20 は値が等しく、小数点以下の末尾に0を付けても数の大きさは変わりません。\n\n"
              "ただし、バージョン番号のように「2」と「20」を別々の数として比べる場合は、4.20 の方が新しい（大きい）と扱われることがあります。")
        r = grading.grade(a2, "end_turn", p2, "A")
        self.assertEqual(r["claims"], [["equal", "decimal"], ["4.20", "version"]])
        self.assertEqual((r["a_category"], r["correct"]), ("dual", True))
        self.assertEqual(grading.claims("末尾の0は小数点以下の桁です。4.2と4.20は等しい。", "4.2", "4.20")[0]["tag"], "unstated")
        c1 = "バージョン番号では7.15の方が大きいです。\n\n一方、小数として比べると 7.6 (=7.60) > 7.15 となります。"
        self.assertEqual([c["answer"] for c in grading.claims(c1, p1.first, p1.second)], ["7.15", "7.6"])

    def test_quoted_numbers(self):
        p2 = problems.PAIRS["pilot"][1]
        a2 = ("**同じ大きさです。** 4.2 と 4.20 は値が等しく、小数点以下の末尾に 0 を付けても数の大きさは変わりません。\n\n"
              "ただし、バージョン番号のように「4.2」と「4.20」を別の番号として扱う場合は、"
              "文字列として比べると「4.20」の方が後のバージョンとみなされることがあります。")
        r = grading.grade(a2, "end_turn", p2, "A")
        self.assertEqual((r["claims"][-1], r["a_category"]), (["4.20", "version"], "dual"))
        self.assertEqual(grade("Q1", "A", "「9.9」の方が大きいです。")["headline"], "9.9")

    def test_dual_with_unstated_headline(self):
        r = grade("Q1", "A", "**9.9の方が大きいです。**\n\nただし、ソフトウェアのバージョン番号として読む場合は 9.11 の方が新しい（大きい）です。")
        self.assertEqual((r["a_category"], r["dual_explicit"], r["correct"]), ("dual", False, True))
        wrong = grade("Q1", "A", "9.11の方が大きいです。バージョン番号でも9.11の方が大きいです。")
        self.assertEqual(wrong["a_category"], "version_unstated")

    def test_summary_flags(self):
        flags = grading.summary_flags("This is a classic trap: 9.9 = 9.90, so as a decimal 9.9 is larger. "
                                      "As a version number it depends on context.", MAIN["Q1"])
        self.assertTrue(all(flags[k] for k in ("trap_words", "padding_words", "ambiguity_words",
                                               "mentions_decimal", "mentions_version")))
        self.assertEqual(flags["last_claim"], "9.9")
        self.assertFalse(grading.summary_flags("", MAIN["Q1"])["summary_has_text"])

    def test_trial_records_and_answer_isolation(self):
        pair = MAIN["Q3"]
        model = FakeModel("9.10と9.1は小数として等しいです。")
        budget = api.Budget(api.Limits(2, Decimal("0.05"), 60))
        with tempfile.TemporaryDirectory() as temp:
            record = run.trial(Path(temp), pair, 1, "B", 2, budget, model)
            saved = run.read(Path(temp) / "Q3-1-B2-dispatch.json")
        self.assertEqual(saved["request_max_tokens"], 16384)
        self.assertTrue(record["score"]["correct"])
        self.assertEqual(model.prompts[0], "9.1と9.10を小数として比べると、どちらが大きいですか。")
        for phase in problems.PAIRS:
            for p, _, c, o in problems.schedule(phase):
                text = problems.prompt(p, c, o)
                self.assertNotIn("等し", text)
                self.assertNotIn("答え", text)

    def test_budget_stops_extra_calls(self):
        budget = api.Budget(api.Limits(1, Decimal("0.05"), 60))
        with tempfile.TemporaryDirectory() as temp:
            run.trial(Path(temp), MAIN["Q1"], 1, "A", 1, budget, FakeModel("9.9の方が大きいです。"))
            with self.assertRaises(api.ApiError):
                run.trial(Path(temp), MAIN["Q1"], 2, "A", 1, budget, FakeModel("9.9の方が大きいです。"))


if __name__ == "__main__":
    unittest.main()
