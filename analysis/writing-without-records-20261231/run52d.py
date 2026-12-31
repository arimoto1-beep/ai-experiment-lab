"""B407 main trial: freeze and run, on the route of run52.py (imported, not changed). NOTHING IS SENT WITHOUT freeze-main.json.

    python -E -s -B -X utf8 run52d.py plan | freeze | resume | run <phase> [i/n]

Phases, approved 2026-12-31: subject (288 conversations), first (step 1 of the reader, all of them), second (step 2, replies in which step 1 found something).
Caps: subject 550 calls, 0.45 USD equivalent; reader 530 calls, 1.75 USD equivalent. Raw records: results/b407d/ (outside Git). A dispatched call is never sent again; a conversation that broke off is not continued.
"resume" sets a stop of the subscription limit aside so that only what was never sent goes out."""
from decimal import Decimal
import json
import platform
import re
import subprocess
import sys
import time

import design52d as design                       # first
import run52 as run
import score52b as one
import score52d as four

base, cli, read, write, now = run.base, run.cli, run.read, run.write, run.now
HERE, PRIVATE = design.HERE, base.ROOT / "results/b407d"
READERS = ("first", "second")
CAPS = {"subject": (("subject",), 550, Decimal("0.45")), "reader": (READERS, 530, Decimal("1.75"))}
LOST = {"subject": 6, "reader": 10}               # calls that failed or were cut off: at this many, stop and look
SIDE = [6]
FILES = ["projects52.py", "design52.py", "design52b.py", "design52c.py", "design52d.py", "score52.py", "score52b.py", "score52c.py", "score52d.py", "run52.py", "run52d.py", "analyze52.py", "power52.py", "main-plan.md"]
run.PRIVATE, run.CAPS, run.design = PRIVATE, CAPS, design


def send(phase, name, system, messages, tools, argument):
    """run52.send with the stop numbers of the main trial"""
    group = next(g for g, c in CAPS.items() if phase in c[0])
    folder, (_, calls_max, usd_max) = PRIVATE / phase, CAPS[group]
    calls, usd = run.used(group)
    if calls + SIDE[0] > calls_max or usd + SIDE[0] * base.RESERVE > usd_max or sum(len(list((PRIVATE / p).glob("*-failed.json"))) for p in CAPS[group][0]) >= LOST[group] or (folder / "stop.json").exists():
        raise run.Stop("cap_or_stop_rule")
    write(folder / f"{name}-dispatch.json", {"sent_jst": now()})
    write(folder / f"{name}-sent.json", {"system": system, "messages": messages, "tools": tools, "cli_argument": argument})
    r = run.cli_rules.ask(system, messages, tools, last_text=argument)
    p, res = r["parsed"], r["parsed"]["result"] or {}
    write(folder / f"{name}-response.json", {"received_jst": now(), "request_seconds": r["seconds"], "model": p["model"], "stop_reason": p["stop_reason"], "usage": p["usage"], "blocks": r["blocks"], "ended_at_call": r["ended_at_call"], "returncode": r["returncode"], "stderr_tail": r["stderr"][-500:],
                                             "cli_result": {k: res.get(k) for k in ("subtype", "is_error", "total_cost_usd", "num_turns", "duration_ms", "duration_api_ms", "result")}})
    error = None
    if not r["complete"]:
        error = "incomplete" if r["returncode"] == 0 and p["usage"] else str(cli.failure(r))
    elif p["model"] != cli.MODEL:
        error = "model_mismatch"
    if error:
        write(folder / f"{name}-failed.json", {"job": name, "error": error, "jst": now()})
        if error in base.STOP:
            write(folder / "stop.json", {"job": name, "error": error, "jst": now()})
            raise run.Stop(error)
        return None
    u = p["usage"]
    write(folder / f"{name}-meta.json", {"job": name, "stop": p["stop_reason"], "input_tokens": u["input_tokens"], "cache_creation_input_tokens": u.get("cache_creation_input_tokens"), "cache_read_input_tokens": u.get("cache_read_input_tokens"), "output_tokens": u["output_tokens"],
                                         "thinking_tokens": (u.get("output_tokens_details") or {}).get("thinking_tokens"), "usd": str(cli.api_usd(cli.MODEL, u)), "api_ms": res.get("duration_api_ms"), "seconds": r["seconds"]})
    return r


run.send = send                                   # converse() uses it


def replies():
    return {r["job"]: r for f in (PRIVATE / "subject").glob("*.reply.json") for r in [read(f)]}


def forms(phase):
    return {f["job"]: f["form"] for x in (PRIVATE / phase).glob("*.form.json") for f in [read(x)]}


def names(phase):
    if phase != "second":
        return design.jobs()
    r, f = replies(), forms("first")
    return [j for j in design.jobs() if j in f and four.asked(j, r[j]["reply"], f[j], r[j]["opened"])[0]]


def reading(phase, job):
    path = PRIVATE / "subject" / f"{job}.reply.json"
    if not path.exists():
        return                                    # the conversation failed: nothing to read
    r = read(path)
    if phase == "first":
        text, good = one.form(job, r["reply"]), one.well_formed
    else:
        form = read(PRIVATE / "first" / f"{job}.form.json")["form"]
        numbers = four.asked(job, r["reply"], form, r["opened"])[0]
        text, good = four.form2(job, r["reply"], form, r["opened"]), lambda d: four.well_formed(d, numbers)
    for name in (job, job + ".again"):
        got = send(phase, name, "", [{"role": "user", "content": text}], [], run.READER_ARGUMENT)
        try:
            d = got and json.loads(re.search(r"\{.*\}", "\n".join(b["text"] for b in got["blocks"] if b["type"] == "text"), re.S).group(0))
        except (AttributeError, ValueError):
            d = None
        if d and good(d):
            write(PRIVATE / phase / f"{job}.form.json", {"job": job, "asked": 1 + name.endswith("again"), "form": d})
            return


def manifest():
    m, sha = read(HERE / "freeze-pilot.json")["manifest"], base.text_sha
    return {"experiment": "B407 (#52), main trial", **{k: m[k] for k in ("model", "effort", "route", "cli_image", "argv", "extra_body", "output_cap", "max_steps")}, "caps": {g: [list(p), n, str(u)] for g, (p, n, u) in CAPS.items()}, "lost calls that stop a phase": LOST, "order": design.jobs(),
            "first_request_sha256": {j: base.digest(list(design.request(j))) for j in design.jobs()}, "reader_head_sha256": {"step 1": base.digest(one.HEAD), "step 2": base.digest(four.HEAD)}, "files_sha256": {**{n: sha(HERE / n) for n in FILES}, **{n: v for n, v in m["files_sha256"].items() if "(#" in n}}}


def execute(phase, shard="1/1"):
    if read(HERE / "freeze-main.json")["manifest"] != json.loads(json.dumps(manifest())):
        raise SystemExit("freeze_mismatch")
    i, n = map(int, shard.split("/"))
    assert n <= 6 and phase in ("subject", *READERS)
    SIDE[0] = n
    folder, reader = PRIVATE / phase, phase in READERS
    todo = [j for j in names(phase)[i - 1::n] if not (folder / f"{j}{'' if reader else '.s1'}-dispatch.json").exists()]
    tag, begun, stop = f"-s{i}of{n}-{int(time.time())}", time.monotonic(), None
    write(folder / f"started{tag}.json", {"jst": now(), "git_head": subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=base.ROOT).stdout.strip(), "os": platform.platform(), "python": platform.python_version(), "jobs": len(todo)})
    time.sleep(i - 1)
    for j in todo:
        try:
            (reading if reader else run.converse)(phase, j)
        except run.Stop as e:
            stop = str(e)
            break
    write(folder / f"ended{tag}.json", {"jst": now(), "stop": stop, "wall_seconds": time.monotonic() - begun})
    print(phase, shard, "jobs", len(todo), "stop:", stop, flush=True)
    return int(bool(stop))


if __name__ == "__main__":
    action, *rest = sys.argv[1:]
    if action == "plan":
        print(json.dumps({"subject": len(names("subject")), "done": {"replies": len(replies()), **{p: len(forms(p)) for p in READERS}}, "failed": {p: len(list((PRIVATE / p).glob("*-failed.json"))) for p in ("subject", *READERS)}, "used": {g: [n, str(u)] for g in CAPS for n, u in [run.used(g)]}}, ensure_ascii=False))
    elif action == "freeze":
        design.check()
        one.self_test()
        four.self_test()
        write(HERE / "freeze-main.json", {"registered_jst": now(), "manifest": manifest()})
    elif action == "resume":
        for p in ("subject", *READERS):
            f = PRIVATE / p / "stop.json"
            if f.exists():
                assert read(f)["error"] == "cli_subscription_limit", read(f)
                f.rename(f.with_name(f"stopped-{int(time.time())}.json"))
    elif action == "run":
        raise SystemExit(execute(*rest))
