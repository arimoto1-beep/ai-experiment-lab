"""Offline checks for the fixed allocation and the SSE capture projection."""

from collections import Counter
from importlib import import_module
import time

import pytest


pilot = import_module("analysis.reasoning-summary-20261209.run")


def test_plan():
    assert Counter(trial[0] + trial[-1] for trial in pilot.ORDER) == dict.fromkeys(
        ["FO", "FS", "AO", "AS", "PO", "PS"], 2
    )
    first = {}
    for left, right in zip(pilot.ORDER[::2], pilot.ORDER[1::2]):
        assert left[:2] == right[:2] and left[-1] != right[-1]
        assert first.get(left[0]) != left[-1]
        first[left[0]] = left[-1]
    assert pilot.LIMITS.calls * pilot.token_cost(
        "anthropic", pilot.MODEL, pilot.RESERVED_INPUT, pilot.MAX_OUTPUT
    ) == pilot.LIMITS.usd


@pytest.mark.parametrize("summary", ["", "Maybe both"])
def test_capture_fragments_and_clock(summary):
    events = [
        {"type": "message_start", "message": {
            "id": "sample", "model": pilot.MODEL, "usage": {"input_tokens": 11},
        }},
        {"type": "content_block_start", "index": 0,
         "content_block": {"type": "thinking", "thinking": ""}},
        {"type": "content_block_delta", "index": 0,
         "delta": {"type": "thinking_delta", "thinking": summary}},
        {"type": "content_block_delta", "index": 0,
         "delta": {"type": "signature_delta", "signature": "PRIVATE_SIGNATURE"}},
        {"type": "content_block_stop", "index": 0},
        {"type": "ping"},
        {"type": "content_block_start", "index": 1,
         "content_block": {"type": "text", "text": "a"}},
        {"type": "content_block_delta", "index": 1,
         "delta": {"type": "text_delta", "text": "b"}},
        {"type": "content_block_stop", "index": 1},
        {"type": "message_delta", "delta": {"stop_reason": "end_turn"},
         "usage": {"output_tokens": 3, "output_tokens_details": {"thinking_tokens": 1}}},
        {"type": "message_stop"},
    ]
    result = pilot.capture_stream(events, time.monotonic())
    fragments = result["fragments"]
    assert [item["event"] for item in fragments] == ([3] if summary else []) + [7, 8]
    assert all(item["received_jst"].endswith("+09:00") for item in fragments)
    elapsed = [item["elapsed_ms"] for item in fragments]
    assert elapsed == sorted(elapsed)
    assert result["content"][0]["content"] == summary
    assert result["content"][1]["content"] == "ab"
    assert "PRIVATE_SIGNATURE" not in str(result)
