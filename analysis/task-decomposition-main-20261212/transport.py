"""B272-only 8192-token transport. The original 4096 path is delegated unchanged."""

import json

from ai_lab import personal_api as api
from ai_lab.api_summary_probe import analyze_stream

from . import prepare


MODEL = prepare.pilot.MODEL


def complete(client, messages, cap, before_dispatch):
    if (not isinstance(messages, list) or len(messages) != 1
            or not isinstance(messages[0], dict) or set(messages[0]) != {"role", "content"}
            or messages[0]["role"] != "user" or not isinstance(messages[0]["content"], str)
            or not messages[0]["content"]):
        raise api.ApiError("single_user_message_required")
    if cap == prepare.LOW:
        return client.complete(
            MODEL, messages, cap, include_reasoning_summary=True,
            stream_parser=analyze_stream, before_dispatch=before_dispatch,
        )
    if cap != prepare.HIGH or client.provider != "anthropic":
        raise api.ApiError("b272_output_limit_out_of_range")
    if len(json.dumps(messages, ensure_ascii=False).encode("utf-8")) > api.MAX_PROMPT_BYTES:
        raise api.ApiError("prompt_size_limit")
    prompt = messages[0]["content"]
    if any(marker in prompt for marker in api.CREDENTIAL_MARKERS):
        raise api.ApiError("possible_credential_in_prompt")
    reservation = api.token_cost("anthropic", MODEL, api.RESERVED_INPUT, cap)
    budget = client.budget
    budget.admit(reservation)
    key = api.WindowsCredentials().get("anthropic")
    if key in prompt:
        raise api.ApiError("credential_in_prompt")
    base = {"model": MODEL, "messages": messages}
    counted = api._http("anthropic", key, "/v1/messages/count_tokens", base, budget.deadline)
    count = counted.get("input_tokens")
    if not api._int_tokens(count) or count > api.MAX_INPUT_ESTIMATE:
        raise api.ApiError("input_estimate_limit")
    payload = {
        **base, "thinking": {"type": "adaptive", "display": "summarized"},
        "output_config": {"effort": "medium"}, "max_tokens": cap,
        "service_tier": "standard_only", "stream": True,
    }
    budget.reserve(reservation)
    before_dispatch(count, reservation)
    result = api._http("anthropic", key, "/v1/messages", payload, budget.deadline, analyze_stream)
    if key in json.dumps(result, ensure_ascii=False):
        raise api.ApiError("credential_in_response")
    usage = result.get("usage")
    if not isinstance(usage, dict):
        raise api.ApiError("usage_unavailable")
    input_tokens, output_tokens = usage.get("input_tokens"), usage.get("output_tokens")
    if not api._int_tokens(input_tokens) or not api._int_tokens(output_tokens):
        raise api.ApiError("usage_unavailable")
    if input_tokens > api.RESERVED_INPUT or output_tokens > cap:
        raise api.ApiError("usage_exceeds_reservation")
    tools = usage.get("server_tool_use") or {}
    if (not isinstance(tools, dict) or any(tools.values()) or usage.get("cache_creation_input_tokens")
            or usage.get("cache_read_input_tokens")):
        raise api.ApiError("unexpected_usage_options")
    cost = api.token_cost("anthropic", MODEL, input_tokens, output_tokens)
    budget.settle(reservation, cost)
    return result, cost
