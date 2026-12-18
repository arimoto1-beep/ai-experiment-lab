"""results.json だけから記事・週刊AI実験室用の図を作る。Pillow と日本語TrueTypeフォントが必要。

    python analysis/graded-difficulty-reanalysis-20261218/figure.py [--font C:/Windows/Fonts/BIZ-UDGothicR.ttc]
"""

import argparse
import json
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
SURFACE, INK, MUTED, GRID, AXIS = "#ffffff", "#191919", "#666666", "#e7e7e7", "#c2c2c2"
# 参照パレットの分類色（スロット順、検証済み）。系列名は文字でも示す。
SLOTS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"]
SEQ = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#0f4a96"]  # 0〜5件の検出
OUTCOME_COLORS = {"合格・正答": SLOTS[0], "出力上限で中断": SLOTS[1], "内容の誤り": SLOTS[2], "形式の誤り（中断なし）": SLOTS[3]}


class Canvas:
    def __init__(self, size, font_path):
        self.image = Image.new("RGB", size, SURFACE)
        self.d = ImageDraw.Draw(self.image)
        self.font_path = font_path
        self._fonts = {}

    def font(self, size):
        if size not in self._fonts:
            self._fonts[size] = ImageFont.truetype(self.font_path, size)
        return self._fonts[size]

    def text(self, xy, s, size, color=INK, anchor="lt"):
        self.d.text(xy, s, fill=color, font=self.font(size), anchor=anchor)

    def width(self, s, size):
        return self.d.textlength(s, font=self.font(size))

    def header(self, title, subtitle):
        self.text((60, 40), title, 38)
        self.text((60, 98), subtitle, 22, MUTED)

    def note(self, lines, y):
        for i, line in enumerate(lines):
            self.text((60, y + i * 32), line, 20, MUTED)

    def save(self, name):
        self.image.save(HERE / name, optimize=True)


def spread(targets, gap):
    """ラベルのy座標を、元の順序を保ったまま最小間隔 gap で重ならないように並べる。"""
    order = sorted(range(len(targets)), key=lambda i: targets[i])
    pos = [targets[i] for i in order]
    for i in range(1, len(pos)):
        pos[i] = max(pos[i], pos[i - 1] + gap)
    out = [0] * len(targets)
    for i, idx in enumerate(order):
        out[idx] = pos[i]
    return out


def y_axis(c, x0, x1, y_of, ticks, fmt):
    for t in ticks:
        y = y_of(t)
        c.d.line([(x0, y), (x1, y)], fill=GRID if t else AXIS, width=2)
        c.text((x0 - 14, y), fmt(t), 20, MUTED, "rm")


def fig_curves(data, c):
    rows = data["spec_set2_curves"]
    series = list(dict.fromkeys(r["series"] for r in rows))
    c.header("必要な要件が増えると、Opus 4.8以外は矛盾を見落としやすくなった",
             "#2〜#4 仕様矛盾の第2セット（保存データの再集計）。矛盾を構成する最小要件ID集合の大きさ別の検出率")
    x0, x1, y0, y1 = 150, 1050, 180, 720
    xs = {2: x0 + 60, 3: (x0 + x1) / 2, 4: x1 - 60}
    y_of = lambda v: y1 - (y1 - y0) * v
    y_axis(c, x0, x1, y_of, [0, 0.25, 0.5, 0.75, 1.0], lambda t: f"{t:.0%}")
    for lv, x in xs.items():
        c.text((x, y1 + 18), f"{lv}要件", 24, INK, "mt")
    c.text((xs[2], y1 + 52), "正解機会 45", 18, MUTED, "mt")
    c.text((xs[3], y1 + 52), "正解機会 15（矛盾3件×5試行）", 18, MUTED, "mt")
    c.text((xs[4], y1 + 52), "正解機会 15（矛盾3件×5試行）", 18, MUTED, "mt")
    ends = []
    for i, s in enumerate(series):
        pts = [(xs[r["level"]], y_of(r["rate"])) for r in rows if r["series"] == s]
        c.d.line(pts, fill=SLOTS[i], width=4, joint="curve")
        for (x, y) in pts:
            c.d.ellipse([x - 9, y - 9, x + 9, y + 9], fill=SLOTS[i], outline=SURFACE, width=3)
        last = [r for r in rows if r["series"] == s and r["level"] == 4][0]
        ends.append((s, pts[-1][1], last))
    label_y = spread([e[1] for e in ends], 34)
    for i, ((s, y, last), ly) in enumerate(zip(ends, label_y)):
        c.d.line([(xs[4] + 16, y), (xs[4] + 40, ly)], fill=AXIS, width=2)
        c.d.ellipse([xs[4] + 46, ly - 7, xs[4] + 60, ly + 7], fill=SLOTS[i])
        c.text((xs[4] + 70, ly), f"{s}  {last['k']}/{last['n']}", 22, INK, "lm")
    c.note(["2要件では全系列が93〜100%。3・4要件は矛盾が各3件しかなく、矛盾ごとの差が大きい（図2）。",
            "系列ごとにモデルとeffortが異なる。同じモデルでeffortだけが違うのはHaiku 5.5のmediumとmaxだけ。",
            "Claude Code CLI（サブスクリプション）での2026-10-12の実行。各仕様書5試行、回答全体のコードフェンスを外す正規化後の採点。"], 830)


def fig_items(data, c):
    items = data["spec_set2_items"]
    series = list(dict.fromkeys(r["series"] for r in items))
    cids = list(dict.fromkeys(r["contradiction"] for r in sorted(items, key=lambda r: (r["size"], r["contradiction"]))))
    c.header("同じ要件数でも、矛盾ごとに見つけやすさが大きく違った",
             "#2〜#4 仕様矛盾の第2セット。矛盾ごとの検出回数（5試行中）。色が濃いほど多く検出")
    left, top, cw, ch = 430, 230, 190, 44
    for j, s in enumerate(series):
        c.text((left + j * cw + cw / 2, top - 16), s, 20, INK, "mb")
    prev = None
    y = top
    for cid in cids:
        size = next(r["size"] for r in items if r["contradiction"] == cid)
        if size != prev:
            if prev is not None:
                y += 18
            c.text((60, y + ch / 2), f"{size}要件", 22, INK, "lm")
            prev = size
        c.text((left - 16, y + ch / 2), cid.replace("_", " "), 18, MUTED, "rm")
        for j, s in enumerate(series):
            v = next(r["detected"] for r in items if r["contradiction"] == cid and r["series"] == s)
            x = left + j * cw
            c.d.rounded_rectangle([x + 2, y + 2, x + cw - 2, y + ch - 2], radius=4, fill=SEQ[v])
            c.text((x + cw / 2, y + ch / 2), f"{v}/5", 20, SURFACE if v >= 3 else INK, "mm")
        y += ch
    c.note(["例：subscription billing の3要件の矛盾は、Haiku 5.5がmedium・maxとも0/5、Opus 4.8は5/5。",
            "段階（要件数）の差には、個々の矛盾の内容の違いが混ざっている。3・4要件は各段階3件しかない。"], y + 30)


def fig_cost(data, c):
    models = {m["series"]: m for m in data["spec_set2_models"]}
    curve4 = {r["series"]: r for r in data["spec_set2_curves"] if r["level"] == 4}
    c.header("費用を多く使う設定ほど、4要件の矛盾を見つけられるとは限らない",
             "#2〜#4 仕様矛盾の第2セット。1試行あたりのAPI換算費用（横軸、対数）と4要件の矛盾の検出率（縦軸）")
    x0, x1, y0, y1 = 150, 1000, 190, 700
    lo, hi = math.log10(0.002), math.log10(0.2)
    x_of = lambda v: x0 + (x1 - x0) * (math.log10(v) - lo) / (hi - lo)
    y_of = lambda v: y1 - (y1 - y0) * v
    y_axis(c, x0, x1, y_of, [0, 0.25, 0.5, 0.75, 1.0], lambda t: f"{t:.0%}")
    for t in (0.003, 0.01, 0.03, 0.1):
        c.d.line([(x_of(t), y0), (x_of(t), y1)], fill=GRID, width=2)
        c.text((x_of(t), y1 + 16), f"{t:g} USD", 20, MUTED, "mt")
    pts = []
    for i, (s, m) in enumerate(models.items()):
        r = curve4[s]
        x, y = x_of(m["api_usd_mean"]), y_of(r["rate"])
        c.d.line([(x, y_of(r["wilson95_lo"])), (x, y_of(r["wilson95_hi"]))], fill=SLOTS[i], width=3)
        pts.append((i, s, m, r, x, y))
    column = [p for p in pts if p[1] != "Haiku 5.5 medium"]
    label_y = spread([p[5] for p in column], 58)
    for (i, s, m, r, x, y), ly in zip(column, label_y):
        c.d.line([(x + 12, y), (x1 + 30, ly)], fill=AXIS, width=2)
        c.text((x1 + 40, ly - 14), s, 20, INK, "lm")
        c.text((x1 + 40, ly + 14), f"4要件 {r['k']}/{r['n']}・{m['api_usd_mean']:.4f} USD", 18, MUTED, "lm")
    for (i, s, m, r, x, y) in pts:
        c.d.ellipse([x - 11, y - 11, x + 11, y + 11], fill=SLOTS[i], outline=SURFACE, width=3)
        if s == "Haiku 5.5 medium":
            c.text((x + 20, y - 14), s, 20, INK, "lm")
            c.text((x + 20, y + 14), f"4要件 {r['k']}/{r['n']}・{m['api_usd_mean']:.4f} USD", 18, MUTED, "lm")
    c.note(["縦線は95%信頼区間（Wilson）。費用は仕様書1件の回答全体の費用で、4要件の矛盾だけに使った費用ではない。",
            "API換算は実験時（2026-10-11〜12確認）の公式単価。100万トークンあたり入力/出力：Haiku 5.5 0.10/0.50、",
            "Haiku 4.5 1/5、Sonnet 4.6 3/15、Opus 4.8 5/25 USD。サブスクリプション経路のCLIでの実行で、実請求額ではない。",
            "誤指摘（偽陽性）は15試行合計でOpus 4.8が0件、他は16〜26件。全件正解の試行はOpus 15/15、他は2〜4/15。"], 790)


def fig_26(data, c):
    s2 = [r for r in data["spec_set2_curves"] if r["series"] == "Haiku 5.5 medium"]
    s26 = data["study26_by_size"]
    c.header("同じ「要件数」でも、課題の形式が違うと下がり方が違った",
             "Haiku 5.5 medium。左：長い仕様書から複数の矛盾を探す（#2〜#4）。右：短い仕様書の唯一の矛盾を答える（#26）")
    panels = [(60, "#2〜#4 第2セット：矛盾の検出率", s2), (740, "#26：課題の成功率", s26)]
    for px, title, rows in panels:
        x0, x1, y0, y1 = px + 90, px + 600, 260, 690
        c.text((px + 20, 160), title, 26)
        y_of = lambda v, y0=y0, y1=y1: y1 - (y1 - y0) * v
        y_axis(c, x0, x1, y_of, [0, 0.5, 1.0], lambda t: f"{t:.0%}")
        bw = 90
        for i, r in enumerate(rows):
            cx = x0 + 90 + i * 160
            y = y_of(r["rate"])
            c.d.rounded_rectangle([cx - bw / 2, y, cx + bw / 2, y1], radius=4, fill=SLOTS[0], corners=(True, True, False, False))
            c.d.line([(cx, y_of(r["wilson95_lo"])), (cx, y_of(r["wilson95_hi"]))], fill=INK, width=3)
            c.text((cx, y_of(r["wilson95_hi"]) - 10), f"{r['k']}/{r['n']}", 22, INK, "mb")
            c.text((cx, y1 + 16), f"{r['level']}要件", 22, INK, "mt")
    c.note(["条件が異なるため一つの曲線には統合しない。#2〜#4はCLI・2026年10月・仕様書あたり複数の矛盾、",
            "#26はCLI・2026年12月・8工程12要件の短い仕様書で矛盾は1件。黒い縦線は95%信頼区間（Wilson）。",
            "名目上の難易度の要因（要件数）だけで、実際の難しさは決まらなかった。"], 780)


def fig_outcomes(data, c):
    c.header("難しい題の失敗の多くは、誤答ではなく出力上限による中断だった",
             "左：#35 経路選択の本番（Haiku 5.5 high、上限4,096）。右：#32 固定20問（Haiku 5.5 medium、上限2,048、Thinking込み）")
    cats = list(OUTCOME_COLORS)
    lx = 60
    for cat in cats:
        c.d.rounded_rectangle([lx, 150, lx + 22, 172], radius=4, fill=OUTCOME_COLORS[cat])
        c.text((lx + 30, 161), cat, 20, INK, "lm")
        lx += 60 + c.width(cat, 20)
    groups = [
        ("#35（各12件）", [(f"{r['level']}・{r['series']}", r) for r in data["study35_outcomes"]], 60),
        ("#32（各50件）", [(f"{r['level']}・{r['series']}", r) for r in data["study32_outcomes"]], 740),
    ]
    for title, rows, px in groups:
        c.text((px, 215), title, 24)
        bx0, bx1 = px + 250, px + 630
        for i, (label, r) in enumerate(rows):
            y = 260 + i * 66
            c.text((bx0 - 12, y + 20), label, 18, INK, "rm")
            counts = {"合格・正答": r.get("合格", r.get("正答", 0)), "出力上限で中断": r["出力上限で中断"],
                      "内容の誤り": r["内容の誤り"], "形式の誤り（中断なし）": r.get("形式の誤り（中断なし）", 0)}
            x = bx0
            for cat in cats:
                v = counts[cat]
                if not v:
                    continue
                w = (bx1 - bx0) * v / r["n"]
                c.d.rounded_rectangle([x, y, x + w - 2, y + 40], radius=4, fill=OUTCOME_COLORS[cat])
                if w > 34:
                    c.text((x + w / 2 - 1, y + 20), str(v), 18, INK, "mm")
                x += w
    c.note(["中断は終了理由（max_tokens）で判定。中断した回答は内容を採点できないため、誤答には数えていない。",
            "#35の分解実行は、子または統合のどこかの呼び出しが上限で中断した場合を中断とした。",
            "#32の難問の通常終了26件は22件が正答。上限を上げたときの正答率はこのデータからは分からない。"], 700)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--font", default="C:/Windows/Fonts/BIZ-UDGothicR.ttc")
    args = parser.parse_args()
    data = json.loads((HERE / "results.json").read_text(encoding="utf-8"))
    for name, fn, size in [("fig1-spec-set2-curves.png", fig_curves, (1400, 950)),
                           ("fig2-spec-set2-items.png", fig_items, (1400, 1060)),
                           ("fig3-spec-set2-cost.png", fig_cost, (1400, 960)),
                           ("fig4-spec26-vs-set2.png", fig_26, (1400, 900)),
                           ("fig5-truncation-vs-content.png", fig_outcomes, (1400, 820))]:
        c = Canvas(size, args.font)
        fn(data, c)
        c.save(name)
        print(name)


if __name__ == "__main__":
    main()
