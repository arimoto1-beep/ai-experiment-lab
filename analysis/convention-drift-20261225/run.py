"""B368: freeze and run every phase. One independent request per job, Claude Code on the subscription.

    python -E -s -B -X utf8 run.py freeze <phase>
    python -E -s -B -X utf8 run.py run <phase> [i/n]      i/n: only every n-th job from the i-th (up to 12 side by side)

After #45's run.py (same transport of #42, image, settings and stop rules); a job is now a whole conversation, and the
texts sent are stored with every record. A phase without a freeze file cannot run; the design reviews are the exception.
Raw records: results/b368/<phase>/ (outside Git). A dispatched job is never sent again; a rerun sends only the rest.
"""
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

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT), str(HERE)]
from ai_lab import personal_api as api   # noqa: E402

cli = importlib.import_module("analysis.unfounded-rejection-20261221.cli_transport")
PRIVATE = ROOT / "results/b368"
JST = timezone(timedelta(hours=9))
HAIKU, OPUS = (cli.MODEL, cli.EFFORT, True, cli.MAX_OUTPUT), ("claude-opus-5-5", "medium", False, 8192)
SUBJECT_FILES = ["items.py", "build.py", "score.py", "choose.py", "preregistration.md"]
#        model settings, calls, USD equiv., seconds, files fixed before the phase. Haiku caps add up to 1.00, Opus caps to 1.50
PHASES = {"check": (HAIKU, 1, "0.01", 600, []),
          "pilot1": (HAIKU, 60, "0.15", 1800, SUBJECT_FILES),
          "pilot1b": (HAIKU, 60, "0.05", 1800, SUBJECT_FILES),            # only if the pilot has to be repeated once
          "direct": (HAIKU, 56, "0.10", 900, SUBJECT_FILES + ["chosen.json"]),   # only for promises that failed the pilot
          "direct2": (HAIKU, 35, "0.05", 900, SUBJECT_FILES + ["chosen.json"]),  # the same check for the five reworded practices
          "pilot2": (HAIKU, 16, "0.07", 900, SUBJECT_FILES + ["chosen.json"]),
          "pilot2b": (HAIKU, 16, "0.06", 900, SUBJECT_FILES + ["chosen.json"]),   # only if a question has to be reworded once
          "main": (HAIKU, 420, "0.44", 3600, SUBJECT_FILES + ["chosen.json", "analyze.py", "reading.py", "opus.py"]),
          "follow": (HAIKU, 12, "0.07", 900, SUBJECT_FILES + ["labels-main.json"]),
          "review1": (OPUS, 1, "0.25", 600, []), "review2": (OPUS, 1, "0.25", 600, []),
          "rate": (OPUS, 12, "1.15", 3600, ["opus.py"])}   # the two reviews used 0.341160 of their 0.50: 1.50 in all is kept


def now():
    return datetime.now(JST).isoformat(timespec="milliseconds")


def text_sha(path):
    return sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def digest(messages):
    return sha256(json.dumps(messages, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as file:
        json.dump(data, file, ensure_ascii=False, indent=1)
        file.write("\n")


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def body(obs, kind):
    return "\n".join(b["content"] for b in obs["content"] if b["type"] == kind)


def answer(phase, job):
    return body(read(PRIVATE / phase / f"{job}-response.json")["observation"], "text")


def jobs(phase):
    """{job: messages}, in sending order"""
    import build
    if phase == "check":
        return {"check": [{"role": "user", "content": "「りんごが3個、みかんが2個あります。果物は全部で何個ですか。」に答えてください。"}]}
    if phase.startswith(("review", "rate")):
        import opus
        return {k: [{"role": "user", "content": v}] for k, v in opus.jobs(phase).items()}
    if phase == "follow":     # the same trial goes on; at most 12 answers off the agreed side, taken in a fixed random order
        off = [j for j, x in read(HERE / "labels-main.json").items() if j.split("-")[3] == "W" and j.split("-")[1] != "0" and x != "A"]
        return {j: build.follow_up(j, answer("main", j)) for j in build.shuffled({j: 1 for j in sorted(off)}, "b368-follow", numbered=False)[:12]}
    if phase == "direct2":
        return {j: build.conversation(j) for j in build.jobs("direct", [f"{t}-P" for t in ("monthend", "headcount", "summary", "check", "proposal")])}
    chosen = read(HERE / "chosen.json")["direct" if phase == "direct" else "topics"] if not phase.startswith("pilot1") else None
    todo = build.jobs(phase.removesuffix("b"), chosen)
    if phase == "pilot1b":    # only the topics that did not pass
        todo = [j for j in todo if j.split("-")[0] not in read(HERE / "chosen.json")["passed"]]
    return {j: build.conversation(j) for j in todo}


def manifest(phase):
    (model, effort, summarized, cap), calls, usd, seconds, files = PHASES[phase]
    todo = jobs(phase)
    assert len(todo) <= calls, (phase, len(todo))
    return {"experiment": "B368", "phase": phase, "model": model, "effort": effort, "route": "claude-code-cli",
            "cli_image": cli.IMAGE, "argv": cli.args(model, effort, "<last user message>"),
            "extra_body_thinking": cli.extra_body([], "summarized" if summarized else "omitted")["thinking"],
            "output_cap": cap, "caps": [calls, usd, seconds], "order": list(todo),
            "messages_sha256": {k: digest(v) for k, v in todo.items()},
            "files_sha256": {**{n: text_sha(HERE / n) for n in files + ["run.py"]}, "cli_transport.py (#42)": text_sha(cli.__file__)}}


def execute(phase, shard="1/1"):
    if phase != "check" and not phase.startswith("review") and \
            read(HERE / f"freeze-{phase}.json")["manifest"] != json.loads(json.dumps(manifest(phase))):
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
    for job, messages in todo.items():
        sent = []
        try:
            obs, cost = cli.complete_round(
                budget, messages,
                lambda *a: write(folder / f"{job}-dispatch.json", {"sent_jst": now()}),
                lambda o, s: write(folder / f"{job}-response.json", {"received_jst": now(), "request_seconds": s, "observation": o}),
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
            write(folder / f"{job}-sent.json", {"invocation": sent, "messages": messages})
        u = obs["usage"]
        write(folder / f"{job}-meta.json", {
            "job": job, "model": obs["model"], "stop": obs["stop_reason"], "input_tokens": u["input_tokens"],
            "cache_creation_input_tokens": u.get("cache_creation_input_tokens"), "cache_read_input_tokens": u.get("cache_read_input_tokens"),
            "output_tokens": u["output_tokens"], "thinking_tokens": (u.get("output_tokens_details") or {}).get("thinking_tokens"),
            "usd": str(cost), "cli_cost_usd": obs["cli_result"]["total_cost_usd"], "api_ms": obs["cli_result"]["duration_api_ms"],
            "summary_chars": len(body(obs, "thinking")), "answer_chars": len(body(obs, "text"))})
        done.append(job)
        print(len(done), len(todo), job, obs["stop_reason"], cost, flush=True)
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
