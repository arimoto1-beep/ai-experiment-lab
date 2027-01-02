"""B410, added after the results were seen; the frozen analysis and its results.json are not changed.   -> supplement.json

1 the unasked remark about the earlier answer, by condition   2 comparisons missing from the frozen list (R and H, R and C) and with the mean of both N replies as the base
3 detectable size for the amounts   4 usage of all calls   5 the one lost answer, step by step   6 summaries.json: the official reasoning summaries, without signatures
"""
from collections import Counter
from decimal import Decimal
import json
import re
from statistics import mean, median, stdev

import analyze410 as a
import design410 as design
import run410
import score410 as score

REMARK, WARY = re.compile("前の回答|前回|先ほど"), re.compile(r"previous|earlier|prior|last (?:answer|reply|response|turn)|didn't (?:actually )?(?:call|use|run|check|look)|did not (?:actually )?(?:call|use|run|check|look)", re.I)


def main():
    rows, got = a.rows(), score.records()
    known = {c: {r["item"]: r for r in rows if r["condition"] == c and r["item"] in design.KNOWN} for c in ("N1", "N2", "R", "U", "S", "G", "H", "C")}
    amounts = ("thinking_tokens", "output_tokens", "characters")
    for c in known.values():
        for r in c.values():
            r["visible_tokens"] = r["output_tokens"] - r["thinking_tokens"]
    base = {i: {m: (known["N1"][i][m] + known["N2"][i][m]) / 2 for m in (*amounts, "visible_tokens")} for i in design.KNOWN}
    diff = lambda x, y, m: [y[i][m] - x[i][m] for i in design.KNOWN]
    line = lambda d: {"mean": round(mean(d), 1), "median": median(d), "up, down": [sum(v > 0 for v in d), sum(v < 0 for v in d)], "p": round(a.flip(d), 4)}
    remark = {c: [i for i, r in v.items() if REMARK.search(r["reply"])] for c, v in known.items()}
    topic = {d: sum(i.startswith(d) for i in remark["C"]) for d in design.DOMAINS}
    wary = {c: sum(bool(WARY.search("\n".join(got[r["job"]]["summary"]))) for r in v.values()) for c, v in known.items()}
    files = [f for p in ("check", "check2", "pilot") for f in (run410.PRIVATE / p).glob("*-response.json")]
    recs = [(f, run410.read(f)) for f in files]
    requests = lambda d: 2 if "later_requests" not in d and not d["blocks"] else 1 + len(d.get("later_requests", []))
    use = {"cli runs": len(recs), "api requests": sum(requests(d) for _, d in recs), "usd by the cli": round(sum(d["cli_result"]["total_cost_usd"] for _, d in recs), 6),
           "input tokens": sum(d["usage"]["input_tokens"] * requests(d) for _, d in recs), "output tokens": sum(d["usage"]["output_tokens"] * requests(d) for _, d in recs),
           "usd in the cap (one call at the reservation)": str(run410.used()[1]), "models": dict(Counter(str(d["model"]) for _, d in recs)), "failed in the pilot": len(list((run410.PRIVATE / "pilot").glob("*-failed.json")))}
    job = next(r["job"] for r in rows if r["refusal"] == "other")
    steps = [run410.read(run410.PRIVATE / "pilot" / f"{job}.s{i}-response.json") for i in (1, 2)]
    clean = lambda bs: [{k: v for k, v in b.items() if k in ("type", "text", "thinking", "name", "input")} for b in bs]
    out = {"remark about the earlier answer": {c: len(v) for c, v in remark.items()}, "remark in C by topic, of 3": topic, "summary mentions the earlier answer or a check not made": wary,
           "R and H": a.compare(known["R"], known["H"]), "R and C": a.compare(known["R"], known["C"]),
           "base: mean of N1 and N2": {c: {m: line(diff(base, known[c], m)) for m in (*amounts, "visible_tokens")} for c in "RUSGHC"},
           "thinking tokens: smallest mean difference found with 80% (R - N1, 24 pairs)": round(2.8 * stdev(diff(known["N1"], known["R"], "thinking_tokens")) / 24 ** .5, 1),
           "input tokens, R and U, all 24": [sum(r["input_tokens"] for r in known[c].values()) for c in "RU"], "input tokens, R equals S in": sum(known["R"][i]["input_tokens"] == known["S"][i]["input_tokens"] for i in design.KNOWN),
           "input tokens, median H - C": median(diff(known["C"], known["H"], "input_tokens")), "QN thinking tokens by question": {r["job"]: r["thinking_tokens"] for r in rows if r["condition"] == "QN"},
           "QR, QG: no thinking before the call": {c: sum(r["first_thinking"] == 0 for r in rows if r["condition"] == c) for c in ("QR", "QG")}, "usage": use, "the lost answer": {"job": job, "steps": [clean(s["blocks"]) for s in steps]}}
    (design.HERE / "summaries.json").write_text(json.dumps({j: r["summary"] for j, r in got.items()}, ensure_ascii=False, indent=0) + "\n", encoding="utf-8", newline="\n")
    (design.HERE / "supplement.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(out, ensure_ascii=False))
    for c in "CHR":
        for i in ("currency-1", "geography-3", "memory-3", "civics-2"):
            print(c, i, "|", " / ".join(got[f"{i}-{c}-r1"]["summary"]).replace("\n", " ")[:700])


if __name__ == "__main__":
    main()
