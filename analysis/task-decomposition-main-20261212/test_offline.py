"""Non-network tests for the main experiment's real request and recording path."""

from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import Mock, patch

from . import prepare, run, transport


api = transport.api


def events(stop, limit):
    return [
        {"type": "message_start", "message": {"model": run.MODEL, "id": "mock-message",
                                              "usage": {"input_tokens": 2000}}},
        {"type": "content_block_start", "index": 0, "content_block": {"type": "thinking", "thinking": "summary"}},
        {"type": "content_block_stop", "index": 0},
        {"type": "content_block_start", "index": 1, "content_block": {"type": "text", "text": '{"tasks":[]}'}},
        {"type": "content_block_stop", "index": 1},
        {"type": "message_delta", "delta": {"stop_reason": stop},
         "usage": {"output_tokens": limit, "output_tokens_details": {"thinking_tokens": limit - 25}}},
        {"type": "message_stop"},
    ]


class OfflineTests(unittest.TestCase):
    def test_request_save_and_stop_both_caps(self):
        client = run.start_client()
        requests = []
        responses = iter(("end_turn", "max_tokens"))

        def http(provider, key, path, payload, deadline, parser=None):
            self.assertEqual(provider, "anthropic")
            self.assertEqual(key, "offline-dummy")
            self.assertEqual(deadline, client.budget.deadline)
            requests.append((path, payload))
            if path.endswith("/count_tokens"):
                return {"input_tokens": 2000}
            return parser(events(next(responses), payload["max_tokens"]), time.monotonic())

        with TemporaryDirectory(dir=run.PRIVATE) as folder:
            folder = Path(folder)
            with patch.object(api, "_http", side_effect=http), patch.object(api, "WindowsCredentials") as creds:
                creds.return_value.get.return_value = "offline-dummy"
                for cap, stop, state in ((4096, "end_turn", "END_JSON"), (8192, "max_tokens", "OUTPUT_CAP")):
                    row = {"id": f"cap-{cap}", "messages": prepare.pilot.message("synthetic"), "max_output": cap,
                           "condition": "B"}
                    obs = run.dispatch(client, folder, row)
                    self.assertEqual(prepare.pilot.read(folder / f"cap-{cap}-observation.json"), obs)
                    self.assertEqual(obs["stop_reason"], stop)
                    self.assertEqual(run.text_block(obs, "thinking"), "summary")
                    self.assertEqual(run.text_block(obs), '{"tasks":[]}')
                    self.assertEqual(obs["usage"]["output_tokens"], cap)
                    self.assertEqual(obs["usage"]["output_tokens_details"]["thinking_tokens"], cap - 25)
                    checked = run.classify_parent(row, obs, {"requirements": [], "sources": {}, "deliverables": []})
                    self.assertEqual(checked["state"], state)
                    attempt = prepare.pilot.read(folder / f"cap-{cap}-attempt.json")
                    self.assertEqual(attempt["max_tokens"], cap)
            self.assertEqual(client.budget.calls, 2)
        self.assertEqual([path for path, _ in requests], ["/v1/messages/count_tokens", "/v1/messages"] * 2)
        low, high = requests[1][1], requests[3][1]
        self.assertEqual(low, {**high, "max_tokens": 4096})
        self.assertEqual(low["thinking"], {"type": "adaptive", "display": "summarized"})
        self.assertEqual(low["output_config"], {"effort": "medium"})
        self.assertEqual(high["max_tokens"], 8192)
        self.assertEqual(api.MAX_OUTPUT, 4096)

    def test_incomplete_parent_never_produces_packet(self):
        obs = {"stop_reason": "max_tokens", "content": [{"type": "text", "content": '{"tasks":[]}' }]}
        route, payload = run.anchor_packet({}, {}, obs, {}, {})
        self.assertEqual(route["state"], "PARENT_INCOMPLETE")
        self.assertIsNone(payload)

    def test_time_and_cost_guard_both_caps(self):
        message = prepare.pilot.message("synthetic")
        for cap in (4096, 8192):
            with self.subTest(cap=cap), patch.object(api, "WindowsCredentials") as creds, patch.object(api, "_http") as http:
                client = api.PersonalApi("anthropic", api.Limits(46, Decimal("0.00001"), 2700))
                with self.assertRaisesRegex(api.ApiError, "cost_limit"):
                    transport.complete(client, message, cap, Mock())
                client = run.start_client()
                client.budget.deadline = time.monotonic() - 1
                with self.assertRaisesRegex(api.ApiError, "time_limit"):
                    transport.complete(client, message, cap, Mock())
                creds.assert_not_called()
                http.assert_not_called()

    def test_shared_phase_guard_carries_budget_and_deadline(self):
        now = time.time()
        mono = time.monotonic()
        prior = {"deadline_epoch": now + 60, "deadline_mono": mono + 60, "calls": 30,
                 "reserved_usd": "0.100", "known_usd": "0.100", "unsettled": False}
        client = run.start_client(prior)
        self.assertEqual(client.budget.calls, 30)
        self.assertEqual(client.budget.reserved, Decimal("0.100"))
        self.assertLessEqual(client.budget.deadline, mono + 60.01)
        with self.assertRaisesRegex(api.ApiError, "time_limit"):
            run.start_client({**prior, "deadline_epoch": now - 1})
