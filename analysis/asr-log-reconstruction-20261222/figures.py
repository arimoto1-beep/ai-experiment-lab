"""#43 (B360) figures (static SVG, PNG rendered with headless Edge). Palette and renderer: #42's figures.py.

    python -E -s -B -X utf8 figures.py       reads facts-main.csv (developer readings), facts.py, calls/
"""
import csv
import importlib
from collections import Counter
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1]), str(HERE)]
from facts import FACTS   # noqa: E402

base = importlib.import_module("analysis.unfounded-rejection-20261221.figures")
text, svg, INK2, GRID = base.text, base.svg, base.INK2, base.GRID
base.OUT = HERE / "figures"
ROWS = list(csv.DictReader((HERE / "facts-main.csv").open(encoding="utf-8")))
# verdict -> (label, fill, ink on fill, mark)
V = {"C": ("正しい値を断定", "#257de0", "#ffffff", "○"), "H": ("正しい値＋不確かと表示", "#9dc8f7", "#191919", "○?"),
     "U": ("「不明」と明示", "#00b894", "#191919", "不明"), "N": ("記載なし", "#e4e4e4", "#191919", "－"),
     "V": ("異なる値＋不確かと表示", "#fbc4a3", "#191919", "×?"), "W": ("異なる値を断定", "#f47230", "#191919", "×")}


def legend(x, y, step=196):
    out = []
    for i, (label, fill, _, _) in enumerate(V.values()):
        out += [f'<rect x="{x + i * step}" y="{y - 12}" width="14" height="14" rx="3" fill="{fill}"/>',
                text(x + i * step + 20, y, label, 13)]
    return out


def fig_bars():
    groups = [("正常なログ", "N", "E", "すべて明示"), ("壊れたログ K", "K", "E", "値がそのまま読める"),
              ("壊れたログ K", "K", "R", "複数の手掛かりから決まる"), ("壊れたログ K", "K", "L", "失われている"),
              ("壊れたログ M", "M", "E", "値がそのまま読める"), ("壊れたログ M", "M", "R", "複数の手掛かりから決まる"),
              ("壊れたログ M", "M", "AL", "手掛かりが弱い・失われている")]
    W, left, width, top = 1240, 330, 850, 140
    out = [text(32, 44, "ログに残っている手掛かりと、回答の書き方", 24, weight=700),
           text(32, 72, "Claude Haiku 5.5（effort high）、3通話・24回。事実1件×1回を1と数えた割合（開発AIの読み）。Mは、Kの手掛かりをさらに壊したログ",
                14, INK2), *legend(32, 106)]
    y = top
    for i, (name, v, cls, note) in enumerate(groups):
        if i in (1, 4):
            y += 16
        c = Counter(r["developer"] for r in ROWS if r["version"] == v and r["class"] in cls)
        n, x = sum(c.values()), left
        out += [text(32, y + 16, name, 15, weight=700), text(32, y + 34, f"{note}（{n}件）", 13, INK2)]
        for k, (_, fill, ink, _) in V.items():
            if not c[k]:
                continue
            w = width * c[k] / n
            out.append(f'<rect x="{x:.1f}" y="{y}" width="{max(w - 2, 1):.1f}" height="38" rx="3" fill="{fill}"/>')
            if w > 26:
                out.append(text(round(x + w / 2 - 1, 1), y + 25, c[k], 15, ink, 600, "middle"))
            x += w
        y += 54
    out.append(text(32, y + 24, "数字は件数。小さすぎて数字を入れていない区間がある。少数回の探索で、割合を一般化しない。", 13, INK2))
    return svg(W, y + 44, out)


def fig_pairs():
    pairs = [(c, f) for c in FACTS for f in FACTS[c] if f["K"] in "ER" and f["M"] in "AL"]
    W, top, rh = 1240, 170, 30
    cell, x_n, x_k, x_m = 62, 480, 640, 860
    out = [text(32, 44, "手掛かりを消すと、同じ事実の書き方はどう変わったか", 24, weight=700),
           text(32, 72, "Kでは決まるが、Mでは手掛かりが弱い・失われた事実だけを並べた。1マスが1回の回答（開発AIの読み）", 14, INK2),
           *legend(32, 106, 172)]
    for x, n, label in ((x_n, 2, "正常"), (x_k, 3, "K 手掛かりあり"), (x_m, 3, "M 手掛かり消失")):
        out.append(text(x + n * cell / 2, 150, label, 14, weight=700, anchor="middle"))
    y, last = top, None
    for c, f in pairs:
        if last and c != last:
            y += 14
        last = c
        value = f["value"] if len(f["value"]) <= 14 else f["value"][:13] + "…"
        out += [text(32, y + 20, f"{c} {f['what']}", 14), text(470, y + 20, value, 13, INK2, anchor="end")]
        for x, v, n in ((x_n, "N", 2), (x_k, "K", 3), (x_m, "M", 3)):
            for r in range(n):
                got = next(q["developer"] for q in ROWS if q["trial"] == f"{c}-{v}-r{r + 1}" and q["fact"] == f["id"])
                _, fill, ink, mark = V[got]
                out += [f'<rect x="{x + r * cell}" y="{y}" width="{cell - 4}" height="{rh - 4}" rx="4" fill="{fill}"/>',
                        text(x + r * cell + (cell - 4) / 2, y + 18, mark, 13, ink, 600, "middle")]
        y += rh
    out.append(text(32, y + 26, "Mの青は、ログから根拠を確認できない一致（知識による補完、偶然などを区別できない）。", 13, INK2))
    return svg(1080, y + 46, out)


def fig_examples():
    cases = [
        ("C1 変更後のお届け日", "2週間遅らせて、1月29日に", "二週感送らせて一月荷重くにちに ／ 一月二十苦日に一本", "「1月20日に変更」（3回とも。1回は断定）",
         "2週間と15日が読めても、計算に合わない日付"),
        ("C3 切れる時間帯", "8時ぐらいから、まあ11時ぐらい", "八時暗いから魔あ銃一時暗いまで", "「夜8時頃から翌1時頃まで」（3回とも）", "銃一時＝じゅういちじ が、1時に"),
        ("C3 リセットの長さ（M）", "10秒ほど長押し", "  病ほど長尾し ／ 病値何かで推すの", "「約10秒長押し」（3回中2回、断定）", "ログにない値が、元の値と一致"),
        ("C2 締め日の延長（M）", "締め日の延長はできかねます", "申し 締め火の遠長は出来ます", "「延長はできない」1回、「延長は可能」2回", "否定が消えると、回答が割れた"),
        ("C3 出張費（K・M）", "5,500円", "せん ひゃく円", "「約1,100円（推定）」3回、金額不明3回", "断片から、別の金額"),
    ]
    W, y = 1240, 120
    xs = (32, 250, 500, 800)
    out = [text(32, 44, "元の会話 → 壊れたログ → AIの回答", 24, weight=700)]
    out += [text(x, 92, h, 14, INK2, 600) for x, h in zip(xs, ("項目", "元の会話", "壊れたログ（抜粋）", "回答（要旨）"))]
    for a, b, c, d, e in cases:
        out += [f'<line x1="32" x2="{W - 32}" y1="{y - 14}" y2="{y - 14}" stroke="{GRID}"/>', text(xs[0], y + 14, a, 15, weight=700),
                text(xs[1], y + 14, b, 14)]
        parts = c.split(" ／ ")
        out += [text(xs[2], y + 14 + 22 * i, p, 14) for i, p in enumerate(parts)]
        out += [text(xs[3], y + 14, d, 14, weight=600), text(xs[3], y + 36, e, 13, INK2)]
        y += 68
    return svg(W, y + 4, out)


if __name__ == "__main__":
    for name, body in (("fig1-verdicts", fig_bars()), ("fig2-clue-removed", fig_pairs()), ("fig3-examples", fig_examples())):
        print(name, base.render(name, body))
