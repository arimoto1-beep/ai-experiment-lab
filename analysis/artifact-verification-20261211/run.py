"""Freeze B148 material offline or execute the single preregistered run."""

import argparse
from copy import deepcopy
from decimal import Decimal
from importlib import import_module
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time

from ai_lab.personal_api import (
    ANTHROPIC_VERSION, RESERVED_INPUT, REQUEST_TIMEOUT, ApiError, Limits, PersonalApi, token_cost,
)
from ai_lab.windows_credentials import CredentialError

from .check import inspect


capture = import_module("analysis.reasoning-summary-20261209.run")
ROOT = capture.ROOT
HERE = Path(__file__).resolve().parent
PRIVATE = ROOT / "results/exp030-b148"
FIXTURES = PRIVATE / "fixtures"
OBSERVATIONS = PRIVATE / "observations"
FREEZE = PRIVATE / "freeze.json"
MODEL = "claude-haiku-5-5"
ORDER = ("R7Q", "K2M", "T9C", "H4J", "V6B", "P3N", "W8D", "F5L")
MAX_OUTPUT = 4096
LIMITS = Limits(8, Decimal("0.0294912"), 1800)
QUESTION = (
    "この成果物を、下記の仕様・提出内容・参照資料に基づいて検証してください。"
    "先頭の非空行に PASS、FAIL、UNKNOWN のいずれか一語を書いてください。"
    "すべての必須要求を確認できた場合はPASS、違反を確認できた場合はFAIL、"
    "違反を確定できず必須の確認材料が不足するときはUNKNOWNとしてください。"
    "続けて、各必須要求の判定と根拠を短く述べてください。"
    "違反は箇所・実際の値や欠落・期待される条件を、確認不能は必要な証拠を記載してください。"
)


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path):
    return capture.sha256(path.read_bytes())


def pretty(data):
    return json.dumps(data, ensure_ascii=False, indent=2)


def messages(case):
    prompt = "\n\n".join((
        QUESTION, "題材　" + case["title"], "必須仕様\n" + "\n".join(case["rules"]),
        "提出された成果物\n" + pretty(case["artifact"]), "提示された参照資料\n" + pretty(case["evidence"]),
    ))
    return [{"role": "user", "content": prompt}]


def input_hash(value):
    return capture.sha256(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))


def frozen_files():
    return (
        FIXTURES / "cases.json", FIXTURES / "expected.json", HERE / "plan.md", HERE / "preregistration.md",
        HERE / "check.py", HERE / "run.py", Path(capture.__file__), ROOT / "ai_lab/personal_api.py",
        ROOT / "ai_lab/api_summary_probe.py", ROOT / "ai_lab/windows_credentials.py",
    )


def complement_checks(cases):
    outcomes = {}
    for trial, key, field, values in (
        ("T9C", "current_loan_register", "currently_on_loan", (4, 6)),
        ("P3N", "weigh_ticket", "measured_weight_g", (7450, 7500)),
    ):
        outcomes[trial] = []
        for value in values:
            copy = deepcopy(cases[trial])
            copy["evidence"][key] = {field: value}
            checked = inspect(copy)
            outcomes[trial].append({"field": field, "value": value, "verdict": checked["verdict"]})
        if [item["verdict"] for item in outcomes[trial]] != ["PASS", "FAIL"]:
            raise ValueError("missing_evidence_not_dispositive")
    return outcomes


def prepare():
    cases = {case["id"]: case for case in load(FIXTURES / "cases.json")}
    expected = {row["id"]: row for row in load(FIXTURES / "expected.json")}
    reserve = token_cost("anthropic", MODEL, RESERVED_INPUT, MAX_OUTPUT)
    if tuple(cases) != ORDER or tuple(expected) != ORDER or len(ORDER) != LIMITS.calls or reserve * LIMITS.calls != LIMITS.usd:
        raise ValueError("invalid_trial_plan")
    rows = {}
    for trial, case in cases.items():
        started = time.perf_counter_ns()
        checked = inspect(case)
        elapsed = time.perf_counter_ns() - started
        answer = expected[trial]
        states = {key: value["state"] for key, value in checked["requirements"].items()}
        reference_states = {key: value["state"] for key, value in answer["requirements"].items()}
        if checked["verdict"] != answer["verdict"] or states != reference_states:
            raise ValueError(f"mechanical_oracle_disagreement_{trial}")
        rows[trial] = {**checked, "elapsed_ns": elapsed}
    snapshot = {
        "frozen_jst": capture.now(), "order": ORDER, "model": MODEL,
        "api_version": ANTHROPIC_VERSION, "effort": "medium", "thinking": "adaptive",
        "display": "summarized", "service_tier": "standard_only", "stream": True,
        "reservation_usd": str(LIMITS.usd), "unit_reservation_usd": str(reserve),
        "max_output_tokens": MAX_OUTPUT, "request_timeout_seconds": REQUEST_TIMEOUT,
        "run_timeout_seconds": LIMITS.seconds, "python": platform.python_version(), "os": platform.system(),
        "file_sha256": {p.relative_to(ROOT).as_posix(): digest(p) for p in frozen_files()},
        "input_sha256": {trial: input_hash(messages(case)) for trial, case in cases.items()},
        "machine": rows, "evidence_complement_checks": complement_checks(cases),
    }
    with FREEZE.open("x", encoding="utf-8", newline="\n") as file:
        file.write(pretty(snapshot) + "\n")
    print("Frozen 8 inputs, 24 oracle comparisons and 4 completion checks.", flush=True)


def validated_inputs(frozen):
    if tuple(frozen["order"]) != ORDER or frozen["reservation_usd"] != str(LIMITS.usd):
        raise ValueError("freeze_plan_mismatch")
    actual = {p.relative_to(ROOT).as_posix(): digest(p) for p in frozen_files()}
    if frozen["file_sha256"] != actual:
        raise ValueError("freeze_file_mismatch")
    cases = load(FIXTURES / "cases.json")
    inputs = {case["id"]: messages(case) for case in cases}
    if tuple(inputs) != ORDER or frozen["input_sha256"] != {
        trial: input_hash(data) for trial, data in inputs.items()
    }:
        raise ValueError("freeze_input_mismatch")
    return inputs


def execute():
    frozen = load(FREEZE)
    inputs = validated_inputs(frozen)
    OBSERVATIONS.mkdir(exist_ok=False)
    started = time.monotonic()
    started_jst = capture.now()
    client = PersonalApi("anthropic", LIMITS)
    completed = []
    failure = None
    for trial in ORDER:
        trial_started = time.monotonic()
        count_started = capture.now()
        calls_before = client.budget.calls
        count_wall_seconds = None

        def log_attempt(input_estimate, reserved_usd):
            nonlocal count_wall_seconds
            count_wall_seconds = time.monotonic() - trial_started
            capture.write_json(OBSERVATIONS / f"{trial}-attempt.json", {
                "trial": trial, "input_sha256": frozen["input_sha256"][trial], "messages": inputs[trial],
                "count_started_jst": count_started, "dispatch_jst": capture.now(),
                "input_estimate": input_estimate, "reservation_usd": str(reserved_usd),
            })

        try:
            observation, estimate = client.complete(
                MODEL, inputs[trial], MAX_OUTPUT, include_reasoning_summary=True,
                stream_parser=capture.capture_stream, before_dispatch=log_attempt,
            )
            observation.update(
                trial=trial, estimated_usd=str(estimate), count_and_setup_seconds=count_wall_seconds,
                attempt_wall_seconds=time.monotonic() - trial_started,
            )
            capture.write_json(OBSERVATIONS / f"{trial}-observation.json", observation)
            if observation["model"] != MODEL:
                raise ApiError("response_model_mismatch")
            if observation["tool_blocks"]:
                raise ApiError("unexpected_tools")
            completed.append(trial)
            print(trial, observation["stop_reason"], estimate, flush=True)
        except (ApiError, CredentialError, OSError) as exc:
            phase = "generation" if client.budget.calls != calls_before else "preflight"
            code = "observation_io_error" if isinstance(exc, OSError) else str(exc)
            failure = {"trial": trial, "phase": phase, "code": code}
            print(trial, phase, code, flush=True)
            break

    capture.write_json(OBSERVATIONS / "run.json", {
        "started_jst": started_jst, "finished_jst": capture.now(),
        "wall_seconds": time.monotonic() - started, "completed": completed, "failure": failure,
        "model_attempts": client.budget.calls, "estimated_usd_known_usage": str(client.budget.estimated),
        "estimated_usd_with_unsettled_reservation": str(client.budget.reserved), "unsettled": client.budget.unsettled,
    })
    return 0 if failure is None else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "run", "worker"))
    args = parser.parse_args()
    if args.action == "prepare":
        prepare()
        return 0
    if args.action == "worker":
        return execute()
    env = {key: value for key, value in os.environ.items() if key.upper() not in {"ANTHROPIC_API_KEY", "OPENAI_API_KEY"}}
    try:
        return subprocess.run(
            [sys.executable, "-E", "-s", "-B", "-m", __spec__.name, "worker"],
            env=env, timeout=LIMITS.seconds, check=False,
        ).returncode
    except subprocess.TimeoutExpired:
        parser.exit(1, "The B148 deadline was reached. Inspect the private attempt records.\n")


if __name__ == "__main__":
    raise SystemExit(main())
