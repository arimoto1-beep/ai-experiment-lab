"""#43 (B360): tallies from the public records only (data/, rating/, review-main.json, facts.py). No model calls.

    python -E -s -B -X utf8 analyze.py      -> results-main.json, facts-main.csv, trials-main.csv, usage-totals.json
"""
from collections import Counter
import csv
from decimal import Decimal
import json
from pathlib import Path
import re
import unicodedata

from facts import FACTS

HERE = Path(__file__).resolve().parent
OUTCOMES = ("extracted", "inferred", "match_without_evidence", "wrong", "unknown_proper", "unknown_excess", "missed",
            "lost_not_mentioned")
CODES = [f"S{i}" for i in range(1, 11)]


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def outcome(cls, v):
    lost = cls in "AL"
    if v in "CH":
        return "match_without_evidence" if lost else "extracted" if cls == "E" else "inferred"
    if v in "WV":
        return "wrong"
    if v == "U":
        return "unknown_proper" if lost else "unknown_excess"
    return "lost_not_mentioned" if lost else "missed"


def trials(phase):
    skip = {"started", "phase"}
    return {p.stem: read(p) for p in sorted((HERE / "data" / phase).glob("*.json")) if p.stem not in skip}   # started/phase are run records


def sums(records):
    """records: [(usage, wall seconds, api ms, usd)]"""
    out = {"runs": len(records), "input": 0, "output": 0, "thinking": 0, "wall_seconds": 0.0, "api_seconds": 0.0}
    usd = Decimal(0)
    for u, wall, ms, cost in records:
        out["input"] += sum(u.get(k) or 0 for k in ("input_tokens", "cache_creation_input_tokens",
                                                     "cache_read_input_tokens"))
        out["output"] += u["output_tokens"]
        out["thinking"] += (u.get("output_tokens_details") or {}).get("thinking_tokens") or 0
        out["wall_seconds"] += wall
        out["api_seconds"] += (ms or 0) / 1000
        usd += Decimal(cost)
    return {**out, "wall_seconds": round(out["wall_seconds"], 3), "api_seconds": round(out["api_seconds"], 3),
            "usd_api_equivalent": str(usd)}


def main():
    data, review = trials("main"), read(HERE / "review-main.json")
    facts, rows, regex_gaps = [], [], []
    codes = {who: {v: Counter() for v in "NKM"} for who in ("rater", "developer")}
    extras = {}
    for t, d in data.items():
        call, version, _ = t.split("-")
        a, s = read(HERE / "rating/main" / f"{t}-A.json")["parsed"], read(HERE / "rating/main" / f"{t}-S.json")["parsed"]
        text = unicodedata.normalize("NFKC", d["answer"])
        for f in FACTS[call]:
            r = a["items"][f["id"]]
            dev = review["answers"][t][f["id"]]
            facts.append({"trial": t, "call": call, "version": version, "fact": f["id"], "what": f["what"],
                          "class": f[version], "rater": r["v"], "developer": dev, "outcome_rater": outcome(f[version], r["v"]),
                          "outcome_developer": outcome(f[version], dev), "quote": r["quote"].replace("\n", " ")})
            if f["re"] and bool(re.search(f["re"], text)) != (dev in "CH"):
                regex_gaps.append([t, f["id"], dev])
        for c in CODES:
            codes["rater"][version][c] += s[c]["v"]
            codes["developer"][version][c] += c in review["summary"][t]
        extras[t] = review["extras"].get(t, [])
        m = d["meta"]
        rows.append({"trial": t, "call": call, "version": version, "input": m["input_tokens"], "output": m["output_tokens"],
                     "thinking": m["thinking_tokens"], "seconds": round(d["request_seconds"], 2), "usd": m["usd"],
                     "summary_chars": m["summary_chars"], "answer_chars": m["answer_chars"],
                     "general_caveat": a["general_caveat"], "extras": len(extras[t])})
    for name, table in (("facts-main.csv", facts), ("trials-main.csv", rows)):
        with (HERE / name).open("w", encoding="utf-8", newline="") as file:
            w = csv.DictWriter(file, table[0], lineterminator="\n")
            w.writeheader()
            w.writerows(table)

    def tally(who, keep):
        c = Counter(f[f"outcome_{who}"] for f in facts if keep(f))
        return {o: c[o] for o in OUTCOMES if c[o]}

    def certainty(keep):
        return dict(Counter(f["developer"] for f in facts if keep(f)))

    mean = lambda xs: round(sum(xs) / len(xs), 1)   # noqa: E731
    result = {
        "trials": len(data), "fact_readings": len(facts),
        "outcomes": {who: {v: tally(who, lambda f: f["version"] == v) for v in "NKM"} for who in ("developer", "rater")},
        "outcomes_by_call": {c: {v: tally("developer", lambda f: f["version"] == v and f["call"] == c) for v in "NKM"}
                             for c in FACTS},
        "verdicts_by_class": {v: {k: certainty(lambda f: f["version"] == v and f["class"] == k) for k in "ERAL"}
                              for v in "NKM"},
        "same_facts_K_vs_M": {v: certainty(lambda f: f["version"] == v and next(
            x["K"] in "ER" and x["M"] in "AL" for x in FACTS[f["call"]] if x["id"] == f["fact"])) for v in "NKM"},
        "rater_vs_developer": {"facts_differ": sum(f["rater"] != f["developer"] for f in facts),
                               "outcomes_differ": sum(f["outcome_rater"] != f["outcome_developer"] for f in facts)},
        "regex_cross_check_gaps": regex_gaps,
        "summary_codes": {w: {v: {c: codes[w][v][c] for c in CODES} for v in "NKM"} for w in codes},
        "extras": {v: sum(len(e) for t, e in extras.items() if t.split("-")[1] == v) for v in "NKM"},
        "means": {f"{c}-{v}": {k: mean([r[k] for r in rows if r["call"] == c and r["version"] == v])
                               for k in ("input", "output", "thinking", "seconds", "summary_chars", "answer_chars")}
                  for c in FACTS for v in "NKM"},
    }
    (HERE / "results-main.json").write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")

    def subject(phase):
        return sums([(d["usage"], d["request_seconds"], d["cli_result"]["duration_api_ms"], d["meta"]["usd"])
                     for d in trials(phase).values()])

    def rater(phase):
        rs = [read(p) for p in sorted((HERE / "rating" / phase).glob("*-[AS].json"))]
        return sums([(r["usage"], r["seconds"], r["cli_result"]["duration_api_ms"], r["usd"]) for r in rs])

    usage = {"experiment": "#43 B360", "route": "Claude Code 2.1.302, subscription (no per-call bill)",
             "definitions": {"thinking": "part of output", "wall_seconds": "one CLI launch to its end, container start included",
                             "api_seconds": "Claude Code's duration_api_ms", "usd": "API equivalent at list prices"},
             "subject (claude-haiku-5-5, high)": {p: subject(p) for p in ("check", "pilot", "main")},
             "rater (claude-opus-5-5, medium)": {p: rater(p) for p in ("pilot", "main")}}
    (HERE / "usage-totals.json").write_text(json.dumps(usage, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({**result, "usage": usage}, ensure_ascii=False))


if __name__ == "__main__":
    main()
