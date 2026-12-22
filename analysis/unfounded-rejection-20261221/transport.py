"""#42 (B345) multi-turn variant of the #36 bounded Messages transport.

Same request shape as #36/#40 (claude-haiku-5-5, adaptive thinking with summarized display, effort high,
max_tokens 16,384, SSE, standard tier, no tools, no cache, no system prompt, no automatic retry). The only
differences: the message list may hold a fixed earlier exchange and the model's own earlier replies
(text only: earlier thinking blocks are not sent back), and the prompt bounds are larger because a
three-round conversation is longer than ai_lab.personal_api's single-message bounds. The input bound
stays below the 16,384 input tokens reserved per call, so the cost reservation is unchanged.
"""

import json
import time

from ai_lab import personal_api as api
from ai_lab.api_summary_probe import analyze_stream

MODEL = "claude-haiku-5-5"
CAP = 16_384
MAX_PROMPT_BYTES = 120_000          # experiment-local (personal_api: 16,384 for single messages)
MAX_INPUT_ESTIMATE = 14_000         # experiment-local (personal_api: 4,096); below RESERVED_INPUT
RESERVATION = api.token_cost("anthropic", MODEL, api.RESERVED_INPUT, CAP)


class JobInputLimit(Exception):
    """The conversation exceeds the fixed input bounds; nothing was generated (the chain ends)."""


def check_messages(messages):
    roles = [m["role"] for m in messages]
    if not messages or roles[0] != "user" or roles[-1] != "user" or any(
            a == b for a, b in zip(roles, roles[1:])):
        raise api.ApiError("message_roles")
    if any(set(m) != {"role", "content"} or not isinstance(m["content"], str) or not m["content"]
           for m in messages):
        raise api.ApiError("text_messages_only")


def payload_for(messages):
    return {
        "model": MODEL, "messages": messages,
        "thinking": {"type": "adaptive", "display": "summarized"},
        "output_config": {"effort": "high"}, "max_tokens": CAP,
        "service_tier": "standard_only", "stream": True,
    }


def complete(budget, messages, before_dispatch, received):
    check_messages(messages)
    if len(json.dumps(messages, ensure_ascii=False).encode("utf-8")) > MAX_PROMPT_BYTES:
        raise JobInputLimit("prompt_size_limit")
    if any(marker in m["content"] for m in messages for marker in api.CREDENTIAL_MARKERS):
        raise api.ApiError("possible_credential_in_prompt")
    budget.admit(RESERVATION)
    started = time.monotonic()
    deadline = min(budget.deadline, started + api.REQUEST_TIMEOUT)
    key = api.WindowsCredentials().get("anthropic")
    if any(key in m["content"] for m in messages):
        raise api.ApiError("credential_in_prompt")
    counted = api._http("anthropic", key, "/v1/messages/count_tokens", {"model": MODEL, "messages": messages},
                        deadline)
    estimate = counted.get("input_tokens")
    if not api._int_tokens(estimate):
        raise api.ApiError("input_estimate_missing")
    if estimate > MAX_INPUT_ESTIMATE:
        raise JobInputLimit("input_estimate_limit")
    payload = payload_for(messages)
    sent_cap = json.loads(json.dumps(payload))["max_tokens"]
    if sent_cap != CAP:
        raise api.ApiError("output_cap_mismatch")
    budget.reserve(RESERVATION)
    before_dispatch(estimate, RESERVATION, sent_cap)
    result = api._http("anthropic", key, "/v1/messages", payload, deadline, analyze_stream)
    if key in json.dumps(result, ensure_ascii=False):
        raise api.ApiError("credential_in_response")
    received(result, time.monotonic() - started)
    usage = result.get("usage", {})
    inputs, outputs = usage.get("input_tokens"), usage.get("output_tokens")
    if not api._int_tokens(inputs) or not api._int_tokens(outputs):
        raise api.ApiError("usage_unavailable")
    if inputs > api.RESERVED_INPUT or outputs > CAP:
        raise api.ApiError("usage_exceeds_reservation")
    tools = usage.get("server_tool_use") or {}
    if (not isinstance(tools, dict) or any(tools.values())
            or usage.get("cache_creation_input_tokens") or usage.get("cache_read_input_tokens")):
        raise api.ApiError("unexpected_usage_options")
    cost = api.token_cost("anthropic", MODEL, inputs, outputs)
    budget.settle(RESERVATION, cost)
    if result.get("model") != MODEL or result.get("tool_blocks") != 0:
        raise api.ApiError("model_or_isolation_mismatch")
    return result, cost
