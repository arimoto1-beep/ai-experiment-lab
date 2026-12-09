"""Run the fixed B269 main comparison using the pilot capture and API client."""

import argparse
from decimal import Decimal
from importlib import import_module
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time

from ai_lab.personal_api import ANTHROPIC_VERSION, ApiError, Limits, PersonalApi, REQUEST_TIMEOUT
from ai_lab.windows_credentials import CredentialError


pilot = import_module("analysis.reasoning-summary-20261209.run")
HERE = Path(__file__).resolve().parent
ROOT = pilot.ROOT
LIMITS = Limits(48, Decimal("0.1277952"), 1800)
ROUNDS = ("FAPMCH", "APMCHF", "PMCHFA", "MCHFAP")
ORDER = [
    f"{case}{round_no}-{condition}"
    for round_no, cases in enumerate(ROUNDS, 1)
    for case in cases
    for condition in ("OS" if ((case in "FPC") == (round_no % 2 == 1)) else "SO")
]


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def messages_by_case():
    messages = {
        case: [{"role": "user", "content": text}]
        for case, text in load(pilot.HERE / "cases.json").items()
    }
    additions = load(HERE / "cases.json")
    if set(messages) != set("FAP") or set(additions) != set("MCH"):
        raise ApiError("invalid_case_ids")
    return {**messages, **additions}


def input_hash(messages):
    return pilot.sha256(json.dumps(messages, ensure_ascii=False, separators=(",", ":")).encode())


def run(output):
    if not output.is_relative_to(ROOT / "results") or output == ROOT / "results":
        raise ApiError("private_results_directory_required")
    messages = messages_by_case()
    reserve = pilot.token_cost("anthropic", pilot.MODEL, pilot.RESERVED_INPUT, pilot.MAX_OUTPUT)
    if len(ORDER) != LIMITS.calls or len(set(ORDER)) != LIMITS.calls or reserve * len(ORDER) != LIMITS.usd:
        raise ApiError("invalid_frozen_plan")
    output.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    client = PersonalApi("anthropic", LIMITS)
    frozen_files = [HERE / name for name in ("run.py", "cases.json", "preregistration.md", "score.py")] + [
        pilot.HERE / "cases.json", pilot.HERE / "run.py",
        ROOT / "ai_lab/personal_api.py", ROOT / "ai_lab/api_summary_probe.py",
    ]
    pilot.write_json(output / "plan.json", {
        "started_jst": pilot.now(), "order": ORDER, "model": pilot.MODEL,
        "api_version": ANTHROPIC_VERSION, "effort": "medium", "thinking": "adaptive",
        "display": pilot.DISPLAY, "service_tier": "standard_only", "stream": True,
        "reservation_usd": str(LIMITS.usd),
        "estimated_planned_usd": str(pilot.token_cost("anthropic", pilot.MODEL, 1000, 512) * len(ORDER)),
        "max_output_tokens": pilot.MAX_OUTPUT, "request_timeout_seconds": REQUEST_TIMEOUT,
        "run_timeout_seconds": LIMITS.seconds, "python": platform.python_version(), "os": platform.system(),
        "file_sha256": {
            path.relative_to(ROOT).as_posix(): pilot.sha256(path.read_bytes()) for path in frozen_files
        },
        "input_sha256": {case: input_hash(value) for case, value in messages.items()},
    })
    completed = []
    failure = None
    for trial in ORDER:
        trial_messages = messages[trial[0]]
        display = pilot.DISPLAY[trial[-1]]
        count_started = pilot.now()
        calls_before = client.budget.calls

        def log_attempt(input_estimate, reserved_usd):
            pilot.write_json(output / f"{trial}-attempt.json", {
                "trial": trial, "display": display, "input_sha256": input_hash(trial_messages),
                "count_started_jst": count_started, "dispatch_jst": pilot.now(),
                "input_estimate": input_estimate, "reservation_usd": str(reserved_usd),
            })

        try:
            result, estimate = client.complete(
                pilot.MODEL, trial_messages, pilot.MAX_OUTPUT,
                include_reasoning_summary=display == "summarized",
                stream_parser=pilot.capture_stream, before_dispatch=log_attempt,
            )
            if result["model"] != pilot.MODEL:
                raise ApiError("response_model_mismatch")
            if result["tool_blocks"]:
                raise ApiError("unexpected_tools")
            pilot.write_json(output / f"{trial}-observation.json", {
                **result, "trial": trial, "display": display, "estimated_usd": str(estimate),
            })
            completed.append(trial)
            print(trial, result["stop_reason"], estimate, flush=True)
        except (ApiError, CredentialError, OSError) as exc:
            phase = "generation" if client.budget.calls != calls_before else "preflight"
            code = "observation_io_error" if isinstance(exc, OSError) else str(exc)
            failure = {"trial": trial, "phase": phase, "code": code}
            print(trial, phase, code, flush=True)
            break
    pilot.write_json(output / "run.json", {
        "finished_jst": pilot.now(), "wall_seconds": round(time.monotonic() - started, 3),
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
            return 0 if run(args.output.resolve()) else 1
        except (ApiError, OSError, ValueError):
            parser.exit(1, "B269 main stopped. Inspect the private attempt records.\n")
    env = {name: value for name, value in os.environ.items()
           if name.upper() not in {"ANTHROPIC_API_KEY", "OPENAI_API_KEY"}}
    try:
        result = subprocess.run(
            [sys.executable, "-E", "-s", "-B", "-m", __spec__.name,
             "--output", str(args.output), "--worker"],
            env=env, timeout=LIMITS.seconds, check=False,
        )
    except subprocess.TimeoutExpired:
        parser.exit(1, "B269 main deadline reached. Inspect the private attempt records.\n")
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
