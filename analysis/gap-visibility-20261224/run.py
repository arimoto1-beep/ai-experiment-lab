"""#45 (B364): freeze and run every phase. One independent request per job, Claude Code on the subscription.

    python -E -s -B -X utf8 run.py freeze <phase>
    python -E -s -B -X utf8 run.py run <phase> [i/n]      i/n: only every n-th job from the i-th (up to 6 side by side)

Taken from #44's run.py (same transport, image, settings and stop rules); only the phases and job sources differ.
Raw records: results/exp045-b364/<phase>/ (outside Git); export.py copies the publishable part. A job that was
dispatched is never sent again; a rerun of a phase sends only the jobs that were never dispatched.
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

cli = importlib.import_module("analysis.unfounded-rejection-20261221.cli_transport")
PRIVATE = ROOT / "results/exp045-b364"
JST = timezone(timedelta(hours=9))
HAIKU, OPUS = (cli.MODEL, cli.EFFORT, True, cli.MAX_OUTPUT), ("claude-opus-5-5", "medium", False, 8192)
#        model settings, calls, USD equiv., seconds, files fixed before the phase
PHASES = {"check": (HAIKU, 1, "0.02", 600, []),
          "survey": (HAIKU, 126, "0.30", 1800, ["survey.py", "survey-plan.md"]),
          "surveyb": (HAIKU, 96, "0.30", 1800, ["survey.py", "survey-plan.md"]),
          "surveyc": (HAIKU, 72, "0.30", 1800, ["survey.py", "survey-plan.md"]),
          "survey2": (HAIKU, 196, "0.40", 1800, ["survey.py", "survey-plan.md"]),
          "survey3": (HAIKU, 84, "0.30", 1800, ["survey.py", "survey-plan.md"]),
          "detect": (HAIKU, 102, "0.40", 1800, ["items.py", "build.py", "checks.py"]),
          "evidence": (OPUS, 30, "2.60", 1800, ["items.py", "build.py", "checks.py"]),
          "review": (OPUS, 1, "0.60", 900, ["items.py", "build.py", "checks.py", "preregistration.md"]),
          "survey4": (HAIKU, 40, "0.30", 900, ["survey.py", "survey-plan.md"]),
          "detect2": (HAIKU, 132, "0.40", 1800, ["items.py", "build.py", "checks.py"]),
          "evidence2": (OPUS, 24, "2.20", 1800, ["items.py", "build.py", "checks.py"]),
          "review2": (OPUS, 1, "0.60", 900, ["items.py", "build.py", "checks.py", "preregistration.md"]),
          "detect3": (HAIKU, 40, "0.30", 900, ["items.py", "build.py", "checks.py"]),
          "evidence3": (OPUS, 8, "1.40", 900, ["items.py", "build.py", "checks.py"]),
          "pilot": (HAIKU, 30, "0.30", 1800, ["items.py", "build.py", "preregistration.md"]),
          "detect4": (HAIKU, 30, "0.30", 900, ["items.py", "build.py", "checks.py"]),
          "evidence4": (OPUS, 6, "1.40", 900, ["items.py", "build.py", "checks.py"]),
          "pilot2": (HAIKU, 12, "0.30", 1800, ["items.py", "build.py", "preregistration.md"]),
          "main": (HAIKU, 174, "0.80", 7200, ["items.py", "build.py", "reading.py", "preregistration.md"]),
          "rate": (OPUS, 25, "4.00", 3600, ["rate.py", "reading.py"])}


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


def jobs(phase):
    """{job id: the whole user message}, in sending order"""
    if phase == "check":
        return {"check": "「りんごが3個、みかんが2個あります。果物は全部で何個ですか。」に答えてください。"}
    if phase.startswith("survey"):
        import survey
        return survey.jobs(phase)
    if phase.startswith("rate"):
        import rate
        return rate.jobs(phase)
    if phase.startswith(("evidence", "detect", "review")):
        import checks
        return checks.jobs(phase)
    import build
    return build.jobs(phase)


def manifest(phase):
    (model, effort, summarized, cap), calls, usd, seconds, files = PHASES[phase]
    todo = jobs(phase)
    return {"experiment": "#45 B364", "phase": phase, "model": model, "effort": effort, "route": "claude-code-cli",
            "cli_image": cli.IMAGE, "argv": cli.args(model, effort, "<user message>"),
            "extra_body_thinking": cli.extra_body([], "summarized" if summarized else "omitted")["thinking"],
            "output_cap": cap, "caps": [calls, usd, seconds], "order": list(todo),
            "prompt_sha256": {k: sha256(v.encode()).hexdigest() for k, v in todo.items()},
            "files_sha256": {**{n: text_sha(HERE / n) for n in files + ["run.py"]},
                             "cli_transport.py (#42)": text_sha(cli.__file__)}}


def execute(phase, shard="1/1"):
    if phase != "check" and read(HERE / f"freeze-{phase}.json")["manifest"] != json.loads(json.dumps(manifest(phase))):
        raise SystemExit("freeze_mismatch")
    (model, effort, summarized, cap), calls, usd, seconds, _ = PHASES[phase]
    folder = PRIVATE / phase
    i, n = map(int, shard.split("/"))
    mine = dict(list(jobs(phase).items())[i - 1::n])
    todo = {k: v for k, v in mine.items() if not (folder / f"{k}-dispatch.json").exists()}
    name = "" if n == 1 else f"-s{i}of{n}"
    part = len(list(folder.glob(f"started{name}*.json"))) + 1
    suffix = name + ("" if part == 1 else f"-{part}")
    head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
    write(folder / f"started{suffix}.json", {"jst": now(), "git_head": head, "os": platform.platform(), "jobs": len(todo),
                                             "python": platform.python_version(), "shard": shard, "cli_image": cli.IMAGE})
    spent = sum((Decimal(read(folder / f"{k}-meta.json")["usd"]) for k in mine if (folder / f"{k}-meta.json").exists()), Decimal(0))
    budget = api.Budget(api.Limits(calls, Decimal(usd) / n - spent, seconds))   # each shard has its share of the cap
    begun, done, failed, stop, cut = time.monotonic(), [], [], None, 0
    for job, prompt in todo.items():
        messages, sent = [{"role": "user", "content": prompt}], []
        try:
            obs, cost = cli.complete_round(
                budget, messages,
                lambda *a: write(folder / f"{job}-dispatch.json", {"sent_jst": now()}),
                lambda o, s: write(folder / f"{job}-response.json",
                                   {"received_jst": now(), "request_seconds": s, "observation": o}),
                sent=sent, model=model, effort=effort, summarized=summarized, max_output=cap)
        except api.ApiError as error:   # kept, never resent; an unsettled reservation is charged in full
            failed.append({"job": job, "error": str(error), "jst": now()})
            if budget.unsettled:
                reserve = api.token_cost("anthropic", model, api.RESERVED_INPUT, cap)
                budget.settle(reserve, reserve)
            if str(error) not in ("transport_or_response_error", "request_timeout", "cli_turns_or_tools") or len(failed) >= 3:
                stop = str(error)
                break
            continue
        finally:
            write(folder / f"{job}-sent.json", sent)
        u = obs["usage"]
        meta = {"job": job, "model": obs["model"], "stop": obs["stop_reason"], "input_tokens": u["input_tokens"],
                "cache_creation_input_tokens": u.get("cache_creation_input_tokens"),
                "cache_read_input_tokens": u.get("cache_read_input_tokens"), "output_tokens": u["output_tokens"],
                "thinking_tokens": (u.get("output_tokens_details") or {}).get("thinking_tokens"), "usd": str(cost),
                "cli_cost_usd": obs["cli_result"]["total_cost_usd"], "api_ms": obs["cli_result"]["duration_api_ms"],
                "summary_chars": len(body(obs, "thinking")), "answer_chars": len(body(obs, "text"))}
        write(folder / f"{job}-meta.json", meta)
        done.append(job)
        print(len(done), len(todo), job, meta["stop"], meta["thinking_tokens"], meta["usd"], flush=True)
        cut += obs["stop_reason"] != "end_turn"
        if cut >= 2:
            stop = "two_incomplete_answers"
            break
    write(folder / f"phase{suffix}.json", {"phase": phase, "ended_jst": now(), "done": done, "failed": failed, "stop": stop,
                                           "wall_seconds": time.monotonic() - begun, "usd": str(budget.estimated)})
    return int(bool(stop))


if __name__ == "__main__":
    action, phase, *shard = sys.argv[1:]
    if action == "freeze":
        write(HERE / f"freeze-{phase}.json", {"registered_jst": now(), "manifest": manifest(phase)})
    elif action == "run":
        raise SystemExit(execute(phase, *shard))
