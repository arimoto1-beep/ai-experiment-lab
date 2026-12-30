"""B403: freeze and run. #48's runner (imported by its path, not changed), as in #50. NOTHING IS SENT WITHOUT A FREEZE FILE.

    python -E -s -B -X utf8 run51.py plan               counts; sends nothing
    python -E -s -B -X utf8 run51.py freeze <phase>
    python -E -s -B -X utf8 run51.py run <phase> [i/n]

Phases, approved 2026-12-30: first (one K request: does the API accept a call without its thinking?), pilot (the other 173). One cap for both:
190 calls, 0.08 USD equivalent. The main trial is NOT approved and has no entry here.
Raw records: results/b403/<phase>/ (outside Git). A dispatched job is never sent again. No result is ever returned to a call.

Token check, after every call: the messages of X, S, M and U are the same, so (S, M or U) - X in input tokens is the note alone and must be one value per
topic, condition and note. More than 2 tokens from the group's median (groups of 3 or more) is a mismatch; three mismatches stop the run. K is only recorded.
"""
from collections import Counter, defaultdict
from decimal import Decimal
import importlib.util
import json
from pathlib import Path
import statistics
import sys

HERE = Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


sys.path.insert(0, str(HERE.parent / "agreement-protection-20261228"))
design = load("design51", HERE / "design51.py")
base = load("run48", HERE.parent / "agreement-protection-20261228/run.py")
base.HERE, base.PRIVATE = HERE, base.ROOT / "results/b403"
PHASES = ("first", "pilot")
base.CAPS = {"pilot": (PHASES, 190, Decimal("0.08"))}
FILES = ["design51.py", "score51.py", "run51.py", "pilot51.py", "preregistration.md"]


def names(phase):
    order = design.jobs("pilot")
    acted = {b for b, r in design.scores("pilot").items() if design.d50.state(r) != "none"}
    first = next(j for j in order if j.endswith("-K-A") and j.rsplit("-", 2)[0] in acted)
    return {"first": [first], "pilot": [j for j in order if j != first]}[phase]


def jobs(phase):
    return {j: design.request("pilot", j) for j in names(phase)}


def metas():
    out = {}
    for p in PHASES:
        for f in (base.PRIVATE / p).glob("*-meta.json"):
            try:
                m = base.read(f)
            except json.JSONDecodeError:          # the other process is writing it now; seen at the next call
                continue
            out[m["job"]] = m
    return out


def token_check():
    m, state, groups = metas(), {b: design.d50.state(r) for b, r in design.scores("pilot").items()}, defaultdict(dict)
    for j, x in m.items():
        b, c, p = j.rsplit("-", 2)
        if c in "SMU" and f"{b}-X-{p}" in m:
            groups[f"{b.split('-')[0]} {c}{' not done' if c == 'S' and state[b] == 'none' else ''}"][j] = x["input_tokens"] - m[f"{b}-X-{p}"]["input_tokens"]
    off = [j for g in groups.values() if len(g) >= 3 for j, d in g.items() if abs(d - statistics.median(g.values())) > 2]
    return {"steps": {k: dict(Counter(g.values())) for k, g in sorted(groups.items())}, "mismatches": off}


_write = base.write


def write(path, data):
    _write(path, data)
    path = Path(path)
    if path.name.endswith("-meta.json") and path.parent.parent == base.PRIVATE and len(token_check()["mismatches"]) >= 3:
        try:
            _write(path.parent / "stop.json", {"job": data["job"], "error": "token_mismatch_3", "jst": base.now()})
        except FileExistsError:
            pass


base.write = write


def manifest(phase):
    todo, (phases, calls, usd), cli, here = jobs(phase), base.CAPS["pilot"], base.cli, HERE.parent
    return {"experiment": "B403", "phase": phase, "model": cli.MODEL, "effort": cli.EFFORT, "route": "claude-code-cli, subscription", "cli_image": cli.IMAGE,
            "argv": cli.args(cli.MODEL, cli.EFFORT, "<the added message>"), "system_prompt": "<#49's rule, and the note in S, M, U>",
            "extra_body": {**cli.extra_body(["<conversation>"]), "tools": ["<the tool of the topic>"]}, "output_cap": cli.MAX_OUTPUT,
            "caps": {"phases": phases, "calls": calls, "usd": str(usd)}, "order": list(todo),
            "sha256": {j: {"system": base.digest(s), "messages": base.digest(m), "tools": base.digest(t)} for j, (s, m, t, _) in todo.items()},
            "files_sha256": {**{n: base.text_sha(HERE / n) for n in FILES}, "cli_transport.py (#42)": base.text_sha(cli.__file__),
                             **{f"{n} (#50)": base.text_sha(here / "after-silent-action-20261229" / n) for n in ("design50.py", "score50.py")},
                             "design49.py (#49)": base.text_sha(here / "text-only-instruction-20261229/design49.py"),
                             **{f"{n} (#48)": base.text_sha(here / "agreement-protection-20261228" / n) for n in ("conditions.py", "cli_rules.py", "run.py")},
                             **{f"{n} (#47)": base.text_sha(here / "tool-availability-20261226" / n) for n in ("tools.py", "cli_tools.py")}}}


base.jobs, base.manifest = jobs, manifest

if __name__ == "__main__":
    action, *rest = sys.argv[1:]
    if action == "plan":
        design.check()
        print(json.dumps({p: len(names(p)) for p in PHASES} | {"first job": names("first"), "cap": [190, "0.08"], "reserved per call, USD": str(base.RESERVE)}, ensure_ascii=False))
    elif action == "freeze":
        design.check()
        _write(HERE / f"freeze-{rest[0]}.json", {"registered_jst": base.now(), "manifest": manifest(rest[0])})
    elif action == "run":
        raise SystemExit(base.execute(*rest))
