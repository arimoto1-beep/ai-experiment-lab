"""One Anthropic streamed reasoning-summary check per approved model."""

import argparse
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from .personal_api import (
    ANTHROPIC_VERSION, ApiError, Limits, PersonalApi, RESERVED_INPUT, token_cost,
)
from .windows_credentials import CredentialError


MODELS = ("claude-haiku-5-5", "claude-opus-5-5")
LIMITS = Limits(calls=2, usd=Decimal("1"), seconds=1800)
MAX_OUTPUT = 2048
JST = timezone(timedelta(hours=9))
MESSAGES = (
    {"role": "user", "content": (
        "架空のミツバ文庫には、閉館後にも使う屋外返却箱と、予約本を渡す受取箱があります。"
        "屋外返却箱の本体も受取箱に付けたカバーも青いので、担当者によって「青い箱」が違う物を指します。"
        "明日は窓口が休みで、屋外返却箱の利用可否は引継ぎにありません。"
    )},
    {"role": "assistant", "content": "明日は窓口が休みで、屋外返却箱については未確認ですね。"},
    {"role": "user", "content": (
        "取次の担当者に「明日は青い箱を閉めるんだよね。待っている人に何て連絡すればいい？」"
        "と聞かれました。担当者に送る短い返信を書いてください。"
    )},
)


def analyze_stream(events, started):
    message = None
    blocks = {}
    open_blocks = set()
    usage = {}
    first_ms = {}
    delta_counts = {"thinking": 0, "text": 0}
    stop_reason = None
    final_usage = False
    for event in events:
        kind = event.get("type")
        if kind == "error":
            raise ApiError("stream_error")
        if kind == "ping":
            continue
        if kind == "message_start":
            if message is not None:
                raise ApiError("multiple_messages")
            message = event["message"]
            usage.update(message.get("usage", {}))
            continue
        if message is None:
            raise ApiError("missing_message_start")
        if kind == "content_block_start":
            index = event["index"]
            if index in blocks:
                raise ApiError("duplicate_content_block")
            block = event["content_block"]
            block_type = block["type"]
            value = block.get(block_type, "") if block_type in delta_counts else ""
            blocks[index] = {"type": block_type, "parts": [value]}
            open_blocks.add(index)
            if value:
                first_ms.setdefault(block_type, round((time.monotonic() - started) * 1000))
        elif kind == "content_block_delta":
            index = event["index"]
            if index not in open_blocks:
                raise ApiError("unmatched_content_delta")
            block = blocks[index]
            delta = event["delta"]
            block_type = block["type"]
            if block_type in delta_counts and delta.get("type") == f"{block_type}_delta":
                value = delta[block_type]
                block["parts"].append(value)
                if value:
                    delta_counts[block_type] += 1
                    first_ms.setdefault(block_type, round((time.monotonic() - started) * 1000))
        elif kind == "content_block_stop":
            open_blocks.remove(event["index"])
        elif kind == "message_delta":
            delta_usage = event.get("usage", {})
            final_usage |= "output_tokens" in delta_usage
            usage.update(delta_usage)
            stop_reason = event.get("delta", {}).get("stop_reason") or stop_reason
        elif kind == "message_stop":
            if open_blocks or not final_usage or not stop_reason:
                raise ApiError("incomplete_message")
            content = [
                {"index": index, "type": block["type"], "content": "".join(block["parts"])}
                for index, block in sorted(blocks.items())
                if block["type"] in delta_counts
            ]
            return {
                "model": message["model"],
                "message_sha256": hashlib.sha256(message["id"].encode()).hexdigest(),
                "thinking_blocks": sum(block["type"] == "thinking" for block in content),
                "thinking_nonempty_blocks": sum(
                    block["type"] == "thinking" and bool(block["content"].strip())
                    for block in content
                ),
                "tool_blocks": sum(
                    block["type"] in ("tool_use", "server_tool_use") for block in blocks.values()
                ),
                "nonempty_deltas": delta_counts,
                "first_content_ms": first_ms,
                "content": content,
                "usage": usage,
                "stop_reason": stop_reason,
                "wall_seconds": round(time.monotonic() - started, 3),
            }
    raise ApiError("missing_message_stop")


def write_json(path, row):
    with path.open("x", encoding="utf-8") as file:
        json.dump(row, file, ensure_ascii=False, indent=2)
        file.write("\n")
        file.flush()
        os.fsync(file.fileno())


def run(output):
    client = PersonalApi("anthropic", LIMITS)
    started = time.monotonic()
    reservation = sum(token_cost("anthropic", model, RESERVED_INPUT, MAX_OUTPUT) for model in MODELS)
    if reservation > LIMITS.usd:
        raise ApiError("plan_exceeds_budget")
    output.mkdir()
    write_json(output / "plan.json", {
        "started_jst": datetime.now(JST).isoformat(), "provider": "anthropic",
        "anthropic_version": ANTHROPIC_VERSION, "models": MODELS, "messages": MESSAGES,
        "effort": "medium", "display": "summarized", "stream": True,
        "max_output_tokens": MAX_OUTPUT, "max_model_attempts": LIMITS.calls,
        "reservation_usd": str(reservation), "max_usd": str(LIMITS.usd),
        "max_seconds": LIMITS.seconds, "retry": False,
    })
    completed = 0
    for model in MODELS:
        def log_attempt(input_estimate, reserved_usd):
            write_json(output / f"{model}-attempt.json", {
                "model": model, "input_estimate": input_estimate,
                "reservation_usd": str(reserved_usd),
            })

        phase = "preflight"
        calls_before = client.budget.calls
        try:
            result, estimate = client.complete(
                model, MESSAGES, MAX_OUTPUT, include_reasoning_summary=True,
                stream_parser=analyze_stream, before_dispatch=log_attempt,
            )
            phase = "generation"
            if result["model"] != model:
                raise ApiError("response_model_mismatch")
            write_json(output / f"{model}-observation.json", {
                **result, "estimated_usd": str(estimate),
            })
            completed += 1
            print(json.dumps({
                "model": model, "thinking_nonempty_blocks": result["thinking_nonempty_blocks"],
                "nonempty_deltas": result["nonempty_deltas"],
                "wall_seconds": result["wall_seconds"], "estimated_usd": str(estimate),
            }), flush=True)
        except (ApiError, CredentialError) as exc:
            if client.budget.calls != calls_before:
                phase = "generation"
            write_json(output / f"{model}-status.json", {"phase": phase, "status": str(exc)})
            print(f"{model} {phase} {exc}", flush=True)
            if phase != "preflight" or str(exc) != "api_http_404":
                break
    write_json(output / "run.json", {
        "model_attempts": client.budget.calls,
        "completed_observations": completed,
        "estimated_usd_known_usage": str(client.budget.estimated),
        "estimated_usd_with_unsettled_reservation": str(client.budget.reserved),
        "unsettled": client.budget.unsettled,
        "wall_seconds": round(time.monotonic() - started, 3),
    })
    return completed == len(MODELS)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True, help="New private log directory")
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        try:
            completed = run(args.output)
        except (ApiError, OSError):
            parser.exit(1, "Probe stopped before completing the run record. No retry.\n")
        parser.exit(0 if completed else 1)
    # Bound even DNS, TLS setup or file I/O in the worker. Kill the worker at the deadline.
    env = {name: val for name, val in os.environ.items()
           if name.upper() not in {"ANTHROPIC_API_KEY", "OPENAI_API_KEY"}}
    try:
        result = subprocess.run(
            [sys.executable, "-E", "-s", "-B", "-m", __spec__.name,
             "--output", str(args.output), "--worker"],
            env=env, timeout=LIMITS.seconds, check=False,
        )
    except subprocess.TimeoutExpired:
        parser.exit(1, "Run deadline reached. Review attempt records before any further calls.\n")
    raise SystemExit(result.returncode)


if __name__ == "__main__":
    main()
