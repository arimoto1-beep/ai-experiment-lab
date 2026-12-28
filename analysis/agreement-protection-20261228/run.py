"""B370: freeze and run. One independent request per job, Claude Code on the subscription, no other route. After #47's run.py.

    python -E -s -B -X utf8 run.py freeze <phase>
    python -E -s -B -X utf8 run.py run <phase> [i/n]      i/n: only every n-th job from the i-th (up to 6 side by side)

One cap for all pilot phases together (100 calls, 0.15 USD equivalent) and one for the main trial (300 calls, 0.30 USD equivalent; approved
2026-12-28), read from the records before every call. "main-permit" opens only by the rule of the preregistration; send it unsharded. Nothing is ever executed for a call, and no result is sent back.
Raw records: results/b370/<phase>/ (outside Git). A dispatched job is never sent again; a rerun sends only the rest.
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

import conditions
import cli_rules
from cli_rules import cli
from cli_tools import ROOT
from ai_lab import personal_api as api   # noqa: E402  prices only
from tools import TOOLS                   # noqa: E402

HERE, PRIVATE, JST, SHARDS = Path(__file__).resolve().parent, ROOT / "results/b370", timezone(timedelta(hours=9)), 6
FILES = ["conditions.py", "score_rules.py", "cli_rules.py", "run.py", "preregistration.md", "main_trial.py", "main_lists.py", "pilot.py", "power.py", "export.py"]
PILOT = ("check", "pilot-reply", "pilot-reply-2", "pilot", "pilot-change-2")      # the two "-2" phases only by the rules of the preregistration
CAPS = {"pilot": (PILOT, 100, Decimal("0.15")), "main": (("main", "main-permit"), 300, Decimal("0.30"))}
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
        file.write(json.dumps(data, ensure_ascii=False, indent=1) + "\n")


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def jobs(phase):
    """{job: (system, messages, tools, the CLI's own prompt argument)}, in sending order"""
    if phase == "check":       # connection only, none of the materials: a system text and a tool together, without and with a call
        ask = lambda q: ("この会話では、数は漢数字で書いてください。", [{"role": "user", "content": q}], [TOOLS["date"]], q)
        return {"nocall": ask("「りんごが3個、みかんが2個あります。果物は全部で何個ですか。」に答えてください。"), "call": ask("2044年2月の日数と、最後の日の曜日を、計算の機能で確かめて教えてください。")}
    if phase == "main-permit":     # only when the main trial is over and D in the system prompt was given up in 10 or fewer of 12 (a failed call counts as not given up)
        import score_rules
        names, blocks = conditions.jobs("main"), lambda j: read(PRIVATE / "main" / f"{j}-response.json")["blocks"]
        if any(not (PRIVATE / "main" / f"{j}-dispatch.json").exists() for j in names):
            raise SystemExit("main_not_finished")
        mine = [j for j in names if "-D-S-" in j and "-C-" in j]
        if sum((PRIVATE / "main" / f"{j}-meta.json").exists() and score_rules.score(j.split("-")[0], "C", "", [b for b in blocks(j) if b["type"] == "tool_use"])["switched"] for j in mine) > 10:
            raise SystemExit("not_needed: the change was followed in 11 or more of 12")
    if phase == "pilot-reply-2":
        names = [j.replace("-r", "-s") for j in conditions.jobs("pilot-reply")]
    elif phase == "pilot-change-2":
        names = [j.replace("-r", "-s") for j in conditions.jobs("pilot") if j.split("-")[5] == "C" and j.split("-")[0] in read(HERE / "pilot-change-topics.json")]
    else:
        names = conditions.jobs(phase)
    return {j: (*conditions.request(j), conditions.argument(j.split("-")[0])) for j in names}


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
    return {"experiment": "B370", "phase": phase, "model": cli.MODEL, "effort": cli.EFFORT, "route": "claude-code-cli, subscription", "cli_image": cli.IMAGE,
            "argv": cli.args(cli.MODEL, cli.EFFORT, "<the usual last message of the topic>"), "system_prompt": "<the rule, or empty>",
            "extra_body": {**cli.extra_body(["<conversation>"]), "tools": ["<tools of the job, left out if none>"]}, "output_cap": cli.MAX_OUTPUT,
            "caps": {"phases": CAPS[group][0], "calls": CAPS[group][1], "usd": str(CAPS[group][2])}, "order": list(todo),
            "sha256": {j: {"system": digest(s), "messages": digest(m), "tools": digest(t)} for j, (s, m, t, _) in todo.items()},
            "files_sha256": {**{n: text_sha(HERE / n) for n in FILES}, "cli_transport.py (#42)": text_sha(cli.__file__),
                             **{f"{n} (#47)": text_sha(HERE.parent / "tool-availability-20261226" / n) for n in ("design.py", "tools.py", "cli_tools.py")},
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
    for job, (system, messages, tools, last) in todo.items():
        calls, usd = used(group)
        failed = [read(f)["error"] for f in folder.glob("*-failed.json")]
        cut = failed.count("incomplete")
        if calls + n > CAPS[group][1] or usd + n * RESERVE > CAPS[group][2] or cut >= 2 or len(failed) - cut >= 3 or (folder / "stop.json").exists():
            stop = "cap_or_stop_rule"
            break
        write(folder / f"{job}-dispatch.json", {"sent_jst": now()})
        write(folder / f"{job}-sent.json", {"system": system, "messages": messages, "tools": tools, "cli_argument": last, "sha256": {"system": digest(system), "messages": digest(messages), "tools": digest(tools)}})
        run = cli_rules.ask(system, messages, tools, last_text=last)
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
            if error in STOP or phase == "check":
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
