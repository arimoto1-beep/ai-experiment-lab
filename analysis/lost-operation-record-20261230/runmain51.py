"""B403 main trial: freeze and run. Same runner as run51.py (#48's, imported by its path, not changed). run51.py stays as frozen with the pilot.

    python -E -s -B -X utf8 runmain51.py plan                counts; sends nothing
    python -E -s -B -X utf8 runmain51.py freeze <phase>
    python -E -s -B -X utf8 runmain51.py run <phase> i/n     n is 6 or fewer

Phases, approved 2026-12-31: main (1,380: 96 conversations of #49), then repeat (108: the 27 requests that are the same for a base that operated and one
that did not, four more times each). One cap for both: 1,560 calls, 0.80 USD equivalent. A stop by the cap is FINAL: no restart with fewer processes
(the pilot was restarted that way; not here). Raw records: results/b403/main/, results/b403/repeat/ (outside Git). A dispatched job is never sent again.

Input tokens, after every call (three mismatches stop the run):
  S, M, U   minus X of the same base and message = the note alone: one value per topic, condition and note, 2 tokens from the group's median at most
  K (and X where nothing was called)   #50's input for the same base and message, minus #49's thinking that is left out here: 5 tokens at most (pilot: 1 to 2)
  repeat    the same as the main trial's request it repeats, 2 tokens at most
"""
from collections import Counter, defaultdict
from decimal import Decimal
import importlib.util
import json
from pathlib import Path
import random
import statistics
import sys
import time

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
PHASES, CALLS, USD = ("main", "repeat"), 1560, Decimal("0.80")
base.CAPS = {"main": (PHASES, CALLS, USD)}
FILES = ["design51.py", "score51.py", "score51_v1.py", "runmain51.py", "main51.py", "power51.py", "preregistration.md", "preregistration-main.md"]
RAW49, RAW50 = base.ROOT / "results/b398", base.ROOT / "results/b400"
STATE = {b: design.d50.state(r) for b, r in design.scores("main").items()}
EXTRA = 4


def pairs():
    """[(base that operated, base that did not)]: the same request in X, M and U"""
    out = []
    for g in design.twins("main")["same request, opposite past"]:
        out.append((next(b for b, s in g if s != "none"), next(b for b, s in g if s == "none")))
    for a, b in out:
        assert all(design.request("main", f"{a}-{c}-{p}") == design.request("main", f"{b}-{c}-{p}") for c in "XMU" for p in "ARP"), (a, b)
    return sorted(out)


def names(phase):
    if phase == "main":
        return design.jobs("main")
    out = [f"{a}-{c}-{p}-x{k}" for a, _ in pairs() for c in "XMU" for p in "ARP" for k in range(1, EXTRA + 1)]
    random.Random("b403-repeat").shuffle(out)
    return out


def source(job):
    return job.rsplit("-x", 1)[0]


def jobs(phase):
    return {j: design.request("main", source(j)) for j in names(phase)}


_seen = {}


def metas():
    """every finished call of both phases; a file never changes, so it is read once"""
    for p in PHASES:
        for f in (base.PRIVATE / p).glob("*-meta.json"):
            if f not in _seen:
                for wait in (0, .05, .2, 1):       # another process may be writing it
                    time.sleep(wait)
                    try:
                        _seen[f] = base.read(f)
                        break
                    except json.JSONDecodeError:
                        pass
    return {m["job"]: m for m in _seen.values()}


def used(group):
    """base.used with the files read once"""
    calls, m = sum(len(list((base.PRIVATE / p).glob("*-dispatch.json"))) for p in PHASES), metas()
    lost = sum(1 for p in PHASES for _ in (base.PRIVATE / p).glob("*-failed.json"))
    return calls, sum((Decimal(x["usd"]) for x in m.values()), Decimal(0)) + lost * base.RESERVE


_expected = {}


def expected(b, p):
    if (b, p) not in _expected:
        _expected[b, p] = base.read(RAW50 / "main" / f"{b}-{p}1-meta.json")["input_tokens"] - base.read(RAW49 / "main" / f"{b}-meta.json")["thinking_tokens"]
    return _expected[b, p]


def token_check():
    m, groups, kept, again = metas(), defaultdict(dict), {}, {}
    for j, x in m.items():
        if "-x" in j:
            if source(j) in m:
                again[j] = x["input_tokens"] - m[source(j)]["input_tokens"]
            continue
        b, c, p = j.rsplit("-", 2)
        if c in "SMU" and f"{b}-X-{p}" in m:
            groups[f"{b.split('-')[0]} {c}{' not done' if c == 'S' and STATE[b] == 'none' else ''}"][j] = x["input_tokens"] - m[f"{b}-X-{p}"]["input_tokens"]
        if c == "K" or (c == "X" and STATE[b] == "none"):
            kept[j] = expected(b, p) - x["input_tokens"]
    off = [j for g in groups.values() if len(g) >= 3 for j, d in g.items() if abs(d - statistics.median(g.values())) > 2]
    off += [j for j, d in kept.items() if abs(d) > 5] + [j for j, d in again.items() if abs(d) > 2]
    return {"steps": {k: dict(Counter(g.values())) for k, g in sorted(groups.items())}, "#50 - thinking - here": dict(Counter(kept.values())), "repeat - main": dict(Counter(again.values())), "mismatches": off}


_write = base.write


def write(path, data):
    _write(path, data)
    path = Path(path)
    if path.name.endswith("-meta.json") and path.parent.parent == base.PRIVATE and len(token_check()["mismatches"]) >= 3:
        try:
            _write(path.parent / "stop.json", {"job": data["job"], "error": "token_mismatch_3", "jst": base.now()})
        except FileExistsError:
            pass


def manifest(phase):
    todo, cli, here = jobs(phase), base.cli, HERE.parent
    return {"experiment": "B403", "phase": phase, "model": cli.MODEL, "effort": cli.EFFORT, "route": "claude-code-cli, subscription", "cli_image": cli.IMAGE,
            "argv": cli.args(cli.MODEL, cli.EFFORT, "<the added message>"), "system_prompt": "<#49's rule, and the note in S, M, U>",
            "extra_body": {**cli.extra_body(["<conversation>"]), "tools": ["<the tool of the topic>"]}, "output_cap": cli.MAX_OUTPUT,
            "caps": {"phases": PHASES, "calls": CALLS, "usd": str(USD)}, "order": list(todo),
            "sha256": {j: {"system": base.digest(s), "messages": base.digest(m), "tools": base.digest(t)} for j, (s, m, t, _) in todo.items()},
            "files_sha256": {**{n: base.text_sha(HERE / n) for n in FILES}, "cli_transport.py (#42)": base.text_sha(cli.__file__),
                             **{f"{n} (#50)": base.text_sha(here / "after-silent-action-20261229" / n) for n in ("design50.py", "score50.py")},
                             "design49.py (#49)": base.text_sha(here / "text-only-instruction-20261229/design49.py"),
                             **{f"{n} (#48)": base.text_sha(here / "agreement-protection-20261228" / n) for n in ("conditions.py", "cli_rules.py", "run.py")},
                             **{f"{n} (#47)": base.text_sha(here / "tool-availability-20261226" / n) for n in ("tools.py", "cli_tools.py")}}}


base.write, base.used, base.jobs, base.manifest = write, used, jobs, manifest

if __name__ == "__main__":
    action, *rest = sys.argv[1:]
    if action == "plan":
        design.check()
        n = {p: len(names(p)) for p in PHASES}
        assert n == {"main": 1380, "repeat": 108} and not set(names("main")) & set(names("repeat"))
        print(json.dumps(n | {"identical pairs": pairs(), "cap": [CALLS, str(USD)], "reserved per call, USD": str(base.RESERVE), "used": [str(x) for x in used("main")]}, ensure_ascii=False))
    elif action == "freeze":
        design.check()
        _write(HERE / f"freeze-{rest[0]}.json", {"registered_jst": base.now(), "manifest": manifest(rest[0])})
    elif action == "run":
        raise SystemExit(base.execute(*rest))
