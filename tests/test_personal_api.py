from decimal import Decimal
from io import BytesIO
import json
import os
import time
import unittest
from unittest.mock import MagicMock, patch

from ai_lab import personal_api as api
from ai_lab.api_summary_probe import analyze_stream
from ai_lab.windows_credentials import (
    CredentialError, CredentialMissing, TARGETS, WindowsCredentials, _validate, _validate_provider,
)


HAIKU = "claude-haiku-5-5"
OPUS = "claude-opus-5-5"
TERRA = "gpt-6.1-terra"
DUMMY = "dummy-offline-key"
MESSAGES = [{"role": "user", "content": "Fictional input."}]
USAGE = {"usage": {"input_tokens": 13, "output_tokens": 21}}


class BudgetTests(unittest.TestCase):
    def setUp(self):
        self.credentials = self.enterContext(patch.object(api, "WindowsCredentials"))
        self.credentials.return_value.get.return_value = DUMMY
        self.http = self.enterContext(patch.object(api, "_http"))
        self.http.side_effect = [{"input_tokens": 12}, USAGE]
        self.client = api.PersonalApi("anthropic", api.Limits(1, Decimal("1"), 60))

    def test_anthropic_route_and_limits(self):
        result, cost = self.client.complete(HAIKU, MESSAGES, 32, include_reasoning_summary=True)
        self.assertEqual(result, USAGE)
        self.assertEqual(cost, Decimal("0.0000118"))
        self.assertEqual(self.client.budget.calls, 1)
        self.assertEqual(self.client.budget.reserved, cost)
        self.credentials.return_value.get.assert_called_once_with("anthropic")
        preflight, generation = self.http.call_args_list
        self.assertEqual(preflight.args[:3], ("anthropic", DUMMY, "/v1/messages/count_tokens"))
        self.assertEqual(generation.args[:3], ("anthropic", DUMMY, "/v1/messages"))
        self.assertEqual(generation.args[3]["max_tokens"], 32)
        self.assertEqual(generation.args[3]["thinking"]["display"], "summarized")
        with self.assertRaisesRegex(api.ApiError, "^call_limit$"):
            self.client.complete(HAIKU, MESSAGES, 32)
        self.assertEqual(self.http.call_count, 2)

    def test_summary_display_is_opt_in(self):
        self.client.complete(HAIKU, MESSAGES, 32)
        self.assertEqual(self.http.call_args.args[3]["thinking"]["display"], "omitted")

    def test_openai_route_and_isolation_from_environment(self):
        client = api.PersonalApi("openai", api.Limits(1, Decimal("1"), 60))
        with self.assertRaisesRegex(api.ApiError, "^reasoning_summary_not_supported_by_runner$"):
            client.complete(TERRA, MESSAGES, 32, include_reasoning_summary=True)
        self.credentials.assert_not_called()
        self.http.assert_not_called()
        with patch.dict(os.environ, {"OPENAI_API_KEY": "ignored", "OPENAI_BASE_URL": "ignored"}):
            client.complete(TERRA, MESSAGES, 32)
        self.credentials.return_value.get.assert_called_once_with("openai")
        preflight, generation = self.http.call_args_list
        self.assertEqual(preflight.args[:3], ("openai", DUMMY, "/v1/responses/input_tokens"))
        self.assertEqual(generation.args[:3], ("openai", DUMMY, "/v1/responses"))
        self.assertIs(generation.args[3]["store"], False)
        self.assertEqual(generation.args[3]["max_output_tokens"], 32)
        self.assertEqual(generation.args[3]["prompt_cache_options"], {"mode": "explicit"})

    def test_reject_budget_before_accessing_credentials(self):
        client = api.PersonalApi("anthropic", api.Limits(2, Decimal("0.001"), 60))
        with self.assertRaisesRegex(api.ApiError, "^cost_limit$"):
            client.complete(OPUS, MESSAGES, 32)
        self.credentials.assert_not_called()
        self.http.assert_not_called()

    def test_expired_deadline_before_accessing_credentials(self):
        self.client.budget.deadline = time.monotonic() - 1
        with self.assertRaisesRegex(api.ApiError, "^time_limit$"):
            self.client.complete(HAIKU, MESSAGES, 32)
        self.credentials.assert_not_called()
        self.http.assert_not_called()

    def test_missing_key_fails_before_network(self):
        self.credentials.return_value.get.side_effect = CredentialMissing("credential_not_registered")
        with self.assertRaises(CredentialMissing):
            self.client.complete(HAIKU, MESSAGES, 32)
        self.http.assert_not_called()

    def test_rejected_key_never_retries(self):
        self.http.side_effect = api.ApiError("credential_rejected_http_401")
        with self.assertRaisesRegex(api.ApiError, "^credential_rejected_http_401$"):
            self.client.complete(HAIKU, MESSAGES, 32)
        self.assertEqual(self.http.call_count, 1)
        self.assertEqual(self.client.budget.calls, 0)

    def test_uncertain_usage_keeps_reservation_and_blocks_further_calls(self):
        self.http.side_effect = [{"input_tokens": 12}, api.ApiError("request_timeout")]
        with self.assertRaisesRegex(api.ApiError, "^request_timeout$"):
            self.client.complete(HAIKU, MESSAGES, 32)
        self.assertEqual(self.client.budget.calls, 1)
        self.assertGreater(self.client.budget.reserved, 0)
        with self.assertRaisesRegex(api.ApiError, "^prior_usage_unknown$"):
            self.client.complete(HAIKU, MESSAGES, 32)
        self.assertEqual(self.http.call_count, 2)

    def test_usage_or_input_exceeding_bounds(self):
        self.http.side_effect = [{"input_tokens": api.MAX_INPUT_ESTIMATE + 1}]
        with self.assertRaisesRegex(api.ApiError, "^input_estimate_limit$"):
            self.client.complete(HAIKU, MESSAGES, 32)
        self.assertEqual(self.http.call_count, 1)
        self.assertEqual(self.client.budget.calls, 0)
        self.http.side_effect = [{"input_tokens": 12}, {"usage": {
            "input_tokens": 12, "output_tokens": 33,
        }}]
        with self.assertRaisesRegex(api.ApiError, "^usage_exceeds_reservation$"):
            self.client.complete(HAIKU, MESSAGES, 32)
        self.assertTrue(self.client.budget.unsettled)

    def test_reject_cross_provider_tool_payload_and_credential_echo(self):
        with self.assertRaisesRegex(api.ApiError, "^model_not_priced_for_provider$"):
            self.client.complete(TERRA, MESSAGES, 32)
        with self.assertRaisesRegex(api.ApiError, "^text_messages_only$"):
            self.client.complete(HAIKU, [{**MESSAGES[0], "tools": []}], 32)
        with self.assertRaisesRegex(api.ApiError, "^credential_in_prompt$"):
            self.client.complete(HAIKU, [{"role": "user", "content": DUMMY}], 32)
        self.http.assert_not_called()
        self.http.side_effect = [{"input_tokens": 12}, {**USAGE, "echo": DUMMY}]
        with self.assertRaisesRegex(api.ApiError, "^credential_in_response$"):
            self.client.complete(HAIKU, MESSAGES, 32)

    def test_cumulative_estimate_across_successful_calls(self):
        prompt_reservation = api.token_cost("anthropic", HAIKU, api.RESERVED_INPUT, 32)
        client = api.PersonalApi("anthropic", api.Limits(2, prompt_reservation, 60))
        client.complete(HAIKU, MESSAGES, 32)
        with self.assertRaisesRegex(api.ApiError, "^cost_limit$"):
            client.complete(HAIKU, MESSAGES, 32)
        self.assertEqual(self.http.call_count, 2)


class TransportTests(unittest.TestCase):
    @patch.object(api, "HTTPSConnection")
    def test_fixed_https_hosts_and_no_redirect_or_error_body(self, connection_class):
        connection = connection_class.return_value
        response = MagicMock()
        connection.getresponse.return_value.__enter__.return_value = response
        for provider, path, header in (
            ("anthropic", "/v1/messages", "Authorization"),
            ("openai", "/v1/responses", "Authorization"),
        ):
            with self.subTest(provider=provider):
                connection.reset_mock()
                response.status = 302
                with self.assertRaisesRegex(api.ApiError, "^redirect_refused_http_302$"):
                    api._http(provider, DUMMY, path, {}, time.monotonic() + 60)
                self.assertEqual(connection_class.call_args.args, (api.HOSTS[provider],))
                context = connection_class.call_args.kwargs["context"]
                self.assertTrue(context.check_hostname)
                self.assertEqual(context.verify_mode, api.ssl.CERT_REQUIRED)
                connection.request.assert_called_once()
                self.assertIn(header, connection.request.call_args.args[3])
                response.read.assert_not_called()
        response.status = 401
        with self.assertRaisesRegex(api.ApiError, "^credential_rejected_http_401$"):
            api._http("anthropic", DUMMY, "/v1/messages", {}, time.monotonic() + 60)
        response.read.assert_not_called()

    def test_separate_streamed_summary_and_answer(self):
        fixture = [
            {"type": "message_start", "message": {
                "id": "synthetic", "model": HAIKU, "usage": {"input_tokens": 12},
            }},
            {"type": "content_block_start", "index": 0, "content_block": {"type": "thinking"}},
            {"type": "content_block_delta", "index": 0, "delta": {
                "type": "thinking_delta", "thinking": "Synthetic summary.",
            }},
            {"type": "content_block_stop", "index": 0},
            {"type": "content_block_start", "index": 1, "content_block": {"type": "text"}},
            {"type": "content_block_delta", "index": 1, "delta": {
                "type": "text_delta", "text": "Synthetic reply.",
            }},
            {"type": "content_block_stop", "index": 1},
            {"type": "message_delta", "delta": {"stop_reason": "end_turn"}, "usage": {
                "output_tokens": 9, "output_tokens_details": {"thinking_tokens": 5},
            }},
            {"type": "message_stop"},
        ]
        wire = b"".join(b"data: " + json.dumps(row).encode() + b"\n\n" for row in fixture)
        actual = analyze_stream(api.sse_events(BytesIO(wire)), time.monotonic())
        self.assertEqual(actual["thinking_nonempty_blocks"], 1)
        self.assertEqual(actual["nonempty_deltas"], {"thinking": 1, "text": 1})
        self.assertEqual([block["type"] for block in actual["content"]], ["thinking", "text"])
        self.assertEqual(actual["usage"]["output_tokens_details"]["thinking_tokens"], 5)
        with self.assertRaisesRegex(api.ApiError, "^missing_message_stop$"):
            analyze_stream(iter(fixture[:-1]), time.monotonic())

    def test_provider_targets_and_malformed_key(self):
        self.assertNotEqual(TARGETS["anthropic"], TARGETS["openai"])
        self.assertEqual(_validate(DUMMY), DUMMY)
        for malformed in ("", "space in token", "line\nbreak", "Ａ"):
            with self.assertRaises(CredentialError):
                _validate(malformed)

    def test_cross_provider_credentials_blocked_at_registration_and_read(self):
        anthropic = "sk-ant-api-dummy-offline"
        openai = "sk-proj-dummy-offline"
        oauth = "sk-ant-oat01-dummy-offline"
        self.assertEqual(_validate_provider("anthropic", anthropic), anthropic)
        self.assertEqual(_validate_provider("openai", openai), openai)
        vault = WindowsCredentials.__new__(WindowsCredentials)
        for provider, wrong in (("anthropic", openai), ("anthropic", oauth), ("openai", anthropic)):
            with patch.object(vault, "_put") as write, patch.object(vault, "_get", return_value=wrong):
                with self.assertRaisesRegex(CredentialError, "^credential_does_not_match_provider$"):
                    vault.put(provider, wrong)
                write.assert_not_called()
                with self.assertRaisesRegex(CredentialError, "^credential_does_not_match_provider$"):
                    vault.get(provider)
