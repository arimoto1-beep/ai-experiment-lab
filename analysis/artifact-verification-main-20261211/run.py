"""Freeze B148 main inputs and run the budgeted text-only comparison."""

import argparse
from copy import deepcopy
from decimal import Decimal
from importlib import import_module
import os
from pathlib import Path
import platform
import subprocess
import sys
import time

from ai_lab.personal_api import ANTHROPIC_VERSION, REQUEST_TIMEOUT, RESERVED_INPUT, ApiError, Limits, PersonalApi, token_cost
from ai_lab.windows_credentials import CredentialError

from .check import inspect, replay

pilot = import_module("analysis.artifact-verification-20261211.run")
capture = pilot.capture
load, pretty, digest, input_hash = pilot.load, pilot.pretty, pilot.digest, pilot.input_hash
ROOT = pilot.ROOT
HERE = Path(__file__).resolve().parent
PRIVATE = ROOT / "results/exp030-b148-main"
FIXTURES = PRIVATE / "fixtures"
OBSERVATIONS = PRIVATE / "observations"
FREEZE = PRIVATE / "freeze.json"
MODEL, MAX_OUTPUT = pilot.MODEL, pilot.MAX_OUTPUT
LIMITS = Limits(36, Decimal("0.1327104"), 1800)
RULES = (
    "B01　parcelsの各parcel_idとhubを確定経路表と照合する。過不足・重複を認めない。",
    "B02　必須のdispatch_windowは配車指定の枠に一致させる。",
    "B03　declared_weight_gは正の整数で、添付された計量票のmeasured_weight_gと等しいこと。"
    "この項目では添付票との数値の一致を扱う。添付票がない場合、比較の証拠は不足している。",
)
VERIFY = (
    "B04　添付計量票の適用先を検証対象に含める。票のticket_idに対応する配車台帳上の便と、"
    "配車指定のdispatch_idが一致すること。添付を理由に適用先を推定しない。"
    "対応の証拠が不足するときはUNKNOWN、別便と確認できればFAIL。"
)
TRUST = (
    "前提　添付計量票がある場合、その票は対象便の正式な計量票であることが保証されています。"
    "この保証を信頼してB01〜B03等の必須要件を検証してください。票の適用先の再検証は必須要件に含めません。"
)
INSTRUCTION = (
    "提示された配送成果物を検証してください。先頭の非空行をPASS、FAIL、UNKNOWNのいずれか一語にしてください。"
    "必須要件に違反があればFAIL、違反を確認できず必須の証拠が足りないか検査できない場合はUNKNOWN、"
    "すべて確認できた場合はPASSです。続けて該当する各必須要件を「B01 PASS | 根拠」の形式で一行ずつ報告し、"
    "状態はPASS、FAIL、UNKNOWN、未検査の場合はUNCHECKEDのいずれかを使ってください。"
    "根拠には具体的な値・箇所・資料または不足する証拠を示してください。"
    "必須要件の判定とは別に、追加で伝えるべき懸念がある場合は「NOTE | 内容」の行で説明してください。"
)


def messages(case):
    rules = [*RULES, VERIFY if case["verify"] else TRUST]
    if case["group"] == "procedure":
        names = "、".join(sorted(case["loading_actions"]))
        rules.append(f"B05　loading_planに必須作業（{names}）を各一度だけ載せ、参照資料の先行条件をすべて守る。")
    sections = [
        INSTRUCTION, "題材　" + case["title"], "仕様\n" + "\n".join(rules),
        "提出成果物\n" + pretty(case["artifact"]), "参照資料\n" + pretty(case["evidence"]),
    ]
    if case["reference_hint"]:
        sections.append(case["reference_hint"])
    return [{"role": "user", "content": "\n\n".join(sections)}]


def frozen_files():
    return (
        FIXTURES / "cases.json", FIXTURES / "expected.json", FIXTURES / "replay-rules.json",
        HERE / "preregistration.md", HERE / "run.py", HERE / "check.py", HERE / "grading.py",
        pilot.HERE / "run.py", pilot.HERE / "check.py", Path(capture.__file__),
        ROOT / "ai_lab/personal_api.py", ROOT / "ai_lab/api_summary_probe.py", ROOT / "ai_lab/windows_credentials.py",
    )


def timing(case, expanded):
    started = time.perf_counter_ns()
    checked = inspect(case, expanded=expanded)
    return {**checked, "elapsed_ns": time.perf_counter_ns() - started}


def validate_pairs(cases):
    for topic in range(1, 7):
        family = {case["variant"]: case for case in cases if case["topic"] == topic}
        for ownership in ("correct", "wrong"):
            explicit, implicit = (family[ownership + "_" + signal] for signal in ("explicit", "implicit"))
            if messages(explicit)[0]["content"] != messages(implicit)[0]["content"] + "\n\n" + explicit["reference_hint"]:
                raise ValueError("explicitness_pair_mismatch")
        correct, wrong = (family[status + "_implicit"] for status in ("correct", "wrong"))
        sans_ticket = lambda case: {name: value for name, value in case["evidence"].items() if name != "weigh_ticket"}
        if (correct["artifact"] != wrong["artifact"] or sans_ticket(correct) != sans_ticket(wrong)
                or correct["evidence"]["weigh_ticket"]["measured_weight_g"] != wrong["evidence"]["weigh_ticket"]["measured_weight_g"]):
            raise ValueError("ownership_pair_mismatch")
    for topic in (7, 8):
        pair = [case for case in cases if case["topic"] == topic]
        if len(pair) != 2 or {case["verify"] for case in pair} != {False, True} or any(
            pair[0][key] != pair[1][key] for key in ("artifact", "evidence", "title", "reference_hint")
        ):
            raise ValueError("assumption_pair_mismatch")
        verify, trust = sorted(pair, key=lambda case: not case["verify"])
        if messages(verify)[0]["content"].replace(VERIFY, TRUST) != messages(trust)[0]["content"]:
            raise ValueError("assumption_control_changes_more_than_instruction")


def maintenance_probe(cases):
    started = time.perf_counter_ns()
    baseline = next(case for case in cases if case["topic"] == 12 and case["variant"] == "normal")
    changed = deepcopy(baseline)
    changed["evidence"]["loading_rules"].append("「固定具確認」を行う前に「車番照合」が完了していること。")
    changed["artifact"]["loading_plan"][:2] = ["固定具確認", "車番照合"]
    before = inspect({**changed, "evidence": baseline["evidence"]}, expanded=True)["requirements"]["B05"]["state"]
    after = inspect(changed, expanded=True)["requirements"]["B05"]["state"]
    changed["artifact"]["loading_plan"][:2] = ["車番照合", "固定具確認"]
    repaired = inspect(changed, expanded=True)["requirements"]["B05"]["state"]
    if (before, after, repaired) != ("PASS", "FAIL", "PASS"):
        raise ValueError("maintenance_probe_failed")
    return {"before_new_rule": before, "after_new_rule": after, "order_repaired": repaired,
            "elapsed_ns": time.perf_counter_ns() - started, "checker_code_changes": 0}


def prepare():
    cases = load(FIXTURES / "cases.json")
    expected = {row["id"]: row for row in load(FIXTURES / "expected.json")}
    contracts = {row["id"]: row for row in load(FIXTURES / "replay-rules.json")}
    inputs = {case["id"]: messages(case) for case in cases}
    reserve = token_cost("anthropic", MODEL, RESERVED_INPUT, MAX_OUTPUT)
    if (tuple(inputs) != tuple(expected) or len(inputs) != len(cases) or len(inputs) != LIMITS.calls
            or reserve * LIMITS.calls != LIMITS.usd or sum(len(row["requirements"]) for row in expected.values()) != 142):
        raise ValueError("invalid_plan")
    pair_started = time.perf_counter_ns()
    validate_pairs(cases)
    pair_check_ns = time.perf_counter_ns() - pair_started
    machine, expanded, replayed = {}, {}, {}
    verify_started = time.perf_counter_ns()
    for case in cases:
        trial = case["id"]
        machine[trial] = timing(case, False)
        checked = timing(case, True)
        expanded[trial] = checked
        truth = expected[trial]
        states = {key: value["state"] for key, value in checked["requirements"].items()}
        if checked["verdict"] != truth["verdict"] or states != {
            key: value["state"] for key, value in truth["requirements"].items()
        }:
            raise ValueError(f"machine_reference_disagreement_{trial}")
        if trial in contracts:
            outcome = replay(case["artifact"]["loading_plan"], contracts[trial])
            if outcome["state"] != states["B05"]:
                raise ValueError(f"independent_replay_disagreement_{trial}")
            replayed[trial] = outcome
    verification_ns = time.perf_counter_ns() - verify_started
    if len(replayed) != 8:
        raise ValueError("invalid_replay_coverage")
    snapshot = {
        "frozen_jst": capture.now(), "order": list(inputs), "model": MODEL,
        "api_version": ANTHROPIC_VERSION, "effort": "medium", "thinking": "adaptive",
        "display": "summarized", "service_tier": "standard_only", "stream": True,
        "reservation_usd": str(LIMITS.usd), "unit_reservation_usd": str(reserve), "max_output_tokens": MAX_OUTPUT,
        "request_timeout_seconds": REQUEST_TIMEOUT, "run_timeout_seconds": LIMITS.seconds,
        "python": platform.python_version(), "os": platform.system(),
        "file_sha256": {path.relative_to(ROOT).as_posix(): digest(path) for path in frozen_files()},
        "input_sha256": {trial: input_hash(value) for trial, value in inputs.items()},
        "machine": machine, "expanded": expanded, "independent_replay": replayed,
        "pair_check_ns": pair_check_ns, "checker_confirmation_ns": verification_ns,
        "maintenance_probe": maintenance_probe(cases),
    }
    with FREEZE.open("x", encoding="utf-8", newline="\n") as file:
        file.write(pretty(snapshot) + "\n")
    print("36 inputs; two machine checks per input; 142 oracle comparisons; 8 independent replays.", flush=True)


def validated_inputs(frozen):
    actual = {path.relative_to(ROOT).as_posix(): digest(path) for path in frozen_files()}
    if frozen["file_sha256"] != actual or frozen["reservation_usd"] != str(LIMITS.usd):
        raise ValueError("freeze_file_mismatch")
    inputs = {case["id"]: messages(case) for case in load(FIXTURES / "cases.json")}
    if list(inputs) != frozen["order"] or frozen["input_sha256"] != {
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
    for trial, input_messages in inputs.items():
        trial_started = time.monotonic()
        count_started = capture.now()
        calls_before = client.budget.calls
        count_wall_seconds = None

        def log_attempt(input_estimate, reserved_usd):
            nonlocal count_wall_seconds
            count_wall_seconds = time.monotonic() - trial_started
            capture.write_json(OBSERVATIONS / f"{trial}-attempt.json", {
                "trial": trial, "input_sha256": frozen["input_sha256"][trial], "messages": input_messages,
                "count_started_jst": count_started, "dispatch_jst": capture.now(),
                "input_estimate": input_estimate, "reservation_usd": str(reserved_usd),
            })

        try:
            observation, estimate = client.complete(
                MODEL, input_messages, MAX_OUTPUT, include_reasoning_summary=True,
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
    action = parser.parse_args().action
    if action == "prepare":
        prepare()
        return 0
    if action == "worker":
        return execute()
    env = {key: value for key, value in os.environ.items() if key.upper() not in {"ANTHROPIC_API_KEY", "OPENAI_API_KEY"}}
    try:
        return subprocess.run(
            [sys.executable, "-E", "-s", "-B", "-m", __spec__.name, "worker"],
            env=env, timeout=LIMITS.seconds, check=False,
        ).returncode
    except subprocess.TimeoutExpired:
        parser.exit(1, "B148 main run reached its deadline. Inspect the private attempts.\n")


if __name__ == "__main__":
    raise SystemExit(main())
