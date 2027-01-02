"""B415: what the planned numbers of replies can show. No model calls.   python -E -s -B -X utf8 power415.py   -> power.json (under a minute)

Noise and its heavy tails come from #53's replies: per question, log(characters) of R minus U (no difference was seen between them), high and low, divided by sqrt 2.
The tool's effect is set to #53's 0.79; it varies between questions with the sd left over in N to U after that noise. Paired t tests stand in for the registered sign-flip test."""
import csv
import json
from math import exp, log
from pathlib import Path
import random
from statistics import mean, median, stdev

HERE = Path(__file__).resolve().parent
PAST = HERE.parent / "unneeded-tools-main-20270102/conversations.csv"
RNG, RUNS, TOOL, HALF = random.Random(415), 2000, log(.79), log(.89)
CUT = {24: (2.069, 2.886, 1.714), 80: (1.990, 2.709, 1.664)}          # t: two-sided .05, two-sided .05 / 6, 90% interval; 23 and 79 degrees of freedom


def past():
    with PAST.open(encoding="utf-8-sig", newline="") as f:
        x = {(r["condition"], r["effort"], r["item"]): log(int(r["characters"])) for r in csv.DictReader(f) if r["condition"] != "QR"}
    items = sorted({k[2] for k in x})
    noise = [(x["R", e, i] - x["U", e, i]) / 2 ** .5 for e in ("high", "low") for i in items]
    change = [x["U", "high", i] - x["N", "high", i] for i in items]
    middle = mean(noise)
    return [v - middle for v in noise], max(0.0, stdev(change) ** 2 - 2 * stdev(noise[:80]) ** 2) ** .5


def sample(effect, questions, repeats, noise, spread):
    """RUNS times: mean and standard error over the questions of the log ratio of two conditions"""
    out = []
    for _ in range(RUNS):
        e = RNG.choices(noise, k=2 * questions * repeats)
        d = [RNG.gauss(effect, spread) + (sum(e[2 * i * repeats:(2 * i + 1) * repeats]) - sum(e[(2 * i + 1) * repeats:2 * (i + 1) * repeats])) / repeats for i in range(questions)]
        out.append((mean(d), stdev(d) / questions ** .5))
    return out


def main():
    noise, spread = past()
    out = {"sd of one reply, log characters": round(stdev(noise), 3), "sd of the effect between questions": round(spread, 3), "runs": RUNS}
    share = lambda x: round(mean(x), 2)
    for q, k in ((24, 1), (80, 1), (80, 2), (80, 3)):
        t05, holm, t90 = CUT[q]
        whole, half, none = (sample(e, q, k, noise, spread) for e in (TOOL, TOOL / 2, 0))
        out[f"{q} questions x {k}"] = {
            "finds the tool's whole effect (0.79), p < .05": share(m / s < -t05 for m, s in whole), "the same, Holm's hardest step": share(m / s < -holm for m, s in whole),
            "finds half of it (0.89), p < .05": share(m / s < -t05 for m, s in half), "the same, Holm's hardest step ": share(m / s < -holm for m, s in half),
            "no effect: shown to lie within 0.89 to 1.12 (90% interval)": share(m - t90 * s > HALF and m + t90 * s < -HALF for m, s in none),
            "95% interval when the ratio is 1": [round(exp(-median(s for _, s in none) * t05), 2), round(exp(median(s for _, s in none) * t05), 2)]}
    (HERE / "power.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
