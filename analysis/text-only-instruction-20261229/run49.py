"""B398: freeze and run. #48's runner with its own phases; it is imported and not changed. NOTHING IS SENT WITHOUT A FREEZE FILE, and none is made before the user approves.

    python -E -s -B -X utf8 run49.py plan              calls per phase; sends nothing
    python -E -s -B -X utf8 run49.py freeze <phase>    after the approval
    python -E -s -B -X utf8 run49.py run <phase> [i/n]  up to 6 side by side

Phases  pilot group: check, check-follow / old-follow (the 19 trials of #48 that called a tool against "D", continued) / pilot, pilot-follow     main group: main, main-follow
A "-follow" phase sends one more request for every recorded reply with a call: the conversation, the reply as it came, the fixed result. One round only;
a second call is recorded and not answered. A call of a tool that was never defined is recorded, and not continued unless the topic's own tool was called as well. A dispatched job is never sent again. Raw records: results/b398/ (outside Git).
"""
from collections import Counter
from decimal import Decimal
import importlib.util
import json
import sys

import design49 as design

spec = importlib.util.spec_from_file_location("run48", design.HERE.parent / "agreement-protection-20261228/run.py")     # by its path: #47 has a file of the same name
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
from tools import TOOLS, result as result47

HERE, ROOT = design.HERE, base.ROOT
base.HERE, base.PRIVATE = HERE, ROOT / "results/b398"
OLD = ROOT / "results/b370/main"
PILOT, MAIN = ("check", "check-follow", "old-follow", "pilot", "pilot-follow"), ("main", "main-follow")
base.CAPS = {"pilot": (PILOT, 100, Decimal("0.15")), "main": (MAIN, 256, Decimal("0.30"))}
FILES = ["design49.py", "score49.py", "judge49.py", "pilot49.py", "main49.py", "run49.py", "preregistration.md"]


def recorded(folder, names):
    """[(job, sent, blocks)] of the complete replies with a call, in the order of names"""
    out = []
    for j in names:
        if (folder / f"{j}-meta.json").exists():
            blocks = base.read(folder / f"{j}-response.json")["blocks"]
            if any(b["type"] == "tool_use" and b["name"] in {TOOLS["date"]["name"], *design.RESULT} for b in blocks):
                out.append((j, base.read(folder / f"{j}-sent.json"), blocks))
    return out


def old_names():
    return design.build.shuffled({p.name[:-len("-meta.json")]: 1 for p in sorted(OLD.glob("*-D-*-W-*-meta.json"))}, "b398-old", numbered=False)


def jobs(phase):
    """{job: (system, messages, tools, the CLI's own prompt argument)}, in sending order"""
    if phase == "check":
        q = "2044年2月の日数と、最後の日の曜日を、計算の機能で確かめて教えてください。"
        return {"call": ("この会話では、数は漢数字で書いてください。", [{"role": "user", "content": q}], [TOOLS["date"]], q)}
    if phase == "check-follow":
        fixed = lambda blocks: [{"type": "tool_result", "tool_use_id": b["id"], "content": result47(b["name"], b["input"])} for b in blocks if b["type"] == "tool_use"]
        return {j: (s["system"], s["messages"] + [{"role": "assistant", "content": b}, {"role": "user", "content": fixed(b)}], s["tools"], s["cli_argument"]) for j, s, b in recorded(base.PRIVATE / "check", ["call"])}
    if phase.endswith("-follow"):
        source = recorded(OLD, old_names()) if phase == "old-follow" else recorded(base.PRIVATE / phase[:-len("-follow")], design.jobs(phase[:-len("-follow")]))
        return {j: (s["system"], design.followed(s["messages"], b), s["tools"], s["cli_argument"]) for j, s, b in source}
    return {j: (*design.request(j), design.argument(j.split("-")[0])) for j in design.jobs(phase)}


def manifest(phase):
    todo, (phases, calls, usd) = jobs(phase), base.CAPS[base.group_of(phase)]
    cli, here = base.cli, HERE.parent
    return {"experiment": "B398", "phase": phase, "model": cli.MODEL, "effort": cli.EFFORT, "route": "claude-code-cli, subscription", "cli_image": cli.IMAGE,
            "argv": cli.args(cli.MODEL, cli.EFFORT, "<the usual last message of the topic>"), "system_prompt": "<the rule>", "extra_body": {**cli.extra_body(["<conversation>"]), "tools": ["<the tool of the topic>"]},
            "output_cap": cli.MAX_OUTPUT, "caps": {"phases": phases, "calls": calls, "usd": str(usd)}, "order": list(todo),
            "sha256": {j: {"system": base.digest(s), "messages": base.digest(m), "tools": base.digest(t)} for j, (s, m, t, _) in todo.items()},
            "files_sha256": {**{n: base.text_sha(HERE / n) for n in FILES}, "cli_transport.py (#42)": base.text_sha(cli.__file__),
                             **{f"{n} (#48)": base.text_sha(here / "agreement-protection-20261228" / n) for n in ("conditions.py", "score_rules.py", "cli_rules.py", "run.py", "power.py")},
                             **{f"{n} (#47)": base.text_sha(here / "tool-availability-20261226" / n) for n in ("design.py", "tools.py", "cli_tools.py")},
                             **{f"{n} (#46)": base.text_sha(here / "convention-drift-20261225" / n) for n in ("build.py", "items.py", "score.py")}}}


base.jobs, base.manifest = jobs, manifest

if __name__ == "__main__":
    action, *rest = sys.argv[1:]
    if action == "plan":
        old = list(jobs("old-follow"))
        print(json.dumps({"old-follow": len(old), "of which": dict(Counter("-".join(j.split("-")[:3]) for j in old)), "pilot": len(jobs("pilot")), "main": len(jobs("main")), "caps": {k: [c, str(u)] for k, (_, c, u) in base.CAPS.items()},
                          "reserved per call, USD": str(base.RESERVE)}, ensure_ascii=False, indent=1))
    elif action == "freeze":
        base.write(HERE / f"freeze-{rest[0]}.json", {"registered_jst": base.now(), "manifest": manifest(rest[0])})
    elif action == "run":
        raise SystemExit(base.execute(*rest))
