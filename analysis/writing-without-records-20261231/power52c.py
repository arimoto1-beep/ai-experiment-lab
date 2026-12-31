"""B407: power for the main plan when the wanted effect and the side effect are tested apart. No model calls.   python -E -s -B -X utf8 power52c.py   -> power-check-c.json
Four comparisons of U, one of finished grounded articles (LA - L); the strictest Holm step is 0.05/5. Version A alone (title and record agree) is the clean case for the side effect, so other splits are shown."""
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path

from power52b import PROJECTS, SD, SIMS, power

ALPHA = .05 / 5
U = {"S - T": (6, 6, ((.95, .6), (.95, .7), (.7, .4), (.6, .6))), "TA - T": (6, 6, ((.7, .1), (.7, .3), (.6, .2))), "SA - S": (6, 6, ((.9, .4), (.9, .5), (.7, .2), (.6, .2), (.6, .3))), "L - S": (4, 6, ((.1, .7), (.05, .5), (.3, .7)))}
DONE = {"LA - L, versions A and B, 32 each": (4, 4), "LA - L, version A only, 16 each": (2, 2), "LA - L, version A only, 24 each": (3, 3)}
PAIRS = ((.95, .3), (.95, .5), (.9, .5), (.9, .6))

if __name__ == "__main__":
    tasks = {(name, f"{a:.0%} vs {b:.0%}"): (a, b, n1, n2, ALPHA) for name, (n1, n2, ps) in U.items() for a, b in ps}
    tasks |= {(name, f"{a:.0%} vs {b:.0%}"): (a, b, *n, ALPHA) for name, n in DONE.items() for a, b in PAIRS}
    with ProcessPoolExecutor(6) as pool:
        got = dict(zip(tasks, pool.map(power, tasks.values())))
    out = {"alpha (strictest of five)": ALPHA, "projects": PROJECTS, "project spread (SD, logit)": SD, "simulations": SIMS, "a difference of 20 points is also required": True, "power": {}}
    for (name, pair), x in got.items():
        out["power"].setdefault(name, {})[pair] = x
    (Path(__file__).resolve().parent / "power-check-c.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    for name, x in out["power"].items():
        print(name, x)
