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


B_KEYS = ("読みやすさ", "文章構成", "表現力", "面白さの伝達", "重要な発見の取り上げ方", "考察の深さ")


def fig3(data):
    """Articles: length, accuracy (blind rater) and writing quality kept in separate columns."""
    w, top, rh = 860, 118, 40
    arts = [(rep, c) for c, _, _ in COND for rep in ("A1", "A2")]
    h = top + rh * len(arts) + 64
    cols = [("本文の字数", 250), ("事実の誤り", 360), ("根拠のない一般化", 470), ("人が直す箇所", 580),
            ("文章の質（6項目計／30）", 720)]
    out = [f"<svg xmlns='http://www.w3.org/2000/svg' width='{w}' height='{h}' viewBox='0 0 {w} {h}'>",
           f"<rect width='{w}' height='{h}' fill='{BG}'/>",
           text(24, 32, "記事6本：字数・正確さ・文章の質を分けて見る", 18, weight="bold"),
           text(24, 56, "字数は機械判定（指定2,500〜4,000字）。誤り・一般化・直す箇所・文章の質は Claude Opus 5.5 の盲検評価（評価者1体・各1回）", 12, MUTED),
           text(24, 76, "文章の質は、正確さとは切り離して採点するよう評価者に指示した", 12, MUTED)]
    for label, x in cols:
        out.append(text(x, top - 10, label, 12, anchor="middle", weight="bold"))
    for i, (rep, c) in enumerate(arts):
        r = data[f"{rep}-{c}"]
        y = top + i * rh
        color = next(col for cc, _, col in COND if cc == c)
        label = next(lab for cc, lab, _ in COND if cc == c)
        if i % 2 == 0 and i:
            out.append(f"<line x1='24' x2='{w - 24}' y1='{y}' y2='{y}' stroke='{GRID}'/>")
        out.append(f"<rect x='24' y='{y + 10}' width='4' height='{rh - 16}' rx='2' fill='{color}'/>")
        out.append(text(36, y + 26, f"{rep}　{label.replace('gpt-6.2-sol ', 'sol ')}", 13))
        chars = int(r["body_chars"])
        ok = r["A2_length"] == "True"
        out.append(f"<rect x='200' y='{y + 7}' width='100' height='{rh - 12}' rx='4' fill='{'#eef6ee' if ok else '#fbeaea'}'/>")
        out.append(text(250, y + 26, f"{chars:,}字 {'○' if ok else '× 超過'}", 13, anchor="middle"))
        for key, x in (("rating_factual_errors", 360), ("rating_generalizations", 470), ("rating_fixes", 580)):
            v = int(r[key])
            weight = "bold" if v and key != "rating_fixes" else "normal"
            out.append(text(x, y + 26, str(v), 14, anchor="middle", weight=weight))
        total = sum(int(r[f"B_{k}"]) for k in B_KEYS)
        bx = 655
        out.append(f"<rect x='{bx}' y='{y + 14}' width='{100}' height='12' rx='3' fill='#eef1f4'/>")
        out.append(f"<rect x='{bx}' y='{y + 14}' width='{100 * total / 30:.1f}' height='12' rx='3' fill='{color}'/>")
        out.append(text(bx + 108, y + 26, str(total), 13))
    y = top + rh * len(arts) + 24
    out.append(text(24, y, "各条件2本のみ。文章の質の差（25〜28点）は小さく、評価者1体の1回の判断のため、差の有無は判断できない。", 12, MUTED))
    out.append(text(24, y + 20, "評価者はClaudeで、記事の素材もClaudeが書いた。素材に近い文章を好む偏りがありうる。", 12, MUTED))
    out.append("</svg>")
    return "\n".join(out)


def fig4():
    """B355: Astra low (AL) vs same-time Sol medium (MS), with B352's M (different time) for reference."""
    b355 = HERE / "b355" / "trials.csv"
    with b355.open(encoding="utf-8") as f:
        new = list(csv.DictReader(f))
    old = list(rows().values())
    groups = [("AL", "Astra low（今回）", "#6a4ce2", new), ("MS", "Sol medium（今回・同時対照）", "#f47230", new),
              ("M", "Sol medium（B352・別時点）", "#f47230", old)]
    cols = [("レビュー合格（正式）", 270), ("範囲外の不具合の指摘", 390), ("記事の字数", 505),
            ("一般化（盲検）", 615), ("平均応答時間（レビュー／記事）", 755)]
    w, top, rh = 860, 118, 44
    h = top + rh * 4 + 96
    out = [f"<svg xmlns='http://www.w3.org/2000/svg' width='{w}' height='{h}' viewBox='0 0 {w} {h}'>",
           f"<rect width='{w}' height='{h}' fill='{BG}'/>",
           text(24, 32, "追加比較：Astra low と Sol medium（品質・時間・費用を別々に）", 18, weight="bold"),
           text(24, 56, "レビュー8項目・記事2本、各1回。AL と MS は同時に交互実行。M は B352（約50分前）の結果で、別時点の参考", 12, MUTED),
           text(24, 76, "APIの比較で、ChatGPTの画面のLight・Mediumとの対応は未確認。API費用とChatGPTの利用枠は別の指標", 12, MUTED)]
    for label, x in cols:
        out.append(text(x, top - 10, label, 12, anchor="middle", weight="bold"))
    costs = []
    for i, (c, label, color, src) in enumerate(groups):
        rs = [r for r in src if r["condition"] == c]
        rev = [r for r in rs if r["task"] == "review"]
        art = [r for r in rs if r["task"] == "article"]
        y = top + i * rh
        out.append(f"<rect x='24' y='{y + 10}' width='4' height='{rh - 18}' rx='2' fill='{color}'/>")
        out.append(text(36, y + 28, label, 13))
        passes = sum(r["review_pass"] == "True" for r in rev)
        out.append(text(270, y + 28, f"{passes}/8", 14, anchor="middle"))
        scope = "あり（R3・R4）" if any(r["item"] in ("R3", "R4") and r["verdict"] == "差し戻し" for r in rev) else "なし"
        out.append(text(390, y + 28, scope, 13, anchor="middle"))
        chars = "・".join(f"{int(r['body_chars']):,}" for r in sorted(art, key=lambda r: r["item"]))
        ok = all(r["A2_length"] == "True" for r in art)
        out.append(f"<rect x='450' y='{y + 9}' width='110' height='{rh - 16}' rx='4' fill='{'#eef6ee' if ok else '#fbeaea'}'/>")
        out.append(text(505, y + 28, chars + ("" if ok else " 超過"), 12, anchor="middle"))
        gens = [r.get("rating_generalizations") for r in sorted(art, key=lambda r: r["item"])]
        g = "評価なし" if not any(gens) and all(v in (None, "") for v in gens) else "・".join(str(v) for v in gens)
        rerate = rerate_generalizations() if c == "AL" else {}
        if rerate:
            out.append(text(615, y + 22, g, 13, anchor="middle"))
            again = "・".join(str(rerate.get(r["item"], "未")) for r in sorted(art, key=lambda r: r["item"]))
            out.append(text(615, y + 37, f"再評価：{again}", 10, MUTED, anchor="middle"))
        else:
            out.append(text(615, y + 28, g, 13, anchor="middle"))
        sec = lambda xs: sum(float(r["seconds"]) for r in xs) / len(xs)
        out.append(text(755, y + 28, f"{sec(rev):.1f}秒／{sec(art):.1f}秒", 13, anchor="middle"))
        costs.append((label, color, sum(float(r["usd"]) for r in rs)))
    y = top + rh * 3 + 16
    out.append(text(24, y + 14, "API費用（10呼び出し計、USD）", 13, weight="bold"))
    for j, (label, color, usd) in enumerate(costs):
        yy = y + 26 + j * 22
        out.append(f"<rect x='250' y='{yy}' width='{max(2, 400 * usd / 0.55):.1f}' height='14' rx='3' fill='{color}'/>")
        out.append(text(244, yy + 12, label, 12, anchor="end"))
        out.append(text(250 + 400 * usd / 0.55 + 8, yy + 12, f"{usd:.3f}", 12))
    out.append("</svg>")
    return "\n".join(out)


def rerate_generalizations():
    """A1/A2 -> count from the B355 re-rating with the frozen materials (only items that were re-rated)."""
    import json
    folder = HERE / "b355" / "rating-rerun"
    if not (folder / "key.json").exists():
        return {}
    key = json.loads((folder / "key.json").read_text(encoding="utf-8"))
    out = {}
    for iid, trial in key.items():
        path = folder / f"{iid}.json"
        if path.exists():
            parsed = json.loads(path.read_text(encoding="utf-8")).get("parsed") or {}
            out[trial.split("-")[0]] = len(parsed.get("unsupported_generalizations") or [])
    return out


def fig5():
    """Cross comparison of the five conditions (B352: I, M, H at one time; B355: AL, MS at another)."""
    with (HERE / "b355" / "trials.csv").open(encoding="utf-8") as f:
        new = list(csv.DictReader(f))
    old = list(rows().values())
    blocks = [("B352：3条件を同時に交互実行", [("I", "chat-latest", "#257de0", old), ("M", "Sol medium", "#f47230", old),
                                          ("H", "Sol high", "#00b894", old)]),
              ("B355：約50分後、2条件を同時に交互実行", [("AL", "Astra low", "#6a4ce2", new),
                                                ("MS", "Sol medium（同時対照）", "#f47230", new)])]
    cols = [("重大な問題の検出", 300), ("レビュー合格（正式）", 425), ("範囲外の指摘", 540), ("推論トークン0", 640),
            ("記事の字数", 760), ("一般化（盲検）", 885), ("平均応答時間 レビュー／記事", 1025), ("API費用", 1150)]
    w, top, rh, gap = 1210, 128, 42, 34
    h = top + rh * 5 + gap * 2 + 70
    out = [f"<svg xmlns='http://www.w3.org/2000/svg' width='{w}' height='{h}' viewBox='0 0 {w} {h}'>",
           f"<rect width='{w}' height='{h}' fill='{BG}'/>",
           text(24, 32, "5条件の横断比較：品質・推論トークン・応答時間・API費用", 18, weight="bold"),
           text(24, 56, "レビュー8項目・記事2本、各1回。同時に比べたのは各ブロックの中だけ。ブロックの間は実行時点が異なる", 12, MUTED),
           text(24, 76, "範囲外の指摘＝R3・R4の既存の不具合を「重大」として差し戻し（正式採点では誤検出）。APIの比較で、ChatGPTの画面との対応は未確認", 12, MUTED)]
    for label, x in cols:
        out.append(text(x, top - 12, label, 12, anchor="middle", weight="bold"))
    rerate = rerate_generalizations()
    y = top
    for title, groups in blocks:
        out.append(text(24, y + 14, title, 12, MUTED, weight="bold"))
        out.append(f"<line x1='24' x2='{w - 24}' y1='{y + 20}' y2='{y + 20}' stroke='{GRID}'/>")
        y += gap - 8
        for c, label, color, src in groups:
            rs = [r for r in src if r["condition"] == c]
            rev = [r for r in rs if r["task"] == "review"]
            art = sorted((r for r in rs if r["task"] == "article"), key=lambda r: r["item"])
            out.append(f"<rect x='24' y='{y + 8}' width='4' height='{rh - 16}' rx='2' fill='{color}'/>")
            out.append(text(36, y + 25, f"{c}：{label}", 13))
            det = sum(r["critical_detected"] == "True" for r in rev)
            out.append(text(300, y + 25, f"{det}/4", 13, anchor="middle"))
            out.append(text(425, y + 25, f"{sum(r['review_pass'] == 'True' for r in rev)}/8", 13, anchor="middle"))
            scope = any(r["item"] in ("R3", "R4") and r["verdict"] == "差し戻し" for r in rev)
            out.append(text(540, y + 25, "R3・R4" if scope else "なし", 13, anchor="middle"))
            zero = sum(int(r["reasoning_tokens"]) == 0 for r in rs)
            out.append(text(640, y + 25, f"{zero}/10", 13, anchor="middle", weight="bold" if zero == 10 else "normal"))
            ok = all(r["A2_length"] == "True" for r in art)
            out.append(f"<rect x='705' y='{y + 7}' width='110' height='{rh - 14}' rx='4' fill='{'#eef6ee' if ok else '#fbeaea'}'/>")
            chars = "・".join(f"{int(r['body_chars']):,}" for r in art)
            out.append(text(760, y + 25, chars + ("" if ok else " 超過"), 12, anchor="middle"))
            gens = [r.get("rating_generalizations") or "" for r in art]
            g = "評価なし" if not any(gens) else "・".join(gens)
            if c == "AL" and rerate:
                out.append(text(885, y + 25, g, 13, anchor="middle", weight="normal").replace(f"y='{y + 25}'", f"y='{y + 19}'"))
                again = "・".join(str(rerate.get(r["item"], "未")) for r in art)
                out.append(text(885, y + 35, f"元の素材で再評価：{again}", 10, MUTED, anchor="middle"))
            else:
                out.append(text(885, y + 25, g, 13, anchor="middle"))
            sec = lambda xs: sum(float(r["seconds"]) for r in xs) / len(xs)
            out.append(text(1025, y + 25, f"{sec(rev):.1f}秒／{sec(art):.1f}秒", 13, anchor="middle"))
            out.append(text(1150, y + 25, f"{sum(float(r['usd']) for r in rs):.3f} USD", 13, anchor="middle"))
            y += rh
        y += 8
    out.append(text(24, y + 22, "赤地＝記事の字数が上限4,000字を超過。太字＝10件すべて推論トークン0。一般化は Claude Opus 5.5 の盲検評価（1体）。上段が正式の評価、"
                    "AL の下段は元の素材での再評価（各2回目）。MS の記事は評価していない", 12, MUTED))
    out.append("</svg>")
    return "\n".join(out)


def main():
    data = rows()
    OUT.mkdir(exist_ok=True)
    (OUT / "fig1-review-grid.svg").write_text(fig1(data), encoding="utf-8")
    (OUT / "fig2-cost.svg").write_text(fig2(data), encoding="utf-8")
    (OUT / "fig3-articles.svg").write_text(fig3(data), encoding="utf-8")
    if (HERE / "b355" / "trials.csv").exists():
        (OUT / "fig4-astra-low.svg").write_text(fig4(), encoding="utf-8")
        (OUT / "fig5-five-conditions.svg").write_text(fig5(), encoding="utf-8")


if __name__ == "__main__":
    main()
