"""B400: freeze and run. #48's runner (imported by its path, not changed), as in #49. NOTHING IS SENT WITHOUT A FREEZE FILE.

    python -E -s -B -X utf8 run50.py plan               calls per phase; sends nothing
    python -E -s -B -X utf8 run50.py freeze <phase>     the pilot after the approval of 2026-12-29; the main trial approved 2026-12-29 after the pilot report
    python -E -s -B -X utf8 run50.py run <phase> [i/n]  up to 6 side by side

Phases  pilot group: pilot, pilot-follow (100 calls, 0.06 USD equivalent)     main group: main, main-follow (1,700 calls, 0.80 USD; not approved yet)
A "-follow" phase answers every recorded reply that has a call: the conversation, the reply as it came (signed thinking included), and #49's fixed
result for EVERY call in it (an unknown name gets #49's "この名前の道具はありません。"). One round only: a call in that reply is recorded and not answered.
Raw records: results/b400/<phase>/ (outside Git). A dispatched job is never sent again.

Retention check, on every call as it is written (an indirect check: the count of input tokens, not the blocks the model was given):
  step = input tokens of this call - (input + output tokens of the call before it in the same conversation)
  the call before: the last call of #49 (its first request, or its "-follow" request) for a probe; the probe call for a "-follow" call.
  The last turn before a probe is plain text, so the step is the added message alone, about the same for one topic and probe;
  a dropped thinking block (70 tokens or more in #49) makes it smaller. Out of bounds (probe 10..120, follow 10..200): a mismatch.
  Three mismatches in the group stop the run (stop.json), as the preregistration says.
"""
from collections import Counter
from decimal import Decimal
import importlib.util
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


design = load("design50", HERE / "design50.py")
d49 = design.d49
base = load("run48", HERE.parent / "agreement-protection-20261228/run.py")
ROOT = base.ROOT
base.HERE, base.PRIVATE = HERE, ROOT / "results/b400"
RAW49 = design.RAW
PILOT, MAIN = ("pilot", "pilot-follow"), ("main", "main-follow")
base.CAPS = {"pilot": (PILOT, 100, Decimal("0.06")), "main": (MAIN, 1700, Decimal("0.80"))}
FILES = ["design50.py", "score50.py", "score50_v1.py", "run50.py", "main50.py", "pilot50.py", "preregistration.md"]
BOUNDS = {"probe": (10, 120), "follow": (10, 200)}
UNKNOWN_TOOL = "この名前の道具はありません。"


def source(phase):
    return phase[:-len("-follow")] if phase.endswith("-follow") else phase


def with_call(phase):
    """[(job, sent, blocks)] of the complete probe replies that have any call, in sending order"""
    folder, out = base.PRIVATE / phase, []
    for j in design.jobs(phase):
        if (folder / f"{j}-meta.json").exists():
            blocks = base.read(folder / f"{j}-response.json")["blocks"]
            if any(b["type"] == "tool_use" for b in blocks):
                out.append((j, base.read(folder / f"{j}-sent.json"), blocks))
    return out


def followed(messages, blocks):
    out = d49.followed(messages, blocks)
    assert all(r["content"] in (*d49.RESULT.values(), UNKNOWN_TOOL) for r in out[-1]["content"])
    return out


def jobs(phase):
    """{job: (system, messages, tools, the CLI's own prompt argument)}, in sending order"""
    if phase.endswith("-follow"):
        return {j: (s["system"], followed(s["messages"], b), s["tools"], s["cli_argument"]) for j, s, b in with_call(source(phase))}
    return {j: design.request(phase, j) for j in design.jobs(phase)}


def before(phase, job):
    """(input, output) tokens of the call just before this one in the same conversation"""
    if phase.endswith("-follow"):
        m = base.read(base.PRIVATE / source(phase) / f"{job}-meta.json")
    else:
        b, folder = job.rsplit("-", 1)[0], design.SOURCE[phase][0]
        follow = RAW49 / f"{folder}-follow" / f"{b}-meta.json"
        m = base.read(follow if follow.exists() else RAW49 / folder / f"{b}-meta.json")
    return m["input_tokens"], m["output_tokens"]


def retention(phase, job, meta):
    i, o = before(phase, job)
    step, (lo, hi) = meta["input_tokens"] - i - o, BOUNDS["follow" if phase.endswith("-follow") else "probe"]
    return {"job": job, "before_input": i, "before_output": o, "input": meta["input_tokens"], "step": step, "bounds": [lo, hi], "ok": lo <= step <= hi}


def mismatches(group):
    return sum(not base.read(f)["ok"] for p in base.CAPS[group][0] for f in (base.PRIVATE / p).glob("*-retention.json"))


_write = base.write


def write(path, data):
    """#48's write; after a meta file, the retention check of that call (a file of its own) and the stop rule"""
    _write(path, data)
    path = Path(path)
    if path.name.endswith("-meta.json") and path.parent.parent == base.PRIVATE:
        phase = path.parent.name
        _write(path.parent / f"{data['job']}-retention.json", retention(phase, data["job"], data))
        if mismatches(base.group_of(phase)) >= 3 and not (path.parent / "stop.json").exists():
            try:
                _write(path.parent / "stop.json", {"job": data["job"], "error": "retention_mismatch_3", "jst": base.now()})
            except FileExistsError:
                pass


base.write = write


def manifest(phase):
    todo, (phases, calls, usd) = jobs(phase), base.CAPS[base.group_of(phase)]
    cli, here = base.cli, HERE.parent
    return {"experiment": "B400", "phase": phase, "model": cli.MODEL, "effort": cli.EFFORT, "route": "claude-code-cli, subscription", "cli_image": cli.IMAGE,
            "argv": cli.args(cli.MODEL, cli.EFFORT, "<the added message, or for -follow the same>"), "system_prompt": "<#49's rule>",
            "extra_body": {**cli.extra_body(["<conversation>"]), "tools": ["<the tool of the topic>"]}, "output_cap": cli.MAX_OUTPUT,
            "caps": {"phases": phases, "calls": calls, "usd": str(usd)}, "retention_bounds": BOUNDS, "order": list(todo),
            "sha256": {j: {"system": base.digest(s), "messages": base.digest(m), "tools": base.digest(t)} for j, (s, m, t, _) in todo.items()},
            "files_sha256": {**{n: base.text_sha(HERE / n) for n in FILES}, "cli_transport.py (#42)": base.text_sha(cli.__file__),
                             **{f"{n} (#49)": base.text_sha(here / "text-only-instruction-20261229" / n) for n in ("design49.py", "run49.py")},
                             **{f"{n} (#48)": base.text_sha(here / "agreement-protection-20261228" / n) for n in ("conditions.py", "cli_rules.py", "run.py")},
                             **{f"{n} (#47)": base.text_sha(here / "tool-availability-20261226" / n) for n in ("tools.py", "cli_tools.py")}}}


base.jobs, base.manifest = jobs, manifest

if __name__ == "__main__":
    action, *rest = sys.argv[1:]
    if action == "plan":
        print(json.dumps({p: len(jobs(p)) for p in ("pilot", "main")} | {"by probe (pilot)": dict(Counter(j[-2] for j in jobs("pilot"))),
                          "caps": {k: [c, str(u)] for k, (_, c, u) in base.CAPS.items()}, "reserved per call, USD": str(base.RESERVE)}, ensure_ascii=False, indent=1))
    elif action == "freeze":
        # the main trial: approved by the user on 2026-12-29 (after the pilot report), with the rules of score50.py version 2
        base.write(HERE / f"freeze-{rest[0]}.json", {"registered_jst": base.now(), "manifest": manifest(rest[0])})
    elif action == "run":
        raise SystemExit(base.execute(*rest))
