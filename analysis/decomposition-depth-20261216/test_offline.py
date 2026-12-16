import re
import tempfile
import unittest
from collections import Counter
from decimal import Decimal
from pathlib import Path

from ai_lab import personal_api as api

from . import fixtures, grading, promote, run, transport

SCOPE = re.compile(r"この担当の範囲は 窓口 ([^、。\s]+)、品目 ([^、。\s]+)、工程 ([^、。\s]+)。")


class FakeModel:
    """Answers from the reference for the scope named in the prompt; plans are scripted."""

    def __init__(self, case, plan, splits=None, wrong=None):
        self.case, self.plan, self.splits, self.wrong = case, plan, splits or {}, wrong or set()
        self.prompts, self.replies = [], []

    def scope(self, prompt):
        match = SCOPE.search(prompt)
        if not match:
            return fixtures.ROOT
        desks, items, stage = match.groups()
        return fixtures.Scope(fixtures._tokens(desks, fixtures.DESKS), fixtures._tokens(items, fixtures.ITEMS), stage)

    def reply(self, prompt):
        if "担当行だけを提出。成果物の計算" in prompt:
            return self.plan
        scope = self.scope(prompt)
        if "そのまま実行して提出するか" in prompt and scope.label() in self.splits:
            return self.splits[scope.label()]
        answer = grading.expected(self.case, scope, grading.gold(self.case))
        return "\n".join(f"{k} {v + (1 if k in self.wrong else 0)}" for k, v in sorted(answer.items()))

    def __call__(self, budget, messages, dispatch, received):
        prompt = messages[0]["content"]
        self.prompts.append(prompt)
        budget.reserve(transport.RESERVATION)
        dispatch(500, transport.RESERVATION, transport.payload_for(messages)["max_tokens"])
        text = self.reply(prompt)
        self.replies.append(text)
        obs = {"model": transport.MODEL, "content": [{"index": 0, "type": "thinking", "content": "要約"},
                                                      {"index": 1, "type": "text", "content": text}],
               "stop_reason": "end_turn", "usage": {"input_tokens": 500, "output_tokens": 100},
               "tool_blocks": 0, "wall_seconds": 0.01}
        received(obs, 0.01)
        budget.settle(transport.RESERVATION, Decimal("0.0001"))
        return obs, Decimal("0.0001")


def run_job(case, method, model):
    folder = Path(tempfile.mkdtemp()) / "job"
    budget = api.Budget(api.Limits(50, Decimal("1"), 600))
    return run.Job(folder, case, 1, method, budget, model, grading.gold(case)).run(), folder


class OfflineTests(unittest.TestCase):
    def setUp(self):
        self.split_case, self.shared_case = fixtures.cases("main")
        self.assertEqual((self.split_case.id, self.split_case.layout), ("M07", "split"))
        self.assertEqual((self.shared_case.id, self.shared_case.layout), ("M08", "shared"))

    def test_schedule_is_balanced(self):
        self.assertEqual(len(list(fixtures.schedule("pilot"))), 6)
        main = list(fixtures.schedule("main"))
        self.assertEqual(len(main), 18)
        self.assertEqual(Counter(method for _, _, method in main), Counter({m: 6 for m in fixtures.METHODS}))
        positions = Counter((method, index % 3) for index, (_, _, method) in enumerate(main))
        self.assertTrue(all(count == 2 for count in positions.values()))

    def test_request_cap_is_16384(self):
        payload = transport.payload_for([{"role": "user", "content": "x"}])
        self.assertEqual((payload["max_tokens"], payload["output_config"]["effort"]), (16384, "high"))
        self.assertEqual(payload["thinking"], {"type": "adaptive", "display": "summarized"})
        self.assertEqual(transport.RESERVATION, Decimal("0.0098304"))

    def test_conditional_allocation_matches_reference(self):
        for phase in ("pilot", "main"):
            for case in fixtures.cases(phase):
                answer = grading.gold(case)
                stock = {k: v for k, v in answer.items() if k.startswith("S ")}
                self.assertEqual(grading.allocate(case, stock),
                                 {k: v for k, v in answer.items() if k.startswith("R ")})

    def test_direct_and_oneshot_pass_with_correct_handoffs(self):
        result, _ = run_job(self.split_case, "direct", FakeModel(self.split_case, ""))
        self.assertTrue(result["final"]["score"]["formal"])
        plan = "SUB K1 K ALL ALL -\nSUB M1 M ALL ALL -"
        result, folder = run_job(self.split_case, "oneshot", FakeModel(self.split_case, plan))
        self.assertEqual(result["status"], "completed")
        self.assertTrue(result["final"]["score"]["formal"])
        self.assertEqual([call["name"] for call in result["calls"]], ["plan", "c-K1", "c-M1", "merge"])
        self.assertTrue(all(call["score"]["formal"] for call in result["calls"] if call["role"] == "leaf"))
        self.assertTrue((folder / "job.json").exists())
        self.assertEqual(run.read(folder / "c-K1-dispatch.json")["request_max_tokens"], 16384)

    def test_actual_upstream_text_reaches_child_and_merge(self):
        plan = "SUB S1 ALL ALL STOCK -\nSUB R1 ALL ALL ALLOC S1"
        model = FakeModel(self.shared_case, plan, wrong={"S X A"})
        run_job(self.shared_case, "oneshot", model)
        stock_text = model.replies[1]
        self.assertIn("S X A", stock_text)
        self.assertIn(stock_text, model.prompts[2])
        self.assertIn(stock_text, model.prompts[3])
        self.assertNotIn("入荷台帳", model.prompts[2])
        conditional = grading.allocate(self.shared_case, grading.received_stock([stock_text]))
        self.assertEqual(set(conditional), {k for k in grading.gold(self.shared_case) if k.startswith("R ")})

    def test_recursive_split_and_budget(self):
        plan = "SUB K1 K ALL ALL -\nSUB M1 M ALL ALL -"
        label = fixtures.Scope(("K",), fixtures.ITEMS, "ALL").label()
        splits = {label: "SUB A K A ALL -\nSUB B K B ALL -\nSUB C K C ALL -"}
        result, _ = run_job(self.split_case, "recursive", FakeModel(self.split_case, plan, splits))
        names = [call["name"] for call in result["calls"]]
        self.assertEqual(names, ["plan", "c-K1", "g-K1-A", "g-K1-B", "g-K1-C", "m-K1", "c-M1", "merge"])
        self.assertTrue(result["final"]["score"]["formal"])
        self.assertEqual(result["nodes"][0]["allowed"], 12 - 2 - 1 - 1)
        too_many = {label: "SUB A K A ALL -\nSUB B K B ALL -\nSUB C K C ALL -\nSUB D K A ALL -"}
        model = FakeModel(self.split_case, plan, too_many)
        result, _ = run_job(self.split_case, "recursive", model)
        self.assertIn("count_out_of_range", result["nodes"][0]["split"]["issues"])
        self.assertEqual([call["name"] for call in result["calls"]], ["plan", "c-K1", "c-M1", "merge"])
        self.assertIn(run.BAD_SPLIT, model.prompts[-1])

    def test_plan_parse_and_checks(self):
        entries, issues, other = fixtures.parse_plan("説明\nSUB A1 K A,B ALL -\nSUB A2 M ALL STOCK A9",
                                                     fixtures.ROOT, 2, 4)
        self.assertEqual((issues, other, len(entries)), (["unknown_or_forward_need"], 1, 2))
        bad = fixtures.parse_plan("SUB A1 K Z ALL -\nSUB A2 M A ALL -", fixtures.ROOT, 2, 4)[1]
        self.assertIn("bad_scope_token", bad)
        self.assertEqual(fixtures.parse_plan("SUB A1 K A ALL -", fixtures.ROOT, 2, 4)[1], ["count_out_of_range"])
        child = fixtures.Scope(("K",), ("A",), "STOCK")
        self.assertEqual(fixtures.parse_plan("SUB A K A ALL -\nSUB B K A STOCK -", child, 2, 3)[1],
                         ["outside_parent_scope"])
        result, _ = run_job(self.split_case, "oneshot", FakeModel(self.split_case, "SUB X1 K ALL ALL"))
        self.assertEqual(result["status"], "plan_invalid")
        desk_split = [{"scope": fixtures.Scope(("K",), fixtures.ITEMS, "ALL"), "provided": set()},
                      {"scope": fixtures.Scope(("M",), fixtures.ITEMS, "ALL"), "provided": set()}]
        self.assertEqual(grading.plan_checks(self.shared_case, desk_split)["shared_pool_split"], 2)
        self.assertTrue(grading.plan_checks(self.split_case, desk_split)["valid"])
        alloc = [{"scope": fixtures.Scope(fixtures.DESKS, fixtures.ITEMS, "STOCK"), "provided": set()},
                 {"scope": fixtures.Scope(fixtures.DESKS, fixtures.ITEMS, "ALLOC"), "provided": set()}]
        self.assertEqual(grading.plan_checks(self.shared_case, alloc)["dependency_missing"], 1)

    def test_consistent_but_wrong_and_mechanical_merge(self):
        case = self.split_case
        answer = grading.gold(case)
        wrong = dict(answer)
        wrong["S K A"] += 7
        text = "\n".join(f"{k} {v}" for k, v in wrong.items())
        score = grading.final(case, text, "end_turn", answer)
        self.assertEqual((score["formal"], score["gate"], score["consistent_but_wrong"]), (False, "PASS", True))
        halves = [grading.expected(case, fixtures.Scope((d,), fixtures.ITEMS, "ALL"), answer) for d in "KM"]
        texts = ["\n".join(f"{k} {v}" for k, v in half.items()) for half in halves]
        self.assertTrue(grading.mechanical_merge(case, texts, answer)["pass"])
        self.assertTrue(grading.mechanical_merge(case, [f"```\n{texts[0]}\n```", texts[1]], answer)["pass"])
        self.assertEqual(grading.mechanical_merge(case, texts[:1], answer)["reason"], "missing_or_wrong")

    def test_prompts_fit_and_hide_answers(self):
        for phase in ("pilot", "main"):
            for case in fixtures.cases(phase):
                for prompt in (fixtures.direct_prompt(case), fixtures.plan_prompt(case, "oneshot"),
                               fixtures.plan_prompt(case, "recursive")):
                    self.assertLess(len(prompt.encode()), api.MAX_PROMPT_BYTES // 2)
                    self.assertNotIn("S K A ", prompt)
                big = fixtures.merge_prompt(case, fixtures.ROOT, [], [(f"X{i}", "R R01 1\n" * 40) for i in range(4)])
                self.assertLess(len(big.encode()), api.MAX_PROMPT_BYTES)
        self.assertEqual(fixtures.direct_prompt(self.split_case), fixtures.base.prompt(self.split_case, "direct"))

    def test_replay_audit_reconstructs_inputs_and_scores(self):
        private = Path(tempfile.mkdtemp())
        case, rep, method = next(iter(fixtures.schedule("pilot")))
        plans = {"oneshot": "SUB K1 K ALL ALL -\nSUB M1 M ALL ALL -",
                 "recursive": "SUB K1 K ALL ALL -\nSUB M1 M ALL ALL -", "direct": ""}
        for case, rep, method in list(fixtures.schedule("pilot"))[:3]:
            budget = api.Budget(api.Limits(50, Decimal("1"), 600))
            run.Job(private / "pilot" / f"{case.id}-{rep}-{method}", case, rep, method, budget,
                    FakeModel(case, plans[method], wrong={"S K A"}), grading.gold(case)).run()
        report = promote.audit("pilot", private)
        self.assertEqual((report["jobs"], report["input_mismatch"], report["score_mismatch"],
                          report["cap_not_16384"]), (3, 0, 0, 0))
        tampered = private / "pilot" / f"{case.id}-{rep}-{method}"
        name = run.read(tampered / "job.json")["calls"][-1]["name"]
        path = tampered / f"{name}-input.json"
        messages = run.read(path)
        messages[0]["content"] += "x"
        path.unlink()
        run.write(path, messages)
        self.assertEqual(promote.audit("pilot", private)["input_mismatch"], 1)


if __name__ == "__main__":
    unittest.main()
