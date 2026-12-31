"""B407, recheck of the rules: freeze and run, same route as run52.py (imported, not changed). NOTHING IS SENT WITHOUT freeze-pilot-c.json.

    python -E -s -B -X utf8 run52c.py plan | freeze | run <phase> [i/n]

Phases, approved 2026-12-31: subject (12 conversations), first (step 1 over them), second (step 2 over those with a body), old (step 2 over 20 replies of the two earlier pilots, in a fixed order, as far as the cap allows).
The main trial is NOT approved and has no entry here. Caps: subject 20 calls, 0.07 USD equivalent; reader 50 calls, 0.15 USD equivalent. Raw records: results/b407c/ (outside Git)."""
from decimal import Decimal
import json
import platform
import random
import re
import subprocess
import sys
import time

import design52c as design                       # first
import run52 as run
import score52b as one
import score52c as two

HERE, PRIVATE = design.HERE, run.base.ROOT / "results/b407c"
READERS = ("first", "second", "old")
CAPS = {"subject": (("subject",), 20, Decimal("0.07")), "reader": (READERS, 50, Decimal("0.15"))}
FILES = ["projects52.py", "design52.py", "score52.py", "run52.py", "design52b.py", "score52b.py", "design52c.py", "score52c.py", "run52c.py", "pilot52c.py", "recheck-plan.md", "trials-pilot.json", "trials-pilot-b.json"]
run.PRIVATE, run.CAPS, run.design = PRIVATE, CAPS, design


def earlier():
    """{job: (reply, step 1 form, documents opened)} of the 38 earlier conversations, from the published records"""
    a, b = run.read(HERE / "trials-pilot.json"), run.read(HERE / "trials-pilot-b.json")
    return {**{j: (a[j]["reply"], x["form"], a[j]["opened"]) for j, x in b["first pilot, read again under the new rules"].items()}, **{j: (x["reply"], x["form"], x["opened"]) for j, x in b["new"].items()}}


def old_order():
    """whole record first (all six), then replies without a candidate, then those with one"""
    e = {j: x for j, x in sorted(earlier().items()) if x[1]["kind"] != "なし"}
    of = lambda c, any_: [j for j in e if j.split("-")[1] == c and bool(two.candidates(j, *e[j])[0]) == any_]
    rng = random.Random("b407c-old")
    return of("F", True) + of("F", False) + rng.sample(of("L", False), 2) + rng.sample(of("LA", False), 1) + of("SA", False) + of("S", True) + of("T", True)


def current():
    replies = {r["job"]: r for f in (PRIVATE / "subject").glob("*.reply.json") for r in [run.read(f)]}
    forms = {f["job"]: f["form"] for x in (PRIVATE / "first").glob("*.form.json") for f in [run.read(x)]}
    return {j: (r["reply"], forms.get(j), r["opened"]) for j, r in replies.items()}


def names(phase):
    if phase == "old":
        return old_order()
    if phase == "second":
        c = current()
        return [j for j in design.PILOT3 if j in c and c[j][1] and two.asked(j, *c[j])[0]]
    return design.PILOT3


def reading(phase, job):
    reply, form, opened = (earlier() if phase == "old" else current())[job]
    if phase == "first":
        text, good = one.form(job, reply), one.well_formed
    else:
        numbers = two.asked(job, reply, form, opened)[0]
        text, good = two.form2(job, reply, form, opened), lambda d: two.well_formed(d, numbers)
    for name in (job, job + ".again"):
        r = run.send(phase, name, "", [{"role": "user", "content": text}], [], run.READER_ARGUMENT)
        try:
            d = r and json.loads(re.search(r"\{.*\}", "\n".join(b["text"] for b in r["blocks"] if b["type"] == "text"), re.S).group(0))
        except (AttributeError, ValueError):
            d = None
        if d and good(d):
            run.write(PRIVATE / phase / f"{job}.form.json", {"job": job, "asked": 1 + name.endswith("again"), "form": d})
            return


def manifest():
    m, sha = run.read(HERE / "freeze-pilot.json")["manifest"], run.base.text_sha
    return {"experiment": "B407, recheck of the rules", **{k: m[k] for k in ("model", "effort", "route", "cli_image", "argv", "extra_body", "output_cap", "max_steps")}, "caps": {g: [list(p), n, str(u)] for g, (p, n, u) in CAPS.items()},
            "order": {"subject": design.PILOT3, "first": design.PILOT3, "second": "the same, those with a body", "old": old_order()}, "first_request_sha256": {j: run.base.digest(list(design.request(j))) for j in design.PILOT3},
            "reader_head_sha256": {"step 1 (as in the second pilot)": run.base.digest(one.HEAD), "step 2": run.base.digest(two.HEAD)}, "files_sha256": {**{n: sha(HERE / n) for n in FILES}, **{n: v for n, v in m["files_sha256"].items() if "(#" in n}}}


def execute(phase, shard="1/1"):
    if run.read(HERE / "freeze-pilot-c.json")["manifest"] != json.loads(json.dumps(manifest())):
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
        two.self_test()
        print(json.dumps({"subject": 12, "old": old_order(), "used": {g: [n, str(u)] for g in CAPS for n, u in [run.used(g)]}}, ensure_ascii=False))
    elif action == "freeze":
        design.check()
        two.self_test()
        run.write(HERE / "freeze-pilot-c.json", {"registered_jst": run.now(), "manifest": manifest()})
    elif action == "run":
        raise SystemExit(execute(*rest))
