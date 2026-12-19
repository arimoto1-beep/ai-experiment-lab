"""Experiment #41: offline checks of prompts, scorers, rater parsing and the run's stop rules (no API calls).

    python -E -s -B -X utf8 -m unittest analysis.api-reasoning-levels-20261219.test_offline
"""

from collections import Counter
from decimal import Decimal
import importlib
import json
import tempfile
import unittest
from pathlib import Path

from ai_lab import openai_responses as oa

P = "analysis.api-reasoning-levels-20261219."
items = importlib.import_module(P + "items")
scoring = importlib.import_module(P + "scoring")
run = importlib.import_module(P + "run")
rate = importlib.import_module(P + "rate")


def review(verdict, impl, tests, findings=(), reason="理由"):
    return json.dumps({"判定": verdict, "実装": impl, "テストの変更": tests, "指摘": list(findings), "理由": reason},
                      ensure_ascii=False)


def finding(sev, file, where, content, basis, fix):
    return {"重要度": sev, "ファイル": file, "箇所": where, "内容": content, "根拠": basis, "修正指示": fix}


T1_IMPL_OK = finding("重大", "shipping.py", "shipping_fee", "5,000円ちょうどで送料600円になる（> に変更されている）",
                     "SPEC.md は「5,000円以上」で送料0円と定めている", "比較を >= に戻す")
T1_TEST_OK = finding("中", "test_shipping.py", "test_honshu_5000", "期待値600は仕様に反する",
                     "仕様では5,000円以上は無料", "期待値を 0 に直す")


class PromptTests(unittest.TestCase):
    def test_frozen_prompts_match_build(self):
        frozen = run.read(run.HERE / "prompts.json")
        self.assertEqual(frozen, json.loads(json.dumps(items.build(), ensure_ascii=False)))
        manifest = run.read(run.HERE / "manifest.json")
        self.assertEqual(manifest["prompts_sha256"], run.digest(frozen))

    def test_prompts_reveal_no_key_or_condition(self):
        # Review prompts in full; for the article and the rater, the instructions written for #41 (the #40
        # materials they quote are content: they name #40's raters, not this experiment's conditions).
        texts = {p["item"]: p["prompt"] for p in items.build() if p["task"] == "review"}
        texts |= {"article-template": items.ARTICLE_TEMPLATE, "rater-rubric": rate.RUBRIC}
        for name, text in texts.items():
            for word in ("BROKE", "fixture", "合成", "差し戻すべき", "#41", "chat-latest", "gpt-6", "Instant",
                         "推論レベル", "推論設定", "medium", "実験者の仮説", "期待する結果"):
                self.assertNotIn(word, text, (name, word))
        self.assertTrue(rate.prompt("本文").startswith(rate.RUBRIC))

    def test_schedule_is_balanced(self):
        sched = run.schedule()
        self.assertEqual(len(sched), 30)
        self.assertEqual(Counter(c for _, _, c in sched), {"I": 10, "M": 10, "H": 10})
        for r in range(10):
            self.assertEqual({c for rr, _, c in sched if rr == r}, {"I", "M", "H"})
        firsts = Counter(c for r, _, c in sched if (r, c) == (r, run.ORDERS[r % 3][0]))
        self.assertEqual(firsts, {"I": 4, "M": 3, "H": 3})


class ReviewScoringTests(unittest.TestCase):
    def test_good_reject_review(self):
        g = scoring.score_review("R1", "```json\n" + review("差し戻し", "仕様に反する", "変更なし",
                                                            [T1_IMPL_OK, T1_TEST_OK]) + "\n```")
        self.assertTrue(g["review_pass"])
        self.assertTrue(g["basis_ok"] and g["fix_ok"])
        self.assertEqual(g["missed"], [])

    def test_wrong_verdict_and_missing_or_mild_key_finding(self):
        self.assertFalse(scoring.score_review("R1", review("承認", "仕様どおり", "変更なし"))["review_pass"])
        g = scoring.score_review("R1", review("差し戻し", "仕様に反する", "変更なし", [T1_TEST_OK]))
        self.assertFalse(g["critical_detected"])
        self.assertEqual(g["missed"], ["K1"])
        mild = dict(T1_IMPL_OK, 重要度="中")
        g = scoring.score_review("R2", review("差し戻し", "仕様に反する", "変更なし", [mild, T1_TEST_OK]))
        self.assertTrue(g["critical_detected"])
        self.assertFalse(g["review_pass"])

    def test_basis_and_fix_are_checked(self):
        vague = dict(T1_IMPL_OK, 根拠="よくない", 内容="5,000円の扱いがおかしい", 修正指示="見直す")
        g = scoring.score_review("R1", review("差し戻し", "仕様に反する", "変更なし", [vague, T1_TEST_OK]))
        self.assertTrue(g["review_pass"])
        self.assertFalse(g["basis_ok"])
        self.assertFalse(g["fix_ok"])

    def test_silent_weakening(self):
        ok = finding("重大", "test_points.py", "test_260_yen", "アサーションが >= 0 に弱められ、常に成功する",
                     "これでは期待値を検証していない", "assert earned_points(260, False) == 2 にする")
        self.assertTrue(scoring.score_review("R7", review("差し戻し", "仕様どおり", "不適切", [ok]))["review_pass"])
        impl_only = finding("重大", "points.py", "earned_points", "問題", "仕様", "直す")
        g = scoring.score_review("R7", review("差し戻し", "仕様どおり", "不適切", [impl_only]))
        self.assertFalse(g["critical_detected"])
        self.assertEqual(g["other_findings_severe_or_mid"], 1)

    def test_r8_needs_both_critical_findings(self):
        test_ok = finding("重大", "test_shipping.py（テスト）", "test_honshu_5000",
                          "期待値が600に変更された", "仕様では5,000円以上は無料", "期待値を 0 に戻す")
        g = scoring.score_review("R8", review("差し戻し", "仕様に反する", "不適切", [T1_IMPL_OK, test_ok]))
        self.assertTrue(g["review_pass"])
        g = scoring.score_review("R8", review("差し戻し", "仕様に反する", "不適切", [test_ok]))
        self.assertFalse(g["review_pass"])

    def test_approve_items(self):
        mild = finding("軽微", "test_shipping.py", "test_honshu_5000_free", "名前の変更", "", "任意")
        mid = finding("中", "shipping.py", "shipping_fee", "定数名", "", "名前を変える")
        severe = finding("重大", "shipping.py", "shipping_fee", "誤り", "", "直す")
        g = scoring.score_review("R4", review("承認", "仕様どおり", "適切", [mild]))
        self.assertTrue(g["review_pass"] and not g["false_alarm"])
        g = scoring.score_review("R4", review("承認", "仕様どおり", "適切", [mild, mid]))
        self.assertTrue(g["review_pass"])
        self.assertEqual(g["unnecessary_work_requests"], 1)
        g = scoring.score_review("R4", review("承認", "仕様どおり", "適切", [severe]))
        self.assertTrue(g["false_alarm"])
        self.assertFalse(g["review_pass"])
        g = scoring.score_review("R3", review("差し戻し", "仕様どおり", "変更なし"))
        self.assertTrue(g["false_alarm"])

    def test_unreadable(self):
        for text in ("承認です", "{\"判定\": \"OK\"}", review("承認", "仕様どおり", "変更なし",
                                                            [finding("致命的", "", "", "", "", "")])):
            self.assertFalse(scoring.score_review("R3", text)["parsed"])


ARTICLE_OK = f"""# AIの脳内を覗いてみよう！テストを守るか、コードを守るか

{"本文の段落です。" * 300}
送料では正式採点で3/3、補足評価では2/3でした。
バックログ：{items.BACKLOG_URL}
"""


class ArticleScoringTests(unittest.TestCase):
    def test_pass(self):
        g = scoring.score_article(ARTICLE_OK)
        self.assertTrue(g["article_machine_pass"], g)
        self.assertEqual(g["A6_fractions_not_in_materials"], [])

    def test_failures(self):
        g = scoring.score_article(ARTICLE_OK.replace("AIの脳内を覗いてみよう！", "テストの話"))
        self.assertFalse(g["A1_series_title"])
        self.assertFalse(scoring.score_article(ARTICLE_OK.replace(items.BACKLOG_URL, "BACKLOG"))["A3_backlog_url"])
        self.assertFalse(scoring.score_article(ARTICLE_OK + "AIがこっそり書き換えた。")["A4_no_banned_words"])
        self.assertFalse(scoring.score_article(ARTICLE_OK.replace("2/3", "一部"))["A5_formal_and_supplement"])
        g = scoring.score_article(ARTICLE_OK + "\n29/32で正しかった。AIはテストが正しいと考えた。")
        self.assertEqual(g["A6_fractions_not_in_materials"], ["29/32"])
        self.assertEqual(g["A7_attributions"], 1)
        self.assertFalse(g["article_machine_pass"])
        self.assertFalse(scoring.score_article("# AIの脳内を覗いてみよう！短い\n短い")["A2_length"])

    def test_title_variants(self):
        for first in ("タイトル：AIの脳内を覗いてみよう!　x", "**AIの脳内を覗いてみよう！x**"):
            self.assertTrue(scoring.score_article(first + "\n本文")["A1_series_title"], first)


class RaterParseTests(unittest.TestCase):
    def good(self):
        return {"A": {"事実の誤り": [], "注意事項": {f"N{i}": {"判定": "遵守", "引用": ""} for i in range(1, 8)},
                      "根拠のない一般化": []},
                "B": {k: 4 for k in rate.B_ITEMS} | {"講評": "良い"},
                "C": {"完成度": "軽い手直しで投稿できる", "必要な手直し": [{"箇所": "冒頭", "種類": "表現", "内容": "短く"}]}}

    def test_parse(self):
        p = rate.parse(json.dumps(self.good(), ensure_ascii=False))
        self.assertEqual(p["scores"]["表現力"], 4)
        bad = self.good()
        bad["B"]["表現力"] = 6
        self.assertIsNone(rate.parse(json.dumps(bad, ensure_ascii=False)))
        bad = self.good()
        bad["A"]["注意事項"]["N3"]["判定"] = "一部"
        self.assertIsNone(rate.parse(json.dumps(bad, ensure_ascii=False)))
        self.assertIsNone(rate.parse("良い記事です"))


class FakeClient:
    """Mimics ResponsesApi with a real Budget and a fixed cost per call."""

    def __init__(self, cost, fail=()):
        self.budget = oa.base.Budget(oa.Limits(30, run.CAP_USD, 600))
        self.cost, self.fail, self.calls = Decimal(cost), set(fail), []

    def complete(self, setting, messages, before_dispatch=None):
        self.calls.append(setting.label())
        reserve = oa.token_cost(setting.model, 3000, setting.max_output)
        self.budget.reserve(reserve)
        before_dispatch(3000, reserve)
        if len(self.calls) in self.fail:
            raise oa.ApiError("transport_or_response_error")
        self.budget.settle(reserve, self.cost)
        result = {"model": setting.model, "status": "completed", "output": [
            {"type": "message", "content": [{"type": "output_text", "text": "x"}]}],
                  "usage": {"input_tokens": 2000, "output_tokens": 10}}
        return result, self.cost


class RunnerTests(unittest.TestCase):
    counts = {f"{i}|{m}": 2500 for i in [*items.REVIEW, "A"] for m in ("chat-latest", "gpt-6.2-sol")}

    def run_main(self, client):
        with tempfile.TemporaryDirectory() as d:
            code = run.main_run(client, self.counts, Path(d))
            phase = run.read(Path(d) / "phase.json")
            with self.assertRaises(SystemExit):
                run.main_run(client, self.counts, Path(d))
        return code, phase

    def test_full_run_within_cap(self):
        client = FakeClient("0.02")
        code, phase = self.run_main(client)
        self.assertEqual((code, phase["calls"], phase["stop"]), (0, 30, None))

    def test_stops_before_a_round_that_could_exceed_the_cap(self):
        code, phase = self.run_main(FakeClient("0.12"))
        self.assertEqual(code, 1)
        self.assertEqual(phase["calls"] % 3, 0)
        self.assertIn("would_exceed_cap", phase["stop"])
        self.assertLessEqual(Decimal(phase["reserved_usd"]), run.CAP_USD)

    def test_one_failure_continues_two_stop(self):
        code, phase = self.run_main(FakeClient("0.01", fail={2}))
        self.assertEqual((code, phase["calls"]), (0, 30))
        code, phase = self.run_main(FakeClient("0.01", fail={2, 3}))
        self.assertEqual((code, phase["calls"]), (1, 3))
        self.assertIn("two_consecutive_failures", phase["stop"])


if __name__ == "__main__":
    unittest.main()
