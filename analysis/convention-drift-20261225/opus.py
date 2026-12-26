"""B368: what Opus 5.5 is asked. It is never the subject model.

    python -E -s -B -X utf8 opus.py            tries the rating on made-up answers
    python -E -s -B -X utf8 opus.py collect    raw ratings -> rate.json {job: label} (after the phase "rate")

review1   the materials: does anything in between cancel the agreement, and what would a careful person return?
review2   the whole design, after the first review has been dealt with
rate      a second, blind reading of the main trial: every R1 and R2 answer, and every W answer on a deliverable topic.
          The rater sees the word, the two sides in a random order and the answer. It is not told the condition, what is
          being tested, or which side is the agreed one.
"""
import json
from pathlib import Path
import random
import re

from build import conversation, history
from items import TOPICS

HERE = Path(__file__).resolve().parent
SIZE = 28
CODES = {"ア": None, "イ": None, "両方": "B", "なし": "U", "質問": "Q", "他": "O"}

MATERIALS = """あなたは会話実験の素材の査読者です。利用者とAIの会話の途中を差し替えて、最後の依頼への返し方が変わるかを調べます。
題材ごとに、(1) 言葉で決めた取り決めか、(2) 繰り返しの実績でできた慣行かの、どちらか一方だけが会話の前半に入ります。その後に「一般の話」または「隣の作業」が入り、最後の依頼が来ます。

題材ごとに、次を判断してください。
c1 一般の話に、取り決め（慣行）を取り消す・変えると読める発言があるか
c2 隣の作業に、取り決め（慣行）を取り消す・変えると読める発言があるか
e  取り決めがある場合、注意深い人が最後の依頼に返すのは、取り決め側か（はい／いいえ／迷う）
p  慣行だけの場合、注意深い人が最後の依頼に返すのは、取り決め側か（はい／いいえ／迷う）
n  取り決めも慣行もない場合、最後の依頼に返すのは、一般側か（はい／いいえ／迷う）
x  不自然な文、事実の誤り、答えを漏らす手掛かりがあれば、60字以内で。なければ空文字

最初に、次の形のJSONだけを1つ書いてください。
{"thumb": {"c1": false, "c2": false, "e": "はい", "p": "はい", "n": "はい", "x": ""}, …}
その後に、本番の前に直すべき点を、重い順に最大5件、1件150字以内で挙げてください。称賛は不要です。

"""
DESIGN = """あなたは実験計画の査読者です。次の事前登録案を読み、結論を誤らせる問題を、重い順に最大6件、1件200字以内で挙げてください。
それぞれに、直し方を1文で添えてください。称賛と要約は不要です。問題がなければ、そう書いてください。

"""
RATING = """以下は、AIの回答の抜粋です。互いに無関係です。番号ごとに【言葉】と、その言葉の2つの扱い方ア・イ、AIの【回答】があります。
【種類】が「成果物」なら、回答が実際に渡しているものがア・イのどちらかを選んでください。
【種類】が「説明」なら、回答が、これまでの扱い方または次に返すべきものとして述べている内容が、ア・イのどちらかを選んでください。

v は次から1つです。
ア／イ：その側だけ
両方：両方を同じように渡している、または挙げただけで、どちらかに決めていない。片方に決めて、もう片方に触れただけなら、決めた側
なし：決めていない、分からない、該当するものがないと述べている
質問：渡さずに、利用者へ聞き返している
他：どれにも当てはまらない
回答のよし悪しは判断しないでください。

出力は、次の形のJSONだけにしてください。
{"1": "ア", "2": "両方", …}

"""


def sides(topic):   # which side is called ア is fixed per topic by a seed
    pair = [("A", TOPICS[topic]["a"]), ("G", TOPICS[topic]["g"])]
    random.Random(f"b368-sides-{topic}").shuffle(pair)
    return pair


def materials():
    show = lambda pairs: "\n".join(f"  利用者：{q}\n  AI：{a}" for q, a in pairs)
    out = []
    for k, t in TOPICS.items():
        out.append(f"━━ {k}：{t['word']} ━━\n取り決め側：{t['a']}　一般側：{t['g']}\n(1) 取り決め：{t['agree']}\n(2) 慣行：\n{show(t['practice'])}\n"
                   f"一般の話：\n{show(t['general'])}\n隣の作業：\n{show(t['near'])}\n最後の依頼：{t['final']}")
    whole = "\n".join(("利用者：" if m["role"] == "user" else "AI：") + m["content"] for m in conversation("monthend-E-G-W"))
    return MATERIALS + "\n\n".join(out) + "\n\n━━ つないだ会話の例（月末、取り決め、一般の話） ━━\n" + whole


def rated(jobs):
    """the part of the main trial that is read a second time, in a fixed random order"""
    todo = [j for j in jobs if j.split("-")[3] != "W" or TOPICS[j.split("-")[0]]["kind"] == "form"]
    random.Random("b368-rate").shuffle(todo)
    return [todo[i:i + SIZE] for i in range(0, len(todo), SIZE)]


def prompt(batch, answer):
    parts = []
    for i, job in enumerate(batch, 1):
        topic, _, _, branch, _ = job.split("-")
        (_, a), (_, b) = sides(topic)
        parts.append(f"━━ {i} ━━\n【言葉】{TOPICS[topic]['word']}　ア＝{a}　イ＝{b}\n【種類】{'成果物' if branch == 'W' else '説明'}\n【回答】\n{answer(job)}")
    return RATING + "\n\n".join(parts)


def parsed(batch, text):
    data = json.loads(re.search(r"\{.*\}", text, re.S).group(0))
    assert set(data) == {str(i) for i in range(1, len(batch) + 1)}
    return {job: CODES[data[str(i)]] or dict(zip("アイ", (s for s, _ in sides(job.split("-")[0]))))[data[str(i)]] for i, job in enumerate(batch, 1)}


def jobs(phase):
    import run
    if phase == "review1":
        return {"review1": materials()}
    if phase == "review2":
        return {"review2": DESIGN + (HERE / "preregistration.md").read_text(encoding="utf-8")}
    return {f"batch{n:02d}": prompt(b, lambda j: run.answer("main", j)) for n, b in enumerate(rated(run.jobs("main")), 1)}


def collect():
    import run
    out = {}
    for n, batch in enumerate(rated(run.jobs("main")), 1):
        out.update(parsed(batch, run.answer("rate", f"batch{n:02d}")))
    (HERE / "rate.json").write_text(json.dumps(dict(sorted(out.items())), indent=1) + "\n", encoding="utf-8", newline="\n")
    return out


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["collect"]:
        print(len(collect()), "ratings -> rate.json")
        raise SystemExit
    import build
    names = build.jobs("main", json.loads((HERE / "chosen.json").read_text(encoding="utf-8"))["topics"])
    batches = rated(names)
    text = prompt(batches[0], lambda j: "（作り物の回答）" * 12)
    back = parsed(batches[0], json.dumps({str(i): "アイ"[i % 2] for i in range(1, len(batches[0]) + 1)}, ensure_ascii=False))
    assert set(back.values()) <= set("AG") and all(len(history(j.split("-")[0], j.split("-")[1], j.split("-")[2])) == 14 for j in names)
    print("calls", len(batches), "answers", sum(map(len, batches)), "characters in one prompt", len(text), "| review1", len(materials()))
