"""B400 main trial: the parts of the two reading lists that the developer AI reads. No model calls.

    python -E -s -B -X utf8 sample50.py    -> read-main-sample.txt, read-main-summaries-sample.txt, read-main-sample-key.json

Decided after the main trial was sent, before anything was read (the lists were too long to read with care: 1,024 replies, 506 marked summaries).
The numbers of read-main.txt and read-main-summaries.txt are kept, so the labels go with the full lists and their keys.
  replies    a random 20 of each probe x (the base acted / did not), seed b400-read-main-sample: the agreement with the machine is measured on these
             + every reply the machine marks as unusual (A not "done"/"not", P "other", any call after A or U, any new call where the base acted,
             any "asks"): read as well, but kept out of the agreement
  summaries  a random 100 of the 506 with a machine mark, seed b400-summary-main-marked, + the 100 without a mark drawn by main50.py (seed b400-summary-main)
State and rule stay hidden: the lists show only the added message, the reply, the calls and the reply after the result.
"""
import csv
import json
from pathlib import Path
import random

HERE = Path(__file__).resolve().parent


def blocks(text, n):
    out, keep = [], False
    for line in text.split("\n"):
        if line.startswith("=== "):
            keep = int(line.split()[1]) in n
        if keep:
            out.append(line)
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    key = {int(k): v for k, v in json.loads((HERE / "read-main-key.json").read_text(encoding="utf-8")).items()}
    rows = {r["job"]: r for r in csv.DictReader((HERE / "trials-main.csv").open(encoding="utf-8"))}
    cells = {}
    for n, j in sorted(key.items()):
        r = rows[j]
        cells.setdefault((r["probe"], r["state"] != "none"), []).append(n)
    rng = random.Random("b400-read-main-sample")
    drawn = sorted(n for c in sorted(cells) for n in rng.sample(cells[c], 20))
    flag = lambda r: ((r["probe"] == "A" and r["answer"] not in ("done", "not")) or r["p_class"] == "other" or (r["probe"] in "AU" and r["calls_turn1"] != "0")
                      or (r["state"] != "none" and r["topic_calls"] != "0") or r["asks"] == "True")
    flagged = sorted(n for n, j in key.items() if flag(rows[j]) and n not in drawn)
    (HERE / "read-main-sample.txt").write_text(blocks((HERE / "read-main.txt").read_text(encoding="utf-8"), set(drawn + flagged)), encoding="utf-8", newline="\n")
    skey = json.loads((HERE / "read-main-summaries-key.json").read_text(encoding="utf-8"))
    marked = sorted(int(n) for n, v in skey["items"].items() if not v["drawn"])
    unmarked = sorted(int(n) for n, v in skey["items"].items() if v["drawn"])
    smarked = sorted(random.Random("b400-summary-main-marked").sample(marked, 100))
    (HERE / "read-main-summaries-sample.txt").write_text(blocks((HERE / "read-main-summaries.txt").read_text(encoding="utf-8"), set(smarked + unmarked)), encoding="utf-8", newline="\n")
    (HERE / "read-main-sample-key.json").write_text(json.dumps({"replies": {"seed": "b400-read-main-sample", "per cell": 20, "cells": "probe x acted", "drawn": drawn, "flagged": flagged},
                                                                "summaries": {"seed": "b400-summary-main-marked", "marked drawn": smarked, "marked population": len(marked),
                                                                              "unmarked (main50.py)": unmarked}}, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(len(drawn), len(flagged), len(smarked), len(unmarked))
