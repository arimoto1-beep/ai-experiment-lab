"""Capture the preregistered B269 SSE comparison with the existing API client."""

import argparse
from datetime import datetime
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time

from ai_lab.api_summary_probe import JST, analyze_stream, write_json
from ai_lab.personal_api import (
    ANTHROPIC_VERSION, ApiError, Limits, PersonalApi, REQUEST_TIMEOUT,
    RESERVED_INPUT, token_cost,
)
from ai_lab.windows_credentials import CredentialError


ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
MODEL = "claude-haiku-5-5"
MAX_OUTPUT = 2048
LIMITS = Limits(12, Decimal("0.0319488"), 1800)
ORDER = "F1-O F1-S A1-S A1-O P1-O P1-S A2-O A2-S P2-S P2-O F2-S F2-O".split()
DISPLAY = {"O": "omitted", "S": "summarized"}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def now():
    return datetime.now(JST).isoformat(timespec="microseconds")


def capture_stream(events, started):
    fragments = []
    block_types = {}

    def observe():
        for sequence, event in enumerate(events, 1):
            received = now()
            elapsed_ms = round((time.monotonic() - started) * 1000, 3)
            kind = event["type"]
            fragment = ""
            if kind == "content_block_start":
                block = event["content_block"]
                block_type = block_types[event["index"]] = block["type"]
                fragment = block.get(block_type, "") if block_type in ("thinking", "text") else ""
            elif kind == "content_block_delta":
                block_type = block_types.get(event["index"])
                delta = event["delta"]
                if block_type in ("thinking", "text") and delta["type"] == f"{block_type}_delta":
                    fragment = delta[block_type]
            if fragment:
                fragments.append({
                    "event": sequence, "block": event["index"], "type": block_type,
                    "received_jst": received, "elapsed_ms": elapsed_ms, "text": fragment,
                })
            yield event

    result = analyze_stream(observe(), started)
    result["fragments"] = fragments
    result["completed_jst"] = now()
    return result


def run(output):
    if not output.is_relative_to(ROOT / "results") or output == ROOT / "results":
        raise ApiError("private_results_directory_required")
    cases = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))
    unit_reservation = token_cost("anthropic", MODEL, RESERVED_INPUT, MAX_OUTPUT)
    if len(ORDER) != LIMITS.calls or len(set(ORDER)) != len(ORDER) or (
        unit_reservation * len(ORDER) != LIMITS.usd
    ):
        raise ApiError("invalid_frozen_plan")
    output.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    client = PersonalApi("anthropic", LIMITS)
    frozen_files = [
        HERE / name for name in ("cases.json", "preregistration.md", "run.py")
    ] + [ROOT / "ai_lab" / name for name in ("personal_api.py", "api_summary_probe.py")]
    write_json(output / "plan.json", {
        "started_jst": now(), "order": ORDER, "model": MODEL,
        "api_version": ANTHROPIC_VERSION, "effort": "medium", "thinking": "adaptive",
        "display": DISPLAY, "service_tier": "standard_only", "stream": True,
        "max_output_tokens": MAX_OUTPUT, "request_timeout_seconds": REQUEST_TIMEOUT,
        "run_timeout_seconds": LIMITS.seconds, "reservation_usd": str(LIMITS.usd),
        "estimated_planned_usd": str(token_cost("anthropic", MODEL, 1000, 512) * len(ORDER)),
        "python": platform.python_version(), "os": platform.system(),
        "file_sha256": {p.relative_to(ROOT).as_posix(): sha256(p.read_bytes()) for p in frozen_files},
    })
    completed = []
    failure = None
    for trial in ORDER:
        prompt = cases[trial[0]]
        display = DISPLAY[trial[-1]]
        count_started_jst = now()
        calls_before = client.budget.calls

        def log_attempt(input_estimate, reserved_usd):
            write_json(output / f"{trial}-attempt.json", {
                "trial": trial, "display": display, "prompt_sha256": sha256(prompt.encode()),
                "count_started_jst": count_started_jst, "dispatch_jst": now(),
                "input_estimate": input_estimate, "reservation_usd": str(reserved_usd),
            })

        try:
            result, estimate = client.complete(
                MODEL, [{"role": "user", "content": prompt}], MAX_OUTPUT,
                include_reasoning_summary=display == "summarized",
                stream_parser=capture_stream, before_dispatch=log_attempt,
            )
            if result["model"] != MODEL:
                raise ApiError("response_model_mismatch")
            if result["tool_blocks"]:
                raise ApiError("unexpected_tools")
            write_json(output / f"{trial}-observation.json", {
                **result, "trial": trial, "display": display, "estimated_usd": str(estimate),
            })
            completed.append(trial)
            print(trial, result["stop_reason"], str(estimate), flush=True)
        except (ApiError, CredentialError, OSError) as exc:
            phase = "generation" if client.budget.calls != calls_before else "preflight"
            code = "observation_io_error" if isinstance(exc, OSError) else str(exc)
            failure = {"trial": trial, "phase": phase, "code": code}
            print(trial, phase, code, flush=True)
            break
    write_json(output / "run.json", {
        "finished_jst": now(), "wall_seconds": round(time.monotonic() - started, 3),
        "completed": completed, "failure": failure, "model_attempts": client.budget.calls,
        "estimated_usd_known_usage": str(client.budget.estimated),
        "estimated_usd_with_unsettled_reservation": str(client.budget.reserved),
        "unsettled": client.budget.unsettled,
    })
    return failure is None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        try:
            completed = run(args.output.resolve())
        except (ApiError, OSError, ValueError):
            parser.exit(1, "B269 stopped. Inspect the private attempt records before any further calls.\n")
        return 0 if completed else 1
    env = {name: value for name, value in os.environ.items()
           if name.upper() not in {"ANTHROPIC_API_KEY", "OPENAI_API_KEY"}}
    try:
        result = subprocess.run(
            [sys.executable, "-E", "-s", "-B", "-m", __spec__.name,
             "--output", str(args.output), "--worker"],
            env=env, timeout=LIMITS.seconds, check=False,
        )
    except subprocess.TimeoutExpired:
        parser.exit(1, "B269 deadline reached. Inspect the private attempt records.\n")
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
