"""Run the fixed B270 pilot with the B269 stream capture and personal API client."""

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
main = import_module("analysis.reasoning-summary-main-20261209.run")
HERE = Path(__file__).resolve().parent
ROOT = pilot.ROOT
CONDITIONS = "NFCWIM"
FIRST_ROUND = ("AN", "BW", "AF", "BC", "AI", "BM", "AW", "BN", "AC", "BF", "AM", "BI")
ORDER = tuple(f"{cell[0]}{repeat}-{cell[1]}" for repeat, cells in (
    (1, FIRST_ROUND), (2, reversed(FIRST_ROUND)),
) for cell in cells)
LIMITS = Limits(24, Decimal("0.0638976"), 1800)


def trial_messages():
    cases = main.load(HERE / "cases.json")
    if set(cases) != {"A", "B"}:
        raise ApiError("invalid_frozen_cases")
    prompts = {}
    for case, versions in cases.items():
        if set(versions) != {"base", *CONDITIONS[1:]}:
            raise ApiError("invalid_frozen_conditions")
        base = versions["base"].splitlines()
        prompts[case + "N"] = versions["base"]
        for condition in CONDITIONS[1:]:
            index, replacement = versions[condition]
            if index != (3 if condition in "FM" else 4) or (
                len(replacement.splitlines()) != 1 or replacement == base[index]
            ):
                raise ApiError("invalid_line_intervention")
            variant = base.copy()
            variant[index] = replacement
            prompts[case + condition] = "\n".join(variant)
    return {trial: [{"role": "user", "content": prompts[trial[0] + trial[-1]]}] for trial in ORDER}


def run(output):
    if not output.is_relative_to(ROOT / "results") or output == ROOT / "results":
        raise ApiError("private_results_directory_required")
    messages = trial_messages()
    reserve = pilot.token_cost("anthropic", pilot.MODEL, pilot.RESERVED_INPUT, pilot.MAX_OUTPUT)
    if set(ORDER) != {f"{case}{rep}-{cond}" for case in "AB" for rep in (1, 2) for cond in CONDITIONS} or (
        len(ORDER) != LIMITS.calls or reserve * len(ORDER) != LIMITS.usd
    ):
        raise ApiError("invalid_frozen_plan")
    output.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    client = PersonalApi("anthropic", LIMITS)
    frozen_files = [HERE / name for name in ("cases.json", "run.py", "preregistration.md")] + [
        pilot.HERE / "run.py", main.HERE / "run.py", ROOT / "ai_lab/personal_api.py",
        ROOT / "ai_lab/api_summary_probe.py", ROOT / "ai_lab/windows_credentials.py",
    ]
    hashes = {trial: main.input_hash(value) for trial, value in messages.items()}
    pilot.write_json(output / "plan.json", {
        "started_jst": pilot.now(), "order": ORDER, "model": pilot.MODEL,
        "api_version": ANTHROPIC_VERSION, "effort": "medium", "thinking": "adaptive",
        "display": "summarized", "service_tier": "standard_only", "stream": True,
        "reservation_usd": str(LIMITS.usd), "unit_reservation_usd": str(reserve),
        "estimated_planned_usd": str(pilot.token_cost("anthropic", pilot.MODEL, 1000, 512) * len(ORDER)),
        "max_output_tokens": pilot.MAX_OUTPUT, "request_timeout_seconds": REQUEST_TIMEOUT,
        "run_timeout_seconds": LIMITS.seconds, "python": platform.python_version(), "os": platform.system(),
        "file_sha256": {p.relative_to(ROOT).as_posix(): pilot.sha256(p.read_bytes()) for p in frozen_files},
        "input_sha256": hashes,
    })
    completed = []
    failure = None
    for trial in ORDER:
        count_started = pilot.now()
        calls_before = client.budget.calls
        input_messages = messages[trial]

        def log_attempt(input_estimate, reserved_usd):
            pilot.write_json(output / f"{trial}-attempt.json", {
                "trial": trial, "input_sha256": hashes[trial], "messages": input_messages,
                "count_started_jst": count_started, "dispatch_jst": pilot.now(),
                "input_estimate": input_estimate, "reservation_usd": str(reserved_usd),
            })

        try:
            result, estimate = client.complete(
                pilot.MODEL, input_messages, pilot.MAX_OUTPUT, include_reasoning_summary=True,
                stream_parser=pilot.capture_stream, before_dispatch=log_attempt,
            )
            pilot.write_json(output / f"{trial}-observation.json", {
                **result, "trial": trial, "display": "summarized", "estimated_usd": str(estimate),
            })
            completed.append(trial)
            if result["model"] != pilot.MODEL:
                raise ApiError("response_model_mismatch")
            if result["tool_blocks"]:
                raise ApiError("unexpected_tools")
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


def cli():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        try:
            return 0 if run(args.output.resolve()) else 1
        except (ApiError, OSError, ValueError):
            parser.exit(1, "B270 stopped. Inspect the private attempt records.\n")
    env = {name: value for name, value in os.environ.items()
           if name.upper() not in {"ANTHROPIC_API_KEY", "OPENAI_API_KEY"}}
    try:
        return subprocess.run(
            [sys.executable, "-E", "-s", "-B", "-m", __spec__.name,
             "--output", str(args.output), "--worker"],
            env=env, timeout=LIMITS.seconds, check=False,
        ).returncode
    except subprocess.TimeoutExpired:
        parser.exit(1, "B270 deadline reached. Inspect the private attempt records.\n")


if __name__ == "__main__":
    raise SystemExit(cli())
