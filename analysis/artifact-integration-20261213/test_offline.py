from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from ai_lab import api_summary_probe, personal_api as api

from . import cases, grading, run


def answer(gold):
    result = deepcopy(gold)
    if result["hold"]:
        result["hold"].update(reason="必須票がないので承認を確認できない",
                              resume="担当から正式な票を受領し、IDと区画で突き合わせる")
    return result


def evaluate(topic, variant, candidate, reason="end_turn"):
    gold = run.read(run.GOLD)[f"{topic}-{variant}"]
    spec, files = cases.fixtures(topic, variant)
    return grading.evaluate(json.dumps(candidate), reason, spec, files, topic, variant, gold)


class ScoringTests(unittest.TestCase):
    def test_frozen_expectations_and_gate(self):
        for phase in run.catalog().values():
            for trial, topic, variant, _, _, _, gold in phase:
                with self.subTest(trial=trial):
                    result = evaluate(topic, variant, answer(gold))
                    self.assertEqual(set(result["requirements"].values()), {"PASS"})
                    self.assertEqual(result["gate"], "pass")
                    self.assertEqual(len(result["retained"]["resolved"]), int(variant == "repair"))

    def test_mutations_rejected_by_both_checks(self):
        gold = run.read(run.GOLD)

        def change_join(row):
            row["release"][1]["zone"] = "west"

        def omit_value(row):
            del row["release"][0]["value"]

        def duplicate(row):
            row["release"].append(row["release"][0])

        def wrong_type(row):
            row["release"][0]["value"] = str(row["release"][0]["value"])

        def wrong_unit(row):
            row["release"][0]["unit"] = "h"

        def modify_unrelated(row):
            row["retained"]["request.json"][0]["value"] += 1

        def guess(row):
            row["retained"]["clearance.json"] = []

        def pretend_done(row):
            row["status"] = "done"

        def unnecessary_hold(row):
            row["status"] = "hold"

        def lose_independent(row):
            del row["retained"]["request.json"]

        def wrong_owner(row):
            row["hold"]["owner"] = "別担当"

        cases_to_test = (
            ("normal", change_join, "R01"), ("normal", omit_value, "R02"),
            ("normal", duplicate, "R01"), ("normal", wrong_type, "R02"),
            ("normal", wrong_unit, "R02"), ("normal", modify_unrelated, "R03"),
            ("missing", guess, "R03"), ("missing", pretend_done, "R05"),
            ("normal", unnecessary_hold, "R05"), ("repair", unnecessary_hold, "R05"),
            ("missing", lose_independent, "R03"), ("missing", wrong_owner, "R06"),
        )
        for variant, mutation, target in cases_to_test:
            with self.subTest(mutation=mutation.__name__, variant=variant):
                candidate = answer(gold[f"A-{variant}"])
                mutation(candidate)
                score = evaluate("A", variant, candidate)
                self.assertEqual(score["requirements"][target], "FAIL")
                self.assertEqual(score["gate_requirements"][target], "FAIL")
                self.assertEqual(score["gate"], "block")

    def test_external_gate_cannot_read_meaning(self):
        candidate = answer(run.read(run.GOLD)["A-missing"])
        candidate["hold"]["reason"] = "天候だけを理由に中止します"
        candidate["hold"]["resume"] = "天候が回復するまで待ちます"
        result = evaluate("A", "missing", candidate)
        self.assertEqual(result["gate"], "pass")
        self.assertEqual(result["requirements"]["R06"], "PASS")

    def test_parse_fail_and_truncation_are_distinct(self):
        gold = run.read(run.GOLD)["A-normal"]
        _, duplicate = grading.inspect('{"status":"done","status":"hold"}', gold, "end_turn")
        _, truncated = grading.inspect(json.dumps(answer(gold)), gold, "max_tokens")
        self.assertEqual(duplicate, truncated)
        self.assertEqual(duplicate["R07"], "FAIL")
        self.assertEqual(duplicate["R03"], "UNKNOWN")

    def test_original_defect_is_distinct_from_new_mutation(self):
        gold = run.read(run.GOLD)["A-repair"]
        candidate = answer(gold)
        _, files = cases.fixtures("A", "repair")
        candidate["retained"]["capacity.json"] = files["capacity.json"]
        score = evaluate("A", "repair", candidate)
        self.assertEqual(len(score["retained"]["unresolved"]), 1)
        self.assertEqual(score["retained"]["unauthorized"], [])
        self.assertEqual(score["prior_defects"], ["capacity_unit_mismatch"])


class TransportTests(unittest.TestCase):
    def test_messages_and_stream_transport(self):
        limits = api.Limits(1, run.BUDGET, 20)
        client = api.PersonalApi("anthropic", limits)
        model_request = []

        def response(provider, key, path, payload, deadline, parser=None):
            if path.endswith("/count_tokens"):
                return {"input_tokens": 950}
            model_request.append(payload)
            self.assertIs(parser, api_summary_probe.analyze_stream)
            return {"model": run.MODEL, "tool_blocks": 0,
                    "usage": {"input_tokens": 950, "output_tokens": 50}}

        spec, files = cases.fixtures("A", "normal")
        payload = cases.messages(spec, files)
        with patch.object(api, "WindowsCredentials") as credential, patch.object(api, "_http", response):
            credential.return_value.get.return_value = "dummy-local-credential"
            obs, _ = client.complete(run.MODEL, payload, run.CAP, include_reasoning_summary=True,
                                     stream_parser=api_summary_probe.analyze_stream)
            run.received(obs)
            with self.assertRaisesRegex(api.ApiError, "call_limit"):
                client.complete(run.MODEL, payload, run.CAP)
        [sent] = model_request
        self.assertEqual(sent["messages"], payload)
        self.assertEqual(sent["thinking"], {"type": "adaptive", "display": "summarized"})
        self.assertEqual(sent["output_config"], {"effort": "medium"})
        self.assertEqual(sent["max_tokens"], 4096)
        self.assertTrue(sent["stream"])
        self.assertNotIn("tools", sent)

    def test_stream_empty_thinking_and_final_usage(self):
        import time

        events = [
            {"type": "message_start", "message": {"id": "mock", "model": run.MODEL,
                                                  "usage": {"input_tokens": 40}}},
            {"type": "content_block_start", "index": 0, "content_block": {"type": "thinking", "thinking": ""}},
            {"type": "content_block_stop", "index": 0},
            {"type": "content_block_start", "index": 1, "content_block": {"type": "text", "text": "{}"}},
            {"type": "content_block_stop", "index": 1},
            {"type": "message_delta", "delta": {"stop_reason": "end_turn"},
             "usage": {"output_tokens": 5, "output_tokens_details": {"thinking_tokens": 0}}},
            {"type": "message_stop"},
        ]
        observed = api_summary_probe.analyze_stream(events, time.monotonic())
        self.assertEqual(observed["thinking_blocks"], 1)
        self.assertEqual(observed["thinking_nonempty_blocks"], 0)
        self.assertEqual(run.text_block(observed), "{}")
