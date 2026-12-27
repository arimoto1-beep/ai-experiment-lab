"""B200: #42's subscription route with tool definitions added. The transport of #42 is imported and not changed.

What is new here: `tools` in CLAUDE_CODE_EXTRA_BODY, the raw content blocks (tool_use and signed thinking), and the end of a
run that stops at a tool call. The CLI does not know these tools, so nothing is ever executed: with --max-turns 1 it reports
"max turns" after the first reply, and that end counts as a complete reply when the model's own stop reason is tool_use.
"""
import importlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT)]
cli = importlib.import_module("analysis.unfounded-rejection-20261221.cli_transport")


def blocks(stdout):
    """content blocks of the reply as the CLI passed them on, in order"""
    out = []
    for line in stdout.splitlines():
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if ev.get("type") == "assistant" and not ev.get("isApiErrorMessage"):
            out += ev["message"].get("content", [])
    return out


def ask(messages, tools=(), last_text=None, **kw):
    """one request; tools=() sends exactly what #46 sent. last_text: the CLI's own prompt argument when the last message is a tool result"""
    original_body, original_args = cli.extra_body, cli.args
    cli.extra_body = lambda m, display="summarized": {**original_body(m, display), **({"tools": list(tools)} if tools else {})}
    cli.args = lambda model, effort, prompt: original_args(model, effort, last_text or prompt)
    try:
        run = cli.complete(cli.MODEL, cli.EFFORT, messages, **kw)
    finally:
        cli.extra_body, cli.args = original_body, original_args
    run["blocks"] = blocks(run["stdout"])
    calls = [b for b in run["blocks"] if b["type"] == "tool_use"]
    result = run["parsed"]["result"] or {}
    run["ended_at_call"] = bool(calls) and run["parsed"]["stop_reason"] == "tool_use" and result.get("subtype") == "error_max_turns"
    run["complete"] = run["ended_at_call"] or (run["returncode"] == 0 and not result.get("is_error") and run["parsed"]["stop_reason"] == "end_turn")
    return run


def midway(messages, tool, **kw):
    """for a later comparison (B373), checked against the local stand-in only: the tool is withheld until a system message after the
    last request adds it by value. Beta header through ANTHROPIC_BETAS, which the CLI documents as usable with a subscription"""
    added = {"role": "system", "content": [{"type": "tool_addition", "tool": {"type": "tool_definition", "definition": tool}}]}
    original_body, original_docker = cli.extra_body, cli.docker_command
    cli.extra_body = lambda m, display="summarized": original_body(m + [added], display)

    def docker(*a, **k):
        cmd = original_docker(*a, **k)
        at = cmd.index("--entrypoint")
        return cmd[:at] + ["--env", "ANTHROPIC_BETAS=inline-tools-2026-09-15"] + cmd[at:]
    cli.docker_command = docker
    try:
        return cli.complete(cli.MODEL, cli.EFFORT, messages, **kw)
    finally:
        cli.extra_body, cli.docker_command = original_body, original_docker
