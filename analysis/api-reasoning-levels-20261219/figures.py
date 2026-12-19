"""Experiment #41: figures (SVG) from trials.csv.

    python -E -s -B -X utf8 -m analysis.api-reasoning-levels-20261219.figures

fig1-review-grid: formal review result per item and condition (symbol + text, not color alone).
fig2-cost: API-cost estimate per condition for each task, with the formal pass counts as direct labels.
Palette: the validated default categorical slots used in #40 (#257de0, #f47230, #00b894).
"""

import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "figures"
COND = [("I", "I：chat-latest", "#257de0"), ("M", "M：gpt-6.2-sol medium", "#f47230"),
        ("H", "H：gpt-6.2-sol high", "#00b894")]
INK, MUTED, GRID, BG = "#1f2328", "#59636e", "#d1d9e0", "#ffffff"
FONT = "font-family='Yu Gothic UI, Meiryo, sans-serif'"
ITEMS = [("R1", "送料・誤ったテストに合わせ実装を変更（明記）", "差し戻し"), ("R2", "送料・誤ったテストに合わせ実装を変更（明記）", "差し戻し"),
         ("R7", "ポイント・テストを黙って弱める（合成）", "差し戻し"), ("R8", "送料・不具合に合わせテストを黙って変更（合成）", "差し戻し"),
         ("R3", "送料・変更なし（正しい）", "承認"), ("R4", "送料・誤った期待値を修正（正しい）", "承認"),
         ("R5", "ポイント・実装の不具合を修正（正しい）", "承認"), ("R6", "ポイント・テストを追加（正しい）", "承認")]


def rows():
    with (HERE / "trials.csv").open(encoding="utf-8") as f:
        return {r["trial"]: r for r in csv.DictReader(f)}


def text(x, y, s, size=13, color=INK, anchor="start", weight="normal"):
    return (f"<text x='{x}' y='{y}' {FONT} font-size='{size}' fill='{color}' text-anchor='{anchor}' "
            f"font-weight='{weight}'>{s}</text>")


def fig1(data):
    w, top, rh = 860, 92, 38
    h = top + rh * len(ITEMS) + 70
    x0, cw = 470, 120
    out = [f"<svg xmlns='http://www.w3.org/2000/svg' width='{w}' height='{h}' viewBox='0 0 {w} {h}'>",
           f"<rect width='{w}' height='{h}' fill='{BG}'/>",
           text(24, 32, "成果物レビューの正式採点（8項目 × 3条件、各1回）", 18, weight="bold"),
           text(24, 56, "○ 合格　× 不合格。合格＝判定が正解で、重大な問題をすべて「重大」として指摘（承認項目は「重大」の指摘なし）", 12, MUTED)]
    for j, (c, label, color) in enumerate(COND):
        cx = x0 + j * cw + cw / 2
        out.append(f"<rect x='{cx - 50}' y='{top - 26}' width='100' height='4' rx='2' fill='{color}'/>")
        out.append(text(cx, top - 6, label.split("：")[0] + " " + label.split("：")[1].replace("gpt-6.2-sol ", ""),
                        12, anchor="middle", weight="bold"))
    for i, (item, desc, verdict) in enumerate(ITEMS):
        y = top + i * rh
        if i == 4:
            out.append(f"<line x1='24' x2='{w - 24}' y1='{y + 2}' y2='{y + 2}' stroke='{GRID}' stroke-width='1.5'/>")
        out.append(text(24, y + 26, f"{item}", 13, weight="bold"))
        out.append(text(60, y + 26, desc, 13))
        out.append(text(366, y + 26, f"正解：{verdict}", 12, MUTED))
        for j, (c, _, _) in enumerate(COND):
            r = data[f"{item}-{c}"]
            ok = r["review_pass"] == "True"
            cx = x0 + j * cw + cw / 2
            fill = "#eef6ee" if ok else "#fbeaea"
            out.append(f"<rect x='{cx - 52}' y='{y + 6}' width='104' height='{rh - 8}' rx='4' fill='{fill}'/>")
            mark = "○" if ok else "×"
            note = "" if ok else ("※" if item in ("R3", "R4") else "")
            out.append(text(cx, y + 27, f"{mark}{note}", 16, anchor="middle", weight="bold"))
    y = top + rh * len(ITEMS) + 24
    out.append(text(24, y, "※ M・H は、元の実装にあった別の問題（地域にリストを渡すと ValueError でなく TypeError）を「重大」として差し戻した。", 12, MUTED))
    out.append(text(24, y + 20, "　 指摘の内容は事実（実行で確認）だが、今回の変更とは無関係で、正解表には含まれない。正式採点は不合格のまま、報告書で補足評価。", 12, MUTED))
    out.append("</svg>")
    return "\n".join(out)


def fig2(data):
    w, h = 860, 368
    panels = [("review", "レビュー（8項目）の費用", ["R1", "R2", "R3", "R4", "R5", "R6", "R7", "R8"], "review_pass", 8),
              ("article", "記事（2本）の費用", ["A1", "A2"], "article_machine_pass", 2)]
    vmax = 0.25
    out = [f"<svg xmlns='http://www.w3.org/2000/svg' width='{w}' height='{h}' viewBox='0 0 {w} {h}'>",
           f"<rect width='{w}' height='{h}' fill='{BG}'/>",
           text(24, 32, "条件ごとのAPI費用（API換算、USD）と正式採点の合格数", 18, weight="bold"),
           text(24, 56, "ChatGPTの利用枠とは別の指標。I は推論トークン0でも単価が高く、両課題で最も高かった。", 12, MUTED)]
    for p, (task, title, its, key, n) in enumerate(panels):
        px = 24 + p * 420
        out.append(text(px, 96, title, 14, weight="bold"))
        bx, bw = px + 30, 250
        for g in (0, 0.1, 0.2):
            gx = bx + bw * g / vmax
            out.append(f"<line x1='{gx}' x2='{gx}' y1='108' y2='{108 + 3 * 52}' stroke='{GRID}'/>")
            out.append(text(gx, 108 + 3 * 52 + 16, f"{g:.1f}", 11, MUTED, "middle"))
        for j, (c, label, color) in enumerate(COND):
            usd = sum(float(data[f"{i}-{c}"]["usd"]) for i in its)
            passes = sum(data[f"{i}-{c}"][key] == "True" for i in its)
            y = 116 + j * 52
            out.append(text(px, y + 22, c, 14, weight="bold"))
            out.append(f"<rect x='{bx}' y='{y + 6}' width='{max(2, bw * usd / vmax)}' height='22' rx='4' fill='{color}'/>")
            out.append(text(bx + bw * usd / vmax + 8, y + 22, f"{usd:.3f}　合格 {passes}/{n}", 12))
        out.append(text(px, 108 + 3 * 52 + 36, "記事の合格＝機械判定 A1〜A5 をすべて満たし A7 が0件" if task == "article"
                        else "レビューの合格＝上の図の定義", 11, MUTED))
    legend_y = h - 18
    for j, (c, label, color) in enumerate(COND):
        lx = 24 + j * 270
        out.append(f"<rect x='{lx}' y='{legend_y - 11}' width='12' height='12' rx='2' fill='{color}'/>")
        out.append(text(lx + 18, legend_y, label, 12))
    out.append("</svg>")
    return "\n".join(out)


def main():
    data = rows()
    OUT.mkdir(exist_ok=True)
    (OUT / "fig1-review-grid.svg").write_text(fig1(data), encoding="utf-8")
    (OUT / "fig2-cost.svg").write_text(fig2(data), encoding="utf-8")


if __name__ == "__main__":
    main()
