from decimal import Decimal
import os
import unittest
from unittest.mock import patch

from ai_lab import openai_responses as oa
from ai_lab import api_transport, personal_api as base

DUMMY = "dummy-offline-key"
MESSAGES = [{"role": "user", "content": "Fictional input."}]


def response(input_tokens=10, output_tokens=40, reasoning=30, status="completed", **extra):
    return {
        "model": "gpt-6.2-sol-2026-12-01", "status": status, "reasoning": {"effort": "high"},
        "output": [
            {"type": "reasoning", "summary": [{"type": "summary_text", "text": "Checked the spec."}]},
            {"type": "message", "content": [{"type": "output_text", "text": "Answer."}]},
        ],
        "usage": {"input_tokens": input_tokens, "output_tokens": output_tokens,
                  "input_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 0},
                  "output_tokens_details": {"reasoning_tokens": reasoning}},
        **extra,
    }


class SettingTests(unittest.TestCase):
    def test_allowed_and_rejected_settings(self):
        oa.Setting("chat-latest")
        oa.Setting("gpt-6.2-sol", "high", summary=True, max_output=32_768)
        for args, kwargs, code in (
            (("gpt-9",), {}, "model_not_priced"),
            (("chat-latest", "low"), {}, "effort_not_allowed_for_model"),
            (("gpt-6.2-sol", None), {}, "effort_not_allowed_for_model"),
            (("gpt-6.2-sol", "none"), {}, "effort_not_allowed_for_model"),
            (("gpt-6.1-terra", None), {"summary": True}, "summary_requires_explicit_effort"),
            (("gpt-6.2-sol", "medium"), {"max_output": 32_769}, "output_limit_out_of_range"),
            (("gpt-6.2-sol", "medium"), {"max_output": 8}, "output_limit_out_of_range"),
        ):
            with self.subTest(args=args), self.assertRaisesRegex(oa.ApiError, f"^{code}$"):
                oa.Setting(*args, **kwargs)

    def test_payload_sends_reasoning_only_when_set(self):
        plain = oa.payload(oa.Setting("chat-latest", max_output=64), MESSAGES)
        self.assertNotIn("reasoning", plain)
        self.assertNotIn("prompt_cache_options", plain)
        self.assertEqual(plain["max_output_tokens"], 64)
        self.assertIs(plain["store"], False)
        sol = oa.payload(oa.Setting("gpt-6.2-sol", "medium", summary=True), MESSAGES)
        self.assertEqual(sol["prompt_cache_options"], {"mode": "explicit"})
        self.assertEqual(sol["reasoning"], {"effort": "medium", "summary": "auto"})
        self.assertEqual(oa.payload(oa.Setting("gpt-6.2-sol", "high"), MESSAGES)["reasoning"], {"effort": "high"})

    def test_costs(self):
        self.assertEqual(oa.token_cost("chat-latest", 1_000_000, 1_000_000), Decimal("35"))
        self.assertEqual(oa.token_cost("gpt-6.2-sol", 1_000, 2_000), Decimal("0.022"))
        self.assertEqual(oa.reserved_input(1000), 1506)
        self.assertEqual(oa.usage_cost("chat-latest", 1_000_000, 400_000, 0), Decimal("3.2"))
        self.assertEqual(oa.token_cost("gpt-6.3-astra", 1_000_000, 1_000_000), Decimal("48"))
        self.assertEqual(oa.usage_cost("gpt-6.3-astra", 1_000_000, 500_000, 0), Decimal("4.2"))
        self.assertEqual(oa.payload(oa.Setting("gpt-6.3-astra", "low"), MESSAGES)["reasoning"], {"effort": "low"})
        with self.assertRaises(oa.ApiError):
            oa.Setting("gpt-6.3-astra", None)


class ClientTests(unittest.TestCase):
    def setUp(self):
        self.credentials = self.enterContext(patch.object(oa, "WindowsCredentials"))
        self.credentials.return_value.get.return_value = DUMMY
        self.http = self.enterContext(patch.object(api_transport, "post_json"))

    def client(self, calls=2, usd="1"):
        return oa.ResponsesApi(oa.Limits(calls, Decimal(usd), 60))

    def test_route_cost_and_extraction(self):
        self.http.side_effect = [{"input_tokens": 9}, response()]
        client = self.client()
        with patch.dict(os.environ, {"OPENAI_API_KEY": "ignored", "OPENAI_BASE_URL": "ignored"}):
            result, cost = client.complete(oa.Setting("gpt-6.2-sol", "high", summary=True, max_output=512), MESSAGES)
        self.assertEqual(cost, Decimal("0.00042"))
        self.credentials.return_value.get.assert_called_once_with("openai")
        count, call = self.http.call_args_list
        self.assertEqual(count.args[:4], ("openai", DUMMY, "/v1/responses/input_tokens",
                                          {"model": "gpt-6.2-sol", "input": MESSAGES}))
        self.assertEqual(call.args[2], "/v1/responses")
        self.assertEqual(call.args[3]["reasoning"], {"effort": "high", "summary": "auto"})
        self.assertEqual(client.budget.calls, 1)
        self.assertEqual(client.budget.estimated, cost)
        got = oa.extract(result)
        self.assertEqual((got["text"], got["reasoning_summary"], got["status"]), ("Answer.", "Checked the spec.", "completed"))
        self.assertEqual((got["reasoning_tokens"], got["reasoning_effort"]), (30, "high"))

    def test_incomplete_response_is_returned_and_billed(self):
        self.http.side_effect = [{"input_tokens": 9}, response(output_tokens=64, reasoning=64, status="incomplete",
                                                               incomplete_details={"reason": "max_output_tokens"})]
        result, cost = self.client().complete(oa.Setting("gpt-6.2-sol", "medium", max_output=64), MESSAGES)
        self.assertEqual(oa.extract(result)["incomplete_reason"], "max_output_tokens")
        self.assertEqual(cost, Decimal("0.00066"))

    def test_cached_input_is_priced_not_refused(self):
        cached = response(**{"usage": {"input_tokens": 100, "output_tokens": 10,
                                       "input_tokens_details": {"cached_tokens": 80, "cache_write_tokens": 0}}})
        self.http.side_effect = [{"input_tokens": 100}, cached]
        _, cost = self.client().complete(oa.Setting("chat-latest", max_output=64), MESSAGES)
        self.assertEqual(cost, Decimal("0.00044"))

    def test_budget_refuses_before_network(self):
        client = self.client(calls=1, usd="0.001")
        with self.assertRaisesRegex(oa.ApiError, "^cost_limit$"):
            client.complete(oa.Setting("chat-latest", max_output=4096), MESSAGES)
        self.credentials.assert_not_called()
        self.http.assert_not_called()

    def test_input_estimate_and_usage_guards(self):
        self.http.side_effect = [{"input_tokens": oa.MAX_INPUT_ESTIMATE + 1}]
        with self.assertRaisesRegex(oa.ApiError, "^input_estimate_limit$"):
            self.client().complete(oa.Setting("chat-latest", max_output=64), MESSAGES)
        for bad, code in (
            (response(input_tokens=1000), "usage_exceeds_reservation"),
            (response(output_tokens=65), "usage_exceeds_reservation"),
            ({"output": []}, "usage_unavailable"),
            (response(**{"usage": {"input_tokens": 9, "output_tokens": 9,
                                   "input_tokens_details": {"cache_write_tokens": 5}}}), "unexpected_usage_options"),
            (response(**{"usage": {"input_tokens": 9, "output_tokens": 9,
                                   "input_tokens_details": {"cached_tokens": 10}}}), "usage_unavailable"),
            (response(echo=DUMMY), "credential_in_response"),
        ):
            with self.subTest(code=code):
                self.http.side_effect = [{"input_tokens": 9}, bad]
                client = self.client()
                with self.assertRaisesRegex(oa.ApiError, f"^{code}$"):
                    client.complete(oa.Setting("gpt-6.2-sol", "low", max_output=64), MESSAGES)
                # Unknown usage blocks later calls in the same run.
                with self.assertRaisesRegex(oa.ApiError, "^prior_usage_unknown$"):
                    client.complete(oa.Setting("gpt-6.2-sol", "low", max_output=64), MESSAGES)

    def test_prompt_guards(self):
        client = self.client()
        for messages, code in (
            ([], "text_messages_only"),
            ([{"role": "system", "content": "x"}], "text_messages_only"),
            ([{"role": "user", "content": "x" * (oa.MAX_PROMPT_BYTES + 1)}], "prompt_size_limit"),
            ([{"role": "user", "content": "sk-proj-abc"}], "possible_credential_in_prompt"),
        ):
            with self.subTest(code=code), self.assertRaisesRegex(oa.ApiError, f"^{code}$"):
                client.complete(oa.Setting("chat-latest", max_output=64), messages)
        with self.assertRaisesRegex(oa.ApiError, "^credential_in_prompt$"):
            client.complete(oa.Setting("chat-latest", max_output=64), [{"role": "user", "content": DUMMY}])
        self.http.assert_not_called()

    def test_personal_api_is_unchanged_in_behaviour(self):
        self.assertNotIn("chat-latest", base.RATES["openai"])
        self.assertEqual(base.MAX_OUTPUT, 4096)


if __name__ == "__main__":
    unittest.main()
