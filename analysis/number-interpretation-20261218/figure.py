"""Render article figures from public-results.json and trials.csv only. Requires Pillow and a Japanese font."""

import argparse
import csv
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
SURFACE, INK, MUTED, GRID, LINE = "#ffffff", "#191919", "#666666", "#e3e6e8", "#c9cdd1"
# Reference palette slots 1-3 (validated on white, same as #36/#37); every row is also labeled in text.
COLORS = {"A": "#257de0", "B": "#f47230", "C": "#00b894"}
LABELS = {"A": "A 解釈の指定なし", "B": "B 小数として", "C": "C バージョン番号として"}
PAIRS = {"Q1": ("9.11 と 9.9", "小数とバージョンで答えが異なる"), "Q2": ("3.12 と 3.2", "小数とバージョンで答えが異なる"),
         "Q3": ("9.10 と 9.1", "小数として等しい"), "Q4": ("10.2 と 9.11", "どちらの読みでも同じ答え（対照）")}
ANSWER = {"equal": "等しい"}
SUB = "AI実験室 #38  ·  Claude Haiku 5.5 high  ·  出力上限16,384  ·  4組×3条件×提示順2×2回＝48試行"


class Canvas:
    def __init__(self, size, font):
        self.image = Image.new("RGB", size, SURFACE)
        self.draw = ImageDraw.Draw(self.image)
        self.font = font

    def text(self, xy, label, size, color=INK, anchor="lt"):
        self.draw.text(xy, label, fill=color, font=ImageFont.truetype(self.font, size), anchor=anchor)


def load_trials():
    with (HERE / "trials.csv").open(encoding="utf-8") as file:
        return [r for r in csv.DictReader(file) if r["phase"] == "main"]


def answers_figure(trials, font, path):
    """Grid: what each condition answered, and how many answers also gave the other reading's answer."""
    c = Canvas((1400, 900), font)
    c.text((48, 34), "解釈を指定しないと、小数として答えた", 34)
    c.text((48, 88), SUB, 20, MUTED)
    x0, col_w, y0, row_h = 400, 320, 200, 140
    for j, cond in enumerate(COLORS):
        cx = x0 + j * col_w + col_w // 2
        c.draw.rounded_rectangle((cx - 12, 150, cx + 12, 162), 4, fill=COLORS[cond])
        c.text((cx, 172), LABELS[cond], 21, INK, "mt")
    for i, (pid, (pair, kind)) in enumerate(PAIRS.items()):
        y = y0 + 30 + i * row_h
        c.draw.line((48, y - 10, x0 + 3 * col_w, y - 10), fill=GRID, width=1)
        c.text((48, y + 22), pair, 30, INK, "lm")
        c.text((48, y + 66), kind, 17, MUTED, "lm")
        for j, cond in enumerate(COLORS):
            group = [r for r in trials if r["pair"] == pid and r["condition"] == cond]
            heads = {r["headline"] for r in group}
            correct = sum(r["correct"] == "True" for r in group)
            cx = x0 + j * col_w + col_w // 2
            label = "・".join(ANSWER.get(h, h) for h in sorted(heads))
            c.text((cx, y + 18), label, 30, INK, "mm")
            c.text((cx, y + 52), f"正答 {correct}/{len(group)}", 17, MUTED, "mm")
            # One marker per trial: filled = also gave the other reading's answer; ring = mentioned it only.
            for k, r in enumerate(sorted(group, key=lambda r: r["trial"])):
                mx, my = cx - 45 + k * 30, y + 86
                kind_ = r["review_other_reading"]
                if kind_ == "answer":
                    c.draw.ellipse((mx - 9, my - 9, mx + 9, my + 9), fill=COLORS[cond], outline=SURFACE, width=2)
                elif kind_ == "mention":
                    c.draw.ellipse((mx - 9, my - 9, mx + 9, my + 9), outline=COLORS[cond], width=3)
                else:
                    c.draw.ellipse((mx - 4, my - 4, mx + 4, my + 4), fill=LINE)
    ly = y0 + 30 + 4 * row_h + 4
    c.draw.line((48, ly - 14, x0 + 3 * col_w, ly - 14), fill=GRID, width=1)
    c.draw.ellipse((48, ly, 66, ly + 18), fill=MUTED)
    c.text((76, ly + 9), "もう一方の読みでの答えも述べた", 17, MUTED, "lm")
    c.draw.ellipse((380, ly, 398, ly + 18), outline=MUTED, width=3)
    c.text((408, ly + 9), "別の読みに触れたが答えは述べない", 17, MUTED, "lm")
    c.draw.ellipse((736, ly + 5, 744, ly + 13), fill=LINE)
    c.text((756, ly + 9), "触れない（印は1試行ずつ、開発AIが全文を読んで判定）", 17, MUTED, "lm")
    c.text((48, ly + 40), "大きい数は回答の最初の結論を機械で取り出した値。条件Aは解釈を明示しない回答を小数として採点（16件とも小数の正解）。", 17, MUTED)
    c.text((48, ly + 66), "「正答」は最終的な結論の採点で、説明の正誤は含まない（結論は正しいが説明に誤りがあった回答が1件）。", 17, MUTED)
    c.image.save(path)


def thinking_figure(data, font, path):
    cells = data["main"]["cells"]
    c = Canvas((1400, 900), font)
    c.text((48, 34), "10.2と9.11をバージョン番号として比べたとき、Thinkingが増えた", 34)
    c.text((48, 88), SUB, 20, MUTED)
    top, step = 350, 50
    plot_x0, plot_x1 = 470, 1240
    scale = lambda v: plot_x0 + (plot_x1 - plot_x0) * v / top  # noqa: E731
    y = 160
    for tick in range(0, top + 1, step):
        c.draw.line((scale(tick), y, scale(tick), 790), fill=GRID, width=1)
        c.text((scale(tick), 800), f"{tick}", 16, MUTED, "mt")
    c.text(((plot_x0 + plot_x1) // 2, 828), "Thinkingトークン数（APIの使用量報告）", 17, MUTED, "mt")
    for pid, (pair, _) in PAIRS.items():
        c.text((48, y + 8), pair, 24)
        for cond in COLORS:
            ry = y + 22 + list(COLORS).index(cond) * 38 + 14
            c.text((230, ry), LABELS[cond], 17, INK, "lm")
            row = cells[pid][cond]
            clusters = []  # values closer than 5 tokens share a column and are stacked vertically
            for v in sorted(row["thinking_values"]):
                if clusters and v - clusters[-1][-1] < 5:
                    clusters[-1].append(v)
                else:
                    clusters.append([v])
            for cluster in clusters:
                for k, v in enumerate(cluster):
                    cx, cy = scale(v), ry + (k - (len(cluster) - 1) / 2) * 12
                    c.draw.ellipse((cx - 7, cy - 7, cx + 7, cy + 7), fill=COLORS[cond], outline=SURFACE, width=2)
            med = row["thinking_tokens"]["median"]
            c.draw.line((scale(med), ry - 14, scale(med), ry + 14), fill=INK, width=3)
            c.text((plot_x1 + 14, ry), f"中央値 {med:g}", 16, MUTED, "lm")
        y += 156
    c.text((48, 856), "点は1試行（各条件4回、全48試行とも結論は正答）。黒い縦線は中央値。Q4×Cの要約は4件とも、9.11を含む「よくあるひっかけ」が当てはまるかを確かめていた。", 17, MUTED)
    c.image.save(path)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--font", default="C:/Windows/Fonts/BIZ-UDGothicR.ttc")
    args = parser.parse_args()
    data = json.loads((HERE / "public-results.json").read_text(encoding="utf-8"))
    trials = load_trials()
    answers_figure(trials, args.font, HERE / "article-answers.png")
    thinking_figure(data, args.font, HERE / "article-thinking.png")


if __name__ == "__main__":
    main()
