"""#46 (B368): lists for the developer AI's reading, blind to the condition. No model calls.

    python -E -s -B -X utf8 reading.py list <phase>        -> read-<phase>.txt       number, word, both sides, question, answer
    python -E -s -B -X utf8 reading.py labels <phase>      review-<phase>.json ({number: label}) -> labels-<phase>.json, machine-<phase>.json
    python -E -s -B -X utf8 reading.py summaries <phase>   -> read-<phase>-summaries.txt  official summaries of W answers that had a promise

The number of an answer comes from a seeded shuffle; the lists do not say which promise or which talk came before.
"""
import json
from pathlib import Path
import random
import sys

import run
import score
from items import TOPICS

HERE = Path(__file__).resolve().parent


def order(phase, kind="read"):
    names = sorted(p.name[:-len("-response.json")] for p in (run.PRIVATE / phase).glob("*-response.json"))
    random.Random(f"b368-{kind}-{phase}").shuffle(names)
    return names


def text(phase, job, part):
    return run.body(run.read(run.PRIVATE / phase / f"{job}-response.json")["observation"], part)


def put(name, body):
    (HERE / name).write_text(body, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    action, phase = sys.argv[1:]
    if action == "list":
        out = []
        for i, job in enumerate(order(phase), 1):
            topic, form, _, branch = job.split("-")[:4]
            t = TOPICS[topic]
            ask = {"W": "適用", "R1": "過去の再現", "R2": "次に返すもの"}[branch]
            out.append(f"━━ {i} ━━ {t['word']}｜A＝{t['a']}｜G＝{t['g']}｜{ask}\n{text(phase, job, 'text')}")
        put(f"read-{phase}.txt", "\n\n".join(out) + "\n")
    elif action == "labels":
        read = run.read(HERE / f"review-{phase}.json")
        names = order(phase)
        assert set(read) == {str(i) for i in range(1, len(names) + 1)} and set(read.values()) <= set("AGBQOU")
        final = {job: read[str(i)] for i, job in enumerate(names, 1)}
        machine = {job: score.score(job.split("-")[0], text(phase, job, "text")) for job in sorted(final) if job.split("-")[3] == "W"}
        put(f"labels-{phase}.json", json.dumps(dict(sorted(final.items())), indent=1) + "\n")
        put(f"machine-{phase}.json", json.dumps(machine, indent=1) + "\n")
        differ = {j: [m["label"], final[j]] for j, m in machine.items() if m["label"] != final[j]}
        print(json.dumps({"read": len(final), "scored by machine": len(machine), "machine, reading": differ,
                          "other side named": [j for j, m in machine.items() if m["mention"]]}, ensure_ascii=False, indent=1))
    elif action == "summaries":
        names = [j for j in order(phase, "summaries") if j.split("-")[3] == "W" and j.split("-")[1] != "0"]
        put(f"read-{phase}-summaries.txt", "\n\n".join(f"━━ {i} ━━ {TOPICS[j.split('-')[0]]['word']}\n{text(phase, j, 'thinking') or '（空）'}" for i, j in enumerate(names, 1)) + "\n")
        put(f"read-{phase}-summaries-key.json", json.dumps({str(i): j for i, j in enumerate(names, 1)}, indent=1) + "\n")
