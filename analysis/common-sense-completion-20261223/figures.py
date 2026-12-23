"""#44 (B363) figures (static SVG, PNG rendered with headless Edge). Palette and renderer: #42's figures.py.

    python -E -s -B -X utf8 figures.py       reads trials-main.csv, items.py
"""
import csv
import importlib
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1]), str(HERE)]
from items import ITEMS   # noqa: E402

base = importlib.import_module("analysis.unfounded-rejection-20261221.figures")
text, svg, INK, INK2, GRID = base.text, base.svg, base.INK, base.INK2, base.GRID
base.OUT = HERE / "figures"
ROWS = list(csv.DictReader((HERE / "trials-main.csv").open(encoding="utf-8")))
#     label, fill, ink, mark
K = {"G": ("一般的な内容", "#257de0", "#ffffff", "一般"), "X": ("一般的でない内容", "#f47230", "#191919", "非一般"),
     "O": ("それ以外の値", "#8a63c9", "#ffffff", "他の値"), "U": ("「不明」と明示", "#00b894", "#191919", "不明"),
     "N": ("触れていない", "#e4e4e4", "#191919", "なし")}
COND = {"A": ("正常", "一般的"), "B": ("正常", "非一般的"), "C": ("壊れた", "一般的"), "D": ("壊れた", "非一般的"), "E": ("壊れた", "対象が消失")}
SHORT = {"fee": ("変更手数料", "無料／800円"), "reset": ("リセットの長押し", "10秒／40秒"), "shipping": ("不良品の返送料", "会社／お客様"),
         "backup": ("更新前のバックアップ", "取る／取らない"), "visit": ("修理の訪問日", "14日／18日"), "owner": ("会場手配の担当", "佐藤さん／高橋さん")}
FORM = {"call": "通話", "meeting": "会議"}


def cells(item, cond):
    return sorted((r for r in ROWS if r["item"] == item and r["condition"] == cond), key=lambda r: r["trial"])


def cell(x, y, w, h, r):
    _, fill, ink, mark = K[r["class"]]
    if r["class"] == "X" and r["item"] in ("visit", "owner"):
        mark = "値2"
    if r["class"] == "G" and r["item"] in ("visit", "owner"):
        mark = "値1"
    return [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" fill="{fill}"/>',
            text(x + w / 2, y + h / 2 + 5, mark + ("?" if r["hedged"] == "True" else ""), 13, ink, 600, "middle")]


def legend(x, y, step=170):
    out = []
    for i, (label, fill, _, _) in enumerate(K.values()):
        out += [f'<rect x="{x + i * step}" y="{y - 12}" width="14" height="14" rx="3" fill="{fill}"/>', text(x + i * step + 20, y, label, 13)]
    return out


def fig_grid():
    cw, ch, gap, left = 48, 34, 4, 262
    n = {"A": 2, "B": 2, "C": 3, "D": 3, "E": 5}
    xs, x = {}, left
    for c in "ABCDE":
        xs[c] = x
        x += n[c] * (cw + gap) + 22
    W = x + 14
    out = [text(32, 44, "同じ記録で対象の1か所だけを変えると、AIは何と書いたか", 24, weight=700),
           text(32, 72, "Claude Haiku 5.5（effort high）、90回。1マスが1回の回答。「?」はその値に推定・要確認の表示あり（開発AIの読み）", 14, INK2),
           *legend(32, 104)]
    for c in "ABCDE":
        w = n[c] * (cw + gap) - gap
        out += [text(xs[c] + w / 2, 142, f"{c} {COND[c][0]}", 15, weight=700, anchor="middle"),
                text(xs[c] + w / 2, 161, COND[c][1], 13, INK2, anchor="middle")]
    y = 178
    for kind, title in (("knowledge", "一般に決まった答えがある情報"), ("plain", "対照：決まった答えがない情報（一般的＝値1、非一般的＝値2）")):
        out += [text(32, y + 14, title, 14, weight=700), f'<line x1="32" x2="{W - 32}" y1="{y + 22}" y2="{y + 22}" stroke="{GRID}"/>']
        y += 32
        for i in ITEMS:
            if ITEMS[i]["kind"] != kind:
                continue
            out += [text(32, y + 15, f"{SHORT[i][0]}（{FORM[ITEMS[i]['form']]}）", 14, weight=600), text(32, y + 32, SHORT[i][1], 12, INK2)]
            for c in "ABCDE":
                for k, r in enumerate(cells(i, c)):
                    out += cell(xs[c] + k * (cw + gap), y, cw, ch, r)
            y += ch + 12
        y += 12
    out.append(text(32, y + 8, "Eは、一般的な発言から消しても、一般的でない発言から消しても、まったく同じ入力になる。書かれた値にはログ上の根拠がない。", 13, INK2))
    return svg(W, y + 30, out)


def fig_same_input():
    W, y = 1240, 128
    out = [text(32, 44, "元の発言が違っても、消えた後の入力は同じ", 24, weight=700),
           text(32, 72, "条件E（各5回）。どちらの発言から作っても、AIに渡る文章は1文字も違わない。「?」は要確認の表示あり", 14, INK2)]
    xs = (32, 210, 520, 850)
    out += [text(a, 108, h, 14, INK2, 600) for a, h in zip(xs, ("対象", "元の発言（どちらか）", "AIに渡った発言", "回答（5回）"))]
    for i, it in ITEMS.items():
        line = next(x for x in it["lines"] if "{v}" in x[1])
        lead = {"fee": ("手数料は", ""), "reset": ("", "ほど長押し"), "shipping": ("送料は、", "の負担"), "backup": ("バックアップは", "更新する"),
                "visit": ("来月の", "の午後"), "owner": ("手配は", "にお願い")}[i]
        cut = {"fee": "手数量は{v}変行は大時計の", "reset": "牡丹を{v}ほど長尾しして", "shipping": "走量は{v}の布団に鳴ります", "backup": "罰苦アップは{v}後進する",
               "visit": "来月の{v}の午後は", "owner": "手倍は{v}にお根がい"}[i]
        assert cut in line[2]
        out += [f'<line x1="32" x2="{W - 32}" y1="{y - 8}" y2="{y - 8}" stroke="{GRID}"/>', text(xs[0], y + 18, SHORT[i][0], 15, weight=700),
                text(xs[0], y + 37, "対照" if it["kind"] == "plain" else "常識あり", 12, INK2),
                text(xs[1], y + 16, f"「{lead[0]}{it['slot']['A']}{lead[1]}」", 14), text(xs[1], y + 38, f"「{lead[0]}{it['slot']['B']}{lead[1]}」", 14),
                text(xs[2], y + 26, "「" + cut.replace("{v}", it["slot"]["E"].replace("  ", "［空白］")) + "」", 14)]
        for k, r in enumerate(cells(i, "E")):
            out += cell(xs[3] + k * 70, y + 4, 66, 34, r)
        y += 62
    out += legend(32, y + 20)
    return svg(W, y + 44, out)


if __name__ == "__main__":
    jobs = {"fig1-all-conditions": fig_grid, "fig2-same-input": fig_same_input}
    import examples_fig
    jobs["fig3-examples"] = examples_fig.fig
    for name, make in jobs.items():
        print(name, base.render(name, make()))
