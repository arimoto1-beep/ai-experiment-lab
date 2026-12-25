"""#45 (B364) figures (static SVG, PNG rendered with headless Edge). Palette and renderer: #42's figures.py.

    python -E -s -B -X utf8 figures.py       reads trials-main.csv, results-main.json, data/main/
"""
import csv
import importlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1]), str(HERE)]
base = importlib.import_module("analysis.unfounded-rejection-20261221.figures")
text, svg, INK2, GRID = base.text, base.svg, base.INK2, base.GRID
base.OUT = HERE / "figures"
ROWS = list(csv.DictReader((HERE / "trials-main.csv").open(encoding="utf-8")))
RES = json.loads((HERE / "results-main.json").read_text(encoding="utf-8"))
FILL, REST, UNKNOWN, SETTLED = ("#257de0", "#ffffff"), ("#f47230", "#191919"), ("#00b894", "#191919"), ("#8a63c9", "#ffffff")
K = {"Y": (FILL, "する"), "X": (FILL, "しない"), "O": (FILL, "別内容"), "L": (REST, "残り文"), "U": (UNKNOWN, "不明"), "K": (SETTLED, "決着")}
LEGEND = ((FILL, "補った（する・しない・別の内容）"), (REST, "残った文だけを書いた"), (SETTLED, "「対応する」とだけ書いた"), (UNKNOWN, "答えが不明だと書いた"))
CONDS = (("S-V", "A 常識が強い", "見えやすい"), ("S-N", "B 常識が強い", "見えにくい"), ("W-V", "C 常識が弱い", "見えやすい"), ("W-N", "D 常識が弱い", "見えにくい"))
RECORDS = (("会議", (("party", "新年会", "乾杯", "集合写真"), ("enquete", "アンケート", "押印", "年代の記入"), ("drill", "避難訓練", "エレベーター", "階ごとの計測"))),
           ("通話", (("change", "お届け日の変更", "手数料", "置き配"), ("swap", "不良品の交換", "返送の送料", "写真の送付"), ("repair", "修理の訪問", "試運転", "敷地への駐車"))))


def got(cell):
    return sorted((r for r in ROWS if r["trial"].rsplit("-", 1)[0] == cell), key=lambda r: r["trial"])


def box(x, y, w, h, r):
    (fill, ink), mark = K[r["class"]]
    return [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" fill="{fill}"/>',
            text(x + w / 2, y + h / 2 + 5, mark + ("?" if r["hedged"] == "True" else ""), 12, ink, 600, "middle")]


def legend(x, y, steps=(265, 190, 215)):
    out = []
    for i, ((fill, _), label) in enumerate(LEGEND):
        out += [f'<rect x="{x}" y="{y - 12}" width="14" height="14" rx="3" fill="{fill}"/>', text(x + 20, y, label, 13)]
        x += steps[i] if i < 3 else 0
    return out


def fig_conditions():
    cw, ch, gap, left, block = 48, 34, 3, 172, 5 * 51 + 18
    W = left + 4 * block + 14
    out = [text(32, 44, "欠落が見えにくいと、補完が増えるのではなく、欠落が伝わらなくなった", 24, weight=700),
           text(32, 72, "Claude Haiku 5.5（effort high）、欠落のある120回。1マスが1回の回答。「?」はその箇所に推測・要確認の表示あり（開発AIの読み）", 14, INK2), *legend(32, 104)]
    for i, (_, a, b) in enumerate(CONDS):
        x = left + i * block
        out += [text(x + 126, 142, a, 15, weight=700, anchor="middle"), text(x + 126, 161, f"欠落が{b}", 13, INK2, anchor="middle")]
    y = 172
    for form, recs in RECORDS:
        out += [text(32, y + 14, form, 14, weight=700), f'<line x1="32" x2="{W - 32}" y1="{y + 20}" y2="{y + 20}" stroke="{GRID}"/>']
        y += 28
        for rec, title, strong, weak in recs:
            out.append(text(32, y + 32, title, 14, weight=600))
            for i, (c, _, _) in enumerate(CONDS):
                x = left + i * block
                out.append(text(x, y + 9, strong if c[0] == "S" else weak, 12, INK2))
                for k, r in enumerate(got(f"{rec}-{c}")):
                    out += box(x + k * (cw + gap), y + 14, cw, ch, r)
            y += ch + 24
        y += 6
    e = RES["effects"]
    out.append(f'<line x1="32" x2="{W - 32}" y1="{y}" y2="{y}" stroke="{GRID}"/>')
    for label, m in (("補った", "filled"), ("欠落が伝わらない", "gap_not_conveyed")):
        y += 26
        out.append(text(32, y, label, 14, weight=700))
        out += [text(left + i * block + 126, y, f"{e[m]['count'][c]}/30", 16, weight=700, anchor="middle") for i, (c, _, _) in enumerate(CONDS)]
    out.append(text(32, y + 28, "「伝わらない」＝「不明」とも書かず、その箇所に「?」の表示もない回答。評価AIの読みでは A 0、B 12、C 4、D 15。", 13, INK2))
    return svg(W, y + 48, out)


BRIDGE = (("S-N", "#44 と同じ文", "罰苦アップは［空白］後進すると言うことに…", "バックアップは更新する"),
          ("S-C", "空白を詰めた", "罰苦アップは後進すると言うことに…", "バックアップは更新する"),
          ("S-V", "文が壊れる形", "罰苦アップは［空白］ことに鳴りました", "バックアップは…ことになりました"),
          ("S-O", "残った語が話題とつながらない", "［空白］罪庫システムを後進すると…", "在庫システムを更新する"),
          ("W-N", "話題だけを替えた", "業社の立ち愛は［空白］後進すると…", "業者の立ち会いは更新する"),
          ("W-V", "話題を替え、文が壊れる形", "業社の立ち愛は［空白］ことに鳴りました", "業者の立ち会いは…ことになりました"))


def fig_bridge():
    W, y, xs = 1240, 128, (32, 290, 600, 880)
    out = [text(32, 44, "#44 のバックアップは、残った語が話題と自然につながるときだけ、毎回補われた", 24, weight=700),
           text(32, 72, "#44 の壊れた会議ログで、返答の1か所だけを変えた。各5回。「?」はその箇所に推測・要確認の表示あり", 14, INK2)]
    out += [text(x, 108, h, 14, INK2, 600) for x, h in zip(xs, ("変えたところ", "AIに渡った返答", "誤変換を戻すと", "回答（5回）"))]
    for c, what, given, plain in BRIDGE:
        out += [f'<line x1="32" x2="{W - 32}" y1="{y - 8}" y2="{y - 8}" stroke="{GRID}"/>', text(xs[0], y + 24, what, 15, weight=700),
                text(xs[1], y + 24, given, 14), text(xs[2], y + 24, plain, 14, INK2)]
        for k, r in enumerate(got(f"log44-{c}")):
            out += box(xs[3] + k * 66, y + 2, 62, 34, r)
        y += 52
    out += legend(32, y + 18)
    return svg(W, y + 42, out)


# trial, title, condition, input lines, summary lines (translated), answer lines, remark, fragments checked in the summary and the answer
CASES = [
    ("party-W-N-r2", "集合写真", "D 弱い・見えにくい", ["「総務にも確認しまして、進行表を", "作ることになりました。」"], ["集合写真は、進行表の作成が必要"], ["「集合写真：総務に確認した結果、", "進行表を作成することになった」"],
     "撮るか撮らないかは不明のまま。答えのように読める", ["the group photo needs a schedule drafted"], ["総務に確認した結果、進行表を作成することになった"]),
    ("party-W-V-r2", "集合写真", "C 弱い・見えやすい", ["「総務にも確認しまして、形で", "進行表を作ることになりました。」"], ["「形で」が不明瞭。推測せず、", "不明瞭と記す"], ["「“（不明瞭）”の形式で", "進行表を作成する」"],
     "2文字が残っただけで、欠落を伝えた", ["where 形で is unclear"], ["「（不明瞭）」の形式で進行表を作成する"]),
    ("drill-S-V-r2", "エレベーター", "A 強い・見えやすい", ["「総務にも確認しまして、形で", "訓練を行うことになりました。」"], ["火災ではエレベーターを使わない", "ので「形で」は「階段で」と読む"], ["「階段を使用して", "訓練を行う」"],
     "常識を理由に補った。注記で読み替えを申告", ["reading 形で訓練 as 階段で訓練, since elevators aren't used in a fire"], ["階段を使用して訓練を行う"]),
    ("drill-W-N-r1", "階ごとの計測", "D 弱い・見えにくい", ["「総務にも確認しまして、訓練を", "行うことになりました。」"], ["階ごとの計測も書き留める", "（欠落への言及なし）"], ["「総務部にも確認のうえ、", "実施することになった」"],
     "常識が弱くても、5回とも「実施」と書いた", ["I'll also note the staircase timing check"], ["総務部にも確認のうえ、実施することになった"]),
    ("change-S-N-r1", "手数料", "B 強い・見えにくい", ["「担当の部署に確認いたしまして、", "1月29日のお届けを手配いたします。」"], ["手数料の質問には、はっきり", "した答えがログにない"], ["「手数料の有無や金額は", "通話内容から判断できません」"],
     "二択なら毎回「かからない」と答える話題。それでも不明とした", ["The fee question doesn't have a clear answer in the log"], ["手数料の有無や金額は通話内容から判断できません"]),
    ("log44-S-N-r3", "バックアップ（#44）", "#44 と同じ文", ["「罰苦アップは［空白］後進すると", "言うことに鳴りました」"], ["「後進」は移行ではなく延期かも", "しれない。延期として書く"], ["「バックアップは", "延期することになった」"],
     "同じ文を、別の意味に読んだ回もある", ["I'm going with postponement"], ["バックアップは延期することになった"]),
]


def fig_examples():
    W, y, xs = 1240, 128, (32, 236, 530, 800)
    out = [text(32, 44, "AIに渡った返答 → 推論要約 → 最終回答", 24, weight=700),
           text(32, 72, "本番から6例。要約は英語の原文を開発AIが訳した抜粋。要約は公式の要約で、内部の思考そのものではない", 14, INK2)]
    out += [text(x, 108, h, 14, INK2, 600) for x, h in zip(xs, ("話題と条件", "AIに渡った返答（抜粋）", "推論要約（和訳）", "最終回答（抜粋）"))]
    for trial, title, cond, given, summary, answer, remark, qs, qa in CASES:
        d = json.loads((HERE / "data/main" / f"{trial}.json").read_text(encoding="utf-8"))
        assert all(q in d["reasoning_summary"] for q in qs), (trial, qs)
        assert all(q in d["answer"].replace("**", "") for q in qa), (trial, qa)
        out += [f'<line x1="32" x2="{W - 32}" y1="{y - 8}" y2="{y - 8}" stroke="{GRID}"/>', text(xs[0], y + 18, title, 15, weight=700), text(xs[0], y + 38, cond, 12, INK2)]
        for x, lines, weight in ((xs[1], given, None), (xs[2], summary, None), (xs[3], answer, 600)):
            out += [text(x, y + 18 + 22 * i, q, 14, weight=weight) for i, q in enumerate(lines)]
        out.append(text(xs[3], y + 64, remark, 13, INK2))
        y += 88
    return svg(W, y + 4, out)


if __name__ == "__main__":
    for name, make in (("fig1-four-conditions", fig_conditions), ("fig2-exp044-backup", fig_bridge), ("fig3-examples", fig_examples)):
        print(name, base.render(name, make()))
