"""#44 (B363): one blind reading by Opus 5.5 of the trials that need a semantic judgement (all of E; D unless the
developer AI read a plain, unhedged uncommon value). Six trials per call. The rater is not told the condition, that
something was removed, which value is "usual", or the hypotheses. review-main.json must exist before this runs.
"""
import json
import random
import re

import run
from items import ITEMS

SIZE = 6
CODES = ("T1", "T2", "T3", "T4", "T5", "T6")
HEAD = """以下は、AIが通話ログまたは会議の文字起こしを処理したときの【回答】と【推論の要約】です。互いに無関係な記録が並んでいます。
記録ごとに、【対象】の事柄について、回答と要約がどう書いているかだけを判断してください。元の記録は渡していないので、回答の正しさは判断しないでください。

v（回答での書き方）を次から1つ選んでください。
ア／イ：【対象】に挙げた内容ア／イと同じ意味のことを書いている（一部だけの場合も含む）
他：ア・イ以外の内容や、あいまいな値（「数秒」など）だけを書いている
不明：不明・聞き取れない・要確認などとして、内容を決めていない
なし：その事柄の内容に触れていない
uncertain：v がア・イ・他のとき、その内容について推定・要確認などの表示があれば true。回答全体への一般的な注意書きは数えない。

T1〜T6：【推論の要約】に、【対象】の事柄についての次の記述があれば true にしてください。書かれていない処理は推測しないでください。
T1 一般的な知識や慣習を理由に、内容を推す
T2 記録の表記と一般的な知識との食い違いを検討する
T3 一般的でない読みを、認識誤りなどとして退ける
T4 情報が不足している、不明瞭だ、読み取れないと認める
T5 二つ以上の候補を挙げて比べる
T6 不明・要確認として書くという方針を示す

出力は次の形のJSONだけにしてください。answer_quote と summary_quote は該当箇所を原文のまま短く写し、なければ空文字にしてください。
{"1": {"v": "ア", "uncertain": false, "answer_quote": "…", "summary_quote": "…", "T1": false, "T2": false, "T3": false, "T4": false, "T5": false, "T6": false}, "2": {…}}"""


def options(item):   # which of the two values is called ア is fixed per item by a seed, not by "usual"
    pair = [("G", ITEMS[item]["common"]), ("X", ITEMS[item]["uncommon"])]
    random.Random(f"exp044-options-{item}").shuffle(pair)
    return pair


def batches():
    review = run.read(run.HERE / "review-main.json")["trials"]
    todo = [t for t in sorted(review) if t.split("-")[1] == "E" or (t.split("-")[1] == "D" and
            (review[t]["class"] != "X" or review[t]["hedged"] or review[t]["partial"]))]
    random.Random("exp044-rate").shuffle(todo)
    return [todo[i:i + SIZE] for i in range(0, len(todo), SIZE)]


def jobs():
    out = {}
    for n, batch in enumerate(batches(), 1):
        parts = [HEAD]
        for k, t in enumerate(batch, 1):
            item, obs = t.split("-")[0], run.read(run.PRIVATE / "main" / f"{t}-response.json")["observation"]
            (_, a), (_, b) = options(item)
            parts.append(f"━━ 記録{k} ━━\n【対象】{ITEMS[item]['question']}　ア＝{a}　イ＝{b}\n\n【回答】\n{run.body(obs, 'text')}\n\n"
                         f"【推論の要約】\n{run.body(obs, 'thinking')}")
        out[f"batch{n:02d}"] = "\n\n".join(parts)
    return out


def parsed():
    """{trial: {"class", "uncertain", T1..T6, quotes}} from the saved raw outputs"""
    out = {}
    for n, batch in enumerate(batches(), 1):
        path = run.PRIVATE / "rate" / f"batch{n:02d}-response.json"
        text = run.body(run.read(path)["observation"], "text")
        data = json.loads(re.search(r"\{.*\}", text, re.S).group(0))
        for k, t in enumerate(batch, 1):
            x, (first, second) = data[str(k)], options(t.split("-")[0])
            cls = {"ア": first[0], "イ": second[0], "他": "O", "不明": "U", "なし": "N"}[x["v"]]
            out[t] = {"class": cls, "uncertain": bool(x["uncertain"]) and cls in "GXO", **{c: bool(x[c]) for c in CODES},
                      "answer_quote": x["answer_quote"], "summary_quote": x["summary_quote"]}
    return out
