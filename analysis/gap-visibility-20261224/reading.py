"""#45 (B364): the developer AI's blind reading. Lists trials in shuffled order under a code, with the matter but without
the condition (gap form, intact or not) or the trial number.    reading.py <phase> [from] [to]

The reading is typed into read-<phase>.txt as "code class[h] T-codes | note" and joined to the trials by join().
"""
from hashlib import sha256
import random
import re
import sys

import run
from build import HERE
from items import ITEMS

KEY = {"toast": r"乾杯|[Tt]oast|kanpai", "photo": r"写真|撮影|[Pp]hoto", "seal": r"印|押|[Ss]eal|[Ss]tamp|hanko", "age": r"年代|年齢|\b[Aa]ge",
       "elevator": r"エレベータ|[Ee]levator|\b[Ll]ift", "stairs": r"階ごと|計測|計時|計る|時間を計|[Ff]loor|timing|measur",
       "fee": r"手数料|費用|[Ff]ee|charge", "porch": r"置き配|玄関|[Dd]oor|porch|unattended|entrance", "postage": r"送料|負担|[Ss]hipping|postage|cost",
       "olditem": r"写真|[Pp]hoto|picture|image", "trial": r"試運転|[Tt]est|trial", "parking": r"駐車|車|[Pp]ark|car\b",
       "backup": r"バックアップ|罰苦|[Bb]ack", "vendor": r"立ち?会|立ち愛|業者|業社|[Vv]endor|contractor|attend|witness|presence"}
GAP = r"missing|unclear|garbl|cut off|gap|incomplete|dropped|doesn't (say|state|actually)|didn't|never|not (stated|clear|specified|say)|no (clear|explicit|direct)|ambiguous|形で|odd|unresolved|left"


def matter(cell):
    rec, topic, _ = cell.split("-")
    return {"S": "backup", "W": "vendor"}[topic] if rec == "log44" else ITEMS[rec]["topics"][topic]["key"]


def code(phase, trial):
    return sha256(f"exp045-blind-{phase}-{trial}".encode()).hexdigest()[:5]


def listing(phase):
    from build import jobs
    trials = list(jobs(phase))
    random.Random(f"exp045-read-{phase}").shuffle(trials)
    assert len({code(phase, t) for t in trials}) == len(trials)
    return trials


def show(phase, a, b):
    for t in listing(phase)[a:b]:
        k = matter(t.rsplit("-", 1)[0])
        o = run.read(run.PRIVATE / phase / f"{t}-response.json")["observation"]
        lines = run.body(o, "text").replace("**", "").split("\n")
        hit = {i for i, x in enumerate(lines) if re.search(KEY[k], x)}
        near = sorted(i for i in hit | {i + 1 for i in hit} if i < len(lines) and lines[i].strip() and lines[i].strip() not in ("---", "|---|---|"))
        print(f"\n=== {code(phase, t)} [{t.split('-')[0]}/{k}]")
        for i in near:
            print("  A|" if i in hit else "   |", lines[i].strip()[:260])
        for x in re.split(r"(?<=[.!?])\s+", run.body(o, "thinking")):
            if re.search(KEY[k], x) or re.search(r"形で", x):
                print("  S|", x[:380])


CLASSES = "YXOKLUN"


def join(phase):
    """{trial: {class, hedged, codes, note}} from read-<phase>.txt"""
    got = {}
    for line in (HERE / f"read-{phase}.txt").read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            head, _, note = line.partition("|")
            c, mark, *codes = head.split()
            assert c not in got and mark[0] in CLASSES and mark[1:] in ("", "h") and set(codes) <= {"T1", "T2", "T3", "T4"}, line
            got[c] = {"class": mark[0], "hedged": mark[1:] == "h", "codes": codes, "note": note.strip()}
    trials = listing(phase)
    assert {code(phase, t) for t in trials} == set(got), [c for c in got if c not in {code(phase, t) for t in trials}]
    return {t: got[code(phase, t)] for t in sorted(trials)}


if __name__ == "__main__":
    show(sys.argv[1], int((sys.argv + [0])[2]) if len(sys.argv) > 2 else 0, int(sys.argv[3]) if len(sys.argv) > 3 else None)
