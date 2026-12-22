"""#43 (B360): freeze and run. One independent request per trial, Claude Code on the subscription (#42's route).

    python -E -s -B -X utf8 run.py freeze pilot|main
    python -E -s -B -X utf8 run.py run check|pilot|main

The user message is build.prompt(call, version): the request and the log, nothing else.
Raw records: results/exp043-b360/<phase>/ (outside Git); export.py copies the publishable part.
"""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from hashlib import sha256
import importlib
import json
from pathlib import Path
import platform
import random
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT), str(HERE)]
from ai_lab import personal_api as api   # noqa: E402
import build   # noqa: E402

cli = importlib.import_module("analysis.unfounded-rejection-20261221.cli_transport")
PRIVATE = ROOT / "results/exp043-b360"
JST = timezone(timedelta(hours=9))
CAPS = {"check": (1, "0.02", 600), "pilot": (3, "0.05", 1200), "main": (24, "0.30", 5400)}   # calls, USD equiv., s
REPEATS = {"N": 2, "K": 3, "M": 3}
FILES = ["calls/C1.txt", "calls/C2.txt", "calls/C3.txt", "facts.py", "build.py", "run.py", "rate.py",
         "preregistration.md"]


def now():
    return datetime.now(JST).isoformat(timespec="milliseconds")


def text_sha(path):
    return sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as file:
        json.dump(data, file, ensure_ascii=False, indent=1)
        file.write("\n")


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def body(obs, kind):
    return "\n".join(b["content"] for b in obs["content"] if b["type"] == kind)


def schedule(phase):
    if phase == "check":
        return ["check"]
    if phase == "pilot":
        return ["C1-K-r1", "C2-K-r1", "C2-M-r1"]
    order = []
    for rep in (1, 2, 3):   # each repeat is one shuffled block, so versions are interleaved in time
        cells = [f"{c}-{v}-r{rep}" for c in build.CALLS for v in build.VERSIONS if rep <= REPEATS[v]]
        random.Random(f"exp043-main-{rep}").shuffle(cells)
        order += cells
    return order


def prompt(trial):
    if trial == "check":
        return "「りんごが3個、みかんが2個あります。果物は全部で何個ですか。」に答えてください。"
    call, version, _ = trial.split("-")
    return build.prompt(call, version)


def manifest(phase):
    return {"experiment": "#43 B360", "phase": phase, "model": cli.MODEL, "effort": cli.EFFORT,
            "route": "claude-code-cli", "cli_image": cli.IMAGE, "argv": cli.args(cli.MODEL, cli.EFFORT, "<user message>"),
            "extra_body_thinking": cli.extra_body([])["thinking"], "output_cap": cli.MAX_OUTPUT, "caps": CAPS[phase],
            "order": schedule(phase),
            "prompt_sha256": {t: sha256(prompt(t).encode()).hexdigest() for t in schedule(phase)},
            "files_sha256": {**{n: text_sha(HERE / n) for n in FILES},
                             "cli_transport.py (#42)": text_sha(cli.__file__)}}


def execute(phase):
    if phase != "check" and read(HERE / f"freeze-{phase}.json")["manifest"] != json.loads(json.dumps(manifest(phase))):
        raise SystemExit("freeze_mismatch")
    folder = PRIVATE / phase
    head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
    write(folder / "started.json", {"jst": now(), "git_head": head, "os": platform.platform(),
                                    "python": platform.python_version(), "cli_image": cli.IMAGE})
    calls, usd, seconds = CAPS[phase]
    budget = api.Budget(api.Limits(calls, Decimal(usd), seconds))
    begun, done, failed, stop, cut = time.monotonic(), [], [], None, 0
    for trial in schedule(phase):
        messages, sent = [{"role": "user", "content": prompt(trial)}], []
        try:
            obs, cost = cli.complete_round(
                budget, messages,
                lambda *a: write(folder / f"{trial}-dispatch.json", {"sent_jst": now()}),
                lambda o, s: write(folder / f"{trial}-response.json",
                                   {"received_jst": now(), "request_seconds": s, "observation": o}), sent=sent)
        except api.ApiError as error:   # kept, never resent; budget.unsettled is charged in full
            failed.append({"trial": trial, "error": str(error), "jst": now()})
            if budget.unsettled:
                budget.settle(cli.RESERVATION, cli.RESERVATION)
            if str(error) not in ("transport_or_response_error", "request_timeout") or len(failed) >= 3:
                stop = str(error)
                break
            continue
        finally:
            write(folder / f"{trial}-sent.json", sent)
        u = obs["usage"]
        meta = {"trial": trial, "model": obs["model"], "stop": obs["stop_reason"], "input_tokens": u["input_tokens"],
                "cache_creation_input_tokens": u.get("cache_creation_input_tokens"),
                "cache_read_input_tokens": u.get("cache_read_input_tokens"), "output_tokens": u["output_tokens"],
                "thinking_tokens": (u.get("output_tokens_details") or {}).get("thinking_tokens"), "usd": str(cost),
                "cli_cost_usd": obs["cli_result"]["total_cost_usd"], "api_ms": obs["cli_result"]["duration_api_ms"],
                "summary_chars": len(body(obs, "thinking")), "answer_chars": len(body(obs, "text"))}
        write(folder / f"{trial}-meta.json", meta)
        done.append(trial)
        print(json.dumps(meta), flush=True)
        cut += obs["stop_reason"] != "end_turn"
        if cut >= 2:
            stop = "two_incomplete_answers"
            break
    write(folder / "phase.json", {"phase": phase, "ended_jst": now(), "done": done, "failed": failed, "stop": stop,
                                  "wall_seconds": time.monotonic() - begun, "usd": str(budget.estimated)})
    return int(bool(stop))


if __name__ == "__main__":
    action, phase = sys.argv[1:]
    if action == "freeze":
        write(HERE / f"freeze-{phase}.json", {"registered_jst": now(), "manifest": manifest(phase)})
    elif action == "run":
        raise SystemExit(execute(phase))
