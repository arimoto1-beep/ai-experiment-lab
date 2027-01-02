"""B415: freeze and run on #53's route. NOTHING IS SENT WITHOUT A FREEZE FILE.

    python -E -s -B -X utf8 run415.py plan | freeze check | run check | tokens | freeze check2 | run check2 | freeze pilot | run pilot i/n

Approved 2027-01-02: Haiku 5.5 at most 300 API requests, Opus 5.5 at most 10 calls (rate415.py), 1.17 USD equivalent together: 0.17 here and 1.00 there, read from the records before every request.
run410.send (#53's pilot) sends and records one request; its caps and folder are set here. Raw records: results/b415/ of the main checkout (outside Git).
"""
from decimal import Decimal
import json
import platform
import subprocess
import sys
import time

import design415 as d
import run410 as r

HERE, read, write, now, Stop, cli, base = d.HERE, r.read, r.write, r.now, r.Stop, r.cli, r.base
r.PRIVATE = PRIVATE = r.PRIVATE.with_name("b415")
r.CALLS, r.USD = CALLS, USD = 300, Decimal("0.17")
counted = r.used
r.used = lambda: (counted()[0] - 1, counted()[1])            # #53's own count starts at 1
SHARDS, RESULTS = 6, 3
FILES = ["materials.json", "design415.py", "run415.py", "preregistration.md"]
LATER = ["followups.json", "evaluation-rules.md", "rate415.py", "analyze415.py"]
CAL = "1年は、何か月ですか。"                                 # not one of the 80 questions


def calibration(job):
    """cal_J2-J-r1: the calibration question under a condition; the digit is the neutral text"""
    name, c, _ = job.rsplit("-", 2)
    system, messages, tools, choice = d.request(f"weather-1-{c}-r1")
    if c in ("J", "E"):
        system = d.TEXTS["neutral_japanese" if c == "J" else "neutral_english"][int(name[-1])]
    return system, [{"role": "user", "content": CAL + (d.TEXTS["ask_for_detail"] if c in ("NI", "TI") else "")}], tools, choice


SHAPES = [f"cal_{c}-{c}-r1" for c in ("N", "T", "S", "M", "P", "D", "NI", "TI")]
NEUTRAL = [f"cal_{c}{k}-{c}-r1" for c in "JE" for k in range(4)]
PHASES = {"check": SHAPES + NEUTRAL, "check2": [j.replace("-r1", "-r2") for j in NEUTRAL], "pilot": d.PILOT_JOBS}
request = lambda job: calibration(job) if job.startswith("cal_") else d.request(job)


def converse(job, one):
    system, messages, tools, choice = request(job)
    text, runs, old = messages[-1]["content"], [], messages
    while len(runs) <= RESULTS:
        run = one(f"{job}.s{len(runs) + 1}", system, old, tools, choice, text)
        runs.append(run)
        calls = [b for b in run["blocks"] if b["type"] == "tool_use"] if run else []
        if not calls:
            break
        old = old + [{"role": "assistant", "content": run["blocks"]}, {"role": "user", "content": [{"type": "tool_result", "tool_use_id": b["id"], "content": d.old.NO_RECORD} for b in calls]}]
    return runs


def manifest(phase):
    sha, up = base.text_sha, HERE.parent
    return {"experiment": "B415", "phase": phase, "model": cli.MODEL, "effort": cli.EFFORT, "route": "claude-code-cli, subscription", "cli_image": cli.IMAGE, "argv": cli.args(cli.MODEL, cli.EFFORT, "<the question>"), "extra_body": cli.extra_body(["<conversation>"]),
            "output_cap": cli.MAX_OUTPUT, "caps": {"requests": CALLS, "usd": str(USD), "failures": r.FAILURES}, "order": PHASES[phase], "request_sha256": {j: base.digest(list(request(j))) for j in PHASES[phase]},
            "files_sha256": {**{n: sha(HERE / n) for n in FILES + (LATER if phase == "pilot" else [])}, **{f"{n} (#53)": sha(d.PILOT / n) for n in ("items.json", "design410.py", "run410.py")}, "questions.json (#53)": sha(d.MAIN53 / "questions.json"),
                             "cli_transport.py (#42)": sha(cli.__file__), **{f"{n} (#48)": sha(up / "agreement-protection-20261228" / n) for n in ("cli_rules.py", "run.py")}, "cli_tools.py (#47)": sha(up / "tool-availability-20261226/cli_tools.py")}}


def execute(phase, shard="1/1"):
    if read(HERE / f"freeze-{phase}.json")["manifest"] != json.loads(json.dumps(manifest(phase))):
        raise SystemExit("freeze_mismatch")
    i, n = map(int, shard.split("/"))
    assert n <= SHARDS and cli.EFFORT == "high"
    folder = PRIVATE / phase
    todo = [j for j in PHASES[phase][i - 1::n] if not (folder / f"{j}.s1-dispatch.json").exists()]
    tag, begun, stop = f"-s{i}of{n}-{int(time.time())}", time.monotonic(), None
    write(folder / f"started{tag}.json", {"jst": now(), "git_head": subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=HERE).stdout.strip(), "os": platform.platform(), "python": platform.python_version(), "jobs": len(todo)})
    time.sleep(i - 1)
    for j in todo:
        try:
            converse(j, lambda name, *a: r.send(phase, name, n, *a))
        except Stop as e:
            stop = str(e)
            break
        print(phase, j, flush=True)
    write(folder / f"ended{tag}.json", {"jst": now(), "stop": stop, "wall_seconds": time.monotonic() - begun})
    return int(bool(stop))


def tokens():
    """input tokens of the calibration calls, above the call without anything  -> tokens-check.json"""
    got = {}
    for phase in ("check", "check2"):
        for f in sorted((PRIVATE / phase).glob("*.s1-meta.json")):
            m = read(f)
            got[phase, m["job"].split("-")[0][4:]] = m["input_tokens"] + (m["cache_creation_input_tokens"] or 0) + (m["cache_read_input_tokens"] or 0)
    n = got["check", "N"]
    out = {"question": CAL, "N": n, "above N": {f"{c} ({p})": v - n for (p, c), v in got.items()}}
    (HERE / "tokens-check.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    action, *rest = sys.argv[1:]
    if action == "plan":
        print({k: len(v) for k, v in PHASES.items()}, "used", [str(x) for x in r.used()], "reserve", base.RESERVE, "effort", cli.EFFORT, PRIVATE.parts[-2:])
    elif action == "freeze":
        d.check()
        if rest[0] == "pilot":
            import analyze415
            analyze415.self_test()
        write(HERE / f"freeze-{rest[0]}.json", {"registered_jst": now(), "manifest": manifest(rest[0])})
    elif action == "run":
        raise SystemExit(execute(*rest))
    elif action == "tokens":
        tokens()
