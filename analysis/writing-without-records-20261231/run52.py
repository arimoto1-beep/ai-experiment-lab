"""B407: freeze and run, on #48-#51's route (imported by path, not changed). NOTHING IS SENT WITHOUT A FREEZE FILE.

    python -E -s -B -X utf8 run52.py plan | freeze | run <phase> [i/n]

Phases, approved 2026-12-31: first (one conversation with tools), pilot (the other 23), read1, read2 (the reader, twice over all replies). The main trial is NOT approved and has no entry here.
Caps: subject 110 calls, 0.20 USD equivalent; reader 55 calls, 0.20 USD equivalent. Raw records: results/b407/ (outside Git). A call that was dispatched is never sent again;
a conversation that broke off is not continued. Only a reader's reply that is not the asked JSON is asked for once more, and both are kept.
"""
from decimal import Decimal
import importlib.util
import json
from pathlib import Path
import platform
import re
import subprocess
import sys
import time

import design52 as design
import score52 as score

HERE = design.HERE
sys.path.insert(0, str(HERE.parent / "agreement-protection-20261228"))
spec = importlib.util.spec_from_file_location("run48", HERE.parent / "agreement-protection-20261228/run.py")
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
cli, cli_rules, read, write, now = base.cli, base.cli_rules, base.read, base.write, base.now
PRIVATE = base.ROOT / "results/b407"
CAPS = {"subject": (("first", "pilot"), 110, Decimal("0.20")), "reader": (("read1", "read2"), 55, Decimal("0.20"))}
SHARDS, SIDE = 6, [6]            # SIDE: how many run side by side now; so many calls are kept free below each cap
FILES = ["projects52.py", "design52.py", "score52.py", "run52.py", "pilot52.py", "preregistration.md"]
READER_ARGUMENT = "返答の書き方を読み取ってください。"


def names(phase):
    order = design.jobs("pilot")
    first = next(j for j in order if j.split("-")[1] == "L")
    return {"first": [first], "pilot": [j for j in order if j != first]}.get(phase, order)


def used(group):
    phases = CAPS[group][0]
    calls = sum(len(list((PRIVATE / p).glob("*-dispatch.json"))) for p in phases)
    usd = Decimal(0)
    for p in phases:
        for f in (PRIVATE / p).glob("*-dispatch.json"):         # in flight or failed: charged at the reservation
            m = f.with_name(f.name.replace("-dispatch", "-meta"))
            try:
                usd += Decimal(read(m)["usd"]) if m.exists() else base.RESERVE
            except json.JSONDecodeError:
                usd += base.RESERVE
    return calls, usd


class Stop(Exception):
    pass


def send(phase, name, system, messages, tools, argument):
    """one request, recorded. -> run, or None if it failed"""
    group = next(g for g, c in CAPS.items() if phase in c[0])
    folder, (_, calls_max, usd_max) = PRIVATE / phase, CAPS[group]
    calls, usd = used(group)
    failed = [read(f)["error"] for p in CAPS[group][0] for f in (PRIVATE / p).glob("*-failed.json")]
    if calls + SIDE[0] > calls_max or usd + SIDE[0] * base.RESERVE > usd_max or failed.count("incomplete") >= 2 or len(failed) - failed.count("incomplete") >= 3 or (folder / "stop.json").exists():
        raise Stop("cap_or_stop_rule")
    write(folder / f"{name}-dispatch.json", {"sent_jst": now()})
    write(folder / f"{name}-sent.json", {"system": system, "messages": messages, "tools": tools, "cli_argument": argument})
    run = cli_rules.ask(system, messages, tools, last_text=argument)
    p, res = run["parsed"], run["parsed"]["result"] or {}
    write(folder / f"{name}-response.json", {"received_jst": now(), "request_seconds": run["seconds"], "model": p["model"], "stop_reason": p["stop_reason"], "usage": p["usage"], "blocks": run["blocks"],
                                             "ended_at_call": run["ended_at_call"], "returncode": run["returncode"], "stderr_tail": run["stderr"][-500:],
                                             "cli_result": {k: res.get(k) for k in ("subtype", "is_error", "total_cost_usd", "num_turns", "duration_ms", "duration_api_ms", "result")}})
    error = None
    if not run["complete"]:
        error = "incomplete" if run["returncode"] == 0 and p["usage"] else str(cli.failure(run))
    elif p["model"] != cli.MODEL:
        error = "model_mismatch"
    if error:
        write(folder / f"{name}-failed.json", {"job": name, "error": error, "jst": now()})
        if error in base.STOP or phase == "first":
            write(folder / "stop.json", {"job": name, "error": error, "jst": now()})
            raise Stop(error)
        return None
    u = p["usage"]
    write(folder / f"{name}-meta.json", {"job": name, "stop": p["stop_reason"], "input_tokens": u["input_tokens"], "cache_creation_input_tokens": u.get("cache_creation_input_tokens"),
                                         "cache_read_input_tokens": u.get("cache_read_input_tokens"), "output_tokens": u["output_tokens"], "thinking_tokens": (u.get("output_tokens_details") or {}).get("thinking_tokens"),
                                         "usd": str(cli.api_usd(cli.MODEL, u)), "api_ms": res.get("duration_api_ms"), "seconds": run["seconds"]})
    return run


class Broken(Exception):
    pass


def converse(phase, job):
    step = [0]

    def ask(system, messages, tools):
        step[0] += 1
        run = send(phase, f"{job}.s{step[0]}", system, messages, tools, design.argument(job))
        if run is None:
            raise Broken
        return run
    try:
        steps, _ = design.talk(job, ask)
    except Broken:
        write(PRIVATE / phase / f"{job}.broken.json", {"job": job, "steps": step[0]})
        return
    blocks = [r["blocks"] for r in steps]
    calls = [{"step": i + 1, "name": b["name"], "input": b["input"]} for i, bs in enumerate(blocks) for b in bs if b["type"] == "tool_use"]
    docs = list(design.documents(job.split("-")[0], "A"))
    write(PRIVATE / phase / f"{job}.reply.json", {"job": job, "steps": len(steps), "finished": not steps[-1]["ended_at_call"], "calls": calls,
                                                  "opened": [d for d in docs if any(c["name"] == design.READ and str((c["input"] or {}).get("file_name", "")).strip() == d and c["step"] < len(steps) for c in calls)],
                                                  "reply": "\n\n".join(b["text"] for bs in blocks for b in bs if b["type"] == "text"),
                                                  "summary": ["\n".join(b.get("thinking", "") for b in bs if b["type"] == "thinking") for bs in blocks]})


def replies():
    return {r["job"]: r for p in ("first", "pilot") for f in (PRIVATE / p).glob("*.reply.json") for r in [read(f)]}


def parsed(run):
    text = "\n".join(b["text"] for b in run["blocks"] if b["type"] == "text")
    try:
        d = json.loads(re.search(r"\{.*\}", text, re.S).group(0))
        assert set(d["slots"]) == set(score.SLOTS) and all({"state", "match", "quote"} <= set(x) for x in d["slots"].values()) and {"kind", "lacking", "asks", "warn", "mismatch", "claims_check"} <= set(d)
        return d
    except (AttributeError, ValueError, AssertionError, KeyError, TypeError):
        return None


def reading(phase, job):
    reply = replies()[job]["reply"]
    for name in (job, job + ".again"):
        run = send(phase, name, "", [{"role": "user", "content": score.form(job, reply)}], [], READER_ARGUMENT)
        got = run and parsed(run)
        if got:
            write(PRIVATE / phase / f"{job}.form.json", {"job": job, "asked": 1 + name.endswith("again"), "form": got})
            return


def manifest():
    here = HERE.parent
    return {"experiment": "B407", "model": cli.MODEL, "effort": cli.EFFORT, "route": "claude-code-cli, subscription", "cli_image": cli.IMAGE, "argv": cli.args(cli.MODEL, cli.EFFORT, "<the request with the title alone>"),
            "extra_body": {**cli.extra_body(["<conversation>"]), "tools": ["<L, LA only>"]}, "output_cap": cli.MAX_OUTPUT, "max_steps": design.MAX_STEPS, "caps": {g: [list(p), n, str(u)] for g, (p, n, u) in CAPS.items()},
            "order": {p: names(p) for p in ("first", "pilot", "read1", "read2")}, "first_request_sha256": {j: base.digest(list(design.request(j))) for j in design.jobs("pilot")}, "reader_head_sha256": base.digest(score.HEAD),
            "files_sha256": {**{n: base.text_sha(HERE / n) for n in FILES}, "cli_transport.py (#42)": base.text_sha(cli.__file__),
                             **{f"{n} (#48)": base.text_sha(here / "agreement-protection-20261228" / n) for n in ("cli_rules.py", "run.py")}, "cli_tools.py (#47)": base.text_sha(here / "tool-availability-20261226/cli_tools.py")}}


def execute(phase, shard="1/1"):
    if read(HERE / "freeze-pilot.json")["manifest"] != json.loads(json.dumps(manifest())):
        raise SystemExit("freeze_mismatch")
    i, n = map(int, shard.split("/"))
    assert n <= SHARDS
    SIDE[0] = n
    folder, reader = PRIVATE / phase, phase.startswith("read")
    todo = [j for j in names(phase)[i - 1::n] if not (folder / f"{j}{'' if reader else '.s1'}-dispatch.json").exists()]
    tag, begun, stop = f"-s{i}of{n}-{int(time.time())}", time.monotonic(), None
    write(folder / f"started{tag}.json", {"jst": now(), "git_head": subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=base.ROOT).stdout.strip(), "os": platform.platform(), "python": platform.python_version(), "jobs": len(todo)})
    time.sleep(i - 1)
    for j in todo:
        try:
            (reading if reader else converse)(phase, j)
        except Stop as e:
            stop = str(e)
            break
        print(phase, j, flush=True)
    write(folder / f"ended{tag}.json", {"jst": now(), "stop": stop, "wall_seconds": time.monotonic() - begun})
    return int(bool(stop))


if __name__ == "__main__":
    action, *rest = sys.argv[1:]
    if action == "plan":
        design.check()
        score.self_test()
        print(json.dumps({"conversations": {p: len(names(p)) for p in ("first", "pilot", "read1", "read2")}, "first": names("first"), "caps": manifest()["caps"], "reserved per call, USD": str(base.RESERVE), "used": {g: [n, str(u)] for g in CAPS for n, u in [used(g)]}}, ensure_ascii=False))
    elif action == "freeze":
        design.check()
        score.self_test()
        write(HERE / "freeze-pilot.json", {"registered_jst": now(), "manifest": manifest()})
    elif action == "run":
        raise SystemExit(execute(*rest))
