"""Budgeted Anthropic Messages client for longer rater prompts (REQ-005 / #41 and later).

personal_api (frozen with #40) limits the counted input to 4,096 tokens, too small for a rater that
reads source material and a whole article. This module keeps personal_api's request shape (adaptive
thinking with the thinking text omitted, an explicit effort, standard tier only, no tools, no system
prompt) and its budget, credential and usage checks, with larger limits and a longer timeout.

No server-side refusal fallback is requested: a fallback would silently replace the rater model, so a
refusal is returned as such (stop_reason) and the caller records it as unreadable.
"""

from dataclasses import dataclass
from decimal import Decimal, ROUND_CEILING
import json

from . import api_transport, personal_api as base
from .windows_credentials import WindowsCredentials

ApiError = base.ApiError
Limits = base.Limits

PROVIDER = "anthropic"
RATES = {"claude-opus-5-5": (Decimal("4"), Decimal("20"))}  # USD per 1M tokens (input, output)
EFFORTS = ("low", "medium", "high")
MAX_PROMPT_BYTES = 98_304
MAX_INPUT_ESTIMATE = 24_576
MAX_OUTPUT = 16_384
INPUT_MARGIN = Decimal("1.25")


@dataclass(frozen=True)
class Setting:
    model: str
    effort: str = "medium"
    max_output: int = 8_192

    def __post_init__(self):
        if self.model not in RATES:
            raise ApiError("model_not_priced")
        if self.effort not in EFFORTS:
            raise ApiError("effort_not_allowed")
        if type(self.max_output) is not int or not 16 <= self.max_output <= MAX_OUTPUT:
            raise ApiError("output_limit_out_of_range")


def token_cost(model, input_tokens, output_tokens):
    input_rate, output_rate = RATES[model]
    return (input_tokens * input_rate + output_tokens * output_rate) / 1_000_000


def payload(setting, messages):
    return {
        "model": setting.model, "messages": messages,
        "thinking": {"type": "adaptive", "display": "omitted"},
        "output_config": {"effort": setting.effort},
        "max_tokens": setting.max_output, "service_tier": "standard_only", "stream": False,
    }


def extract(result):
    text = "".join(b.get("text", "") for b in result.get("content") or []
                   if isinstance(b, dict) and b.get("type") == "text")
    usage = result.get("usage") or {}
    return {"text": text, "stop_reason": result.get("stop_reason"), "model": result.get("model"),
            "input_tokens": usage.get("input_tokens"), "output_tokens": usage.get("output_tokens")}


class MessagesApi:
    def __init__(self, limits, timeout=api_transport.DEFAULT_TIMEOUT):
        self.budget = base.Budget(limits)
        self.timeout = timeout

    def complete(self, setting, messages):
        if not isinstance(setting, Setting):
            raise ApiError("setting_required")
        if not isinstance(messages, (tuple, list)) or not messages or any(
            not isinstance(item, dict) or set(item) != {"role", "content"}
            or item["role"] not in ("user", "assistant")
            or not isinstance(item["content"], str) or not item["content"]
            for item in messages
        ):
            raise ApiError("text_messages_only")
        if len(json.dumps(messages, ensure_ascii=False).encode("utf-8")) > MAX_PROMPT_BYTES:
            raise ApiError("prompt_size_limit")
        if any(prefix in item["content"] for item in messages for prefix in base.CREDENTIAL_MARKERS):
            raise ApiError("possible_credential_in_prompt")
        self.budget.admit(token_cost(setting.model, 0, setting.max_output))
        key = WindowsCredentials().get(PROVIDER)
        if any(key in item["content"] for item in messages):
            raise ApiError("credential_in_prompt")
        deadline = self.budget.deadline
        counted = api_transport.post_json(PROVIDER, key, "/v1/messages/count_tokens",
                                          {"model": setting.model, "messages": messages}, deadline, 60)
        estimate_in = counted.get("input_tokens")
        if not base._int_tokens(estimate_in) or estimate_in > MAX_INPUT_ESTIMATE:
            raise ApiError("input_estimate_limit")
        input_cap = int((estimate_in * INPUT_MARGIN).to_integral_value(ROUND_CEILING)) + 256
        reserve = token_cost(setting.model, input_cap, setting.max_output)
        self.budget.reserve(reserve)
        result = api_transport.post_json(PROVIDER, key, "/v1/messages", payload(setting, messages), deadline,
                                         self.timeout)
        if key in json.dumps(result, ensure_ascii=False):
            raise ApiError("credential_in_response")
        usage = result.get("usage")
        if not isinstance(usage, dict):
            raise ApiError("usage_unavailable")
        input_tokens, output_tokens = usage.get("input_tokens"), usage.get("output_tokens")
        if not base._int_tokens(input_tokens) or not base._int_tokens(output_tokens):
            raise ApiError("usage_unavailable")
        if input_tokens > input_cap or output_tokens > setting.max_output:
            raise ApiError("usage_exceeds_reservation")
        tools = usage.get("server_tool_use") or {}
        if (not isinstance(tools, dict) or any(tools.values())
                or usage.get("cache_creation_input_tokens") or usage.get("cache_read_input_tokens")):
            raise ApiError("unexpected_usage_options")
        estimate = token_cost(setting.model, input_tokens, output_tokens)
        self.budget.settle(reserve, estimate)
        return result, estimate
