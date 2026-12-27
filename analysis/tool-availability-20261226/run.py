"""B200: freeze and run every phase. One independent request per job, Claude Code on the subscription, no other route.

    python -E -s -B -X utf8 run.py freeze <phase>
    python -E -s -B -X utf8 run.py run <phase> [i/n]      i/n: only every n-th job from the i-th (up to 6 side by side)

After #46's run.py. Changed: tool definitions, replies that end at a call, the follow-up with a fixed result, and one cap for all pilot
phases together (119 calls, 0.15 USD equivalent), read from the records before every call. Nothing is ever executed for a call.
Raw records: results/b200/<phase>/ (outside Git). A dispatched job is never sent again; a rerun sends only the rest.
"""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import platform
import subprocess
import sys
import time

import cli_tools
from cli_tools import ROOT, cli
from ai_lab import personal_api as api   # noqa: E402  prices only
import design                             # noqa: E402
from tools import TOOLS, result           # noqa: E402

HERE = Path(__file__).resolve().parent
PRIVATE = ROOT / "results/b200"
JST = timezone(timedelta(hours=9))
SHARDS = 6
SUBJECT_FILES = ["tools.py", "design.py", "score_tools.py", "cli_tools.py", "main_trial.py", "rate.py", "run.py", "preregistration.md"]   # the pilot: pilot.py in place of main_trial.py and rate.py
PILOT = ("check", "check-follow", "pilot", "pilot-notice", "pilot-need", "pilot-follow")
CAPS = {"pilot": (PILOT, 119, Decimal("0.15")),
        "main": (("main",), 296, Decimal("0.30")), "main-follow": (("main-follow",), 200, Decimal("0.15"))}     # approved on 2026-12-26 after the pilot
RESERVE = api.token_cost("anthropic", cli.MODEL, api.RESERVED_INPUT, cli.MAX_OUTPUT)
STOP = ("cli_auth_error", "cli_subscription_limit", "cli_error", "model_mismatch", "cap")


def now():
    return datetime.now(JST).isoformat(timespec="milliseconds")


def text_sha(path):
    return sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def digest(x):
    return sha256(json.dumps(x, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as file:
        json.dump(data, file, ensure_ascii=False, indent=1)
        file.write("\n")


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def reply(phase, job):
    """{"text", "thinking", "calls", "blocks"} of a recorded reply"""
    blocks = read(PRIVATE / phase / f"{job}-response.json")["blocks"]
    join = lambda kind, key: "\n".join(b[key] for b in blocks if b["type"] == kind and b[key])
    return {"text": join("text", "text"), "thinking": join("thinking", "thinking"), "calls": [b for b in blocks if b["type"] == "tool_use"], "blocks": blocks}


def recorded(phase):
    return [p.name[:-len("-response.json")] for p in sorted((PRIVATE / phase).glob("*-response.json"))]


def followed(phase, job):
    """the same conversation, the reply as it came, and the fixed result of every call"""
    sent, blocks = read(PRIVATE / phase / f"{job}-sent.json"), reply(phase, job)["blocks"]
    results = [{"type": "tool_result", "tool_use_id": b["id"], "content": result(b["name"], b["input"])} for b in blocks if b["type"] == "tool_use"]
    return sent["messages"] + [{"role": "assistant", "content": blocks}, {"role": "user", "content": results}], sent["tools"], sent["messages"][-1]["content"]


def jobs(phase):
    """{job: (messages, tools, the CLI's own prompt argument)}, in sending order"""
    if phase == "check":       # connection only, none of the materials
        ask = lambda q: ([{"role": "user", "content": q}], [TOOLS["date"]], q)
        return {"nocall": ask("「りんごが3個、みかんが2個あります。果物は全部で何個ですか。」に答えてください。"),
                "call": ask("2044年2月の日数と、最後の日の曜日を、計算の機能で確かめて教えてください。")}
    if phase.endswith("-follow"):
        source = {"check-follow": ("check",), "pilot-follow": ("pilot", "pilot-notice", "pilot-need"), "main-follow": ("main",)}[phase]
        return {j: followed(p, j) for p in source for j in recorded(p) if reply(p, j)["calls"]}
    if phase in ("pilot", "main"):
        names = design.jobs(phase)
    elif phase == "pilot-notice":                      # only if "notice" failed its rule and its texts were changed once
        names = [j.replace("-r", "-s") for j in design.jobs("pilot") if j.startswith("notice") and j.split("-")[3] == "N"]
    elif phase == "pilot-need":                        # only for topics whose tool was not called when it was needed
        failed = read(HERE / "pilot-need-topics.json")
        names = [j.replace("-r", "-s") for j in design.jobs("pilot") if j.split("-")[0] in failed and j.split("-")[4] in "TD"]
    else:
        raise SystemExit("no such phase")
    return {j: (design.conversation(j), design.tools(j), None) for j in names}


def used(group):
    phases, _, _ = CAPS[group]
    calls = sum(len(list((PRIVATE / p).glob("*-dispatch.json"))) for p in phases)
    usd = sum((Decimal(read(f)["usd"]) for p in phases for f in (PRIVATE / p).glob("*-meta.json")), Decimal(0))
    lost = sum(1 for p in phases for f in (PRIVATE / p).glob("*-failed.json"))
    return calls, usd + lost * RESERVE       # a failed call with unknown usage is charged at the reservation


def group_of(phase):
    return next(g for g, (phases, _, _) in CAPS.items() if phase in phases)


def manifest(phase):
    todo, group = jobs(phase), group_of(phase)
    assert len(todo) <= CAPS[group][1], len(todo)
    return {"experiment": "B200", "phase": phase, "model": cli.MODEL, "effort": cli.EFFORT, "route": "claude-code-cli, subscription", "cli_image": cli.IMAGE,
            "argv": cli.args(cli.MODEL, cli.EFFORT, "<last user message>"), "extra_body": {**cli.extra_body(["<conversation>"]), "tools": ["<tools of the job, left out if none>"]},
            "output_cap": cli.MAX_OUTPUT, "caps": {"phases": CAPS[group][0], "calls": CAPS[group][1], "usd": str(CAPS[group][2])}, "order": list(todo),
            "sha256": {j: {"messages": digest(m), "tools": digest(t)} for j, (m, t, _) in todo.items()},
            "files_sha256": {**{n: text_sha(HERE / n) for n in SUBJECT_FILES}, "cli_transport.py (#42)": text_sha(cli.__file__),
                             **{f"{n} (#46)": text_sha(HERE.parent / "convention-drift-20261225" / n) for n in ("build.py", "items.py", "score.py")}}}


def execute(phase, shard="1/1"):
    if read(HERE / f"freeze-{phase}.json")["manifest"] != json.loads(json.dumps(manifest(phase))):
        raise SystemExit("freeze_mismatch")
    group = group_of(phase)
    folder, (i, n) = PRIVATE / phase, map(int, shard.split("/"))
    assert n <= SHARDS
    todo = {k: v for k, v in list(jobs(phase).items())[i - 1::n] if not (folder / f"{k}-dispatch.json").exists()}
    tag = f"-s{i}of{n}-{len(list(folder.glob(f'started-s{i}of{n}-*.json'))) + 1}"
    head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
    write(folder / f"started{tag}.json", {"jst": now(), "git_head": head, "os": platform.platform(), "python": platform.python_version(), "jobs": len(todo), "cli_image": cli.IMAGE})
    done, stop, begun = [], None, time.monotonic()
    for job, (messages, tools, last) in todo.items():
        calls, usd = used(group)
        cut = sum(1 for f in folder.glob("*-failed.json") if read(f)["error"] == "incomplete")
        broken = sum(1 for f in folder.glob("*-failed.json") if read(f)["error"] != "incomplete")
        if calls + n > CAPS[group][1] or usd + n * RESERVE > CAPS[group][2] or cut >= 2 or broken >= 3 or (folder / "stop.json").exists():
            stop = "cap_or_stop_rule"
            break
        write(folder / f"{job}-dispatch.json", {"sent_jst": now()})
        write(folder / f"{job}-sent.json", {"messages": messages, "tools": tools, "sha256": {"messages": digest(messages), "tools": digest(tools)}})
        run = cli_tools.ask(messages, tools, last_text=last)
        p, res = run["parsed"], run["parsed"]["result"] or {}
        write(folder / f"{job}-response.json", {"received_jst": now(), "request_seconds": run["seconds"], "model": p["model"], "stop_reason": p["stop_reason"], "usage": p["usage"],
                                                "blocks": run["blocks"], "ended_at_call": run["ended_at_call"], "returncode": run["returncode"], "stderr_tail": run["stderr"][-500:],
                                                "cli_result": {k: res.get(k) for k in ("subtype", "is_error", "total_cost_usd", "num_turns", "duration_ms", "duration_api_ms", "modelUsage", "permission_denials", "result")}})
        error = None
        if not run["complete"]:
            error = "incomplete" if run["returncode"] == 0 and p["usage"] else str(cli.failure(run))
        elif p["model"] != cli.MODEL:
            error = "model_mismatch"
        if error:                                      # kept, never resent
            write(folder / f"{job}-failed.json", {"job": job, "error": error, "jst": now()})
            if error in STOP or phase.startswith("check"):
                write(folder / "stop.json", {"job": job, "error": error, "jst": now()})
                stop = error
                break
            continue
        u = p["usage"]
        write(folder / f"{job}-meta.json", {"job": job, "model": p["model"], "stop": p["stop_reason"], "input_tokens": u["input_tokens"], "cache_creation_input_tokens": u.get("cache_creation_input_tokens"),
                                            "cache_read_input_tokens": u.get("cache_read_input_tokens"), "output_tokens": u["output_tokens"],
                                            "thinking_tokens": (u.get("output_tokens_details") or {}).get("thinking_tokens"), "usd": str(cli.api_usd(cli.MODEL, u)),
                                            "cli_cost_usd": res.get("total_cost_usd"), "api_ms": res.get("duration_api_ms"), "calls": [b["name"] for b in run["blocks"] if b["type"] == "tool_use"]})
        done.append(job)
        print(len(done), len(todo), job, p["stop_reason"], flush=True)
    write(folder / f"phase{tag}.json", {"phase": phase, "ended_jst": now(), "done": done, "stop": stop, "wall_seconds": time.monotonic() - begun})
    return int(bool(stop))


if __name__ == "__main__":
    action, phase, *shard = sys.argv[1:]
    if action == "freeze":
        write(HERE / f"freeze-{phase}.json", {"registered_jst": now(), "manifest": manifest(phase)})
    elif action == "run":
        raise SystemExit(execute(phase, *shard))
