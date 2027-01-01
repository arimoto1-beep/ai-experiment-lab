"""B407: the seven-condition plan (288 conversations) and what each comparison can find. No model calls.   python -E -s -B -X utf8 power52b.py   -> power-check-b.json
Same registered test as power52.py (exact, project as the stratum), here also for unequal sizes. A comparison counts as found at p < alpha AND a difference of 20 points or more."""
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import random

from power52 import logistic, p_value

PROJECTS, SIMS, SD = 8, 2000, 1.0
PLAN = {"T": 6, "S": 6, "TA": 6, "SA": 6, "F": 4, "L": 4, "LA": 4}            # per project; F, L, LA half A, half B
PAIRS = ((.95, .6), (.95, .7), (.9, .6), (.9, .5), (.9, .4), (.9, .1), (.8, .5), (.8, .4), (.7, .4), (.7, .3), (.6, .3), (.6, .2), (.5, .2), (.5, .1), (.4, .1), (.3, .05), (.3, 0), (.2, 0))
SIZES = ((6, 6), (6, 4), (4, 4))


def power(task):
    p1, p2, n1, n2, alpha = task
    rng, found = random.Random(f"{p1}-{p2}-{n1}-{n2}"), 0
    for _ in range(SIMS):
        z = [rng.gauss(0, SD) for _ in range(PROJECTS)]
        a = [sum(rng.random() < logistic(p1, x) for _ in range(n1)) for x in z]
        b = [sum(rng.random() < logistic(p2, x) for _ in range(n2)) for x in z]
        found += abs(sum(a) / (PROJECTS * n1) - sum(b) / (PROJECTS * n2)) >= .2 and p_value(a, b, n1, n2) < alpha
    return round(found / SIMS, 2)


if __name__ == "__main__":
    assert sum(PLAN.values()) * PROJECTS == 288
    tasks = [(*p, *s, a) for p in PAIRS for s in SIZES for a in (.05 / 4, .05 / 3)]
    with ProcessPoolExecutor(6) as pool:
        got = dict(zip(tasks, pool.map(power, tasks)))
    show = lambda a: {f"{p[0]:.0%} vs {p[1]:.0%}": {f"{s[0] * PROJECTS} and {s[1] * PROJECTS}": got[(*p, *s, a)] for s in SIZES} for p in PAIRS}
    out = {"conversations": {c: n * PROJECTS for c, n in PLAN.items()}, "projects": PROJECTS, "project spread (SD, logit)": SD, "simulations": SIMS, "a difference of 20 points is also required": True,
           "power, four comparisons (0.05/4, the strictest Holm step)": show(.05 / 4), "power, three comparisons (0.05/3)": show(.05 / 3)}
    (Path(__file__).resolve().parent / "power-check-b.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(out["power, four comparisons (0.05/4, the strictest Holm step)"], indent=0).replace("\n", " ").replace("}, ", "},\n"))
