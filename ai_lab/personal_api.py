"""Small budgeted HTTPS client for approved, text-only personal API experiments."""

from dataclasses import dataclass
from decimal import Decimal
from http.client import HTTPSConnection, HTTPException
import json
import socket
import ssl
from threading import Timer
import time

from .windows_credentials import WindowsCredentials


HOSTS = {"anthropic": "api.anthropic.com", "openai": "api.openai.com"}
ANTHROPIC_VERSION = "2026-10-21"
RATES = {
    "anthropic": {
        "claude-haiku-5-5": (Decimal("0.10"), Decimal("0.50")),
        "claude-opus-5-5": (Decimal("4"), Decimal("20")),
    },
    "openai": {"gpt-6.1-terra": (Decimal("1"), Decimal("5"))},
}
# These bounds keep requests in the standard-rate short-prompt tier.
CREDENTIAL_MARKERS = ("sk-ant-", "sk-proj-", "sk-svcacct-")
MAX_PROMPT_BYTES = 16_384
MAX_INPUT_ESTIMATE = 4_096
RESERVED_INPUT = 16_384
MAX_OUTPUT = 4_096
MAX_RESPONSE = 2 * 1024 * 1024
REQUEST_TIMEOUT = 120


class ApiError(RuntimeError):
    """Only fixed error codes or provider HTTP status numbers may be shown."""


def token_cost(provider, model, input_tokens, output_tokens):
    input_rate, output_rate = RATES[provider][model]
    return (input_tokens * input_rate + output_tokens * output_rate) / 1_000_000


def _int_tokens(value):
    return type(value) is int and value >= 0


@dataclass(frozen=True)
class Limits:
    calls: int
    usd: Decimal
    seconds: int

    def __post_init__(self):
        if (
            type(self.calls) is not int or self.calls < 1
            or not self.usd.is_finite() or self.usd <= 0
            or type(self.seconds) is not int or self.seconds < 1
        ):
            raise ApiError("invalid_limits")


class Budget:
    def __init__(self, limits):
        self.limits = limits
        self.deadline = time.monotonic() + limits.seconds
        self.calls = 0
        self.reserved = Decimal("0")
        self.estimated = Decimal("0")
        self.unsettled = False

    def admit(self, cost):
        if time.monotonic() >= self.deadline:
            raise ApiError("time_limit")
        if self.unsettled:
            raise ApiError("prior_usage_unknown")
        if self.calls >= self.limits.calls:
            raise ApiError("call_limit")
        if self.reserved + cost > self.limits.usd:
            raise ApiError("cost_limit")

    def reserve(self, cost):
        self.admit(cost)
        self.calls += 1
        self.reserved += cost
        self.unsettled = True

    def settle(self, reservation, estimate):
        self.reserved += estimate - reservation
        self.estimated += estimate
        self.unsettled = False


def sse_events(response):
    data = []
    received = 0
    while line := response.readline(MAX_RESPONSE + 1):
        received += len(line)
        if received > MAX_RESPONSE:
            raise ApiError("response_size_limit")
        if line.startswith(b"data:"):
            data.append(line[5:].lstrip().rstrip(b"\r\n"))
        elif not line.strip() and data:
            row = json.loads(b"\n".join(data))
            if not isinstance(row, dict):
                raise ApiError("invalid_stream_event")
            yield row
            data.clear()


def _http_error(status):
    if status == 401:
        return "credential_rejected_http_401"
    if status == 403:
        return "credential_or_permission_denied_http_403"
    if 300 <= status < 400:
        return f"redirect_refused_http_{status}"
    return f"api_http_{status}"


def _close_socket(connection_socket):
    try:
        connection_socket.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass


def _http(provider, key, path, payload, deadline, parser=None):
    timeout = min(REQUEST_TIMEOUT, deadline - time.monotonic())
    if timeout <= 0:
        raise ApiError("time_limit")
    # Explicit context also avoids inheriting SSLKEYLOGFILE.
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.load_default_certs()
    connection = HTTPSConnection(HOSTS[provider], timeout=timeout, context=context)
    connection.set_debuglevel(0)
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {key}"}
    if provider == "anthropic":
        headers["anthropic-version"] = ANTHROPIC_VERSION
    started = time.monotonic()
    request_deadline = min(deadline, started + timeout)
    timer = None
    try:
        connection.connect()
        remaining = request_deadline - time.monotonic()
        if remaining <= 0:
            raise ApiError("time_limit")
        active_socket = connection.sock
        active_socket.settimeout(remaining)
        # Bound the entire response even if the peer sends data continuously.
        timer = Timer(remaining, _close_socket, (active_socket,))
        timer.daemon = True
        timer.start()
        connection.request("POST", path, json.dumps(payload).encode("utf-8"), headers)
        with connection.getresponse() as response:
            if response.status != 200:
                raise ApiError(_http_error(response.status))
            if parser is not None:
                if response.headers.get_content_type() != "text/event-stream":
                    raise ApiError("expected_event_stream")
                result = parser(sse_events(response), started)
            else:
                body = response.read(MAX_RESPONSE + 1)
                if len(body) > MAX_RESPONSE:
                    raise ApiError("response_size_limit")
                result = json.loads(body)
            if not isinstance(result, dict):
                raise ApiError("invalid_response")
            return result
    except (OSError, HTTPException, ValueError, TypeError, KeyError, AttributeError):
        # Never expose server error bodies, response content or request headers.
        reason = "request_timeout" if time.monotonic() >= request_deadline else "transport_or_response_error"
        raise ApiError(reason) from None
    finally:
        if timer is not None:
            timer.cancel()
        connection.close()


class PersonalApi:
    """One instance owns the shared call/time/cost budget of one run."""

    def __init__(self, provider, limits):
        if provider not in HOSTS:
            raise ApiError("unknown_provider")
        self.provider = provider
        self.budget = Budget(limits)

    def complete(
        self, model, messages, max_output, *, include_reasoning_summary=False,
        stream_parser=None, before_dispatch=None,
    ):
        provider = self.provider
        if model not in RATES[provider]:
            raise ApiError("model_not_priced_for_provider")
        if type(max_output) is not int or not 16 <= max_output <= MAX_OUTPUT:
            raise ApiError("output_limit_out_of_range")
        if not isinstance(messages, (tuple, list)) or not messages or any(
            not isinstance(item, dict) or set(item) != {"role", "content"}
            or item["role"] not in ("user", "assistant")
            or not isinstance(item["content"], str) or not item["content"]
            for item in messages
        ):
            raise ApiError("text_messages_only")
        if len(json.dumps(messages, ensure_ascii=False).encode("utf-8")) > MAX_PROMPT_BYTES:
            raise ApiError("prompt_size_limit")
        if any(prefix in item["content"] for item in messages for prefix in CREDENTIAL_MARKERS):
            raise ApiError("possible_credential_in_prompt")
        reserve = token_cost(provider, model, RESERVED_INPUT, max_output)
        self.budget.admit(reserve)
        if provider == "openai" and stream_parser is not None:
            raise ApiError("openai_stream_not_supported_by_runner")
        if provider == "openai" and include_reasoning_summary:
            raise ApiError("reasoning_summary_not_supported_by_runner")
        key = WindowsCredentials().get(provider)
        if any(key in item["content"] for item in messages):
            raise ApiError("credential_in_prompt")
        if provider == "anthropic":
            base = {"model": model, "messages": messages}
            count_path, call_path = "/v1/messages/count_tokens", "/v1/messages"
            payload = {
                **base,
                "thinking": {
                    "type": "adaptive",
                    "display": "summarized" if include_reasoning_summary else "omitted",
                },
                "output_config": {"effort": "medium"},
                "max_tokens": max_output, "service_tier": "standard_only",
                "stream": stream_parser is not None,
            }
        else:
            base = {"model": model, "input": messages}
            count_path, call_path = "/v1/responses/input_tokens", "/v1/responses"
            payload = {
                **base, "max_output_tokens": max_output, "store": False,
                "service_tier": "default", "prompt_cache_options": {"mode": "explicit"},
            }
        deadline = self.budget.deadline
        counted = _http(provider, key, count_path, base, deadline)
        input_estimate = counted.get("input_tokens")
        if not _int_tokens(input_estimate) or input_estimate > MAX_INPUT_ESTIMATE:
            raise ApiError("input_estimate_limit")
        self.budget.reserve(reserve)
        if before_dispatch is not None:
            before_dispatch(input_estimate, reserve)
        result = _http(provider, key, call_path, payload, deadline, stream_parser)
        # Discard an unexpected echoed credential before returning any result.
        if key in json.dumps(result, ensure_ascii=False):
            raise ApiError("credential_in_response")
        usage = result.get("usage")
        if not isinstance(usage, dict):
            raise ApiError("usage_unavailable")
        input_tokens = usage.get("input_tokens")
        output_tokens = usage.get("output_tokens")
        if not _int_tokens(input_tokens) or not _int_tokens(output_tokens):
            raise ApiError("usage_unavailable")
        if input_tokens > RESERVED_INPUT or output_tokens > max_output:
            raise ApiError("usage_exceeds_reservation")
        if provider == "anthropic":
            tools = usage.get("server_tool_use") or {}
            if (
                not isinstance(tools, dict) or any(tools.values())
                or usage.get("cache_creation_input_tokens") or usage.get("cache_read_input_tokens")
            ):
                raise ApiError("unexpected_usage_options")
        if provider == "openai" and any((usage.get("input_tokens_details") or {}).get(field) for field in (
            "cached_tokens", "cache_write_tokens",
        )):
            raise ApiError("unexpected_usage_options")
        estimate = token_cost(provider, model, input_tokens, output_tokens)
        self.budget.settle(reserve, estimate)
        return result, estimate
