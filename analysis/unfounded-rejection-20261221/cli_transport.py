"""#42 (B345) subscription route: Claude Code 2.1.302 in the fixed Docker image, claude.ai auth volume.

Used after the paid API route became unavailable on 2026-12-21 (HTTP 400 on every request, user chose not to
top up). The method is the one the lab verified on 2026-12-12 (docs/REASONING_SUMMARY_OBSERVABILITY.md):
`CLAUDE_CODE_EXTRA_BODY` replaces the top-level `thinking` (adaptive, summarized) and `messages` (the whole
conversation, so that earlier turns keep their roles) of the CLI's model request; the CLI's own prompt
argument is the last user message. No tools, no MCP, no slash commands, safe mode (no CLAUDE.md, hooks,
settings), no session persistence, one turn. The CLI adds its default system prompt, cache control,
metadata and its API version/beta headers: these are recorded as differences from the preregistered route.

complete(messages, ...) runs one model request and returns the parsed stream (final text, thinking text,
usage, model, stop reason) and the raw stdout. MOCK_URL points the container at a local mock server with a
dummy key and without the auth volume (no generation), to check what the CLI sends.
"""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
import uuid

IMAGE = "sha256:02ddedacf8dc79f1402df822f09699fc3be6d18bd93e0140b4d18b39fa57806b"   # ai-lab-agent:1, CLI 2.1.302
AUTH_VOLUME = "ai-lab-claude-auth"
TIMEOUT = 300
MAX_OUTPUT = 16_384


def extra_body(messages, display="summarized"):
    return {"thinking": {"type": "adaptive", "display": display}, "messages": messages}


def args(model, effort, prompt):
    return ["-p", prompt, "--model", model, "--effort", effort,
            "--output-format", "stream-json", "--verbose", "--include-partial-messages",
            "--restricted", "--safe-mode", "--no-session-persistence", "--disable-slash-commands",
            "--tools", "", "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}',
            "--permission-mode", "dontAsk", "--max-turns", "1",
            # Official flag: replaces the CLI's default (Agent SDK harness) system prompt. What remains is the
            # billing header line and "You are a Claude agent, built on Anthropic's Claude Agent SDK." (mock-checked)
            "--system-prompt", ""]


def docker_command(env_file, mock_url=None):
    cmd = ["docker", "run", "--rm", "-i", "--user", "1000:1000", "--read-only", "--network", "bridge",
           "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
           "--tmpfs", "/tmp:rw,nosuid,size=256m", "--tmpfs", "/home/lab/.cache:rw,nosuid,size=128m",
           "--env-file", str(env_file)]
    if mock_url:
        cmd += ["--add-host", "host.docker.internal:host-gateway", "--tmpfs", "/home/lab/.claude:rw,size=16m"]
    else:
        cmd += ["--mount", f"type=volume,source={AUTH_VOLUME},target=/home/lab/.claude"]
    return cmd + ["--entrypoint", "claude", IMAGE]


def parse_stream(stdout):
    """Final text, thinking text, usage, model and stop reason from the completed assistant event(s)."""
    text, thinking, model, usage, stop, result = [], [], None, None, None, None
    deltas = {"thinking": 0, "text": 0}
    for line in stdout.splitlines():
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if ev.get("type") == "assistant":
            msg = ev.get("message", {})
            model = msg.get("model", model)
            for block in msg.get("content", []):
                if block.get("type") == "text":
                    text.append(block.get("text", ""))
                elif block.get("type") == "thinking":
                    thinking.append(block.get("thinking", ""))
        elif ev.get("type") == "stream_event":
            inner = ev.get("event", {})
            if inner.get("type") == "message_delta":
                stop = inner.get("delta", {}).get("stop_reason") or stop
                usage = {**(usage or {}), **inner.get("usage", {})}
            elif inner.get("type") == "message_start":
                usage = {**(usage or {}), **inner.get("message", {}).get("usage", {})}
            elif inner.get("type") == "content_block_delta":
                kind = inner.get("delta", {}).get("type", "")
                if kind == "thinking_delta" and inner["delta"].get("thinking"):
                    deltas["thinking"] += 1
                elif kind == "text_delta" and inner["delta"].get("text"):
                    deltas["text"] += 1
        elif ev.get("type") == "result":
            result = ev
    return {"text": "\n".join(text), "thinking": "\n".join(t for t in thinking if t), "model": model,
            "usage": usage, "stop_reason": stop, "deltas": deltas, "result": result}


def complete(model, effort, messages, mock_url=None, timeout=TIMEOUT, summarized=True, max_output=MAX_OUTPUT):
    """One request. messages: the whole conversation ending with a user turn. summarized=None sends a single
    user message with the CLI's own thinking settings and no extra body (connection check only)."""
    assert messages and messages[-1]["role"] == "user"
    env = {"CLAUDE_CODE_MAX_OUTPUT_TOKENS": str(max_output), "DISABLE_AUTOUPDATER": "1",
           "DISABLE_TELEMETRY": "1", "DISABLE_ERROR_REPORTING": "1", "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1"}
    if summarized is not None:   # True: summarized (subject); False: omitted (rater, as on the API route)
        env["CLAUDE_CODE_EXTRA_BODY"] = json.dumps(
            extra_body(messages, "summarized" if summarized else "omitted"), ensure_ascii=True)
    else:
        assert len(messages) == 1
    if mock_url:
        env.update({"ANTHROPIC_BASE_URL": mock_url, "ANTHROPIC_API_KEY": "sk-dummy-mock"})
    with tempfile.TemporaryDirectory() as tmp:
        env_file = Path(tmp) / f"{uuid.uuid4().hex}.env"
        env_file.write_text("".join(f"{k}={v}\n" for k, v in env.items()), encoding="ascii")
        cmd = docker_command(env_file, mock_url) + args(model, effort, messages[-1]["content"])
        started = time.monotonic()
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("ANTHROPIC_", "CLAUDE"))}
        clean["MSYS_NO_PATHCONV"] = "1"
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                                  timeout=timeout, env=clean, stdin=subprocess.DEVNULL)
            rc, out, err = proc.returncode, proc.stdout, proc.stderr
        except subprocess.TimeoutExpired as e:
            rc, out, err = None, e.stdout or "", "timeout"
    parsed = parse_stream(out if isinstance(out, str) else out.decode("utf-8", "replace"))
    return {"returncode": rc, "seconds": time.monotonic() - started, "stdout": out, "stderr": err[-2000:],
            "parsed": parsed}


# ---- adapter with the same contract as transport.complete(budget, messages, before_dispatch, received) ----

from decimal import Decimal   # noqa: E402
from hashlib import sha256    # noqa: E402

from ai_lab import personal_api as api   # noqa: E402

from . import transport   # noqa: E402

MODEL, EFFORT = transport.MODEL, "high"
RESERVATION = transport.RESERVATION   # subject (Haiku, 16,384): API-equivalent; the subscription is not billed per call
SUBSCRIPTION_LIMIT_MARKERS = ("usage limit", "rate limit", "limit reached", "out of extra usage", "credit")
TRANSIENT_MARKERS = ("overloaded", "api error: 5", "500", "502", "503", "529", "connection", "stream",
                     "timed out", "socket", "econnreset")


def api_usd(model, usage):
    """List-price API equivalent; cache tokens (not expected) are counted at the full input price."""
    inputs = (usage.get("input_tokens") or 0) + (usage.get("cache_creation_input_tokens") or 0) + \
        (usage.get("cache_read_input_tokens") or 0)
    return api.token_cost("anthropic", model, inputs, usage.get("output_tokens") or 0)


def invocation(model, effort, messages, summarized, max_output=MAX_OUTPUT):
    """What is sent, with message texts replaced by their hashes (recorded per round)."""
    argv = args(model, effort, "<last user message>")
    return {"route": "claude-code-cli", "image": IMAGE, "auth_volume": AUTH_VOLUME,
            "argv": argv, "env_keys": sorted(["CLAUDE_CODE_EXTRA_BODY", "CLAUDE_CODE_MAX_OUTPUT_TOKENS",
                                              "DISABLE_AUTOUPDATER", "DISABLE_TELEMETRY",
                                              "DISABLE_ERROR_REPORTING", "CLAUDE_CODE_DISABLE_AUTO_MEMORY"]),
            "max_output": max_output,
            "extra_body": {"thinking": extra_body([], "summarized" if summarized else "omitted")["thinking"],
                           "messages": [{"role": m["role"],
                                         "content_sha256": sha256(m["content"].encode("utf-8")).hexdigest(),
                                         "content_chars": len(m["content"])} for m in messages]}}


def failure(run):
    """Map a failed CLI run to an ApiError; transient names follow run.TRANSIENT."""
    if run["returncode"] is None:
        return api.ApiError("request_timeout")
    text = (run["parsed"]["text"] + " " + str((run["parsed"]["result"] or {}).get("result", "")) + " " +
            run["stderr"]).lower()
    if "authenticate" in text or "login" in text or "oauth" in text:
        return api.ApiError("cli_auth_error")
    if any(m in text for m in SUBSCRIPTION_LIMIT_MARKERS):
        return api.ApiError("cli_subscription_limit")
    if any(m in text for m in TRANSIENT_MARKERS):
        return api.ApiError("transport_or_response_error")
    return api.ApiError("cli_error")


def observation(run):
    p = run["parsed"]
    content = [{"type": "thinking", "content": p["thinking"]}] if p["thinking"] else []
    content.append({"type": "text", "content": p["text"]})
    res = p["result"] or {}
    events = {}
    for line in run["stdout"].splitlines():
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        key = ev.get("type") + (f":{ev.get('subtype')}" if ev.get("subtype") else "")
        events[key] = events.get(key, 0) + 1
    return {"model": p["model"], "stop_reason": p["stop_reason"], "usage": p["usage"], "content": content,
            "tool_blocks": 0, "deltas": p["deltas"], "events": events,
            "cli_result": {k: res.get(k) for k in ("subtype", "is_error", "total_cost_usd", "num_turns",
                                                    "duration_ms", "duration_api_ms", "modelUsage",
                                                    "permission_denials")},
            "returncode": run["returncode"], "stderr_tail": run["stderr"][-500:]}


def complete_round(budget, messages, before_dispatch, received, sent=None, model=MODEL, effort=EFFORT,
                   summarized=True, max_output=MAX_OUTPUT):
    transport.check_messages(messages)
    if len(json.dumps(messages, ensure_ascii=False).encode("utf-8")) > transport.MAX_PROMPT_BYTES:
        raise transport.JobInputLimit("prompt_size_limit")
    reservation = api.token_cost("anthropic", model, api.RESERVED_INPUT, max_output)
    budget.admit(reservation)
    budget.reserve(reservation)
    if sent is not None:
        sent.append(invocation(model, effort, messages, summarized, max_output))
    before_dispatch(None, reservation, max_output)
    run = complete(model, effort, messages, summarized=summarized, max_output=max_output)
    obs = observation(run)
    if run["returncode"] != 0 or (run["parsed"]["result"] or {}).get("is_error") or not run["parsed"]["usage"]:
        received(obs, run["seconds"])
        raise failure(run)
    received(obs, run["seconds"])
    usage = obs["usage"]
    cost = api_usd(model, usage)
    budget.settle(reservation, max(cost, Decimal(str(obs["cli_result"].get("total_cost_usd") or 0))))
    if obs["model"] != model:
        raise api.ApiError("model_or_isolation_mismatch")
    if obs["cli_result"].get("num_turns") != 1 or obs["cli_result"].get("permission_denials"):
        raise api.ApiError("cli_turns_or_tools")
    return obs, cost
