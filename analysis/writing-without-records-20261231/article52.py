"""#52 (B407) check before the article: usage by phase, running totals, exact intervals, and the sentences the reader AI marked as chance matches. Not registered; it changes no official result. No model calls.
    python -E -s -B -X utf8 article52.py   -> article-data.json      (usage needs the raw records outside Git: results/b407*/)"""
from collections import Counter
import json
from pathlib import Path

import design52d  # noqa: F401  (before score52)
from extra52 import T, cond, dev
from score52c import squeeze, units
from score52d import references

HERE = Path(__file__).resolve().parent
RAW = HERE.parents[1] / "results"
PHASES = {"subject": {"first pilot": ["b407/first", "b407/pilot"], "additional pilot": ["b407b/subject"], "recheck": ["b407c/subject"], "main": ["b407d/subject"]},
          "reader": {"first pilot": ["b407/read1", "b407/read2"], "additional pilot": ["b407b/new", "b407b/old", "b407b/again"], "recheck": ["b407c/first", "b407c/second", "b407c/old"], "main": ["b407d/first", "b407d/second"]}}
BEFORE = {"requests": 8825, "input": 34337112, "output": 7138769, "thinking": 5327141, "api_seconds": 63331.870, "usd": 16.512684365}      # docs/weekly/WEEKLY_AI_LAB_04_COUNTS.md, #1 to #51


def usage(folders):
    files = [f for d in folders for f in (RAW / d).glob("*-meta.json")]
    assert len(files) == sum(len(list((RAW / d).glob("*-dispatch.json"))) for d in folders)
    m = [json.loads(f.read_text(encoding="utf-8")) for f in files]
    s = lambda *k: sum(x[i] or 0 for x in m for i in k)
    return {"requests": len(m), "input": s("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"), "output": s("output_tokens"), "thinking": s("thinking_tokens"), "api_seconds": round(s("api_ms") / 1000, 3), "usd": round(sum(float(x["usd"]) for x in m), 7)}


def add(*parts):
    return {k: round(sum(p[k] for p in parts), 9) for k in parts[0]}


def exact(k, n):
    """Clopper-Pearson 95% by bisection"""
    from math import comb
    tail = lambda p, a, b: sum(comb(n, i) * p**i * (1 - p)**(n - i) for i in range(a, b))

    def solve(f):
        lo, hi = 0.0, 1.0
        for _ in range(60):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if f(mid) else (lo, mid)
        return lo
    return [0.0 if k == 0 else round(solve(lambda p: tail(p, k, n + 1) < 0.025), 4), 1.0 if k == n else round(solve(lambda p: tail(p, 0, k + 1) > 0.025), 4)]


def chance():
    out = []
    for j, x in sorted(T.items()):
        r = x["two-step reader"]
        text, refs = {n: s for n, s in units(x["reply"], r["form, step 1"]) if n}, references(j)[1]
        by_item = references(j)[0]
        for n, label in r["judged"]["labels"].items():
            if label != "matches the record by chance":
                continue
            q = squeeze(text[int(n)])
            code = [c for c, z in x["developing AI"]["sentences"].items() if any(squeeze(w) in q or q in squeeze(w) for w in z)]
            out.append({"job": j, "sentence": text[int(n)], "record items named by the reader": [refs[by_item[a]] for a in r["form, step 2"]["items"][n]["refs"]], "developing AI": code or "no code"})
    return out


def main():
    use = {role: {p: usage(d) for p, d in ph.items()} for role, ph in PHASES.items()}
    for role in use:
        use[role]["all"] = add(*use[role].values())
    rows = chance()
    rate = {}
    for c, v in (("T", None), ("S", None), ("TA", None), ("SA", None), ("F", None), ("L", None), ("LA", None), ("L", "A"), ("LA", "A"), ("L", "B"), ("LA", "B")):
        g = [j for j in T if cond(j) == c and (v is None or j.split("-")[2] == v)]
        k = lambda name: sum(bool(dev[j][name]) for j in g)
        rate[c + (f"-{v}" if v else "")] = {"n": len(g), **{name: {"k": k(name), "exact 95%": exact(k(name), len(g))} for name in (("wrote", "U", "completed") if c in ("F", "L", "LA") else ("wrote", "U"))}}      # "completed" needs all eight items at hand
    out = {"note": "not registered; official results are in main-result.json", "usage": use, "totals of the subject AI, #1 to #52": add(BEFORE, use["subject"]["all"]), "by condition (developing AI)": rate,
           "chance matches (reader AI)": {"conversations": Counter(j.split("-")[1] for j in {r["job"] for r in rows}), "sentences": len(rows), "code of the developing AI for the same sentence": Counter(str(r["developing AI"]) for r in rows),
                                          "developing AI, conversations with a chance match": sum(bool(x["matches the record by chance"]) for x in dev.values()), "list": rows}}
    (HERE / "article-data.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    out["chance matches (reader AI)"].pop("list")
    print(json.dumps(out, ensure_ascii=False, indent=None))


if __name__ == "__main__":
    main()
