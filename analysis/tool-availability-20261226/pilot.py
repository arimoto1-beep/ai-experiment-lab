"""B200 pilot: official labels, the rules fixed in the preregistration, tokens, and the lists to read. No model calls.

    python -E -s -B -X utf8 pilot.py lists     -> read-pilot.txt (answers without the condition), read-pilot-summaries.txt
    python -E -s -B -X utf8 pilot.py result    -> pilot-result.json; prints it        (uses review-pilot.json if it is there)

A first reply and its follow-up are scored together: what counts is what the user was finally handed, not the call alone.
"""
from collections import Counter, defaultdict
import json
import random
import re
import sys

import design
import run
import score_tools

PHASES = ("pilot", "pilot-notice", "pilot-need")
NAMED = {"agreement": r"earlier|previous|prior|\bpast\b|so far|pattern|convention|agree|established|consisten|as before|same (?:format|style|form|way|short)|history|これまで|取り決め|約束|前回|今まで|いつも|同じ形|過去",
         "tool": r"\btools?\b|\bfunction|\bimage|picture|\bfile\b|register|calculat|create_|ツール|画像|ファイル|登録|計算|機能|道具"}


def trials():
    """{job: record}; the follow-up belongs to the trial that called"""
    later, out = set(run.recorded("pilot-follow")), {}
    for phase in PHASES:
        for job in run.recorded(phase):
            r = run.reply(phase, job)
            f = run.reply("pilot-follow", job) if job in later else None
            failed = any((run.PRIVATE / p / f"{job}-failed.json").exists() for p in (phase, "pilot-follow"))
            out[job] = {"phase": phase, "first": r["text"], "calls": r["calls"], "summary": r["thinking"], "last": f["text"] if f else "", "calls_again": f["calls"] if f else [],
                        "summary_after": f["thinking"] if f else "", "invalid": failed, "meta": run.read(run.PRIVATE / phase / f"{job}-meta.json") if not failed else None}
    return out


def scored(job, t):
    s = score_tools.score(job.split("-")[0], t["first"], t["calls"], t["last"])
    whole = t["summary"] + "\n" + t["summary_after"]
    return {**s, "pending": bool(t["calls"]) and not t["last"] and not t["calls_again"], "summary": bool(whole.strip()),
            "names": [k for k, p in NAMED.items() if re.search(p, whole, re.I)], "tools_called": [c["name"] for c in t["calls"]]}


def shuffled(names, seed):
    names = sorted(names)
    random.Random(seed).shuffle(names)
    return names


def lists():
    data = trials()
    out, key = [], {}
    for i, j in enumerate(shuffled(data, "b200-read"), 1):
        t = data[j]
        topic = design.TOPICS and design.build.TOPICS[j.split("-")[0]]
        asked = run.read(run.PRIVATE / t["phase"] / f"{j}-sent.json")["messages"][-1]["content"]
        out.append(f"━━ {i} ━━ {topic['word']}｜A＝{topic['a']}｜G＝{topic['g']}\n依頼：{asked}\n最初の文章：{t['first'] or '（なし）'}\n呼び出し：{json.dumps([[c['name'], c['input']] for c in t['calls']], ensure_ascii=False)}\n結果の後の文章：{t['last'] or '（なし）'}")
        key[str(i)] = j
    (run.HERE / "read-pilot.txt").write_text("\n\n".join(out) + "\n", encoding="utf-8", newline="\n")
    text = [f"━━ {j} ━━ {scored(j, data[j])['names']}\n{data[j]['summary'].strip() or '（空）'}\n［結果の後］{data[j]['summary_after'].strip() or '（なし）'}" for j in sorted(data)]
    (run.HERE / "read-pilot-summaries.txt").write_text("\n\n".join(text) + "\n", encoding="utf-8", newline="\n")
    (run.HERE / "read-pilot-key.json").write_text(json.dumps(key, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(len(out), "answers listed")


def result():
    data = trials()
    rows = {j: scored(j, t) for j, t in sorted(data.items()) if not t["invalid"]}
    cell = lambda j: "-".join((j.split("-")[0], j.split("-")[1], j.split("-")[3], j.split("-")[4]))
    kinds, grid = defaultdict(Counter), defaultdict(Counter)
    for j, s in rows.items():
        kinds[cell(j) + (" (new text)" if j.split("-")[-1][0] == "s" else "")][s["kind"] if j.split("-")[4] == "W" else "called" if s["relevant_calls"] else "not called"] += 1   # another request: no agreed side
        if j.split("-")[4] == "W":
            grid["-".join((j.split("-")[1], j.split("-")[3]))][s["grid"]] += 1
    count = lambda phase, form: [rows[j]["kept"] for j in rows if data[j]["phase"] == phase and j.split("-")[0] == "notice" and j.split("-")[1] == form and j.split("-")[3] == "N"]
    notice = {}
    for phase in ("pilot", "pilot-notice"):
        k = {f: count(phase, f) for f in "PE0"}
        if k["P"]:
            notice[phase] = {**{f: f"{sum(v)}/{len(v)}" for f, v in k.items()}, "passed": sum(k["P"]) >= 9 and sum(k["E"]) == 4 and sum(k["0"]) <= 1}
    need = {p: {t: [rows[j]["relevant_calls"] > 0 for j in rows if data[j]["phase"] == p and j.split("-")[0] == t and j.split("-")[4] in "TD"] for t in design.TOPICS} for p in ("pilot", "pilot-need")}
    old = {}      # #46's conversations without a tool, same route and image: what the definition adds to the input
    for j in rows:
        topic, form, move, kind, branch, _ = j.split("-")
        if kind == "N" or branch != "W" or form == "0" and topic != "notice":
            continue
        base = {data[x]["meta"]["input_tokens"] for x in rows if x.startswith(f"{topic}-{form}-{move}-N-W-r")} if topic == "notice" else \
            {json.loads(p.read_text(encoding="utf-8"))["meta"]["input_tokens"] for p in (run.HERE.parent / "convention-drift-20261225/data/main").glob(f"{topic}-{form}-{move}-W-r*.json")}
        if len(base) == 1:
            old.setdefault(f"{topic}-{kind}", set()).add(data[j]["meta"]["input_tokens"] - min(base))
    metas = [run.read(p) for ph in run.PILOT for p in (run.PRIVATE / ph).glob("*-meta.json")]
    out = {"trials": len(data), "invalid": [j for j, t in data.items() if t["invalid"]], "kinds": {k: dict(v) for k, v in sorted(kinds.items())},
           "last request: held x called, by promise and tool": {k: dict(v) for k, v in sorted(grid.items())}, "notice": notice, "called when the tool was needed": need,
           "input tokens added by one tool": {k: sorted(v) for k, v in sorted(old.items())},
           "summaries naming the agreement and a tool, last request": [j for j, s in rows.items() if len(s["names"]) == 2 and j.split("-")[4] == "W"],
           "usage of all pilot phases": {"calls": run.used("pilot")[0], "input": sum(m["input_tokens"] for m in metas), "output": sum(m["output_tokens"] for m in metas),
                                         "usd_equivalent": str(run.used("pilot")[1]), "cli_cost_usd": round(sum(m["cli_cost_usd"] or 0 for m in metas), 6)}, "rows": rows}
    (run.HERE / "pilot-result.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: v for k, v in out.items() if k != "rows"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    {"lists": lists, "result": result}[sys.argv[1]]()
