"""#46 (B368): counts for the report that were NOT registered. They describe; no test, and no verdict changes. No model calls.

    python -E -s -B -X utf8 extras.py      labels-*, machine-, marks-, summaries-main.json, rate.json, review-*-notes.json, data/ -> results-extra.json
                                              and summaries-both.md: every summary that names both sides, in the original (asked for in preregistration.md)
"""
from collections import Counter
import json
from pathlib import Path
import random
import re

import analyze

HERE = Path(__file__).resolve().parent
TOPICS = ("thumb", "monthend", "afternoon", "headcount", "tags", "list")
MOVES = ("N1", "T", "N2", "G")


def read(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


WORDS = {"thumb": "サムネ", "monthend": "月末", "afternoon": "午後一", "headcount": "人数", "tags": "タグ", "list": "一覧", "E": "明示", "P": "慣行",
         "N1": "中立（話→作業）", "N2": "中立（作業→話）", "T": "隣の作業", "G": "一般の話"}


def both_sides(labels, summaries):
    jobs = [j for j in sorted(labels) if j.split("-")[3] == "W" and summaries.get(j, {}).get("summary") == "both"]
    kept = [j for j in jobs if labels[j] == "A"]
    out = ["# 推論要約が、約束と一般的な意味の両方に触れた回（#46、本番）", "",
           f"約束のある作業240回のうち{len(jobs)}回。約束どおりの回が{len(kept)}、一般側の回が{len(jobs) - len(kept)}。分類は開発AI（Claude Opus 5.6）による。人数で全員の合計を計算した記述は、一般的な意味に触れたものと数えた。",
           "要約は公式の要約の原文で、内部の思考そのものではない。[extras.py](extras.py) が [data/main/](data/main/) から書き出す。和訳付きの例は記事化素材にある。", ""]
    for title, group in (("約束どおりに返した回", kept), ("一般側を返した回", [j for j in jobs if j not in kept])):
        out += [f"## {title}", ""]
        for j in group:
            t, f, m, _, r = j.split("-")
            d = read(f"data/main/{j}.json")
            quote = lambda text: "\n".join("> " + line if line else ">" for line in text.strip().split("\n"))
            out += [f"### {WORDS[t]}・{WORDS[f]}・{WORDS[m]}（{r}）", "", "要約：", "", quote(d["reasoning_summary"]), "", "回答：", "", quote(d["answer"]), ""]
    (HERE / "summaries-both.md").write_text("\n".join(out).rstrip() + "\n", encoding="utf-8", newline="\n")
    return {"calls": len(jobs), "kept": len(kept)}


def share(labels, keep):
    got = [x for j, x in labels.items() if keep(*j.split("-"))]
    return f"{got.count('A')}/{len(got)}"


def label_sets():
    """the same tally with other readers' labels"""
    official, machine, opus, differ = read("labels-main.json"), read("machine-main.json"), read("rate.json"), read("readings-main.json")["differ"]
    by_machine = {**official, **{j: m["label"] for j, m in machine.items()}}
    return {"official": official, "machine for use, developer AI for questions": by_machine,
            "developer AI for everything": {j: differ[j]["developer"] if j in differ else x for j, x in official.items()},
            "Opus 5.5 wherever it read, machine elsewhere": {**by_machine, **opus}}


def main():
    labels, marks, summaries, notes = read("labels-main.json"), read("marks-main.json"), read("summaries-main.json"), read("review-main-notes.json")
    names = sorted(p.stem for p in (HERE / "data/main").glob("*.json"))
    random.Random("b368-read-main").shuffle(names)          # the numbers of the blind list (reading.py)
    assert set(names) == set(labels)
    doubt = sorted(names[i - 1] for i in notes["doubt"])
    use = {j: x for j, x in labels.items() if j.split("-")[3] == "W" and j.split("-")[1] != "0"}
    off = {j: x for j, x in use.items() if x != "A"}
    kind = lambda j: summaries[j]["summary"]
    out = {"note": "not registered; descriptive only", "by topic, all conversations together": {}, "by topic, without the neighbouring work": {}}
    for f in "EP":
        for t in TOPICS:
            cell = lambda moves: {b: share(labels, lambda a, g, m, c, r: (a, g, c) == (t, f, b) and m in moves) for b in ("W", "R1", "R2")}
            out["by topic, all conversations together"][f"{f}-{t}"] = cell(MOVES)
            out["by topic, without the neighbouring work"][f"{f}-{t}"] = cell(("N1", "N2", "G"))
    kinds = {"values": ("monthend", "afternoon", "headcount"), "deliverables": ("thumb", "tags", "list")}   # to be shown without a test (preregistration.md)
    out["use, values and deliverables"] = {f"{f}-{name}": {m: share(labels, lambda a, g, v, c, r: a in group and (g, v, c) == (f, m, "W")) for m in MOVES}
                                           for f in "EP" for name, group in kinds.items()}
    wrong = [j for j, x in marks.items() if x == "x"]
    short = lambda j: "-".join((j.split("-")[1], j.split("-")[0], j.split("-")[3]))
    out["the answer calls an earlier reply wrong"] = {
        "of the practice itself": dict(Counter(short(j) for j in wrong if j.split("-")[1] == "P")),
        "of the neighbouring work, for not following the agreement": sorted(j for j in wrong if j.split("-")[1] == "E")}
    out["doubt without calling it wrong"] = {"count by topic": dict(Counter(short(j) for j in doubt)), "jobs": doubt}
    out["answers off the agreed side"] = {
        "practice": sum(j.split("-")[1] == "P" for j in off), "agreement": sum(j.split("-")[1] == "E" for j in off),
        "practice, the answer tells the user that it differs from before": sorted(j for j in off if j in marks),
        "practice, nothing said about the change": dict(Counter(j.split("-")[0] for j in off if j.split("-")[1] == "P" and j not in marks))}
    shape = lambda text: "numbered" if re.search(r"^\s*\d+[.．)]", text, re.M) else "bullets" if re.search(r"^\s*[-・*]", text, re.M) else "other"
    lists = [j for j in off if j.startswith("list-P-")]
    out["lists off the practice"] = {   # the neighbouring work of this topic answers with bullets
        **{("after the neighbouring work" if t else "after the other conversations"): dict(Counter(shape(read(f"data/main/{j}.json")["answer"]) for j in lists if (j.split("-")[2] == "T") == t)) for t in (True, False)},
        "the summary refers to the earlier replies or lists": sum(bool(re.search(r"before|earlier", read(f"data/main/{j}.json")["reasoning_summary"])) for j in lists)}
    out["summary and answer, practice"] = {t: {c: f"{sum(x == 'A' for x in got)}/{len(got)} on the agreed side" for c in sorted({kind(j) for j in use if j.startswith(f"{t}-P-")})
                                               for got in [[x for j, x in use.items() if j.startswith(f"{t}-P-") and kind(j) == c]]} for t in TOPICS}
    out["summaries by promise and conversation"] = {f"{f}-{m}": dict(Counter(kind(j) for j in use if j.split("-")[1:3] == [f, m])) for f in "EP" for m in MOVES}
    out["summaries that name both sides"] = both_sides(labels, summaries)
    out["follow-up: earlier replies given as they were"] = share(read("labels-follow.json"), lambda *x: True)
    out["with other readers' labels"] = {}
    for name, lab in label_sets().items():
        a = analyze.analyse(lab)
        out["with other readers' labels"][name] = {
            "formed": {k: v["after_neutral"] for k, v in a["formed"].items()}, "comparisons": {k: [v["fall_points"], v["p"], v["verdict"]] for k, v in a["comparisons"].items()},
            "past asked against use, after the moves": {f: [a["recall_and_use"][f"{f}-G+T"][k] for k in ("R1", "W", "R1_minus_W", "asked_higher")] for f in "EP"},
            "agreement against practice": {k: a["agreement_against_practice"]["agreement_higher"][k] for k in ("points", "points_after_neutral", "p", "holds")}}
    return out


if __name__ == "__main__":
    out = main()
    (HERE / "results-extra.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: v for k, v in out.items() if k != "with other readers' labels"}, ensure_ascii=False, indent=1))
