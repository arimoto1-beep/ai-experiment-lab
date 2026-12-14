"""Render article figures from the public result table."""

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from . import run


METHOD_LABELS = (
    ("always_direct", "常に直接"),
    ("always_split", "常に分解"),
    ("fixed", "固定ルール"),
    ("judge", "AIの事前判断"),
    ("plan", "AIの手順立案後の判断"),
    ("failure_replay", "直接 → 検査不合格時に分解"),
)
INK = "#162a37"
FADED = "#526876"
TEAL = "#12685e"
BLUE = "#2f5c86"
LIGHT = "#e1e8ec"
BACKGROUND = "#f6f9fa"


def canvas(size, font_path):
    figure = Image.new("RGB", size, BACKGROUND)
    draw = ImageDraw.Draw(figure)

    def text(x, y, label, size, color=INK):
        font = ImageFont.truetype(str(font_path), size)
        draw.text((x, y), label, fill=color, font=font, anchor="lt")

    return figure, draw, text


def render(font_path, filename):
    data = run.read(run.HERE / "public-results.json")
    phase = "main" if "main" in data and data["main"]["routes"] else "pilot"
    phase_title = "本番" if phase == "main" else "予備"
    data = data[phase]
    figure, draw, text = canvas((1240, 694), font_path)
    text(46, 36, "経路の選び方で、合格数と費用はどう変わったか", 33)
    text(46, 94, f"AI実験室 #35  ·  {phase_title}  ·  Claude Haiku 5.5 high", 22, FADED)
    text(430, 154, "正式合格数", 22)
    text(820, 154, "成功1件あたり換算費用", 22)
    methods = data["summary"]["methods"]
    max_cost = max((row["usd_per_pass"] or 0 for row in methods.values()), default=0) or 1
    for index, (method, label) in enumerate(METHOD_LABELS):
        row = methods[method]
        y = 206 + index * 65
        text(46, y + 3, label, 21)
        n, passed = row["n"], row["passed"]
        usd = row["usd_per_pass"]
        for left, fraction, width, color in ((430, passed / n if n else 0, 225, TEAL),
                                              (820, usd / max_cost if usd else 0, 230, BLUE)):
            draw.rounded_rectangle((left, y, left + width, y + 24), radius=4, fill=LIGHT)
            if fraction:
                draw.rounded_rectangle((left, y, left + width * fraction, y + 24), radius=4, fill=color)
        text(675, y + 1, f"{passed}/{n}", 21)
        text(1068, y + 1, f"${usd:.5f}" if usd is not None else "―", 20)
    draw.line((46, 613, 1190, 613), fill=LIGHT, width=2)
    text(46, 634, "同じ課題・反復の実行結果を再利用。判断・失敗の費用を含み、担当票の初期作成費は別計上。", 19, FADED)
    figure.save(filename, dpi=(144, 144))

    references = data["references"]
    figure, draw, text = canvas((1060, 225 + 57 * len(references)), font_path)
    text(44, 32, "同じ課題を直接実行と分解実行で比較", 32)
    text(44, 84, f"AI実験室 #35  ·  {phase_title}  ·  課題別の正式合格数", 21, FADED)
    text(440, 142, "直接実行", 21)
    text(760, 142, "分解実行", 21)
    words = {"short": "短い", "dense": "高密度", "split": "独立", "shared": "共有在庫"}
    for index, row in enumerate(references):
        y = 190 + index * 57
        text(44, y, f"{row['case']}     {words[row['difficulty']]}／{words[row['layout']]}", 21)
        for left, prefix, fill in ((440, "direct", TEAL), (760, "split", BLUE)):
            n, passed = row[f"{prefix}_n"], row[f"{prefix}_pass"]
            for cell in range(n):
                x = left + cell * 38
                draw.rounded_rectangle((x, y, x + 26, y + 26), radius=4,
                                       fill=fill if cell < passed else LIGHT)
            text(left + 133, y, f"{passed}/{n}", 20)
    figure.save(filename.with_name("article-routes.png"), dpi=(144, 144))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--font", type=Path, required=True)
    args = parser.parse_args()
    render(args.font, run.HERE / "article-policy.png")
