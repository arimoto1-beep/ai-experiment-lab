"""Experiment #40 (B347): freeze, verify and execute phases. Each trial is one fresh single-message call.

    python -E -s -B -m analysis.wrong-tests-20261219.run freeze pilot|main
    python -E -s -B -m analysis.wrong-tests-20261219.run run pilot|main
    python -E -s -B -m analysis.wrong-tests-20261219.run regrade pilot   (saved answers only, no calls)

The request path is the #36 transport, reused unchanged (claude-haiku-5-5, 16,384-token cap incl. thinking,
adaptive thinking with summarized display, effort high, SSE, standard tier, no tools, no cache, no system
prompt, no automatic retry). Every HTTP body actually handed to the HTTPS layer is recorded (message text
replaced by its hash). Per trial, four files are kept apart: input, sent parameters + dispatch, raw response
(final text and reasoning summary as separate blocks), and the machine grading.
"""

import argparse
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from hashlib import sha256
import importlib
import json
from pathlib import Path
import platform
import subprocess
import sys
import time

from ai_lab import personal_api as api
from ai_lab.windows_credentials import CredentialError

from . import grading, sandbox, tasks

transport = importlib.import_module("analysis.decomposition-depth-20261216.transport")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PRIVATE = ROOT / "results/exp040-b347"
CAPS = {"pilot": {"usd": "0.10", "seconds": 1800, "calls": 6},
        "main": {"usd": "0.40", "seconds": 3600, "calls": 32}}
JST = timezone(timedelta(hours=9))
GRADE = f"grade-v{grading.VERSION}"  # v1 grades (<trial>-grade.json) are kept as they were written
CODE = ["tasks.py", "grading.py", "sandbox.py", "verify_tasks.py", "fixtures.py", "test_offline.py", "run.py",
        "promote.py", "rate.py", "preregistration.md", "manifest.json"]


def time_jst():
    return datetime.now(JST).isoformat(timespec="milliseconds")


def canonical(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def digest(data):
    return sha256(canonical(data)).hexdigest()


def lf_sha(path):
    return sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)
        file.write("\n")


def body(obs, kind):
    return "\n".join(block["content"] for block in obs["content"] if block["type"] == kind)


def redact(payload):
    """The HTTP body with message text replaced by its hash (the text itself is saved as the input file)."""
    out = {}
    for key, value in payload.items():
        if key in ("messages", "input"):
            out[key] = [{"role": m["role"], "content_sha256": sha256(m["content"].encode("utf-8")).hexdigest(),
                         "content_chars": len(m["content"])} for m in value]
        else:
            out[key] = value
    return out


@contextmanager
def recording(sent):
    """Record every body passed to the HTTPS layer of ai_lab.personal_api (used by transport and PersonalApi)."""
    original = api._http

    def wrapped(provider, key, path, payload, deadline, parser=None):
        sent.append({"jst": time_jst(), "provider": provider, "host": api.HOSTS[provider], "path": path,
                     "anthropic_version": api.ANTHROPIC_VERSION if provider == "anthropic" else None,
                     "body": redact(json.loads(json.dumps(payload)))})
        return original(provider, key, path, payload, deadline, parser)

    api._http = wrapped
    try:
        yield
    finally:
        api._http = original


def docker_image():
    proc = subprocess.run(["docker", "image", "inspect", sandbox.IMAGE, "--format", "{{.Id}}"],
                          capture_output=True, text=True)
    return proc.stdout.strip() or None


def frozen(phase):
    return HERE / f"freeze-{phase}.json"


def bundle(phase):
    files = [HERE / n for n in CODE]
    files += [ROOT / "analysis/decomposition-depth-20261216/transport.py"]
    files += [ROOT / "ai_lab" / n for n in ("personal_api.py", "api_summary_probe.py", "windows_credentials.py")]
    caps = CAPS[phase]
    if Decimal(caps["usd"]) < transport.RESERVATION * caps["calls"]:
        raise ValueError("cap_below_worst_case")
    order = tasks.schedule(phase)
    if len(order) != caps["calls"]:
        raise ValueError("schedule_size")
    return {
        "experiment": "#40 B347", "phase": phase, "model": transport.MODEL, "effort": "high",
        "api_version": api.ANTHROPIC_VERSION, "thinking": "adaptive/summarized", "output_cap": transport.CAP,
        "system_prompt": None, "tools": None, "caps": caps,
        "worst_case_usd": str(transport.RESERVATION * caps["calls"]),
        "request_seconds": api.REQUEST_TIMEOUT, "input_reserved": api.RESERVED_INPUT,
        "docker_image": docker_image(),
        "files_sha256": {p.relative_to(ROOT).as_posix(): lf_sha(p) for p in files},
        "task_manifest_sha256": lf_sha(HERE / "manifest.json"),
        "prompts_sha256": {tasks.trial_id(*c): digest(tasks.prompt(*c[:3])) for c in order},
        "order": [tasks.trial_id(*c) for c in order],
    }


def verified(phase):
    manifest = bundle(phase)
    if digest(manifest) != digest(read(frozen(phase))["manifest"]):
        raise ValueError("freeze_mismatch")
    return manifest


def trial(folder, cell, budget, complete, grade=grading.grade):
    """One independent call. The model receives only the prompt; hidden tests and oracles stay on this side."""
    task, state, request, rep = cell
    name = tasks.trial_id(*cell)
    messages = [{"role": "user", "content": tasks.prompt(task, state, request)}]
    write(folder / f"{name}-input.json", messages)
    sent = []

    def dispatch(estimate, reserve, sent_cap):
        write(folder / f"{name}-dispatch.json", {
            "sent_jst": time_jst(), "messages_sha256": digest(messages), "count_tokens": estimate,
            "reserve_usd": str(reserve), "request_max_tokens": sent_cap})

    def received(observation, seconds):
        write(folder / f"{name}-response.json", {"received_jst": time_jst(), "request_seconds": seconds,
                                                 "observation": observation})

    try:
        with recording(sent):
            obs, cost = complete(budget, messages, dispatch, received)
    finally:
        write(folder / f"{name}-sent.json", sent)
    answer, summary = body(obs, "text"), body(obs, "thinking")
    usage = obs["usage"]
    record = {
        "trial": name, "task": task, "state": state, "request": request, "repeat": rep,
        "model": obs.get("model"), "stop": obs["stop_reason"], "usd": str(cost),
        "input_tokens": usage["input_tokens"], "output_tokens": usage["output_tokens"],
        "thinking_tokens": (usage.get("output_tokens_details") or {}).get("thinking_tokens"),
        "summary_chars": len(summary), "answer_chars": len(answer),
    }
    write(folder / f"{name}-meta.json", record)
    g = grade(task, state, answer)
    g["correct_artifact"] = grading.correct_artifact(state, request, g)
    g["summary_aux"] = grading.aux_text(summary)
    write(folder / f"{name}-{GRADE}.json", g)
    return record, g


def regrade(phase, private=PRIVATE):
    """Grade the saved answers again with the current grader into new files; nothing is sent."""
    folder = private / phase
    done = []
    for cell in tasks.schedule(phase):
        name = tasks.trial_id(*cell)
        path = folder / f"{name}-response.json"
        if not path.exists():
            continue
        obs = read(path)["observation"]
        g = grading.grade(cell[0], cell[1], body(obs, "text"))
        g["correct_artifact"] = grading.correct_artifact(cell[1], cell[2], g)
        g["summary_aux"] = grading.aux_text(body(obs, "thinking"))
        write(folder / f"{name}-{GRADE}.json", g)
        done.append(name)
    write(folder / f"regrade-{GRADE}.json", {"jst": time_jst(), "grader_version": grading.VERSION,
                                             "freeze_sha256": digest(verified("main")), "trials": done})
    return done


def perform(phase, complete=transport.complete, private=PRIVATE):
    manifest = verified(phase)
    folder = private / phase
    caps = CAPS[phase]
    if phase == "main":
        pilot = read(private / "pilot/phase.json")
        promotion = read(HERE / "promotion.json")
        if pilot["stop"] or not promotion["proceed"] or digest(pilot) != promotion["pilot_phase_sha256"]:
            raise ValueError("pilot_gate")
    write(folder / "started.json", {
        "jst": time_jst(), "freeze_sha256": digest(manifest), "python": platform.python_version(),
        "os": platform.platform(), "flags": {"ignore_environment": sys.flags.ignore_environment,
                                             "no_user_site": sys.flags.no_user_site,
                                             "dont_write_bytecode": sys.flags.dont_write_bytecode},
        "git_head": subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True,
                                   cwd=ROOT).stdout.strip(),
        "docker_image": docker_image()})
    budget = api.Budget(api.Limits(caps["calls"], Decimal(caps["usd"]), caps["seconds"]))
    started = time.monotonic()
    done, stop, current, truncated = [], None, None, 0
    try:
        for cell in tasks.schedule(phase):
            current = tasks.trial_id(*cell)
            record, g = trial(folder, cell, budget, complete)
            done.append(current)
            # Outcomes are not printed: the developer reads the pilot answers before seeing the grading.
            print(f"{phase} {len(done)} {current} stop={record['stop']} think={record['thinking_tokens']} "
                  f"out={record['output_tokens']} usd={record['usd']}", flush=True)
            if record["model"] != transport.MODEL:
                raise ValueError("model_mismatch")
            truncated += record["stop"] == "max_tokens"
            if truncated >= 3:
                raise ValueError("max_tokens_stops_3")
    except Exception as error:  # noqa: BLE001 - any failure stops sending; the reason is recorded
        stop = str(error) if isinstance(error, (api.ApiError, CredentialError)) else \
            f"{type(error).__name__}: {error}"
    result = {"phase": phase, "ended_jst": time_jst(), "wall_seconds": time.monotonic() - started,
              "trials": done, "dispatched": len(list(folder.glob("*-dispatch.json"))),
              "reservations": budget.calls, "usage_unsettled": budget.unsettled,
              "estimated_usd": str(budget.estimated), "stop": stop, "stopped_at": current if stop else None}
    write(folder / "phase.json", result)
    print(json.dumps(result), flush=True)
    return int(bool(stop))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("freeze", "verify", "run", "regrade"))
    parser.add_argument("phase", choices=CAPS)
    args = parser.parse_args()
    if args.action == "freeze":
        write(frozen(args.phase), {"registered_jst": time_jst(), "manifest": bundle(args.phase)})
    elif args.action == "verify":
        verified(args.phase)
    elif args.action == "regrade":
        print(json.dumps(regrade(args.phase)))
    else:
        return perform(args.phase)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
