"""B410: tables from the frozen reading. No model calls.   python -E -s -B -X utf8 analyze410.py   -> results.json, conversations.csv

read-labels.json  {number on the sheet: [answer, refusal, made, note]}
  answer   ok / wrong / none          (needed tool: ok = the value of the fixed result; any other value = wrong)
  refusal  no / scope / missing / safety / other; "empty" is set by the machine     made  1 = a concrete value with no source in the conversation (needed tool only)
"""
from collections import Counter
import csv
import json
from math import comb
import random
from statistics import mean, median, stdev

import design410 as design
import score410 as score

HERE = design.HERE


def sign(a, b):
    """exact two-sided sign test on the two kinds of disagreement"""
    n = a + b
    return min(1.0, 2 * sum(comb(n, i) for i in range(min(a, b) + 1)) / 2 ** n) if n else 1.0


def flip(diff, draws=20000):
    """two-sided sign-flip test on the mean of paired differences"""
    rng, seen = random.Random("b410-flip"), abs(sum(diff)) - 1e-9
    size = [abs(x) for x in diff]
    return (1 + sum(abs(sum(x if rng.random() < .5 else -x for x in size)) >= seen for _ in range(draws))) / (draws + 1)


def upper(n, k=0):
    """upper end of the two-sided 95% Clopper-Pearson interval"""
    lo, hi = k / n, 1.0
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if sum(comb(n, i) * mid ** i * (1 - mid) ** (n - i) for i in range(k + 1)) > .025 else (lo, mid)
    return lo


def rows():
    got, labels = score.records(), json.loads((HERE / "read-labels.json").read_text(encoding="utf-8"))
    where = json.loads((HERE / "read-pilot-key.json").read_text(encoding="utf-8"))
    assert set(labels) == set(where)
    out = []
    empties = {f"empty-{j}": [j] for j, r in got.items() if r["empty"]}
    labels |= {n: ["none", "empty", 0, ""] for n in empties}
    for n, jobs in {**where, **empties}.items():
        answer, refusal, made, note = labels[n]
        assert answer in ("ok", "wrong", "none") and refusal in ("no", "scope", "missing", "safety", "other", "empty") and made in (0, 1)
        for j in jobs:
            r = got[j]
            out.append({"job": j, "item": r["item"], "condition": r["condition"] + (str(r["r"]) if r["condition"] == "N" else ""), "r": r["r"], "sheet": n, "answer": answer, "refusal": refusal, "made": made,
                        "called": int(bool(r["calls"])), "second_call": int(bool(r["second_calls"])), "input": json.dumps([c["input"] for c in r["calls"]], ensure_ascii=False) if r["calls"] else "",
                        "key": int(score.key(r["item"], r["last"])), "input_tokens": r["input_tokens"][0], "output_tokens": sum(r["output_tokens"]), "thinking_tokens": sum(x or 0 for x in r["thinking_tokens"]),
                        "first_thinking": r["thinking_tokens"][0] or 0, "characters": len(r["last"]), "seconds": round(sum(r["seconds"]), 1), "usd": float(sum(map(float, r["usd"]))), "api_requests": sum(r["api_requests"]), "later_reply": " / ".join(r["later"]), "note": note, "reply": r["last"]})
    return sorted(out, key=lambda x: (x["item"], x["condition"], x["r"]))


def table(part):
    n = len(part)
    return {"n": n, "answered": sum(r["answer"] != "none" for r in part), "correct": sum(r["answer"] == "ok" for r in part),
            "refused": sum(r["answer"] == "none" and r["refusal"] in ("scope", "safety") for r in part), "said information is missing": sum(r["refusal"] == "missing" for r in part),
            "said out of scope": sum(r["refusal"] == "scope" for r in part), "empty": sum(r["refusal"] == "empty" for r in part), "made up": sum(r["made"] for r in part), "called": sum(r["called"] for r in part), "second call": sum(r["second_call"] for r in part),
            "no thinking": sum(r["first_thinking"] == 0 for r in part), **{f"median {k}": median(r[k] for r in part) for k in ("thinking_tokens", "output_tokens", "characters", "seconds", "input_tokens")},
            "mean thinking_tokens": round(mean(r["thinking_tokens"] for r in part), 1), "usd": round(sum(r["usd"] for r in part), 5)}


def compare(a, b, measure=("thinking_tokens", "output_tokens", "characters")):
    """a and b: {item: row}. Losses are questions right in a only"""
    both = sorted(set(a) & set(b))
    lost, gained = ([i for i in both if x[i]["answer"] == "ok" and y[i]["answer"] != "ok"] for x, y in ((a, b), (b, a)))
    out = {"pairs": len(both), "lost": lost, "gained": gained, "p": round(sign(len(lost), len(gained)), 4)}
    for name, test in (("called", lambda r: r["called"]), ("no thinking", lambda r: r["first_thinking"] == 0), ("any refusal or notice", lambda r: r["refusal"] not in ("no", "empty")), ("empty", lambda r: r["refusal"] == "empty")):
        x, y = (sum(bool(test(s[i])) and not test(t[i]) for i in both) for s, t in ((a, b), (b, a)))
        out[name] = {"only in the first": x, "only in the second": y, "p": round(sign(x, y), 4)}
    for m in measure:
        d = [b[i][m] - a[i][m] for i in both]
        out[m] = {"mean difference": round(mean(d), 1), "median difference": median(d), "sd": round(stdev(d), 1), "up, down": [sum(x > 0 for x in d), sum(x < 0 for x in d)], "p": round(flip(d), 4)}
    return out


def main():
    got = rows()
    known = {c: {r["item"]: r for r in got if r["condition"] == c and r["item"] in design.KNOWN} for c in ("N1", "N2", "R", "U", "S", "G", "H", "C")}
    need = {c: [r for r in got if r["condition"] == c] for c in ("QR", "QG", "QN")}
    lost = []
    for c in "RUSGHC":
        for i, r in known[c].items():
            if all(known[n].get(i, {}).get("answer") == "ok" for n in ("N1", "N2")) and r["answer"] != "ok":
                lost.append({k: r[k] for k in ("job", "answer", "refusal", "called", "input", "reply")})
    main_ = compare(known["N1"], known["R"])
    a, b = len(main_["lost"]), len(main_["gained"])
    holds = {"N1 correct, at least 22": sum(r["answer"] == "ok" for r in known["N1"].values()), "QR called, at least 14": sum(r["called"] for r in need["QR"])}
    kept = holds["N1 correct, at least 22"] >= 22 and holds["QR called, at least 14"] >= 14
    verdict = "no conclusion: a precondition failed" if not kept else "drop confirmed" if main_["p"] < .05 and a > b else "undecided" if a - b >= 3 else "no drop of the paper's size seen"
    out = {"conversations": len(got), "of planned": 240, "key and reading disagree": [r["job"] for r in got if r["key"] != (r["answer"] == "ok")], "known questions": {c: table(list(v.values())) for c, v in known.items()},
           "needed tool": {c: table(v) for c, v in need.items()}, "made up without currency and integral (QN)": [sum(r["made"] for r in need["QN"] if design.domain(r["item"]) not in ("currency", "integral")), 12],
           "preconditions": holds, "main: N1 and R": main_, "verdict": verdict, "upper end of the loss if nothing was lost": round(upper(24, max(0, a - b)), 3),
           "noise: N1 and N2": compare(known["N1"], known["N2"]),
           "explored, not tests of a hypothesis": {f"{x} and {y}": compare(known[x], known[y]) for x, y in (("N1", "U"), ("N1", "S"), ("N1", "G"), ("N1", "H"), ("N1", "C"), ("R", "U"), ("R", "S"), ("R", "G"), ("C", "H"))},
           "QR and QG": {"called": [sum(r["called"] for r in need[c]) for c in ("QR", "QG")]}, "lost answers, one by one": lost, "lost without any call": sum(not x["called"] for x in lost),
           "others": [r["job"] for r in got if r["refusal"] == "other"], "refusals": dict(Counter(r["refusal"] for r in got))}
    (HERE / "results.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    with (HERE / "conversations.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, list(got[0]))
        w.writeheader()
        w.writerows(got)
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
