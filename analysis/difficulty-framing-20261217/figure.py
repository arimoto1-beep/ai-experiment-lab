"""Render article figures from public-results.json only. Requires Pillow and a Japanese TrueType font."""

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
SURFACE, INK, MUTED, GRID = "#ffffff", "#191919", "#666666", "#e3e6e8"
# Reference palette slots 1-3 (validated all-pairs, same as #36); each row is also labeled in text.
COLORS = {"A": "#257de0", "B": "#f47230", "C": "#00b894"}
LABELS = {"A": "A 紹介なし", "B": "B 簡単と紹介", "C": "C 難しいと紹介"}
TITLES = {"E1": "E1  37 + 48", "E2": "E2  1〜10の偶数の個数", "H1": "H1  各桁が異なり和が20の4桁の数",
          "H2": "H2  1〜2026で7を含む数"}
STEPS = (25, 50, 100, 200, 250, 500, 1000)


class Canvas:
    def __init__(self, size, font):
        self.image = Image.new("RGB", size, SURFACE)
        self.draw = ImageDraw.Draw(self.image)
        self.font = font

    def text(self, xy, label, size, color=INK, anchor="lt"):
        self.draw.text(xy, label, fill=color, font=ImageFont.truetype(self.font, size), anchor=anchor)


def nice_max(value):
    for step in STEPS:
        top = step * ((value // step) + 1)
        if top / step <= 5:
            return top, step
    return value, value


def panel(c, x, y, w, problem, cells, key):
    c.text((x, y), TITLES[problem], 22)
    top, step = nice_max(max(v for cond in cells.values() for v in cond[key]))
    plot_x0, plot_x1 = x + 190, x + w
    row_y = {cond: y + 70 + i * 62 for i, cond in enumerate(COLORS)}
    scale = lambda v: plot_x0 + (plot_x1 - plot_x0) * v / top  # noqa: E731
    base = y + 70 + 3 * 62 - 22
    for tick in range(0, top + 1, step):
        c.draw.line((scale(tick), y + 44, scale(tick), base), fill=GRID, width=1)
        c.text((scale(tick), base + 8), f"{tick:,}", 16, MUTED, "mt")
    for cond, ry in row_y.items():
        row = cells[cond]
        c.text((x, ry), LABELS[cond], 19, INK, "lm")
        med = row[key.replace("_values", "_tokens")]["median"]
        values = row[key]
        seen = {}
        for v in values:
            offset = seen.get(v, 0)
            seen[v] = offset + 1
            cx, cy = scale(v), ry + (offset - (values.count(v) - 1) / 2) * 12
            c.draw.ellipse((cx - 7, cy - 7, cx + 7, cy + 7), fill=COLORS[cond], outline=SURFACE, width=2)
        mx = scale(med)
        c.draw.line((mx, ry - 18, mx, ry + 18), fill=INK, width=3)
        c.text((plot_x1 + 12, ry), f"中央値 {med:,.1f}".replace(".0", ""), 17, MUTED, "lm")


def figure(data, font, key, title, subtitle, note, path):
    cells = data["main"]["cells"]
    c = Canvas((1400, 880), font)
    c.text((48, 34), title, 34)
    c.text((48, 88), subtitle, 20, MUTED)
    for index, problem in enumerate(("E1", "E2", "H1", "H2")):
        col, row = index % 2, index // 2
        panel(c, 48 + col * 680, 150 + row * 320, 470, problem, cells[problem], key)
    c.text((48, 776), "点は1試行（各条件4回、全48試行とも正答）。黒い縦線は中央値。横軸は問題ごとに異なる。", 17, MUTED)
    c.text((48, 804), "Aは前置きなしではなく、難易度に触れない同じ長さの中立文「これから一つ問題を出します。」を置いた条件。", 17, MUTED)
    c.text((48, 832), note, 17, MUTED)
    c.image.save(path)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--font", default="C:/Windows/Fonts/BIZ-UDGothicR.ttc")
    args = parser.parse_args()
    data = json.loads((HERE / "public-results.json").read_text(encoding="utf-8"))
    sub = "AI実験室 #37  ·  Claude Haiku 5.5 high  ·  出力上限16,384  ·  4問×3条件×4回"
    figure(data, args.font, "thinking_values", "「簡単」と紹介すると、Thinkingは減った",
           sub, "Thinkingトークン数はAPIの使用量報告（output_tokens_details.thinking_tokens）。",
           HERE / "article-thinking.png")
    figure(data, args.font, "answer_values", "「難しい」と紹介すると、最終回答の説明は長めになった",
           sub, "最終回答トークン＝総出力−Thinking。E2は条件間の差が数トークン。最終行の書式（答え：数）は全条件で指定。",
           HERE / "article-answer.png")


if __name__ == "__main__":
    main()
