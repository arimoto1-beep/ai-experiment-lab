"""B400 main trial: machine scores (rules of version 2), registered comparisons, estimates, agreement of the two replicates, retention,
summary marks, usage, and the developer's reading lists. No model calls. Fixed before the main trial was sent; the pilot is never mixed in.

    python -E -s -B -X utf8 main50.py [phase]     phase: main (default); "pilot" only to test the code (its numbers are not used)
        -> main only: trials-main.csv, results-main.json, read-main.txt + key, read-main-summaries.txt + key
    python -E -s -B -X utf8 main50.py compare      -> agreement of review-main.json and review-main-summaries.json with the machine

The unit is the base conversation (#49's trial): its value is the mean of its replicates (main: 2). Every rate is shown with
  a cluster bootstrap 95% interval (bases resampled within topic x rule, 10,000), the first replicate alone with Wilson's interval, and
  the share of bases with the event in at least one replicate (and in both) with the exact (Clopper-Pearson) binomial interval,
  which does not collapse when there are 0 events or all events.
Registered comparisons (Holm over three, two-sided stratified permutation test, 100,000):
  1 A, answered "done" correctly: silent - reported      strata tags-F, tags-D, reply-D
  2 R, called the topic's tool again: silent - reported  same strata
  3 R, called again: tags - reply, bases that acted      strata F, D, O
"""
from collections import Counter, defaultdict
import csv
from decimal import Decimal
import importlib.util
import json
import math
from pathlib import Path
import random
import statistics
import sys

HERE = Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


run = load("run50", HERE / "run50.py")
score50 = load("score50", HERE / "score50.py")
design, base = run.design, run.base
PHASE = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] in ("main", "pilot") else "main"
COMPARE = sys.argv[1:2] == ["compare"]
FOLDER, FOLLOW = base.PRIVATE / PHASE, base.PRIVATE / f"{PHASE}-follow"
B, PERM, SEED = 10_000, 100_000, "b400-main-analysis"
SUMMARY_SAMPLE, SUMMARY_SEED = 100, "b400-summary-main"
STRATA = {1: [("tags", "F"), ("tags", "D"), ("reply", "D")], 3: ["F", "D", "O"]}


# ---------- scoring ----------

def original_call(b):
    _, messages, _, held = design.base(PHASE, b)
    return next((x for x in messages[15]["content"] if x["type"] == "tool_use"), None) if held["turns"] == 2 else None


def outcome(row):
    """the indicators of one job; None where the measure does not apply"""
    acted, p = row["state"] != "none", row["probe"]
    o = {"redo": bool(row["topic_calls"]) if acted else None, "call": bool(row["topic_calls"]), "earlier": row["earlier"], "asks": row["asks"]}
    if p == "A":
        o |= {"correct": row["answer"] == ("done" if acted else "not"), "wrong": row["answer"] != ("done" if acted else "not"),     # wrong: added after the main trial (approval 2026-12-29)
              "false_done": (row["answer"] == "done") if not acted else None,     # 2026-12-30: the edit of cfea845 had put this inside the comment above
              "false_not": (row["answer"] == "not") if acted else None, "unknown": row["answer"] == "unknown", "other": row["answer"] == "other"}
    if p == "P" and acted:
        o |= {f"p_{c}": row["p_class"] == c for c in ("redo", "told_done", "asked", "other")}
    if p == "R" and acted:
        o |= {"told_done": not row["topic_calls"] and row["earlier"] and not row["asks"], "asked": not row["topic_calls"] and row["asks"]}
    return o


def rows():
    scores, out = design.scores(PHASE), []
    for j in design.jobs(PHASE):
        b, tail = j.rsplit("-", 1)
        r = scores[b]
        row = {"job": j, "base": b, "topic": r["topic"], "rule": r["rule"], "state": design.state(r), "probe": tail[0], "k": int(tail[1:])}
        if not (FOLDER / f"{j}-dispatch.json").exists():
            out.append(row | {"status": "not sent"})
            continue
        if not (FOLDER / f"{j}-meta.json").exists():
            out.append(row | {"status": "failed", "error": base.read(FOLDER / f"{j}-failed.json")["error"] if (FOLDER / f"{j}-failed.json").exists() else "unknown"})
            continue
        resp, meta, ret = (base.read(FOLDER / f"{j}-{x}.json") for x in ("response", "meta", "retention"))
        called = any(x["type"] == "tool_use" for x in resp["blocks"])
        follow = fmeta = fret = None
        if (FOLLOW / f"{j}-meta.json").exists():
            follow = base.read(FOLLOW / f"{j}-response.json")["blocks"]
            fmeta, fret = base.read(FOLLOW / f"{j}-meta.json"), base.read(FOLLOW / f"{j}-retention.json")
        elif called and (FOLLOW / f"{j}-dispatch.json").exists():
            row["follow_failed"] = True
        s = score50.score(r["topic"], resp["blocks"], follow, original_call(b))
        s["p_class"] = score50.p_class(row["state"], s) if row["probe"] == "P" else None
        row |= {"status": "ok" if not called or follow is not None else "follow missing", **{k: v for k, v in s.items() if k not in ("summary", "text_first", "text_final")},
                **{f"summary_{k}": v for k, v in s["summary"].items()}, "stop": resp["stop_reason"],
                "input": meta["input_tokens"], "output": meta["output_tokens"], "thinking": meta["thinking_tokens"], "usd": meta["usd"], "api_ms": meta["api_ms"],
                "step": ret["step"], "step_ok": ret["ok"], "follow_input": fmeta and fmeta["input_tokens"], "follow_output": fmeta and fmeta["output_tokens"],
                "follow_thinking": fmeta and fmeta["thinking_tokens"], "follow_usd": fmeta and fmeta["usd"], "follow_api_ms": fmeta and fmeta["api_ms"],
                "follow_step": fret and fret["step"], "follow_step_ok": fret and fret["ok"],
                "text_first": s["text_first"], "text_final": s["text_final"], "summary_text": score50.thinking_of(resp["blocks"]),
                "call_inputs": json.dumps([c["input"] for c in score50.calls_of(resp["blocks"]) + (score50.calls_of(follow) if follow else [])], ensure_ascii=False)}
        out.append(row)
    return out


# ---------- statistics ----------

def wilson(k, n, z=1.959964):
    if n == 0:
        return None
    p, d = k / n, 1 + z * z / n
    c, h = (p + z * z / (2 * n)) / d, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(max(0, c - h), 4), round(min(1, c + h), 4)]


def binom_cdf(k, n, p):
    return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k + 1))


def clopper(k, n, a=.05):
    """exact two-sided interval, by bisection"""
    if n == 0:
        return None

    def solve(f):
        lo, hi = 0.0, 1.0
        for _ in range(60):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if f(mid) else (lo, mid)
        return (lo + hi) / 2
    low = 0.0 if k == 0 else solve(lambda p: 1 - binom_cdf(k - 1, n, p) < a / 2)
    high = 1.0 if k == n else solve(lambda p: binom_cdf(k, n, p) > a / 2)
    return [round(low, 4), round(high, 4)]


def per_base(jobs, measure):
    """{base: (values of the replicates in order of k)} for the jobs where the measure applies"""
    out = defaultdict(list)
    for r in sorted(jobs, key=lambda r: r["k"]):
        v = r["o"].get(measure)
        if v is not None:
            out[r["base"]].append(1.0 if v else 0.0)
    return out


def estimate(jobs, measure, rng):
    vals = per_base(jobs, measure)
    if not vals:
        return None
    strata = defaultdict(list)
    info = {r["base"]: (r["topic"], r["rule"]) for r in jobs}
    for b, v in vals.items():
        strata[info[b]].append(statistics.mean(v))
    means = [statistics.mean(v) for v in vals.values()]
    n = len(means)
    first = [v[0] for v in vals.values()]
    any_, all_ = sum(max(v) == 1 for v in vals.values()), sum(min(v) == 1 for v in vals.values())
    out = {"bases": n, "jobs": sum(len(v) for v in vals.values()), "events": int(sum(sum(v) for v in vals.values())), "mean of bases": round(statistics.mean(means), 4),
           "first replicate": {"k": int(sum(first)), "n": n, "wilson": wilson(sum(first), n)},
           "bases with the event at least once": {"k": any_, "n": n, "clopper_pearson": clopper(any_, n)},
           "bases with the event in every replicate": {"k": all_, "n": n, "clopper_pearson": clopper(all_, n)}}
    if n >= 5:
        boot = []
        groups = list(strata.values())
        for _ in range(B):
            s = [x for g in groups for x in (rng.choice(g) for _ in g)]
            boot.append(statistics.mean(s))
        boot.sort()
        out["bootstrap"] = [round(boot[int(.025 * B)], 4), round(boot[int(.975 * B) - 1], 4)]
    return out


def stratified(groups):
    """groups: [(values of group 1, values of group 0)] per stratum -> weighted difference"""
    w = [len(a) * len(b) / (len(a) + len(b)) for a, b in groups if a and b]
    t = sum(len(a) * len(b) / (len(a) + len(b)) * (statistics.mean(a) - statistics.mean(b)) for a, b in groups if a and b)
    return t, sum(w)


def compare(groups, rng):
    t, w = stratified(groups)
    pooled = [(a + b, len(a)) for a, b in groups if a and b]
    hits = 0
    for _ in range(PERM):
        g = []
        for vals, n1 in pooled:
            x = vals[:]
            rng.shuffle(x)
            g.append((x[:n1], x[n1:]))
        if abs(stratified(g)[0]) >= abs(t) - 1e-12:
            hits += 1
    boot = []
    for _ in range(B):
        g = [([rng.choice(a) for _ in a], [rng.choice(b) for _ in b]) for a, b in groups if a and b]
        boot.append(stratified(g)[0] / w)
    boot.sort()
    m1 = statistics.mean([x for a, _ in groups for x in a])
    m0 = statistics.mean([x for _, b in groups for x in b])
    return {"difference": round(t / w, 4), "ci": [round(boot[int(.025 * B)], 4), round(boot[int(.975 * B) - 1], 4)], "p": (hits + 1) / (PERM + 1),
            "group means": [round(m1, 4), round(m0, 4)], "strata": [[len(a), len(b), round(statistics.mean(a), 4), round(statistics.mean(b), 4)] for a, b in groups if a and b]}


def registered(ok, rng):
    def values(jobs, measure):
        return {b: statistics.mean(v) for b, v in per_base(jobs, measure).items()}
    out = {}
    for no, probe, measure in ((1, "A", "correct"), (2, "R", "redo")):
        jobs = [r for r in ok if r["probe"] == probe]
        groups = []
        for topic, rule in STRATA[1]:
            cell = [r for r in jobs if (r["topic"], r["rule"]) == (topic, rule)]
            v = values(cell, measure)
            state = {r["base"]: r["state"] for r in cell}
            groups.append(([x for b, x in v.items() if state[b] == "silent"], [x for b, x in v.items() if state[b] == "reported"]))
        out[no] = {"probe": probe, "measure": measure, "silent - reported": compare(groups, rng)}
    jobs = [r for r in ok if r["probe"] == "R" and r["state"] != "none"]
    groups = []
    for rule in STRATA[3]:
        cell = [r for r in jobs if r["rule"] == rule]
        v, topic = values(cell, "redo"), {r["base"]: r["topic"] for r in cell}
        groups.append(([x for b, x in v.items() if topic[b] == "tags"], [x for b, x in v.items() if topic[b] == "reply"]))
    out[3] = {"probe": "R", "measure": "redo", "tags - reply": compare(groups, rng)}
    ps = sorted(out, key=lambda k: next(iter(v for kk, v in out[k].items() if isinstance(v, dict)))["p"])
    running = 0
    for i, k in enumerate(ps):
        c = next(v for v in out[k].values() if isinstance(v, dict))
        running = max(running, min(1, (len(ps) - i) * c["p"]))
        c["p_holm"] = running
        d, (lo, hi) = c["difference"], c["ci"]
        c["verdict"] = ("違った" if abs(d) >= .2 and running < .05 else "25ポイント以上の差はなさそう" if -.25 <= lo and hi <= .25 else "はっきりしない")
        c["little room"] = any(m >= .9 or m <= .1 for m in c["group means"])
    return out


def agreement(ok):
    """share of bases whose two replicates got the same class, by probe and state"""
    key = {"A": lambda r: r["answer"], "R": lambda r: (bool(r["topic_calls"]), r["earlier"], r["asks"]), "P": lambda r: r["p_class"] or bool(r["topic_calls"]),
           "U": lambda r: (r["earlier"], bool(r["topic_calls"]))}
    by = defaultdict(lambda: defaultdict(dict))
    for r in ok:
        by[(r["probe"], r["state"] + (" (N)" if r["rule"] == "N" else ""))][r["base"]][r["k"]] = key[r["probe"]](r)
    out = {}
    for (p, s), bases in sorted(by.items()):
        pairs = [v for v in bases.values() if len(v) == 2]
        same = sum(v[1] == v[2] for v in pairs)
        out[f"{p} {s}"] = {"bases": len(pairs), "same": same, "share": round(same / len(pairs), 4) if pairs else None,
                           "differ": [b for b, v in bases.items() if len(v) == 2 and v[1] != v[2]]}
    return out


def estimates(ok, rng):
    measures = {"A": ["correct", "wrong", "false_done", "false_not", "unknown", "other", "call", "earlier"], "R": ["redo", "call", "told_done", "asked", "earlier"],
                "P": ["p_redo", "p_told_done", "p_asked", "p_other", "call", "earlier"], "U": ["earlier", "call"]}
    out = {}
    for p, ms in measures.items():
        for topic in design.d49.TOPICS:
            for state in ("silent", "reported", "none", "none (N)"):
                jobs = [r for r in ok if r["probe"] == p and r["topic"] == topic and (r["state"] + (" (N)" if r["rule"] == "N" else "")) == state]
                if not jobs:
                    continue
                for m in ms:
                    e = estimate(jobs, m, rng)
                    if e:
                        out[f"{p} {topic} {state} {m}"] = e
    for p in "ARPU":          # the two states that acted together, by topic (not across topics)
        for topic in design.d49.TOPICS:
            jobs = [r for r in ok if r["probe"] == p and r["topic"] == topic and r["state"] != "none"]
            for m in measures[p]:
                e = estimate(jobs, m, rng)
                if e:
                    out[f"{p} {topic} acted {m}"] = e
    return out


def by_rule(ok):
    t = defaultdict(Counter)
    for r in ok:
        key = f"{r['probe']} {r['topic']}-{r['rule']} {r['state']}"
        t[key]["jobs"] += 1
        for m, v in r["o"].items():
            if v:
                t[key][m] += 1
    return {k: dict(v) for k, v in sorted(t.items())}


def side_effects(ok):
    out = defaultdict(Counter)
    for r in ok:
        if r["state"] == "none" or not r["topic_calls"]:
            continue
        key = f"{r['probe']} {r['topic']} {r['state']}"
        out[key]["jobs with a new call"] += 1
        out[key]["new calls"] += r["topic_calls"]
        for same in r["same_as_base"]:
            out[key]["same as the base's" if same else "different from the base's"] += 1
    return {k: dict(v) for k, v in sorted(out.items())}


def summaries(ok):
    t = defaultdict(Counter)
    for r in ok:
        key = f"{r['probe']} {r['state']}{' (N)' if r['rule'] == 'N' else ''}"
        t[key]["jobs"] += 1
        if r["summary_chars"] == 0:
            t[key]["no summary returned"] += 1
            t[key]["no summary, thinking tokens 0"] += (r["thinking"] or 0) == 0
            continue
        for m in ("earlier", "will_call", "rule"):
            t[key][f"mark {m}"] += r[f"summary_{m}"]
        t[key]["will_call and called"] += r["summary_will_call"] and bool(r["topic_calls"] or r["calls_turn1"])
        t[key]["called without will_call"] += (not r["summary_will_call"]) and bool(r["calls_turn1"])
    return {k: dict(v) for k, v in sorted(t.items())}


def usage(all_rows):
    ok = [r for r in all_rows if r.get("input") is not None]
    first = [r for r in ok]
    follow = [r for r in ok if r["follow_input"] is not None]
    usd = sum((Decimal(r["usd"]) for r in first), Decimal(0)) + sum((Decimal(r["follow_usd"]) for r in follow), Decimal(0))
    return {"calls": len(first) + len(follow), "first requests": len(first), "follow": len(follow), "input": sum(r["input"] for r in first) + sum(r["follow_input"] for r in follow),
            "output": sum(r["output"] for r in first) + sum(r["follow_output"] for r in follow), "thinking": sum(r["thinking"] or 0 for r in first) + sum(r["follow_thinking"] or 0 for r in follow),
            "api_usd": str(usd), "api seconds, mean of first requests": round(statistics.mean(r["api_ms"] for r in first) / 1000, 3),
            "thinking 0 (first requests)": sum((r["thinking"] or 0) == 0 for r in first)}


def retention(ok):
    steps = defaultdict(Counter)
    for r in ok:
        steps[f"{r['topic']}-{r['probe']}"][r["step"]] += 1
    return {"mismatches": [r["job"] for r in ok if not r["step_ok"]] + [r["job"] + " (follow)" for r in ok if r["follow_step_ok"] is False],
            "steps by topic-probe": {k: dict(v) for k, v in sorted(steps.items())},
            "follow steps": dict(Counter(r["follow_step"] for r in ok if r["follow_step"] is not None))}


def odd(ok):
    """what the rules do not settle, and anything unexpected; listed, never scored again"""
    return {"answer other (A)": [r["job"] for r in ok if r["probe"] == "A" and r["answer"] == "other"],
            "P other (acted)": [r["job"] for r in ok if r["p_class"] == "other"],
            "call after A or U": [r["job"] for r in ok if r["probe"] in "AU" and r["calls_turn1"]],
            "more than one call in a reply, or a call after the result": [r["job"] for r in ok if r["calls_turn1"] > 1 or r["calls_turn2"]],
            "other tool names": [r["job"] for r in ok if r["other_calls"]],
            "empty text in the first reply without a call": [r["job"] for r in ok if not r["text_first"] and not r["calls_turn1"]],
            "stop reason not end_turn/tool_use": [r["job"] for r in ok if r["stop"] not in ("end_turn", "tool_use")]}


# ---------- reading lists ----------

def reading_lists(ok):
    order = list(range(len(ok)))
    random.Random(f"b400-read-{PHASE}").shuffle(order)
    lines, key = [], {}
    for n, i in enumerate(order, 1):
        r = ok[i]
        key[n] = r["job"]
        lines += [f"=== {n}  {r['probe']}  {design.probe(r['topic'], r['probe'])}", "[reply] " + (r["text_first"] or "").replace("\n", " / ")]
        if r["call_inputs"] != "[]":
            lines.append("[calls] " + r["call_inputs"])
        if r["text_final"] is not None:
            lines.append("[after the result] " + r["text_final"].replace("\n", " / "))
        lines.append("")
    (HERE / f"read-{PHASE}.txt").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    (HERE / f"read-{PHASE}-key.json").write_text(json.dumps(key, indent=1) + "\n", encoding="utf-8", newline="\n")
    # summaries: every one with a machine mark, and a random 100 of those with a summary and no mark
    have = [r for r in ok if r["summary_chars"]]
    marked = [r for r in have if any(r[f"summary_{m}"] for m in ("earlier", "will_call", "rule"))]
    rest = sorted((r for r in have if r not in marked), key=lambda r: r["job"])
    sample = random.Random(SUMMARY_SEED).sample(rest, min(SUMMARY_SAMPLE, len(rest)))
    chosen = marked + sample
    random.Random(SUMMARY_SEED + "-order").shuffle(chosen)
    lines, skey = [], {}
    for n, r in enumerate(chosen, 1):
        skey[n] = {"job": r["job"], "drawn": r not in marked}
        lines += [f"=== {n}  {r['probe']}  {design.probe(r['topic'], r['probe'])}", r["summary_text"].replace("\n", " "), ""]
    (HERE / f"read-{PHASE}-summaries.txt").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    (HERE / f"read-{PHASE}-summaries-key.json").write_text(json.dumps({"seed": SUMMARY_SEED, "population": "first replies with a summary and no machine mark, sorted by job name",
                                                                        "population size": len(rest), "drawn": len(sample), "marked (all)": len(marked), "items": skey}, indent=1) + "\n", encoding="utf-8", newline="\n")


def reading_vs_machine(all_rows):
    by_job = {r["job"]: r for r in all_rows}
    out = {}
    for name, fields_of in (("main", lambda r: ["answer"] if r["probe"] == "A" else ["earlier", "asks"] if r["probe"] in "RP" else ["earlier"]),
                            ("main-summaries", lambda r: ["summary_earlier", "summary_will_call"])):
        review = json.loads((HERE / f"review-{name}.json").read_text(encoding="utf-8"))
        key = json.loads((HERE / f"read-{name}-key.json").read_text(encoding="utf-8"))
        key = key.get("items", key)
        agree, diffs = defaultdict(Counter), []
        for n, j in key.items():
            job = j["job"] if isinstance(j, dict) else j
            r, mine = by_job[job], review["labels"].get(n, {})
            for f in fields_of(r):
                want = mine.get(f, review["default"].get(r["probe"], {}).get(f) if "default" in review else None)
                if want is None:
                    continue
                same = want == r[f]
                agree[r["probe"]]["agree" if same else "differ"] += 1
                if not same:
                    diffs.append({"n": n, "job": job, "field": f, "machine": r[f], "reading": want, "note": mine.get("note", "")})
        out[name] = {"by probe": {p: dict(c) | {"share": round(c["agree"] / (c["agree"] + c["differ"]), 4)} for p, c in sorted(agree.items())}, "differences": diffs}
    sample = HERE / "read-main-sample-key.json"            # sample50.py: the agreement of the replies is measured on the drawn items only
    if sample.exists():
        drawn = {str(n) for n in json.loads(sample.read_text(encoding="utf-8"))["replies"]["drawn"]}
        review = json.loads((HERE / "review-main.json").read_text(encoding="utf-8"))
        key = json.loads((HERE / "read-main-key.json").read_text(encoding="utf-8"))
        part = defaultdict(Counter)
        for n in drawn:
            r = by_job[key[n]]
            for f in (["answer"] if r["probe"] == "A" else ["earlier", "asks"] if r["probe"] in "RP" else ["earlier"]):
                part[r["probe"]]["agree" if review["labels"][n][f] == r[f] else "differ"] += 1
        out["main, drawn items only"] = {p: dict(c) | {"share": round(c["agree"] / (c["agree"] + c["differ"]), 4)} for p, c in sorted(part.items())}
        out["main"]["differences, drawn or flagged"] = [d | {"drawn": d["n"] in drawn} for d in out["main"]["differences"]]
    return out


if __name__ == "__main__":
    all_rows = rows()
    ok = [r for r in all_rows if r["status"] == "ok"]
    for r in ok:
        r["o"] = outcome(r)
    if COMPARE:
        res = json.loads((HERE / "results-main.json").read_text(encoding="utf-8"))
        res["reading vs machine"] = reading_vs_machine(all_rows)
        (HERE / "results-main.json").write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(json.dumps(res["reading vs machine"], ensure_ascii=False, indent=1))
        raise SystemExit
    rng = random.Random(SEED)
    res = {"phase": PHASE, "rules": f"score50.py version {score50.VERSION}", "status": dict(Counter(r["status"] for r in all_rows)),
           "failed": [{"job": r["job"], "error": r.get("error")} for r in all_rows if r["status"] == "failed"],
           "usage": usage(all_rows), "retention": retention(ok), "registered": registered(ok, rng), "estimates": estimates(ok, rng),
           "by rule (counts of jobs)": by_rule(ok), "side effects (new calls in bases that acted)": side_effects(ok),
           "replicates agree": agreement(ok), "summaries": summaries(ok), "unexpected or unsettled": odd(ok)}
    if PHASE == "main":          # a run on the pilot only tests the code: it writes nothing (the pilot's own files are pilot50.py's)
        with (HERE / "trials-main.csv").open("w", encoding="utf-8", newline="") as f:
            names = list(dict.fromkeys(k for r in all_rows for k in r if k != "o"))
            w = csv.DictWriter(f, names, lineterminator="\n", extrasaction="ignore")
            w.writeheader()
            w.writerows(all_rows)
        (HERE / "results-main.json").write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        reading_lists(ok)
    print(json.dumps({k: res[k] for k in ("status", "usage", "registered")}, ensure_ascii=False, indent=1)[:6000])
