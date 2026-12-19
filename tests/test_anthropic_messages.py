from decimal import Decimal
import os
import unittest
from unittest.mock import patch

from ai_lab import anthropic_messages as am
from ai_lab import api_transport

DUMMY = "dummy-offline-key"
MESSAGES = [{"role": "user", "content": "Fictional input."}]
OPUS = am.Setting("claude-opus-5-5", "medium", 2048)


def response(input_tokens=10, output_tokens=40, **usage):
    return {"model": "claude-opus-5-5", "stop_reason": "end_turn",
            "content": [{"type": "thinking", "thinking": ""}, {"type": "text", "text": "{\"ok\": 1}"}],
            "usage": {"input_tokens": input_tokens, "output_tokens": output_tokens, **usage}}


class MessagesTests(unittest.TestCase):
    def setUp(self):
        self.credentials = self.enterContext(patch.object(am, "WindowsCredentials"))
        self.credentials.return_value.get.return_value = DUMMY
        self.http = self.enterContext(patch.object(api_transport, "post_json"))

    def client(self, usd="1"):
        return am.MessagesApi(am.Limits(2, Decimal(usd), 60), timeout=300)

    def test_route_payload_and_cost(self):
        self.http.side_effect = [{"input_tokens": 9}, response()]
        with patch.dict(os.environ, {"ANTHROPIC_API_KEY": "ignored", "ANTHROPIC_BASE_URL": "ignored"}):
            result, cost = self.client().complete(OPUS, MESSAGES)
        self.assertEqual(cost, Decimal("0.00084"))
        self.credentials.return_value.get.assert_called_once_with("anthropic")
        count, call = self.http.call_args_list
        self.assertEqual(count.args[2], "/v1/messages/count_tokens")
        self.assertEqual(call.args[2], "/v1/messages")
        body = call.args[3]
        self.assertEqual(body["thinking"], {"type": "adaptive", "display": "omitted"})
        self.assertEqual(body["output_config"], {"effort": "medium"})
        self.assertEqual((body["max_tokens"], body["service_tier"]), (2048, "standard_only"))
        self.assertNotIn("fallbacks", body)
        self.assertNotIn("system", body)
        self.assertEqual(call.args[5], 300)
        self.assertEqual(am.extract(result)["text"], "{\"ok\": 1}")

    def test_guards(self):
        with self.assertRaisesRegex(am.ApiError, "^effort_not_allowed$"):
            am.Setting("claude-opus-5-5", "max")
        with self.assertRaisesRegex(am.ApiError, "^model_not_priced$"):
            am.Setting("claude-haiku-5-5")
        with self.assertRaisesRegex(am.ApiError, "^cost_limit$"):
            self.client("0.01").complete(OPUS, MESSAGES)
        self.http.assert_not_called()
        for bad, code in (
            (response(cache_read_input_tokens=5), "unexpected_usage_options"),
            (response(server_tool_use={"web_search_requests": 1}), "unexpected_usage_options"),
            (response(output_tokens=4096), "usage_exceeds_reservation"),
            ({"content": []}, "usage_unavailable"),
        ):
            with self.subTest(code=code):
                self.http.side_effect = [{"input_tokens": 9}, bad]
                with self.assertRaisesRegex(am.ApiError, f"^{code}$"):
                    self.client().complete(OPUS, MESSAGES)


class TransportTests(unittest.TestCase):
    def test_timeout_is_bounded_by_deadline(self):
        with self.assertRaisesRegex(api_transport.ApiError, "^time_limit$"):
            api_transport.post_json("openai", DUMMY, "/v1/responses", {}, deadline=0, timeout=600)


if __name__ == "__main__":
    unittest.main()
