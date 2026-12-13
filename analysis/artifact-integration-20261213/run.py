"""Freeze, verify, and run the two pre-registered phases without retries."""

import argparse
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import platform
import time

from ai_lab import api_summary_probe, personal_api as api
from ai_lab.windows_credentials import CredentialError

from . import cases, grading


HERE, ROOT = cases.HERE, cases.ROOT
PRIVATE = ROOT / "results/exp033-b273"
GOLD = PRIVATE / "expected.json"
MANIFEST = HERE / "freeze-manifest.json"
MODEL = "claude-haiku-5-5"
CAP = 4096
BUDGET = Decimal("0.041")
SECONDS = {"pilot": 480, "main": 1320}
JST = timezone(timedelta(hours=9))


def now():
    return datetime.now(JST).isoformat(timespec="milliseconds")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(data):
    return sha(grading.parser.canonical(data).encode("utf-8"))


def catalog():
    gold = read(GOLD)
    bundle = {}
    for phase, trials in cases.SCHEDULE.items():
        bundle[phase] = []
        for trial, topic, variant in trials:
            spec, files = cases.fixtures(topic, variant)
            text = cases.messages(spec, files)
            expected = gold[f"{topic}-{variant}"]
            if not grading.matches(expected, grading.external_reference(spec, files, topic)):
                raise ValueError(f"reference_mismatch_{trial}")
            if len(json.dumps(text, ensure_ascii=False).encode()) > api.MAX_PROMPT_BYTES:
                raise ValueError(f"prompt_byte_limit_{trial}")
            bundle[phase].append((trial, topic, variant, spec, files, text, expected))
    return bundle


def freeze_data(bundle):
    local = ("cases.py", "grading.py", "run.py", "test_offline.py", "preregistration.md")
    dependencies = ("ai_lab/personal_api.py", "ai_lab/api_summary_probe.py",
                    "analysis/task-decomposition-20261212/check.py")
    files = [HERE / name for name in local] + [ROOT / name for name in dependencies]
    legacy = cases.LEGACY / "challenge.json"
    legacy_hash = cases.digest_bytes(legacy)
    old_manifest = read(ROOT / "analysis/task-decomposition-main-20261212/freeze-manifest.json")
    legacy_name = legacy.relative_to(ROOT).as_posix()
    if legacy_hash != old_manifest["file_sha256"][legacy_name]:
        raise ValueError("legacy_fixture_hash")
    reserve = api.token_cost("anthropic", MODEL, api.RESERVED_INPUT, CAP)
    if sum(len(rows) for rows in bundle.values()) * reserve > BUDGET:
        raise ValueError("reservation_limit")
    return {
        "registered_jst": read(MANIFEST)["registered_jst"] if MANIFEST.exists() else now(),
        "model": MODEL, "effort": "medium", "api_version": api.ANTHROPIC_VERSION,
        "thinking": {"type": "adaptive", "display": "summarized"},
        "max_output": CAP, "max_input_estimate": api.MAX_INPUT_ESTIMATE,
        "http_timeout_s": api.REQUEST_TIMEOUT, "phase_seconds": SECONDS,
        "budget_usd": str(BUDGET), "reservation_per_call_usd": str(reserve),
        "files_sha256": {path.relative_to(ROOT).as_posix(): sha(path.read_bytes().replace(b"\r\n", b"\n"))
                         for path in files},
        "legacy_fixture_sha256": legacy_hash,
        "answer_key_sha256": digest(read(GOLD)),
        "schedule": {
            phase: [{"id": trial, "topic": topic, "variant": variant,
                     "spec_and_files_sha256": digest((spec["rule"], files)),
                     "messages_sha256": digest(text), "expected_sha256": digest(expected)}
                    for trial, topic, variant, spec, files, text, expected in rows]
            for phase, rows in bundle.items()
        },
    }


def verified():
    bundle = catalog()
    if freeze_data(bundle) != read(MANIFEST):
        raise ValueError("freeze_mismatch")
    return bundle


def text_block(observation, kind="text"):
    return "\n".join(row["content"] for row in observation["content"] if row["type"] == kind)


def received(result):
    if result.get("model") != MODEL:
        raise api.ApiError("model_mismatch")
    if result.get("tool_blocks") != 0:
        raise api.ApiError("unexpected_tool_block")
    return result


def execute(phase):
    bundle = verified()
    folder = PRIVATE / phase
    prior = Decimal("0")
    if phase == "main":
        pilot = read(PRIVATE / "pilot/phase.json")
        if pilot["stop"] or pilot["received_and_scored"] != len(bundle["pilot"]):
            raise ValueError("pilot_technical_gate")
        prior = Decimal(pilot["estimated_usd"])
    start = time.monotonic()
    started = now()
    write(folder / "started.json", {"started_jst": started, "manifest_sha256": digest(read(MANIFEST)),
                                   "python": platform.python_version(), "platform": platform.system()})
    client = api.PersonalApi("anthropic", api.Limits(len(bundle[phase]), BUDGET - prior, SECONDS[phase]))
    stop, completed, stopped_at = None, 0, None
    for trial, topic, variant, spec, files, payload, expected in bundle[phase]:
        launched = False
        attempted = now()

        def dispatch(estimate, reservation):
            nonlocal launched
            write(folder / f"{trial}-dispatch.json", {
                "dispatch_jst": now(), "input_estimate": estimate, "reservation_usd": str(reservation),
                "messages_sha256": digest(payload),
            })
            launched = True

        try:
            obs, cost = client.complete(MODEL, payload, CAP, include_reasoning_summary=True,
                                        stream_parser=api_summary_probe.analyze_stream, before_dispatch=dispatch)
            write(folder / f"{trial}-response.json", {"observation": obs, "cost_usd": str(cost),
                                                      "received_jst": now(), "attempted_jst": attempted})
            received(obs)
            scored = grading.evaluate(text_block(obs), obs["stop_reason"], spec, files, topic, variant, expected)
            write(folder / f"{trial}-score.json", scored)
            completed += 1
            print(f"{trial}: received and scored", flush=True)
        except (api.ApiError, CredentialError, OSError, ValueError) as error:
            stop = str(error) if isinstance(error, (api.ApiError, CredentialError)) else type(error).__name__
            stopped_at = trial
            write(folder / f"{trial}-error.json", {"error": stop, "generation_dispatched": launched,
                                                   "attempted_jst": attempted, "ended_jst": now()})
            break
    budget = client.budget
    record = {"phase": phase, "started_jst": started, "ended_jst": now(),
              "wall_seconds": round(time.monotonic() - start, 3),
              "generation_reservations": budget.calls, "usage_unsettled": budget.unsettled,
              "estimated_usd": str(budget.estimated), "received_and_scored": completed,
              "stop": stop, "stopped_at": stopped_at}
    write(folder / "phase.json", record)
    print(json.dumps(record), flush=True)
    return int(stop is not None)


def main():
    command = argparse.ArgumentParser()
    command.add_argument("phase", choices=("freeze", "verify", "pilot", "main"))
    phase = command.parse_args().phase
    if phase == "freeze":
        write(MANIFEST, freeze_data(catalog()))
    elif phase == "verify":
        verified()
        print("freeze verified")
    else:
        return execute(phase)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
