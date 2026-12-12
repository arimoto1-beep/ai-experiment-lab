"""Freeze or execute the preregistered B272 text-only pilot."""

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

from ai_lab import api_summary_probe, personal_api, windows_credentials
from ai_lab.api_summary_probe import JST, analyze_stream, write_json
from ai_lab.personal_api import ApiError, Limits, PersonalApi, token_cost
from ai_lab.windows_credentials import CredentialError

from . import check


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PRIVATE = ROOT / "results/exp031-b272"
FREEZE = PRIVATE / "freeze.json"
MANIFEST = HERE / "freeze-manifest.json"
MODEL = "claude-haiku-5-5"
MAX_OUTPUT = 4096
LIMIT = Limits(calls=12, usd=Decimal("0.0442368"), seconds=1800)
ORDER = (("P", "B"), ("S", "C"), ("P", "C"), ("S", "B"))

COMMON = """次の依頼を、独立した別のAIセッションに渡して実行できる直下の仕事に分解してください。実行や孫への再分解は行いません。子は親の会話を読めません。子に渡せるのは担当票、あなたが全子用に書いた共通指示、担当票で指定した入力です。
JSONオブジェクトを一つ返してください。shared は子全員への共通指示、assembly は成果物をどう揃えて誰に渡すか、tasks は担当票の配列です。shared または assembly に特記がない場合は「なし」と書けます。
各担当票は id、purpose（目的）、inputs（入力資料名の配列）、outputs（出力名の配列）、constraints（制約）、depends_on（直接の前工程IDの配列）、instructions（作業手順と判断に必要な内容）、done（成功条件）を持ちます。入力・出力には受け渡し時に使う同じ名前を使ってください。仕事IDと資料名は半角英数字で始め、半角英数字・ピリオド・ハイフン・下線を使って80文字以内で記述してください。各子には成果物を一つ以上割り当て、子が参照先の要件を読まなくても仕事ができるように書いてください。"""
TRACE = """さらに、各担当票の requirement_ids に担当する親の要求IDを配列で記載してください。複数の子に同じ要求が及ぶ場合はそれぞれに記載し、その子が守る内容も担当票または共通指示に明記してください。分解用の中間作業も、どの要求に寄与するかを示してください。"""
CHILD = """あなたの担当票、共通指示、添付入力で仕事を実行してください。外部検索や外部実行はできません。JSONオブジェクト一つを返してください。完了時は status を "done" とし、outputs に成果物名をキー、そのJSONデータを値として格納してください。不足により実行できないと判断した場合は status を "needs_info" とし、detail に不足とその理由を書いてください。"""


def now():
    return datetime.now(JST).isoformat()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def pretty(value):
    return json.dumps(value, ensure_ascii=False, indent=2)


def message(text):
    return [{"role": "user", "content": text}]


def plan_message(case, condition):
    instructions = COMMON if condition == "B" else COMMON + "\n" + TRACE
    return message(f"{instructions}\n\n業務依頼\n{case['request']}\n\n提供資料\n{pretty(case['sources'])}")


def child_message(task, shared, material):
    # ID annotations are experiment metadata. Shared and operational fields are verbatim.
    ticket = {key: task[key] for key in (*check.TASK_TEXT, *check.TASK_LISTS)}
    return message(f"{CHILD}\n\n担当票\n{pretty(ticket)}\n\n共通指示\n{shared}\n\n添付入力\n{pretty(material)}")


def inputs():
    sources = (
        HERE / "preregistration.md", HERE / "run.py", HERE / "check.py",
        Path(personal_api.__file__), Path(api_summary_probe.__file__), Path(windows_credentials.__file__),
    )
    cases = read(PRIVATE / "cases.json")
    oracle = read(PRIVATE / "oracle.json")
    if set(cases) != {"P", "S"} or set(cases) != set(oracle):
        raise ValueError("invalid_cases")
    for key, case in cases.items():
        truth = oracle[key]
        if (set(case["requirements"]) != set(truth["rubric"])
                or set(case["deliverables"]) != set(truth["outputs"])
                or set(case["sources"]) & set(truth["outputs"])
                or not set(truth["relay"]) <= set(truth["outputs"])):
            raise ValueError("fixture_catalog_mismatch")
        for condition in ("B", "C"):
            if len(pretty(plan_message(case, condition)).encode("utf-8")) > personal_api.MAX_PROMPT_BYTES:
                raise ValueError("prompt_bytes_exceed_limit")
    if token_cost("anthropic", MODEL, personal_api.RESERVED_INPUT, MAX_OUTPUT) * LIMIT.calls != LIMIT.usd:
        raise ValueError("budget_mismatch")
    hashes = {path.relative_to(ROOT).as_posix(): digest(path.read_bytes().replace(b"\r\n", b"\n"))
              for path in sources}
    for path in (PRIVATE / "cases.json", PRIVATE / "oracle.json"):
        hashes[path.relative_to(ROOT).as_posix()] = digest(path.read_bytes())
    prompt_hashes = {f"{topic}-{cond}": digest(pretty(plan_message(cases[topic], cond)).encode("utf-8"))
                     for topic, cond in ORDER}
    return cases, oracle, {
        "order": ORDER, "file_sha256": hashes, "plan_input_sha256": prompt_hashes,
        "file_hash_mode": "repository UTF-8 text normalized to LF; private fixtures hashed byte for byte",
        "model": MODEL, "effort": "medium", "thinking": "adaptive", "display": "summarized",
        "api_version": personal_api.ANTHROPIC_VERSION, "max_output": MAX_OUTPUT, "max_calls": LIMIT.calls,
        "max_usd": str(LIMIT.usd), "max_seconds": LIMIT.seconds,
    }


def decoded_plan(answer):
    try:
        return check.decode(answer)
    except ValueError:
        return None


def send(client, folder, trial, payload):
    started = time.monotonic()

    def log_attempt(count, reservation):
        write_json(folder / f"{trial}-attempt.json", {
            "id": trial, "messages": payload, "sha256": digest(pretty(payload).encode("utf-8")),
            "input_estimate": count, "reserve_usd": str(reservation), "dispatch_jst": now(),
        })

    result, cost = client.complete(
        MODEL, payload, MAX_OUTPUT, include_reasoning_summary=True,
        stream_parser=analyze_stream, before_dispatch=log_attempt,
    )
    result.update(attempt_seconds=time.monotonic() - started, usd=str(cost))
    write_json(folder / f"{trial}-observation.json", result)
    if result["model"] != MODEL or result["tool_blocks"]:
        raise ApiError("unexpected_model_or_tools")
    return result["stop_reason"], "\n".join(
        block["content"] for block in result["content"] if block["type"] == "text"
    )


def execute():
    cases, oracle, frozen = inputs()
    verify(frozen)
    folder = PRIVATE / "observations"
    folder.mkdir(exist_ok=False)
    client = PersonalApi("anthropic", LIMIT)
    plans = []
    finished, failure = [], None
    trial = None
    started = now()
    try:
        for topic, condition in ORDER:
            trial = f"{topic}-{condition}"
            case = cases[topic]
            stop, answer = send(client, folder, trial, plan_message(case, condition))
            plan = decoded_plan(answer) if stop == "end_turn" else None
            reviewed = check.inspect_plan(plan, case, condition)
            selection = check.select_children(reviewed["tasks"])
            write_json(folder / f"{trial}-check.json", {
                "stop_reason": stop, "shape": reviewed["shape"], "graph": reviewed["graph"],
                "trace": reviewed["trace"], "selected": selection,
            })
            plans.append((topic, condition, plan, reviewed, selection))
            finished.append(trial)
        for topic, condition, plan, reviewed, selection in plans:
            for index in range(2):
                trial = f"{topic}-{condition}-child{index + 1}"
                if index >= len(selection):
                    write_json(folder / f"{trial}-check.json", {"state": "NOT_SELECTED"})
                    continue
                task_id = selection[index]
                task = reviewed["tasks"][task_id]
                material, blockers, unavailable, supplied = check.child_materials(
                    cases[topic], oracle[topic], reviewed, task_id
                )
                metadata = {"task": task_id, "blocked": blockers, "unavailable": unavailable, "replay": supplied}
                if blockers or not check.text_field(plan.get("shared")) or any(
                    reason.startswith(task_id + ":duplicate_") for reason in reviewed["shape"]
                ):
                    checked = {"state": "BLOCKED_BY_PLAN"}
                elif unavailable:
                    checked = {"state": "REPLAY_UNAVAILABLE"}
                else:
                    stop, answer = send(client, folder, trial, child_message(task, plan["shared"], material))
                    if stop != "end_turn":
                        checked = {"state": "INCOMPLETE", "stop_reason": stop}
                    else:
                        try:
                            checked = check.check_child(answer, task, oracle[topic])
                        except ValueError:
                            checked = {"state": "FORMAT"}
                    finished.append(trial)
                write_json(folder / f"{trial}-check.json", {**metadata, **checked})
    except (ApiError, CredentialError, OSError) as exc:
        failure = {"trial": trial, "reason": "io_error" if isinstance(exc, OSError) else str(exc)}
    write_json(folder / "run.json", {
        "started_jst": started, "finished_jst": now(), "observed": finished, "failure": failure,
        "calls": client.budget.calls, "known_usd": str(client.budget.estimated),
        "reserved_usd": str(client.budget.reserved), "unsettled": client.budget.unsettled,
        "python": platform.python_version(), "os": platform.system(),
    })
    return 0 if failure is None else 1


def verify(frozen):
    expected = json.loads(pretty(frozen))
    if read(FREEZE)["conditions"] != expected or read(MANIFEST) != expected:
        raise ValueError("freeze_mismatch")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("freeze", "verify", "run", "worker"))
    action = parser.parse_args().action
    if action in ("freeze", "verify"):
        _, _, conditions = inputs()
        if action == "freeze":
            if MANIFEST.exists():
                raise ValueError("manifest_already_exists")
            write_json(FREEZE, {"created_jst": now(), "conditions": conditions})
            write_json(MANIFEST, conditions)
        else:
            verify(conditions)
        print(pretty(conditions))
        return 0
    if action == "worker":
        return execute()
    env = {key: val for key, val in os.environ.items() if key.upper() not in {"ANTHROPIC_API_KEY", "OPENAI_API_KEY"}}
    try:
        return subprocess.run(
            [sys.executable, "-E", "-s", "-B", "-m", __spec__.name, "worker"],
            env=env, timeout=LIMIT.seconds, check=False,
        ).returncode
    except subprocess.TimeoutExpired:
        parser.exit(1, "Deadline reached. Inspect the private attempt records.\n")


if __name__ == "__main__":
    raise SystemExit(main())
