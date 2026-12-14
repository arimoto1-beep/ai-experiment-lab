"""B271's high-effort invocation of the existing bounded Messages transport."""

import json
import time

from ai_lab import personal_api as api
from ai_lab.api_summary_probe import analyze_stream

MODEL = "claude-haiku-5-5"
CAP = 4096
RESERVATION = api.token_cost("anthropic", MODEL, api.RESERVED_INPUT, CAP)


def complete(budget, messages, before_dispatch, received):
    assert len(messages) == 1 and messages[0]["role"] == "user"
    prompt = messages[0]["content"]
    if len(json.dumps(messages, ensure_ascii=False).encode("utf-8")) > api.MAX_PROMPT_BYTES:
        raise api.ApiError("prompt_size_limit")
    if any(marker in prompt for marker in api.CREDENTIAL_MARKERS):
        raise api.ApiError("possible_credential_in_prompt")
    budget.admit(RESERVATION)
    started = time.monotonic()
    deadline = min(budget.deadline, started + api.REQUEST_TIMEOUT)
    key = api.WindowsCredentials().get("anthropic")
    if key in prompt:
        raise api.ApiError("credential_in_prompt")
    base = {"model": MODEL, "messages": messages}
    counted = api._http("anthropic", key, "/v1/messages/count_tokens", base, deadline)
    estimate = counted.get("input_tokens")
    if not api._int_tokens(estimate) or estimate > api.MAX_INPUT_ESTIMATE:
        raise api.ApiError("input_estimate_limit")
    payload = {
        **base, "thinking": {"type": "adaptive", "display": "summarized"},
        "output_config": {"effort": "high"}, "max_tokens": CAP,
        "service_tier": "standard_only", "stream": True,
    }
    budget.reserve(RESERVATION)
    before_dispatch(estimate, RESERVATION)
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
