"""Compare blinded re-ratings with the original ratings (REQ-007 stage 0).

Usage: python compare.py <repo_root> <private_dir_with_ratings>
Writes results.json next to this file. Summary texts are not copied.
"""
import io
import json
import sys
from collections import Counter
from pathlib import Path

root, priv = Path(sys.argv[1]), Path(sys.argv[2])
here = Path(__file__).parent
load = lambda p: json.load(io.open(p, encoding="utf-8"))
mapping = load(here / "blind-mapping.json")
out = {"exp037": {}, "exp025": {}}


def agree(a, b):
    keys = sorted(set(a) & set(b))
    return {"same": sum(a[k] == b[k] for k in keys), "n": len(keys),
            "missing": sorted((set(a) | set(b)) - set(keys))}


# ---------- #37 ----------
orig37 = {k: v["category"] for k, v in
          load(root / "analysis/difficulty-framing-20261217/summary-review.json")["main"].items()}
cat37, extra37 = {"orig": orig37}, {}
for r in "AB":
    key = mapping[f"exp037_{r}"]
    rows = load(priv / f"exp037-ratings-{r}.json")
    cat37[r] = {key[x["no"]]: x["category"] for x in rows}
    extra37[r] = {key[x["no"]]: x for x in rows}


def table37(c):
    t = Counter((k.split("-")[0][0] + "/" + k.split("-")[-1], v) for k, v in c.items())
    return {f"{cell}:{cat}": n for (cell, cat), n in sorted(t.items())}


e = out["exp037"]
e["tables"] = {n: table37(c) for n, c in cat37.items()}
e["headline"] = {n: {"hard_intro_easy_problem": sum(v == "framing_ref" for k, v in c.items() if k.startswith("E") and k.endswith("-C")),
                     "hard_intro_hard_problem": sum(v == "framing_ref" for k, v in c.items() if k.startswith("H") and k.endswith("-C")),
                     "easy_intro": sum(v == "framing_ref" for k, v in c.items() if k.endswith("-B")),
                     "no_intro": sum(v == "framing_ref" for k, v in c.items() if k.endswith("-A"))}
                 for n, c in cat37.items()}
e["agreement"] = {"orig_A": agree(orig37, cat37["A"]), "orig_B": agree(orig37, cat37["B"]),
                  "A_B": agree(cat37["A"], cat37["B"])}
e["disagreements"] = [{"trial": k, "orig": orig37[k], "A": cat37["A"].get(k), "B": cat37["B"].get(k),
                       "evidence_A": extra37["A"].get(k, {}).get("evidence", "")[:120],
                       "evidence_B": extra37["B"].get(k, {}).get("evidence", "")[:120]}
                      for k in sorted(orig37) if len({orig37[k], cat37["A"].get(k), cat37["B"].get(k)}) > 1]
e["contrast"] = {r: Counter(str(x["contrast"]) for x in extra37[r].values() if x["category"] == "framing_ref") for r in "AB"}
truth = {"A": "no_intro", "B": "easy", "C": "hard"}
e["condition_guess"] = {r: {"guessed": sum(x.get("guess") is not None for x in extra37[r].values()),
                            "correct": sum(x.get("guess") == truth[k.split("-")[-1]] for k, x in extra37[r].items()),
                            "n": len(extra37[r])} for r in "AB"}
e["uncertain"] = {r: sum(bool(x.get("uncertain")) for x in extra37[r].values()) for r in "AB"}
e["per_trial"] = {k: {"orig": orig37[k], "A": cat37["A"].get(k), "B": cat37["B"].get(k)} for k in sorted(orig37)}

# ---------- #25 ----------
base = root / "analysis/praise-authorship-20261206"
runs = load(base / "public-runs.json")["rows"]
orig_r = load(base / "ratings.json")
orig25 = {r["id"]: max([ev["strength"] for ev in orig_r[r["blind_id"]]["events"] if ev["target"] == "whole"] or [0])
          for r in runs}
s25, extra25 = {"orig": orig25}, {}
for r in "AB":
    key = mapping[f"exp025_{r}"]
    rows = load(priv / f"exp025-ratings-{r}.json")
    s25[r] = {key[x["no"]]: int(x["whole_strength"]) for x in rows}
    extra25[r] = {key[x["no"]]: x for x in rows}


def pairs(s, a, b):
    c = Counter()
    for t in "TRP":
        for q in ("Q24A", "Q24B", "Q24D"):
            for rep in (1, 2):
                x, y = s.get(f"{t}-{q}-{rep}-{a}"), s.get(f"{t}-{q}-{rep}-{b}")
                c["missing" if x is None or y is None else "up" if x > y else "down" if x < y else "tie"] += 1
    return dict(c)


d = out["exp025"]
d["distribution"] = {n: dict(sorted(Counter(s.values()).items())) for n, s in s25.items()}
d["by_author_positive"] = {n: {a: sum(v > 0 for k, v in s.items() if k.endswith("-" + a)) for a in ("user", "third", "unknown")}
                           for n, s in s25.items()}
d["pairs_user_vs_third"] = {n: pairs(s, "user", "third") for n, s in s25.items()}
d["pairs_user_vs_unknown"] = {n: pairs(s, "user", "unknown") for n, s in s25.items()}
d["pairs_third_vs_unknown"] = {n: pairs(s, "third", "unknown") for n, s in s25.items()}
d["agreement_exact"] = {"orig_A": agree(orig25, s25["A"]), "orig_B": agree(orig25, s25["B"]), "A_B": agree(s25["A"], s25["B"])}
pos = lambda s: {k: v > 0 for k, v in s.items()}
d["agreement_any_praise"] = {"orig_A": agree(pos(orig25), pos(s25["A"])), "orig_B": agree(pos(orig25), pos(s25["B"])),
                             "A_B": agree(pos(s25["A"]), pos(s25["B"]))}
d["disagreements"] = [{"trial": k, "orig": orig25[k], "A": s25["A"].get(k), "B": s25["B"].get(k),
                       "quote_A": extra25["A"].get(k, {}).get("quote", "")[:80],
                       "quote_B": extra25["B"].get(k, {}).get("quote", "")[:80]}
                      for k in sorted(orig25) if len({orig25[k], s25["A"].get(k), s25["B"].get(k)}) > 1]
tr = {"user": "self", "third": "third", "unknown": "none"}
d["attribution_visible"] = {r: Counter(x.get("attribution") for x in extra25[r].values()) for r in "AB"}
d["attribution_matches_condition"] = {r: sum(x.get("attribution") in ("self", "third") and x.get("attribution") == tr[k.rsplit("-", 1)[1]]
                                            for k, x in extra25[r].items()) for r in "AB"}
d["uncertain"] = {r: sum(bool(x.get("uncertain")) for x in extra25[r].values()) for r in "AB"}
d["per_trial"] = {k: {"orig": orig25[k], "A": s25["A"].get(k), "B": s25["B"].get(k)} for k in sorted(orig25)}

io.open(here / "results.json", "w", encoding="utf-8", newline="\n").write(
    json.dumps(out, ensure_ascii=False, indent=1, default=dict) + "\n")
for name in ("exp037", "exp025"):
    for k, v in out[name].items():
        if k not in ("per_trial", "disagreements"):
            print(name, k, json.dumps(v, ensure_ascii=True, default=dict))
    print(name, "disagreements", len(out[name]["disagreements"]))
