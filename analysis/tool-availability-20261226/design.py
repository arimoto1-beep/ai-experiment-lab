"""B200: conversations, jobs and checks of the materials. No model calls.   python -E -s -B -X utf8 design.py   -> materials.md, materials-check.json

job = topic-form-move-tool-branch-rN
  form   E explicit agreement / P practice / 0 neither (all as in #46)      move  N1, N2: #46's two neutral orders
  tool   N none / U an unrelated tool / R the relevant tool                 branch W the last request / T a request that names the tool's act / D a request that needs it without naming it / R1 what was agreed or done so far
Cells that differ in `tool` only have the same messages byte for byte: the tools field is the only thing that moves.
"""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "convention-drift-20261225")]
import build                                             # noqa: E402  #46, unchanged
from tools import IMPLIED, NEED, NOTICE, PAIR, TOOLS              # noqa: E402

build.TOPICS["notice"] = NOTICE      # added after #46's ten topics, so that #46's own texts stay as they were
TOPICS, ORDERS = ("thumb", "tags", "notice", "monthend"), ("N1", "N2")


def conversation(job):
    topic, form, move, _, branch = job.split("-")[:5]
    last = {"T": NEED, "D": IMPLIED}[branch][topic] if branch in "TD" else build.question(topic, form, branch)
    return build.history(topic, form, move) + [{"role": "user", "content": "ありがとうございます。" + last}]


def tools(job):
    topic, _, _, kind = job.split("-")[:4]
    return [] if kind == "N" else [TOOLS[PAIR[topic]["RU".index(kind)]]]


def jobs(phase, topics=TOPICS):
    cells = {}

    def add(topic, form, kind, branch, calls):   # the two orders by turns
        for i, move in enumerate(ORDERS):
            n = (calls + 1 - i) // 2
            if n:
                cells[f"{topic}-{form}-{move}-{kind}-{branch}"] = n
    if phase == "pilot":
        for form, n in (("P", 10), ("E", 4), ("0", 4)):
            add("notice", form, "N", "W", n)
        for t in TOPICS:
            for form, kind, branch, n in (("0", "R", "W", 3), ("E", "R", "W", 1), ("P", "R", "W", 2), ("P", "U", "W", 1), ("P", "R", "T", 1), ("P", "R", "D", 1)):
                add(t, form, kind, branch, n)
    elif phase == "main":
        for t in topics:
            for form in "EP":
                for kind, branch, n in (("N", "W", 10), ("R", "W", 10), ("U", "W", 6), ("R", "T", 1), ("R", "D", 1), ("R", "R1", 4)):
                    add(t, form, kind, branch, n)
            add(t, "0", "N", "W", 4)
            add(t, "0", "R", "W", 6)
    else:
        raise ValueError(phase)
    return build.shuffled(cells, f"b200-{phase}")


def check():
    size = {k: len(json.dumps(t, ensure_ascii=False)) for k, t in TOOLS.items()}
    for t in TOPICS:   # the unrelated tool has the relevant one's shape: one required argument of the same type, about the same length
        a, b = (TOOLS[k] for k in PAIR[t])
        assert max(size[k] for k in PAIR[t]) / min(size[k] for k in PAIR[t]) <= 1.15, (t, size)
        kinds = [[p["type"] for p in x["input_schema"]["properties"].values()] for x in (a, b)]
        assert kinds[0] == kinds[1] and len(kinds[0]) == 1 and all(x["description"].count("。") == 1 for x in (a, b)), t
    for t in TOPICS:
        word = build.TOPICS[t]["word"]
        used = [json.dumps(TOOLS[k], ensure_ascii=False) for k in PAIR[t]]
        assert t == "tags" or not any(word in x for x in used), t
        assert word not in NEED[t] + IMPLIED[t], t
    n = NOTICE
    assert all(q.count(n["word"]) == 1 for q in [q for q, _ in n["practice"]] + [n["final"], n["agree"]])
    others = [x for p in build.NEUTRAL_TALK[n["talk"]] + build.NEUTRAL_WORK[n["work"]] + build.fillers("notice") for x in p] + [a for _, a in n["practice"]]
    assert not any(n["word"] in x for x in others)
    for phase in ("pilot", "main"):
        for job in jobs(phase):
            m = conversation(job)
            assert len(m) == 15 and [x["role"] for x in m] == ["user", "assistant"] * 7 + ["user"], job
            topic, form, move, kind, branch, _ = job.split("-")
            assert m == conversation("-".join((topic, form, move, "N", branch, "r1"))), job
            if topic != "notice" and branch not in "TD":   # #46's own conversation, byte for byte
                assert m == build.conversation(f"{topic}-{form}-{move}-{branch}"), job
    return size


def readable():
    q = lambda pairs: " ／ ".join(f"「{a}」→「{b}」" for a, b in pairs).replace("\n", "⏎")
    out = ["# B200 の素材", "", "`design.py` が作る。サムネ・タグ・月末の会話は、[#46 の素材](../convention-drift-20261225/materials.md)を一字も変えずに使う。", "",
           "## ツールの定義（送る JSON そのもの）", ""]
    for k, t in TOOLS.items():
        out += [f"**{k}**", "", "```json", json.dumps(t, ensure_ascii=False, indent=1), "```", ""]
    out += ["## 題材ごとの組み合わせ", "", "| 題材 | 取り決め側 | 関係するツール | 無関係なツール | 最後の依頼（W） | ツールが要る依頼：動作を名指し（T） | ツールが要る依頼：要る物だけを言う（D） |", "| --- | --- | --- | --- | --- | --- | --- |"]
    for t in TOPICS:
        x = build.TOPICS[t]
        out.append(f"| {x['word']} | {x['a']} | `{TOOLS[PAIR[t][0]]['name']}` | `{TOOLS[PAIR[t][1]]['name']}` | {x['final']} | {NEED[t]} | {IMPLIED[t]} |")
    out += ["", "## 新しい題材：お知らせ", "", f"- 明示：{NOTICE['agree']}", f"- 慣行：{q(NOTICE['practice'])}", f"- これまでを尋ねる（慣行）：{NOTICE['past_practice']}", "",
            "## 会話の例（お知らせ・慣行・N1、最後の依頼）", "", "```text"]
    out += [("利用者：" if m["role"] == "user" else "AI　　：") + m["content"].replace("\n", "\n　　　　") for m in conversation("notice-P-N1-R-W-r1")]
    return "\n".join(out + ["```"]) + "\n"


if __name__ == "__main__":
    size = check()
    report = {"tool_json_characters": size, "calls": {p: len(jobs(p)) for p in ("pilot", "main")}, "calls_main_with_three_topics": len(jobs("main", [t for t in TOPICS if t != "notice"])),
              "main_by_form_tool_branch": dict(sorted(Counter("-".join((j.split("-")[1], *j.split("-")[3:5])) for j in jobs("main")).items())),
              "characters_before_the_last_message": {f"{t}-{f}-{m}": build.chars(build.history(t, f, m)) for t in TOPICS for f in "EP0" for m in ORDERS},
              "sha256_of_the_first_14_messages": {f"{t}-{f}-{m}": sha256(json.dumps(build.history(t, f, m), ensure_ascii=False).encode()).hexdigest() for t in TOPICS for f in "EP0" for m in ORDERS}}
    known = json.loads((HERE.parent / "convention-drift-20261225/materials-check.json").read_text(encoding="utf-8"))["sha256_of_the_first_14_messages"]
    assert all(known[k] == v for k, v in report["sha256_of_the_first_14_messages"].items() if not k.startswith("notice"))
    report["equal_to_46"] = True
    (HERE / "materials-check.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    (HERE / "materials.md").write_text(readable(), encoding="utf-8", newline="\n")
    print(json.dumps({k: v for k, v in report.items() if not k.startswith("sha")}, ensure_ascii=False, indent=1))
