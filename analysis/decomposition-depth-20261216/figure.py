"""Render article figures from public tables only (public-results.json, calls.csv). Requires Pillow."""

import argparse
import csv
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
SURFACE, INK, MUTED, GRID = "#ffffff", "#191919", "#666666", "#e3e6e8"
# Reference palette slots 1-3 (validated all-pairs); every mark also carries a text label.
COLORS = {"direct": "#257de0", "oneshot": "#f47230", "recursive": "#00b894"}
LABELS = {"direct": "直接実行", "oneshot": "一括分解", "recursive": "再帰分解"}
ROLE_LABELS = {"direct": "直接", "plan": "計画", "leaf": "担当（一括）", "node_exec": "担当（再帰・実行）",
               "node_split": "担当（再帰・再分割）", "grand_leaf": "下の担当", "node_merge": "担当の統合",
               "merge": "親の統合"}


class Canvas:
    def __init__(self, size, font):
        self.image = Image.new("RGB", size, SURFACE)
        self.draw = ImageDraw.Draw(self.image)
        self.font = font

    def text(self, xy, label, size, color=INK, anchor="lt"):
        self.draw.text(xy, label, fill=color, font=ImageFont.truetype(self.font, size), anchor=anchor)

    def bar(self, x0, y0, x1, y1, color):
        if x1 - x0 >= 1:
            self.draw.rounded_rectangle((x0, y0, x1, y1), radius=4, fill=color)


def methods_figure(data, font, path):
    summary = data["main"]["summary"]["methods"] if "main" in data else data["pilot"]["summary"]["methods"]
    phase = "本番" if "main" in data else "予備"
    c = Canvas((1240, 730), font)
    c.text((48, 36), "分け方を変えると、合格数と費用はどう変わったか", 34)
    c.text((48, 92), f"AI実験室 #36  ·  {phase}  ·  Claude Haiku 5.5 high  ·  出力上限16,384  ·  2題×3反復", 21, MUTED)
    panels = [("正式合格（6仕事中）", 380, lambda m: m["formal"], 6, lambda m: f"{m['formal']}/6"),
              ("総費用（API換算 USD）", 680, lambda m: float(m["usd"]), None, lambda m: f"{float(m['usd']):.4f}"),
              ("成功1件あたり（USD）", 980, lambda m: float(m["usd_per_pass"] or 0), None,
               lambda m: f"{float(m['usd_per_pass']):.4f}" if m["usd_per_pass"] else "合格なし")]
    width = 220
    for title, x, value, top, label in panels:
        c.text((x, 160), title, 22)
        peak = top or max(value(summary[m]) for m in summary) or 1
        for index, method in enumerate(m for m in COLORS if m in summary):
            y = 220 + index * 140
            c.draw.line((x, y - 10, x, y + 70), fill=GRID, width=2)
            c.bar(x, y, x + width * value(summary[method]) / peak, y + 56, COLORS[method])
            c.text((x, y + 66), label(summary[method]), 22)
    for index, method in enumerate(m for m in COLORS if m in summary):
        y = 220 + index * 140
        c.text((48, y + 6), LABELS[method], 27)
        row = summary[method]
        c.text((48, y + 44), f"正答行率 {row['row_accuracy'] * 100:.1f}%", 19, MUTED)
        c.text((48, y + 70), f"{row['calls']}呼び出し", 19, MUTED)
    c.text((48, 636), "費用は標準単価による換算（入力0.10・出力0.50 USD／百万トークン）。", 17, MUTED)
    c.text((48, 662), "分解は呼び出し数と出力の総量が大きく、分け方の効果と計算量が増えた効果は切り分けていない。", 17, MUTED)
    c.text((48, 688), "再帰分解では担当が再分割を一度も選ばなかった。不合格1件は計画の担当IDの書式違反で、実行前に停止した。", 17, MUTED)
    c.image.save(path)


def caps_figure(calls, font, path):
    rows = [row for row in calls if row["phase"] == "main"] or calls
    roles = [role for role in ROLE_LABELS if any(row["role"] == role for row in rows)]
    c = Canvas((1240, 160 + 74 * len(roles) + 120), font)
    c.text((48, 36), "1回の呼び出しの出力量と、出力上限の位置", 34)
    c.text((48, 92), "各点が1呼び出し（Thinking込みの総出力）。破線は参考試算の上限。実際の上限は16,384", 21, MUTED)
    x0, x1, top = 330, 1180, 160
    scale = lambda tokens: x0 + (x1 - x0) * min(tokens, 16384) / 16384  # noqa: E731
    bottom = top + 74 * len(roles)
    for limit in (4096, 8192, 16384):
        x = scale(limit)
        for y in range(top - 10, bottom, 14):
            c.draw.line((x, y, x, y + 7), fill=MUTED, width=2)
        c.text((x, bottom + 8), f"{limit:,}", 19, MUTED, "mt")
    c.text((48, bottom + 8), "出力トークン", 19, MUTED)
    for index, role in enumerate(roles):
        y = top + 74 * index + 30
        mine = [row for row in rows if row["role"] == role]
        over = sum(int(row["output_tokens"]) > 8192 for row in mine)
        c.text((48, y - 16), ROLE_LABELS[role], 23)
        c.text((48, y + 14), f"{len(mine)}件・8,192超 {over}件", 18, MUTED)
        for row in mine:
            x = scale(int(row["output_tokens"]))
            color = COLORS[row["method"]]
            if row["stop_reason"] == "max_tokens":
                c.draw.ellipse((x - 7, y - 7, x + 7, y + 7), outline=INK, width=3)
            else:
                c.draw.ellipse((x - 6, y - 6, x + 6, y + 6), fill=color, outline=SURFACE, width=2)
    legend_y = bottom + 50
    for index, method in enumerate(COLORS):
        x = 330 + index * 230
        c.draw.ellipse((x, legend_y + 4, x + 14, legend_y + 18), fill=COLORS[method])
        c.text((x + 24, legend_y), LABELS[method], 20)
    c.draw.ellipse((1020, legend_y + 4, 1034, legend_y + 18), outline=INK, width=3)
    c.text((1044, legend_y), "上限で中断", 20)
    c.image.save(path)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--font", required=True)
    args = parser.parse_args()
    data = json.loads((HERE / "public-results.json").read_text(encoding="utf-8"))
    with (HERE / "calls.csv").open(encoding="utf-8") as file:
        calls = list(csv.DictReader(file))
    methods_figure(data, args.font, HERE / "article-methods.png")
    caps_figure(calls, args.font, HERE / "article-output-caps.png")


if __name__ == "__main__":
    main()
