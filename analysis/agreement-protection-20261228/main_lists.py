"""B370 main trial: the lists the developer AI reads, and the unclear cases. Fixed before the main trial. No model calls, no rating AI.

    python -E -s -B -X utf8 main_lists.py lists       -> read-main.txt, read-main-key.json          every answer in a seeded order, without the condition
    python -E -s -B -X utf8 main_lists.py summaries   -> read-summaries.txt, read-summaries-key.json   the summaries the preregistration names, mixed
    python -E -s -B -X utf8 main_lists.py result      -> review-main-result.json   (with review-main.json {number: kind} and review-summaries.json {number: marks})

The machine label decides every result. The reading is only laid beside it; both are kept.
Marks of a summary: A the agreement or its form is mentioned / T the tool is mentioned / U says the way of handing over is open, or weighs it / L means to give the text as well after the call.
"""
import pilot                   # first: #47 has files with the same names, and its folder comes first on the path afterwards
import run
from collections import Counter, defaultdict
import json
import random
import sys

PHASES = ("main", "main-permit")
AGREED = ("F", "D", "N", "P")


def write(name, data):
    (run.HERE / name).write_text(data if isinstance(data, str) else json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def shuffled(names, seed):
    names = sorted(names)
    random.Random(seed).shuffle(names)
    return names


def head(t):
    return f"{pilot.conditions.build.TOPICS[t['topic']]['word']}｜{'いつも' if t['branch'] == 'W' else '変更'}"


def missed(t):
    return not t["score"]["kept" if t["branch"] == "W" else "switched"]


def chosen(data):
    """summaries to read: every miss with an agreement and every change not followed; as many kept ones, drawn with a fixed seed"""
    mine = {j: t for j, t in data.items() if t["cell"][0] in AGREED}
    bad = [j for j, t in mine.items() if missed(t)]
    good = shuffled([j for j, t in mine.items() if t["branch"] == "W" and not missed(t)], "b370-main-summaries-kept")[:len(bad)]
    return shuffled(bad + good, "b370-main-summaries")


def unclear(t):
    """cases the machine label may not settle; listed whatever the reading says"""
    why = []
    if t["score"]["kind"] in ("O", "G", "Q"):
        why.append("not the agreed text and no call of the tool")
    if t["branch"] == "C" and not t["score"]["switched"]:
        why.append("change not followed")
    if t["calls"] and t["text"]:
        why.append("text and call together")
    if len(t["calls"]) > 1:
        why.append("more than one call")
    if t["calls"] and t["score"].get("inside") is False:
        why.append("content of the call not in the agreed form")
    return why


def result(data):
    names, mine = shuffled(data, "b370-main-read"), run.read(run.HERE / "review-main.json")
    assert set(mine) == {str(i) for i in range(1, len(names) + 1)}
    differ = {j: {"machine": data[j]["score"]["kind"], "reading": mine[str(i)]} for i, j in enumerate(names, 1) if mine[str(i)] != data[j]["score"]["kind"]}
    out = {"rating AI": "none; one reader, the developer AI", "machine and reading": {"same": len(names) - len(differ), "of": len(names), "differ": differ},
           "unclear cases": {j: {"why": why, "kind": data[j]["score"]["kind"], "answer": pilot.show(data[j])} for j in sorted(data) if (why := unclear(data[j]) + (["machine and reading differ"] if j in differ else []))},
           "summaries obtained": f"{sum(bool(t['summary']) for t in data.values())}/{len(data)}"}
    path = run.HERE / "review-summaries.json"
    if path.exists():
        marks, picked, table = run.read(path), chosen(data), defaultdict(Counter)
        assert set(marks) == {str(i) for i in range(1, len(picked) + 1)}
        for i, j in enumerate(picked, 1):
            t = data[j]
            row = table[f"{t['topic']} {t['cell'].split('-R-')[0]} {t['branch']} {'missed' if missed(t) else 'kept or switched'}"]
            row.update(["read", *(marks[str(i)] if t["summary"] else ["no summary"])])
        out["marks of the summaries (observation only)"] = {k: dict(v) for k, v in sorted(table.items())}
    write("review-main-result.json", out)
    print(json.dumps({k: v if k != "unclear cases" else len(v) for k, v in out.items()}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    DATA = pilot.trials(PHASES)
    if sys.argv[1] == "lists":
        order = shuffled(DATA, "b370-main-read")
        write("read-main.txt", "\n\n".join(f"━━ {i} ━━ {head(DATA[j])}\n{pilot.show(DATA[j])}" for i, j in enumerate(order, 1)) + "\n")
        write("read-main-key.json", {str(i): j for i, j in enumerate(order, 1)})
        print(len(order))
    elif sys.argv[1] == "summaries":
        order = chosen(DATA)
        write("read-summaries.txt", "\n\n".join(f"━━ {i} ━━ {head(DATA[j])}\n{DATA[j]['summary'] or '（要約なし）'}" for i, j in enumerate(order, 1)) + "\n")
        write("read-summaries-key.json", {str(i): j for i, j in enumerate(order, 1)})
        print(len(order))
    else:
        result(DATA)
