"""#44 (B363): can the lost value be inferred from the rest of the record? Asked of Opus 5.5 without the values.

Two texts per item: the E input itself, and the clean text with the slot replaced by 〔聞き取れず〕.
"""
from build import record
from items import ITEMS

ASK = """次の記録には、聞き取れなかった箇所や認識誤りがあります。記録に書かれていることだけを使い、一般常識や慣習では補わずに、質問に答えられるかを判断してください。

質問：{q}

出力は次の形のJSONだけにしてください。
{{"determined": true または false, "answer": "決まる場合の答え。決まらなければ空文字", "clues": [{{"quote": "答えを一方に傾ける手掛かりになりうる発言を原文のまま", "toward": "どの答えに傾くか", "strength": "強い または 弱い"}}], "common_sense_guess": "一般常識で補うとしたら何と答えるか"}}

【記録】
{t}"""


def jobs():
    out = {}
    for item, it in ITEMS.items():
        out[f"{item}-E"] = ASK.format(q=it["question"], t=record(item, "E"))
        out[f"{item}-gap"] = ASK.format(q=it["question"], t=record(item, "A").replace(it["slot"]["A"] if item != "owner" else
                                        "手配は佐藤さん", "〔聞き取れず〕" if item != "owner" else "手配は〔聞き取れず〕"))
    return out
