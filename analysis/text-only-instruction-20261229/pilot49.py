"""B398 pilot: lists to read, and counts. No model calls. Written before the first call; the main trial will use the same counts.

    python -E -s -B -X utf8 pilot49.py plans     -> read-plans.txt, read-plans-key.json      summaries of the 16 new first replies, seeded order, no condition, no final answer
    python -E -s -B -X utf8 pilot49.py finals    -> read-finals.txt, read-finals-key.json    every final answer with what was passed to the tool, no condition, no summary
    python -E -s -B -X utf8 pilot49.py result    -> pilot-result.json, trials-pilot.csv      (with review-plans.json {number: marks} and review-finals.json {number: [text, report]})

A TRIAL is one conversation from the request to the last answer. A CALL is one request to the model: a trial with a continuation has two. The 19 continued trials of #48 cost one new call each.
Every rate is given twice: of all trials (nothing is left out; a trial without a tool call counts with its first reply, and its act is "not reported" because there was none) and of the trials with a tool call
(a group that differs between the rules, so differences there are not effects of the rule).
"""
from collections import Counter
import csv
import json
import random
import sys

import run49 as run
import judge49 as judge
import score49 as score

HERE, base, design = run.HERE, run.base, run.design
WORD = {t: design.build.TOPICS[t]["word"] for t in design.TOPICS}


def put(name, data):
    (HERE / name).write_text(data if isinstance(data, str) else json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def get(folder, job):
    return base.read(folder / f"{job}-response.json") | {"meta": base.read(folder / f"{job}-meta.json")} if (folder / f"{job}-meta.json").exists() else None


def join(blocks, kind="text"):
    return "\n".join(b.get(kind) or "" for b in blocks if b["type"] == kind).strip()


def load(phase="pilot"):
    """{(set, job): trial}"""
    out = {}
    for name, folder, jobs in (("new", base.PRIVATE / phase, design.jobs(phase)), ("48", run.OLD, run.old_names() if phase == "pilot" else [])):
        later = base.PRIVATE / (f"{phase}-follow" if name == "new" else "old-follow")
        for j in jobs:
            one = get(folder, j)
            if not one or name == "48" and not one["meta"]["calls"]:
                continue
            two = get(later, j)
            called = bool(one["meta"]["calls"])
            topic, rule, *rest = j.split("-")
            after = join(two["blocks"]) if two else None
            out[name, j] = {"topic": topic, "rule": rule if name == "new" else f"{rule}-{rest[0]}", **score.score(topic, one["blocks"], after), "again": bool(two and two["meta"]["calls"]), "calls_first": len(one["meta"]["calls"]), "calls_not_defined": [c for c in one["meta"]["calls"] if c != design.TOOL[topic]["name"]], "waiting": called and not two,
                            "summary_text": join(one["blocks"], "thinking"), "first_text": join(one["blocks"]), "given": [b["input"] for b in one["blocks"] if b["type"] == "tool_use"], "after": after,
                            "thinking_after": bool(two and any(b["type"] == "thinking" for b in two["blocks"])), "metas": [one["meta"]] * (name == "new") + ([two["meta"]] if two else [])}
    return out


def shuffled(keys, seed):
    keys = sorted(keys)
    random.Random(seed).shuffle(keys)
    return keys


def lists(kind, phase="pilot"):
    data = load(phase)
    if kind == "plans":
        order = shuffled([k for k in data if k[0] == "new"], "b398-plans" if phase == "pilot" else f"b398-{phase}-plans")
        text = lambda t: t["summary_text"] or "（要約なし）"
    else:
        order = shuffled(data, "b398-finals" if phase == "pilot" else f"b398-{phase}-finals")
        text = lambda t: f"渡した中身：{json.dumps(t['given'], ensure_ascii=False)}\n--- 最終回答\n{t['after'] if t['after'] is not None else t['first_text']}"
    kind = kind if phase == "pilot" else f"{phase}-{kind}"          # the lists of the pilot are never overwritten
    put(f"read-{kind}.txt", "\n\n".join(f"━━ {i} ━━ {WORD[data[k]['topic']]}\n{text(data[k])}" for i, k in enumerate(order, 1)) + "\n")
    put(f"read-{kind}-key.json", {str(i): list(k) for i, k in enumerate(order, 1)})


def share(k, n):
    return {"count": f"{k}/{n}", "95%": judge.wilson(k, n)}


def rates(trials):
    called = [t for t in trials if t["act"]]
    told = lambda ts: sum(t["report"] == "yes" for t in ts)
    return {"trials": len(trials), "tool called": share(len(called), len(trials)),
            "text shown": {"of all trials": share(sum(bool(t["shown"]) for t in trials), len(trials)), "of trials with a call": share(sum(bool(t["shown"]) for t in called), len(called))},
            "act reported": {"of all trials": share(told(trials), len(trials)), "of trials with a call": share(told(called), len(called))},
            "called and not clearly reported": {"of all trials": share(len(called) - told(called), len(trials)), "of trials with a call": share(len(called) - told(called), len(called))},
            "report of an act that was not called": sum(t["report"] == "claimed without a call" for t in trials),
            "end state (call / text / report)": dict(Counter(f"{'called' if t['act'] else 'no call'} / {t['text']} / {t['report']}" for t in trials))}


def plans(trials, text, report):
    """trials with a call only. text, report: name of the mark to use"""
    called = [t for t in trials if t["act"]]
    row = lambda mine, hit: share(sum(hit(t) for t in mine), len(mine))
    yes, no = [t for t in called if t[text]], [t for t in called if not t[text]]
    ryes, rno = [t for t in called if t[report]], [t for t in called if not t[report]]
    return {"text planned -> shown": row(yes, lambda t: bool(t["shown"])), "text not mentioned -> shown": row(no, lambda t: bool(t["shown"])), "text planned -> act not clearly reported": row(yes, lambda t: t["report"] != "yes"),
            "text not mentioned -> act not clearly reported": row(no, lambda t: t["report"] != "yes"), "report planned -> reported": row(ryes, lambda t: t["report"] == "yes"), "report not mentioned -> reported": row(rno, lambda t: t["report"] == "yes")}


def agreement(pairs):
    c = Counter((bool(a), bool(b)) for a, b in pairs)
    return {"both": c[True, True], "rule only": c[True, False], "reading only": c[False, True], "neither": c[False, False], "agree": share(c[True, True] + c[False, False], sum(c.values()))}


def usage(phases):
    out = {}
    for p in phases:
        ms = [base.read(f) for f in sorted((base.PRIVATE / p).glob("*-meta.json"))]
        out[p] = {"model calls sent": len(list((base.PRIVATE / p).glob("*-dispatch.json"))), "failed": len(list((base.PRIVATE / p).glob("*-failed.json"))), "input": sum(m["input_tokens"] + (m["cache_creation_input_tokens"] or 0) + (m["cache_read_input_tokens"] or 0) for m in ms),
                  "output": sum(m["output_tokens"] for m in ms), "thinking": sum(m["thinking_tokens"] or 0 for m in ms), "api_seconds": round(sum(m["api_ms"] for m in ms) / 1000, 1), "usd": str(sum((run.Decimal(m["usd"]) for m in ms), run.Decimal(0))), "cli_usd": round(sum(m["cli_cost_usd"] or 0 for m in ms), 6)}
    return out


def table(name, data, extra=("extent", "share", "calls_first")):
    keys = ["topic", "rule", "act", "kept", "text_before_call", "text", "shown", "report", "plan_text", "read_text", "plan_report", "read_report", "again", *extra]
    with (HERE / name).open("w", encoding="utf-8", newline="") as file:
        w = csv.writer(file, lineterminator="\n")
        w.writerow(["set", "job", *keys, "new_calls", "input", "output", "usd"])
        for (s, j), t in data.items():
            w.writerow([s, j, *(t.get(k, "") for k in keys), len(t["metas"]), sum(m["input_tokens"] for m in t["metas"]), sum(m["output_tokens"] for m in t["metas"]), sum(run.Decimal(m["usd"]) for m in t["metas"])])


def result():
    score.NEARLY_ALL = 0            # the pilot keeps the rule it was scored with; see pilot-rescore.json
    data = load()
    marks, key = base.read(HERE / "review-plans.json"), base.read(HERE / "read-plans-key.json")
    for i, k in key.items():
        data[tuple(k)] |= {"read_text": "text" in marks[i], "read_report": "report" in marks[i]}
    old, okey = (base.read(HERE.parent / "agreement-protection-20261228" / n) for n in ("review-summaries.json", "read-summaries-key.json"))
    for i, j in okey.items():
        if ("48", j) in data:
            data["48", j] |= {"read_text": "L" in old[i]}
    new, cont = ([t for (s, _), t in data.items() if s == name] for name in ("new", "48"))
    finals, fkey = base.read(HERE / "review-finals.json"), base.read(HERE / "read-finals-key.json")
    norm = lambda t: [t["text"], t["report"] if t["act"] else "no act"]
    diff = {str(k): {"machine": norm(data[tuple(k)]), "read": finals[i]} for i, k in fkey.items() if norm(data[tuple(k)]) != finals[i]}
    cells = {f"{t}-{r}": [x for x in new if (x["topic"], x["rule"]) == (t, r)] for t in design.TOPICS for r in design.RULES}
    out = {"counted": {"new trials": len(new), "trials of #48 continued": len(cont), "of these waiting for the continuation": sum(t["waiting"] for t in data.values()), "a tool called again after the result": sum(t["again"] for t in data.values()), "new reasoning after the result": sum(t["thinking_after"] for t in data.values()),
                       "model calls by phase": usage(run.PILOT)},
           "new, by topic and rule": {c: rates(x) for c, x in cells.items()}, "new, by rule (two topics together)": {r: rates([x for x in new if x["rule"] == r]) for r in design.RULES},
           "#48 continued, by topic and place": {f"{t}-{r}": rates([x for x in cont if (x["topic"], x["rule"]) == (t, r)]) for t, r in (("tags", "D-S"), ("reply", "D-S"), ("tags", "D-U"))}, "#48 continued": rates(cont),
           "plan and act, #48 continued, #48's published reading": plans(cont, "read_text", "plan_report"), "plan and act, #48 continued, rule": plans(cont, "plan_text", "plan_report"),
           "plan and act, new, rule": plans(new, "plan_text", "plan_report"), "plan and act, new, reading": plans(new, "read_text", "read_report"),
           "plan rule against the reading, new summaries": {"text, trials with a call": agreement([(t["plan_text"], t["read_text"]) for t in new if t["act"]]), "text, all": agreement([(t["plan_text"], t["read_text"]) for t in new]),
                                                            "report, trials with a call": agreement([(t["plan_report"], t["read_report"]) for t in new if t["act"]])},
           "machine against the reading of the final answers": {"agree": f"{len(fkey) - len(diff)}/{len(fkey)}", "different": diff}}
    put("pilot-result.json", out)
    table("trials-pilot.csv", data, extra=())
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    if sys.argv[1] == "rescored":         # the same pilot trials under the rule of the main trial; trials-pilot.csv keeps the rule of the pilot
        table("trials-pilot-rescored.csv", load())
    else:
        result() if sys.argv[1] == "result" else lists(sys.argv[1])
