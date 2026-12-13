"""Render the one article figure from the allowlisted trial table."""

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from . import run


def render(font_path):
    rows = run.read(run.HERE / "public-runs.json")["trials"]
    chart = Image.new("RGB", (1120, 515), "#f8fafc")
    draw = ImageDraw.Draw(chart)
    ink, muted, line, teal = "#172433", "#405267", "#e0e7ee", "#0f766e"

    def label(x, y, value, size, color=ink, anchor="lt"):
        draw.text((x, y), value, font=ImageFont.truetype(str(font_path), size),
                  fill=color, anchor=anchor)

    label(48, 42, "子成果物の統合　形式要件を含む合格と補足採点", 32)
    label(48, 95, "AI実験室 #33　Claude Haiku 5.5 medium　本番8試行", 22, muted)
    label(315, 157, "事前登録どおり", 23)
    label(700, 157, "コードフェンスだけ除去", 23)
    for index, (name, title) in enumerate((("normal", "正常"), ("repair", "修正可能"), ("missing", "必須資料欠損"))):
        selected = [row for row in rows if row["phase"] == "main" and row["condition"] == name]
        y = 222 + index * 72
        label(48, y + 8, title, 23)
        pass_count = sum(row["parent_pass"] for row in selected)
        diagnostic_count = sum(set(row["diagnostic"]["requirements"].values()) == {"PASS"} for row in selected)
        for x, count in ((315, pass_count), (700, diagnostic_count)):
            total = len(selected)
            for cell in range(total):
                left = x + cell * 45
                draw.rounded_rectangle((left, y, left + 35, y + 35), radius=5,
                                       fill=teal if cell < count else line)
            label(x + 205, y + 3, f"{count}/{total}", 25)
    draw.line((48, 441, 1065, 441), fill=line, width=2)
    label(48, 459, "同じ8応答を再採点。補足採点のための追加呼び出しなし。", 20, muted)
    chart.save(run.HERE / "article-figure.png", dpi=(144, 144))


if __name__ == "__main__":
    command = argparse.ArgumentParser()
    command.add_argument("--font", type=Path, required=True, help="Japanese TrueType font")
    render(command.parse_args().font)
