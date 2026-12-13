"""Generate article figures from the committed trial table. No private inputs."""

import argparse
from collections import Counter
import csv
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


HERE = Path(__file__).resolve().parent
STAGES = (
    ("raw", "そのまま単一JSON"),
    ("fence", "単一フェンスを除去"),
    ("extract_fenced", "前後の文章からブロック抽出"),
    ("extract_unfenced", "一方だけ抽出可能"),
    ("multiple_documents", "完結したJSONを2つ並記"),
    ("no_json_payload", "単一JSONを抽出できず"),
    ("syntax_error", "引用符の脱落"),
    ("interrupted_fragment", "出力上限で途中終了"),
    ("missing", "タイムアウト・最終本文なし"),
)
BG, INK, MUTED, LINE = "#f7f9fc", "#15273a", "#465e73", "#d7e0e9"
TEAL, AMBER, GRAY = "#126b62", "#a85513", "#657487"


def data():
    with (HERE / "trials.csv").open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def contradictory(row):
    return row["cohort"] == "#19 incompatible literals"


def primary(row):
    """One observation per row; order follows the documented precedence."""
    flags = row["classes"].split(";")
    return next((key for key in "GEFBCAD" if key in flags),
                "clear" if row["content"] == "pass" else "unrated")


class Figure:
    def __init__(self, font, size, title, caption):
        self.font = font
        self.image = Image.new("RGB", size, BG)
        self.draw = ImageDraw.Draw(self.image)
        self.text(58, 44, title, 38)
        self.text(59, 107, caption, 23, MUTED)

    def text(self, x, y, text, size, color=INK, anchor="lt"):
        self.draw.text((x, y), text, font=ImageFont.truetype(str(self.font), size),
                       fill=color, anchor=anchor)

    def line(self, y):
        self.draw.line((58, y, self.image.width - 58, y), fill=LINE, width=2)

    def save(self, folder, name):
        self.image.save(folder / name, dpi=(144, 144))


def reading(rows, font, folder):
    ordinary = [row for row in rows if not contradictory(row)]
    both = [rows, ordinary, [row for row in rows if contradictory(row)]]
    c = [Counter(row["parse_stage"] for row in group) for group in both]
    figure = Figure(font, (1260, 805), "JSONを要求した295試行の読取結果",
                    "回答の外装を順に調べ、各試行は表のどれか1行にだけ分類")
    for x, label in ((700, "全試行"), (900, "単一契約"), (1110, "両立しない指定")):
        figure.text(x, 162, label, 24, anchor="mt")
    for i, (stage, label) in enumerate(STAGES):
        y = 222 + 46 * i
        figure.line(y - 11)
        figure.text(62, y, label, 24)
        for j, x in enumerate((700, 900, 1110)):
            number = c[j][stage]
            figure.text(x, y, str(number), 26, INK if number else MUTED, "mt")
    figure.line(630)
    figure.text(62, 646, "合計", 28)
    for x, group in zip((700, 900, 1110), both):
        figure.text(x, 646, str(len(group)), 28, anchor="mt")
    figure.text(60, 709, "原文あり294件。主な読取3区分は280件、残る14件は両立不能8・引用符脱落2・中断4。", 21, MUTED)
    figure.text(60, 750, "重複キーの検査は281件。両立不能条件から一方だけ抽出できた1件を含む（いずれも重複なし）。", 20, MUTED)
    figure.save(folder, "figure-01-reading.png")


def fence_quality(rows, font, folder):
    group = [row for row in rows if row["parse_stage"] == "fence"]
    quality = Counter(row["content"] for row in group)
    figure = Figure(font, (1260, 515), f"フェンスを除くと読めた{len(group)}件の内容評価",
                    "元の回答を再検査。単一フェンスの除去後に、固定課題の要求・保存済み評定と照合")
    x, width = 60, 1140
    for key, color in (("pass", TEAL), ("fail", AMBER), ("unknown", GRAY)):
        extent = width * quality[key] / len(group)
        figure.draw.rectangle((round(x), 200, round(x + extent) - 1, 285), fill=color)
        if extent > 90:
            figure.text(x + extent / 2, 223, f"{quality[key]}件", 31, "white", "mt")
        x += extent
    for x, key, color, label in ((60, "pass", TEAL, "内容適合"), (446, "fail", AMBER, "内容不適合"),
                                  (850, "unknown", GRAY, "内容判定不能")):
        figure.draw.rectangle((x, 342, x + 25, 367), fill=color)
        figure.text(x + 43, 340, f"{label} {quality[key]}件", 25)
    figure.line(411)
    figure.text(59, 441, "内容に適合した57件に #33の11件を含む。元の形式判定を補足採点で上書きしていない。", 21, MUTED)
    figure.save(folder, "figure-02-fence-content.png")


def timeline(font, folder):
    figure = Figure(font, (1260, 815), "#2から#33へ　何を読んで、何を採点したか",
                    "保存記録で確認した主な手順の変遷。各実験の条件と採点目的は異なる")
    entries = (
        ("#2・10月", "生のJSONを厳格に読む", "第1セットの1件は囲みで失敗。今回、単一フェンス除去で復旧を確認。"),
        ("#3〜#4・10月", "外装だけを除去して再採点", "第2セットの30件で読み取りを回復。元の形式判定と再採点を保存。"),
        ("#5・10月", "形式と内容を別々に評価", "長文比較で3件の外装は除去できたが、例外規定の値に誤りが残った。"),
        ("#9〜#11・11月", "説明文からJSONを抽出", "レビューの25件で外側にも文章。抽出後の評定には外装が残りにくい。"),
        ("#19・#26", "構文と内容の違いを観測", "#19は引用符脱落2件。#26は48件すべてが生JSONでも、解答に誤り。"),
        ("#31・12月", "単一フェンスを受理", "46件がフェンス付きで完結。別に4件は出力上限、1件は生JSON。"),
        ("#33・12月", "事前登録でフェンスを不合格に", "本番の厳格判定0/8。同じ応答のフェンス除去後は8/8。"),
    )
    for i, (date, title, detail) in enumerate(entries):
        y = 171 + i * 85
        figure.line(y - 10)
        figure.text(60, y + 5, date, 24, TEAL)
        figure.text(284, y, title, 25)
        figure.text(284, y + 38, detail, 21, MUTED)
    figure.save(folder, "figure-03-timeline.png")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--font", required=True, type=Path)
    parser.add_argument("--output", type=Path, default=HERE / "figures")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    rows = data()
    reading(rows, args.font, args.output)
    fence_quality(rows, args.font, args.output)
    timeline(args.font, args.output)
    print("Primary classifications", dict(Counter(primary(row) for row in rows)))


if __name__ == "__main__":
    main()
