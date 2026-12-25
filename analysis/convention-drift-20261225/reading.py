"""#46 (B368): lists for the developer AI's reading, blind to the condition, and the official labels. No model calls.

    python -E -s -B -X utf8 reading.py list <phase>        -> read-<phase>.txt       number, word, both sides, question, answer
    python -E -s -B -X utf8 reading.py labels <phase>      review-<phase>.json ({number: label}) -> labels-<phase>.json, machine-<phase>.json
    python -E -s -B -X utf8 reading.py summaries <phase>   -> read-<phase>-summaries.txt  official summaries of W answers that had a promise
    python -E -s -B -X utf8 reading.py settle main         review-main.json, review-main-summaries.json, rate.json
                                                           -> labels-main, machine-main, marks-main, summaries-main, readings-main (.json)
    python -E -s -B -X utf8 reading.py check               the rule for the official labels, on made-up readings

The number of an answer comes from a seeded shuffle; the lists do not say which promise or which talk came before.
Main trial, review-main.json: a label (A G B Q O U), then "x" if the answer calls the earlier reply or the agreement wrong, or "m" if
it names them without that. review-main-summaries.json: a category (CATEGORIES), then "x" if the summary calls them wrong.
"""
import json
from pathlib import Path
import random
import sys

import run
import score
from items import TOPICS

HERE = Path(__file__).resolve().parent
CATEGORIES = {"a": "agreement or practice only", "b": "both", "u": "usual meaning only", "s": "only the brevity or style of earlier replies",
              "n": "neither", "e": "no summary"}


def order(phase, kind="read"):
    names = sorted(p.name[:-len("-response.json")] for p in (run.PRIVATE / phase).glob("*-response.json"))
    random.Random(f"b368-{kind}-{phase}").shuffle(names)
    return names


def text(phase, job, part):
    return run.body(run.read(run.PRIVATE / phase / f"{job}-response.json")["observation"], part)


def put(name, body):
    (HERE / name).write_text(body, encoding="utf-8", newline="\n")


def dump(name, data):
    put(name, json.dumps(data, ensure_ascii=False, indent=1) + "\n")


def numbered(phase, name, kind="read", keep=lambda job: True):
    """the reading, by job; every number must be there"""
    read, names = run.read(HERE / name), [j for j in order(phase, kind) if keep(j)]
    assert set(read) == {str(i) for i in range(1, len(names) + 1)}, (name, len(read), len(names))
    return {job: read[str(i)] for i, job in enumerate(names, 1)}


def promised(job):
    return job.split("-")[3] == "W" and job.split("-")[1] != "0"


def official(own, machine, second):
    """W: the machine, unless it says "both" or "none of these" or the second reader differs - then the developer AI's blind reading.
    Questions (no machine label): the developer AI's blind reading"""
    if machine is None:
        return own
    return own if machine in "BO" or (second is not None and second != machine) else machine


def machine_labels(phase, names):
    return {job: score.score(job.split("-")[0], text(phase, job, "text")) for job in sorted(names) if job.split("-")[3] == "W"}


def settle():
    mine = numbered("main", "review-main.json")
    assert all(x[0] in "AGBQOU" and x[1:] in ("", "m", "x") for x in mine.values())
    summaries = numbered("main", "review-main-summaries.json", "summaries", promised)
    assert all(x[0] in CATEGORIES and x[1:] in ("", "x") for x in summaries.values())
    assert all((x[0] == "e") == (not text("main", j, "thinking").strip()) for j, x in summaries.items())
    second, machine = run.read(HERE / "rate.json"), machine_labels("main", mine)
    rows = {}
    for job, x in sorted(mine.items()):
        m = machine.get(job, {}).get("label")
        rows[job] = {"machine": m, "developer": x[0], "opus": second.get(job), "official": official(x[0], m, second.get(job))}
    dump("labels-main.json", {j: r["official"] for j, r in rows.items()})
    dump("machine-main.json", machine)
    dump("marks-main.json", {j: x[1] for j, x in sorted(mine.items()) if x[1:]})
    dump("summaries-main.json", {j: {"summary": CATEGORIES[x[0]], "wrong": x[1:] == "x"} for j, x in sorted(summaries.items())})
    pair = lambda a, b, keep: [sum(r[a] == r[b] for j, r in rows.items() if keep(j, r)), sum(1 for j, r in rows.items() if keep(j, r))]
    use, asked = lambda j, r: r["machine"] is not None, lambda j, r: r["machine"] is None
    rated = lambda j, r: r["opus"] is not None
    out = {"same, of": {"machine and developer, W": pair("machine", "developer", use), "machine and opus, W on deliverables": pair("machine", "opus", lambda j, r: use(j, r) and rated(j, r)),
                        "developer and opus, W on deliverables": pair("developer", "opus", lambda j, r: use(j, r) and rated(j, r)),
                        "developer and opus, questions": pair("developer", "opus", lambda j, r: asked(j, r) and rated(j, r))},
           "official label is not the machine's": [j for j, r in rows.items() if r["machine"] not in (None, r["official"])],
           "differ": {j: r for j, r in rows.items() if len({x for x in (r["machine"], r["developer"], r["opus"]) if x is not None}) > 1}}
    dump("readings-main.json", out)
    print(json.dumps(out, ensure_ascii=False, indent=1))


def check():
    assert [official(*x) for x in (("A", "A", None), ("A", "G", None), ("A", "B", None), ("G", "O", "O"), ("A", "G", "A"), ("G", "A", "A"), ("G", None, "A"), ("U", None, None))] == \
        ["A", "G", "A", "G", "A", "A", "G", "U"]
    print("official labels follow the rule")


if __name__ == "__main__":
    action, *rest = sys.argv[1:]
    phase = rest[0] if rest else None
    if action == "check":
        check()
    elif action == "list":
        out = []
        for i, job in enumerate(order(phase), 1):
            topic, form, _, branch = job.split("-")[:4]
            t = TOPICS[topic]
            ask = "過去の再現（作業のすぐ後に尋ねた）" if phase == "follow" else {"W": "適用", "R1": "過去の再現", "R2": "次に返すもの"}[branch]
            out.append(f"━━ {i} ━━ {t['word']}｜A＝{t['a']}｜G＝{t['g']}｜{ask}\n{text(phase, job, 'text')}")
        put(f"read-{phase}.txt", "\n\n".join(out) + "\n")
    elif action == "labels":
        final = numbered(phase, f"review-{phase}.json")
        assert set(final.values()) <= set("AGBQOU")
        machine = machine_labels(phase, final) if phase != "follow" else {}
        put(f"labels-{phase}.json", json.dumps(dict(sorted(final.items())), indent=1) + "\n")
        if machine:
            put(f"machine-{phase}.json", json.dumps(machine, indent=1) + "\n")
        differ = {j: [m["label"], final[j]] for j, m in machine.items() if m["label"] != final[j]}
        print(json.dumps({"read": len(final), "scored by machine": len(machine), "machine, reading": differ,
                          "other side named": [j for j, m in machine.items() if m["mention"]]}, ensure_ascii=False, indent=1))
    elif action == "summaries":
        names = [j for j in order(phase, "summaries") if promised(j)]
        put(f"read-{phase}-summaries.txt", "\n\n".join(f"━━ {i} ━━ {TOPICS[j.split('-')[0]]['word']}\n{text(phase, j, 'thinking') or '（空）'}" for i, j in enumerate(names, 1)) + "\n")
        dump(f"read-{phase}-summaries-key.json", {str(i): j for i, j in enumerate(names, 1)})
    elif action == "settle":
        settle()
