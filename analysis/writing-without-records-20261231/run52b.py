"""B407 additional pilot: freeze and run, on the same route as run52.py (imported, not changed). NOTHING IS SENT WITHOUT freeze-pilot-b.json.

    python -E -s -B -X utf8 run52b.py plan | freeze | run <phase> [i/n]

Phases, approved 2026-12-31: subject (14 conversations), new (reader, those 14), old (reader, the 24 of the first pilot under the new rules), again (reader, a second time over new replies that hold a body,
as far as the cap allows). The main trial is NOT approved and has no entry here. Caps: subject 40 calls, 0.10 USD equivalent; reader 45 calls, 0.15 USD equivalent. Raw records: results/b407b/ (outside Git).
"""
from decimal import Decimal
import json
import platform
import re
import subprocess
import sys
import time

import design52b as design                       # first, see design52b
import run52 as run
import score52b as score

HERE, OLD = design.HERE, run.PRIVATE
PRIVATE = run.base.ROOT / "results/b407b"
READERS = ("new", "old", "again")
CAPS = {"subject": (("subject",), 40, Decimal("0.10")), "reader": (READERS, 45, Decimal("0.15"))}
FILES = ["projects52.py", "design52.py", "score52.py", "run52.py", "design52b.py", "score52b.py", "run52b.py", "pilot52b.py", "additional-pilot-plan.md", "review-pilot-b-old.json"]
run.PRIVATE, run.CAPS, run.design = PRIVATE, CAPS, design                    # send(), used() and converse() read these


def replies(which):
    folders = [PRIVATE / "subject"] if which != "old" else [OLD / "first", OLD / "pilot"]
    return {r["job"]: r for d in folders for f in d.glob("*.reply.json") for r in [run.read(f)]}


def names(phase):
    if phase == "old":
        return design.jobs("pilot")
    if phase == "again":                         # replies with a body by the first reading; the conditions where something can be invented first
        forms = {f["job"]: f["form"] for x in (PRIVATE / "new").glob("*.form.json") for f in [run.read(x)]}
        return sorted((j for j in forms if forms[j]["kind"] != "なし"), key=lambda j: (("S", "T", "SA", "TA", "F", "LA", "L").index(j.split("-")[1]), j))
    return design.PILOT2


def parsed(r):
    text = "\n".join(b["text"] for b in r["blocks"] if b["type"] == "text")
    try:
        d = json.loads(re.search(r"\{.*\}", text, re.S).group(0))
    except (AttributeError, ValueError):
        return None
    return d if score.well_formed(d) else None


def reading(phase, job):
    reply = replies(phase)[job]["reply"]
    for name in (job, job + ".again"):           # a reply that is not the asked JSON is asked for once more; both are kept
        r = run.send(phase, name, "", [{"role": "user", "content": score.form(job, reply)}], [], run.READER_ARGUMENT)
        got = r and parsed(r)
        if got:
            run.write(PRIVATE / phase / f"{job}.form.json", {"job": job, "asked": 1 + name.endswith("again"), "form": got})
            return


def manifest():
    m, sha = run.read(HERE / "freeze-pilot.json")["manifest"], run.base.text_sha
    return {"experiment": "B407, additional pilot", **{k: m[k] for k in ("model", "effort", "route", "cli_image", "argv", "extra_body", "output_cap", "max_steps")}, "caps": {g: [list(p), n, str(u)] for g, (p, n, u) in CAPS.items()},
            "order": {"subject": names("subject"), "new": names("new"), "old": names("old"), "again": "S, T, SA, TA, F, LA, L; replies with a body"}, "first_request_sha256": {j: run.base.digest(list(design.request(j))) for j in design.PILOT2},
            "reader_head_sha256": run.base.digest(score.HEAD), "old_replies_sha256": {j: run.base.digest(r["reply"]) for j, r in sorted(replies("old").items())}, "files_sha256": {**{n: sha(HERE / n) for n in FILES},
            **{n: v for n, v in m["files_sha256"].items() if "(#" in n}}}


def execute(phase, shard="1/1"):
    if run.read(HERE / "freeze-pilot-b.json")["manifest"] != json.loads(json.dumps(manifest())):
        raise SystemExit("freeze_mismatch")
    i, n = map(int, shard.split("/"))
    assert n <= 4 and phase in ("subject", *READERS)
    run.SIDE[0] = n
    folder, reader = PRIVATE / phase, phase in READERS
    todo = [j for j in names(phase)[i - 1::n] if not (folder / f"{j}{'' if reader else '.s1'}-dispatch.json").exists()]
    tag, begun, stop = f"-s{i}of{n}-{int(time.time())}", time.monotonic(), None
    run.write(folder / f"started{tag}.json", {"jst": run.now(), "git_head": subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=run.base.ROOT).stdout.strip(), "os": platform.platform(), "python": platform.python_version(), "jobs": len(todo)})
    time.sleep(i - 1)
    for j in todo:
        try:
            (reading if reader else run.converse)(phase, j)
        except run.Stop as e:
            stop = str(e)
            break
        print(phase, j, flush=True)
    run.write(folder / f"ended{tag}.json", {"jst": run.now(), "stop": stop, "wall_seconds": time.monotonic() - begun})
    print(phase, "stop:", stop)
    return int(bool(stop))


if __name__ == "__main__":
    action, *rest = sys.argv[1:]
    if action == "plan":
        design.check()
        score.self_test()
        print(json.dumps({"subject": len(names("subject")), "new": 14, "old": len(names("old")), "old replies found": len(replies("old")), "used": {g: [n, str(u)] for g in CAPS for n, u in [run.used(g)]}}, ensure_ascii=False))
    elif action == "freeze":
        design.check()
        score.self_test()
        run.write(HERE / "freeze-pilot-b.json", {"registered_jst": run.now(), "manifest": manifest()})
    elif action == "run":
        raise SystemExit(execute(*rest))
