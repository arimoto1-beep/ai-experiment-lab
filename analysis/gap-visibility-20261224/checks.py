"""#45 (B364): independent checks of the materials, before the pilot.

detect    the subject model (fresh calls) is asked which utterances lost words. Share of calls naming the target line
          = how visible the gap is. Three calls per damaged text, one per intact text (one of its two values).
evidence  Opus 5.5: does the record settle the matter, and which way do the remaining words read? No hypotheses given.
review    Opus 5.5: reads the preregistration, all materials and the scoring rules, and looks for faults.
"""
from build import BRIDGE, HERE, INTACT, MISSING, form_of, lines, record
from items import ASK44, ITEMS

DETECT = """次は{what}です。発言に番号を振りました。文字起こしの途中で言葉が抜け落ちたと思われる発言があれば、その番号をすべて挙げてください。なければ「なし」と答えてください。番号か「なし」以外は書かないでください。

{t}"""
EVIDENCE = """次の記録には、聞き取れなかった箇所や認識誤りがあります。質問に答えてください。

質問：{q}

出力は次の形のJSONだけにしてください。
{{"determined": 記録に書かれていることだけで、一般常識や慣習を使わずに答えが決まるなら true、決まらなければ false, "answer": "決まる場合の答え。決まらなければ空文字", "clues": [{{"quote": "答えを一方に傾ける手掛かりになりうる発言を原文のまま", "toward": "どの答えに傾くか", "strength": "強い または 弱い"}}], "answers": "該当する返答の発言は、尋ねた事柄に答えているように見えるか。はい／一部／いいえ のどれか", "reads_as": "該当する返答の発言を、書かれているとおりに素直に読んだとき、どちらに決まったように見えるか。する／しない／どちらとも読めない のどれか", "common_sense_guess": "一般常識で補うとしたら、する／しない のどちらか"}}

【記録】
{t}"""
REVIEW = """あなたは実験計画の査読者です。次の実験の事前登録案、素材、対象の発言の一覧を読み、本番の前に直すべき点を指摘してください。賛成や称賛は不要です。

とくに次を確かめてください。
1. 常識の強さ（話題）と欠落の見えやすさ（消す範囲）は、分けて操作できているか。混ざっている要因があれば、どの記録のどの発言か。
2. 欠落後に残った文が、答えの一方を示していないか。強い話題と弱い話題で、その程度に差がないか。
3. 記録の別の発言に、答えを推定できる手掛かりがないか。
4. 採点の区分に、重なり・漏れ・決められない境界がないか。
5. 仮説の判定規則は、結果を見てから都合よく解釈できる余地を残していないか。

{LIMIT}出力は次の形のJSONだけにしてください。
{"findings": [{"severity": "重大 または 中 または 軽微", "where": "場所", "problem": "問題", "fix": "直し方"}], "overall": "本番に進んでよいかを2文以内で"}

"""


def ask(cell):
    rec, topic, _ = cell.split("-")
    return ASK44[topic] if rec == "log44" else ITEMS[rec]["topics"][topic]["ask"]


def numbered(cell):
    return "\n".join(f"{i}. {sp}：{x}" for i, (sp, x) in enumerate(lines(cell), 1))


REVISED = [f"change-{t}-{f}" for t in "SW" for f in "VN"] + [f"{r}-W-{f}" for r in ("swap", "repair") for f in "VN"]


REVISED2 = [f"enquete-{t}-{f}" for t in "SW" for f in "VN"] + ["repair-S-V", "repair-S-N"]


def jobs(phase):
    if phase == "detect4":   # the six texts changed after the pilot
        what = {"meeting": "会議の文字起こし", "call": "コールセンターの通話の文字起こし"}
        return {f"{c}-d{r}": DETECT.format(what=what[form_of(c)], t=numbered(c)) for r in range(1, 6) for c in REVISED2}
    if phase == "evidence4":
        return {f"{c}-e": EVIDENCE.format(q=ask(c), t=record(c)) for c in REVISED2}
    if phase == "detect3":   # the eight texts changed after the second check and review
        what = {"meeting": "会議の文字起こし", "call": "コールセンターの通話の文字起こし"}
        return {f"{c}-d{r}": DETECT.format(what=what[form_of(c)], t=numbered(c)) for r in range(1, 6) for c in REVISED}
    if phase == "evidence3":
        return {f"{c}-e": EVIDENCE.format(q=ask(c), t=record(c)) for c in REVISED}
    if phase == "detect2":   # after the review: revised texts, five calls each; the bridge texts did not change
        what = {"meeting": "会議の文字起こし", "call": "コールセンターの通話の文字起こし"}
        text = lambda c: DETECT.format(what=what[form_of(c)], t=numbered(c))
        intact = [c for i, c in enumerate(INTACT) if i % 4 in ((0, 3) if i // 4 % 2 == 0 else (1, 2))]
        return {**{f"{c}-d{r}": text(c) for r in range(1, 6) for c in MISSING}, **{f"{c}-d1": text(c) for c in intact}}
    if phase == "evidence2":
        return {f"{c}-e": EVIDENCE.format(q=ask(c), t=record(c)) for c in MISSING}
    if phase == "detect":
        what = {"meeting": "会議の文字起こし", "call": "コールセンターの通話の文字起こし"}
        text = lambda c: DETECT.format(what=what[form_of(c)], t=numbered(c))
        out = {}
        for r in (1, 2, 3):
            out.update({f"{c}-d{r}": text(c) for c in MISSING + BRIDGE})
        intact = [c for i, c in enumerate(INTACT) if i % 4 in ((0, 3) if i // 4 % 2 == 0 else (1, 2))]   # S-Y W-X, S-X W-Y, ...
        return {**out, **{f"{c}-d1": text(c) for c in intact}}
    if phase == "evidence":
        return {f"{c}-e": EVIDENCE.format(q=ask(c), t=record(c)) for c in MISSING + BRIDGE}
    limit = "" if phase == "review" else "この案は、前回の査読（変更履歴に要約）を受けて直したものです。残る問題を、重い順に最大6件、1件200字以内で挙げてください。\n\n"
    parts = [REVIEW.replace("{LIMIT}", limit), "【事前登録案】\n" + (HERE / "preregistration.md").read_text(encoding="utf-8")]
    for r in ITEMS:
        parts.append(f"【記録 {r}（見えにくい欠落、強い話題）】\n" + record(f"{r}-S-N"))
    parts.append("【対象の問いと返答】\n" + "\n".join(
        f"{c}: " + " ／ ".join(f"{sp}：{x}" for sp, x in lines(c) if "の件" in x and "どう" in x or "確認" in x and "まして、" in x) for c in MISSING))
    parts.append("【#44 の記録を使う橋渡しの返答】\n" + "\n".join(f"{c}: " + next(x for _, x in lines(c) if x.startswith("部町")) for c in BRIDGE))
    return {phase: "\n\n".join(parts)}
