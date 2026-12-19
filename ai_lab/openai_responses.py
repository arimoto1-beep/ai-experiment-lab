"""Budgeted OpenAI Responses client with an explicit reasoning setting (REQ-005 and later).

Experiment #40 froze ai_lab.personal_api, so this module adds what it lacks without changing it:
a fixed reasoning effort per call, opt-in reasoning summaries, larger prompts and output limits, a
longer request timeout, and the reasoning-token and completion-status fields of each response. It
reuses personal_api's budget, errors and HTTPS handling (through api_transport, which only adds the
timeout argument) and the Windows Credential Manager key; environment variables are ignored.

A Setting names one condition. effort=None sends no reasoning parameter (the server default applies);
chat-latest accepts only None because its model page lists no reasoning control. Nothing here maps a
ChatGPT reasoning level to an API setting: the official pages checked on 2026-12-19 state no such
equivalence, so experiments name API conditions by model and effort only.
"""

from dataclasses import dataclass
from decimal import Decimal, ROUND_CEILING
import json

from . import api_transport, personal_api as base
from .windows_credentials import WindowsCredentials

ApiError = base.ApiError
Limits = base.Limits

PROVIDER = "openai"
# USD per 1M tokens (input, output), standard tier, short context (up to 272K input tokens).
# Source: https://developers.openai.com/api/docs/pricing, checked 2026-12-19.
RATES = {
    "chat-latest": (Decimal("5"), Decimal("30")),
    "gpt-6.2-sol": (Decimal("2"), Decimal("10")),
    "gpt-6.1-terra": (Decimal("1"), Decimal("5")),
    # Standard short-context rate (pricing page, checked 2026-12-19); inputs here stay far below 272K.
    "gpt-6.3-astra": (Decimal("8"), Decimal("40")),
}
CACHED_INPUT_RATES = {"chat-latest": Decimal("0.5"), "gpt-6.2-sol": Decimal("0.10"), "gpt-6.1-terra": Decimal("0.05"),
                      "gpt-6.3-astra": Decimal("0.40")}
# Models that accept prompt_cache_options (sent in explicit mode so that nothing is cached unless asked).
# chat-latest rejects the field (HTTP 400, found by #41's connection check on 2026-12-19); its model page
# lists no prompt-caching feature, although the pricing page gives it a cached-input rate.
# gpt-6.3-astra: not yet confirmed; the connection check of the planned B355 run decides (as with chat-latest).
CACHE_OPTION_MODELS = {"gpt-6.2-sol", "gpt-6.1-terra", "gpt-6.3-astra"}
# Efforts this client will send. gpt-6.2-sol rejects "none" (model page); other values are not listed
# officially, so only the levels an experiment needs are allowed. None = parameter omitted.
EFFORTS = {
    "chat-latest": (None,),
    "gpt-6.2-sol": ("low", "medium", "high"),
    "gpt-6.1-terra": (None, "low", "medium", "high"),
    # gpt-6.3-astra: the reasoning guide lists low, medium, high, xhigh (and max in Responses); no none/minimal.
    "gpt-6.3-astra": ("low", "medium", "high"),
}
MAX_PROMPT_BYTES = 65_536
MAX_INPUT_ESTIMATE = 16_384     # far below the 272K short-context tier boundary
MAX_OUTPUT = 32_768             # max_output_tokens covers reasoning and visible output
MIN_OUTPUT = 16
INPUT_MARGIN = Decimal("1.25")  # reserve 25% + 256 tokens over the free preflight count


@dataclass(frozen=True)
class Setting:
    model: str
    effort: str | None = None
    summary: bool = False
    max_output: int = 4_096

    def __post_init__(self):
        if self.model not in RATES:
            raise ApiError("model_not_priced")
        if self.effort not in EFFORTS[self.model]:
            raise ApiError("effort_not_allowed_for_model")
        if self.summary and self.effort is None:
            raise ApiError("summary_requires_explicit_effort")
        if type(self.max_output) is not int or not MIN_OUTPUT <= self.max_output <= MAX_OUTPUT:
            raise ApiError("output_limit_out_of_range")

    def label(self):
        return self.model if self.effort is None else f"{self.model}@{self.effort}"


def token_cost(model, input_tokens, output_tokens):
    input_rate, output_rate = RATES[model]
    return (input_tokens * input_rate + output_tokens * output_rate) / 1_000_000


def usage_cost(model, input_tokens, cached_tokens, output_tokens):
    """Cost with cached input at the cached rate (cached tokens are part of input_tokens)."""
    input_rate, output_rate = RATES[model]
    return ((input_tokens - cached_tokens) * input_rate + cached_tokens * CACHED_INPUT_RATES[model]
            + output_tokens * output_rate) / 1_000_000


def reserved_input(input_estimate):
    return int((input_estimate * INPUT_MARGIN).to_integral_value(ROUND_CEILING)) + 256


def payload(setting, messages):
    body = {
        "model": setting.model, "input": messages, "max_output_tokens": setting.max_output,
        "store": False, "service_tier": "default",
    }
    if setting.model in CACHE_OPTION_MODELS:
        body["prompt_cache_options"] = {"mode": "explicit"}
    if setting.effort is not None:
        body["reasoning"] = {"effort": setting.effort}
        if setting.summary:
            body["reasoning"]["summary"] = "auto"
    return body


def check_messages(messages):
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


def extract(result):
    """Visible text, reasoning summary, completion status and token counts of one response."""
    text, summary, refusal = [], [], []
    for item in result.get("output") or []:
        if not isinstance(item, dict):
            continue
        if item.get("type") == "message":
            for part in item.get("content") or []:
                if isinstance(part, dict) and part.get("type") == "output_text":
                    text.append(part.get("text", ""))
                elif isinstance(part, dict) and part.get("type") == "refusal":
                    refusal.append(part.get("refusal", ""))
        elif item.get("type") == "reasoning":
            for part in item.get("summary") or []:
                if isinstance(part, dict) and part.get("type") == "summary_text":
                    summary.append(part.get("text", ""))
    usage = result.get("usage") or {}
    details = usage.get("output_tokens_details") or {}
    incomplete = result.get("incomplete_details") or {}
    return {
        "text": "".join(text), "reasoning_summary": "\n\n".join(summary), "refusal": "".join(refusal),
        "status": result.get("status"), "incomplete_reason": incomplete.get("reason"),
        "model": result.get("model"), "input_tokens": usage.get("input_tokens"),
        "output_tokens": usage.get("output_tokens"), "reasoning_tokens": details.get("reasoning_tokens"),
        "reasoning_effort": (result.get("reasoning") or {}).get("effort"),
    }


class ResponsesApi:
    """One instance owns the shared call/time/cost budget of one run (personal_api.Budget)."""

    def __init__(self, limits, timeout=api_transport.DEFAULT_TIMEOUT):
        self.budget = base.Budget(limits)
        self.timeout = timeout

    def complete(self, setting, messages, *, before_dispatch=None):
        if not isinstance(setting, Setting):
            raise ApiError("setting_required")
        check_messages(messages)
        # Admit against the largest possible input before touching the credential or the network.
        self.budget.admit(token_cost(setting.model, 0, setting.max_output))
        key = WindowsCredentials().get(PROVIDER)
        if any(key in item["content"] for item in messages):
            raise ApiError("credential_in_prompt")
        deadline = self.budget.deadline
        # Resolved at call time so a run can wrap api_transport.post_json to record request bodies.
        counted = api_transport.post_json(PROVIDER, key, "/v1/responses/input_tokens",
                                          {"model": setting.model, "input": messages}, deadline, 60)
        input_estimate = counted.get("input_tokens")
        if not base._int_tokens(input_estimate) or input_estimate > MAX_INPUT_ESTIMATE:
            raise ApiError("input_estimate_limit")
        input_cap = reserved_input(input_estimate)
        reserve = token_cost(setting.model, input_cap, setting.max_output)
        self.budget.reserve(reserve)
        if before_dispatch is not None:
            before_dispatch(input_estimate, reserve)
        result = api_transport.post_json(PROVIDER, key, "/v1/responses", payload(setting, messages), deadline,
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
        details = usage.get("input_tokens_details") or {}
        if details.get("cache_write_tokens"):
            raise ApiError("unexpected_usage_options")  # never requested; would be billed at a write rate
        cached = details.get("cached_tokens") or 0
        if not base._int_tokens(cached) or cached > input_tokens:
            raise ApiError("usage_unavailable")
        # Automatic cache reads (possible on chat-latest) are recorded and priced, not refused.
        estimate = usage_cost(setting.model, input_tokens, cached, output_tokens)
        self.budget.settle(reserve, estimate)
        return result, estimate
