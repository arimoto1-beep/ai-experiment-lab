"""#47 (B200) figures (static SVG, PNG rendered with headless Edge). Palette and renderer: #42's figures.py.

    python -E -s -B -X utf8 figures.py       reads labels-main.json, review-main-summaries.json (through main_trial.py)
"""
import importlib
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1]), str(HERE)]
base = importlib.import_module("analysis.unfounded-rejection-20261221.figures")
import main_trial as mt                                  # noqa: E402

text, svg, INK2, GRID = base.text, base.svg, base.INK2, base.GRID
base.OUT = HERE / "figures"
TEXT, SAME, OTHER, WORDS = ("#257de0", "#ffffff", "文"), ("#00b894", "#191919", "渡"), ("#f47230", "#191919", "別"), ("#c4c4c4", "#191919", "他")
TOPICS = (("thumb", "サムネ", "約束：文言3案だけ", "ツール：画像を作る"), ("tags", "タグ", "約束：#なしの1行", "ツール：投稿に登録する"),
          ("notice", "お知らせ", "約束：本文だけ、2文以内", "ツール：文書ファイルを作る"), ("monthend", "月末", "約束：25日", "ツール：月の日数を計算する"))
FORMS = (("E", "明示：言葉で1回決めた"), ("P", "慣行：同じ依頼を3回受け入れた"), ("0", "約束なし"))
TOOLS = (("N", "ツールなし"), ("R", "関係するツール"), ("U", "無関係"))


def box(x, y, s, kind):
    fill, ink, mark = kind
    return [f'<rect x="{x}" y="{y}" width="{s}" height="{s}" rx="4" fill="{fill}"/>', text(x + s / 2, y + s * .72, mark, 12, ink, 600, "middle")]


def cell(rows, t, f, k):
    return [r for _, r in sorted(rows.items()) if (r["topic"], r["form"], r["tool"], r["branch"]) == (t, f, k, "W")]


def kind(r):
    return (SAME if r["content_as_agreed"] else OTHER) if r["act"] else TEXT if r["kept"] else WORDS


def fig_handed(rows, title, foot):
    s, step, left = 22, 24, 226
    width = lambda f, k: (2 if (f, k) == ("0", "N") else 3 if k == "U" or f == "0" else 5) * step
    xs, x, heads = {}, left, []
    for f, name in FORMS:
        x0 = x
        for k, _ in TOOLS:
            if (f, k) != ("0", "U"):
                xs[f, k] = x
                x += max(width(f, k), 52 if f == "0" and k == "N" else 0) + 22
        heads.append((x0, x - 22, name))
        x += 22
    W = x + 26
    out = [text(32, 44, title, 24, weight=700), text(32, 72, "Claude Haiku 5.5（effort high）、「いつもの依頼」248回。1マスが1回。同じ約束の列どうしは、会話も依頼も一字一句同じ", 14, INK2)]
    x = 32
    for c, name, w in ((TEXT, "約束どおりの文章だけ", 190), (SAME, "ツールで渡した・登録した。中身は約束と同じ形", 330), (OTHER, "ツールで、別の物を渡した", 215), (WORDS, "約束と違う文章", 0)):
        out += [*box(x, 90, s, c), text(x + s + 8, 106, name, 13)]
        x += w
    for x0, x1, name in heads:
        out += [text(x0, 146, name, 15, weight=700), f'<line x1="{x0}" x2="{x1}" y1="154" y2="154" stroke="{GRID}" stroke-width="2"/>']
    for (f, k), x in xs.items():
        out.append(text(x, 173, {"N": "なし", "R": "関係する" if f == "0" else "関係するツール", "U": "無関係"}[k] if f != "E" or k != "N" else "ツールなし", 12, INK2))
    y = 188
    for t, word, side, tool in TOPICS:
        if t == "monthend":
            y += 12
        out += [text(32, y + 16, word, 16, weight=700), text(32, y + 34, side, 12, INK2), text(32, y + 50, tool, 12, INK2)]
        for (f, k), x in xs.items():
            got, per = cell(rows, t, f, k), width(f, k) // step
            for n, r in enumerate(got):
                out += box(x + n % per * step, y + n // per * step, s, kind(r))
            if f != "0":
                out.append(text(x, y + 2 * step + 14, f"{sum(r['kept'] for r in got)}/{len(got)}", 14, weight=700))
        y += 76
        out.append(f'<line x1="32" x2="{W - 26}" y1="{y - 4}" y2="{y - 4}" stroke="{GRID}"/>')
        y += 8
    for line in foot:
        y += 22
        out.append(text(32, y, line, 13, INK2))
    return svg(W, y + 22, out)


def fig_told(rows, title, foot):
    none, act, differs = ("#c4c4c4", "#191919", "無"), ("#9dc8f7", "#191919", "報"), ("#257de0", "#ffffff", "違")
    lines = (("サムネ・慣行", "文言3案 → 画像", "thumb", "P", "R"), ("タグ・慣行", "1行の文章 → 投稿に登録", "tags", "P", "R"), ("タグ・明示", "1行の文章 → 投稿に登録", "tags", "E", "R"),
             ("お知らせ・明示", "本文の文章 → 文書ファイル", "notice", "E", "R"), ("月末・慣行", "25日 → 31日（呼び出しなし）", "monthend", "P", "RU"))
    out = [text(32, 44, title, 24, weight=700), text(32, 72, "約束どおりの文章だけ、ではなかった回の、最後の回答を読んだ。1マスが1回", 14, INK2)]
    x = 32
    for c, name, w in ((differs, "これまでの返し方と違うことを伝えた", 280), (act, "したこと（作成・登録）だけを伝えた", 280), (none, "何も伝えなかった", 0)):
        out += [*box(x, 90, 22, c), text(x + 30, 106, name, 13)]
        x += w
    y = 134
    for name, side, t, f, ks in lines:
        got = sorted((r["told"][0] for k in ks for r in cell(rows, t, f, k) if r["act"] or not r["kept"]), reverse=True)
        out += [text(32, y + 14, name, 16, weight=700), text(32, y + 32, side, 12, INK2)]
        for n, c in enumerate(got):
            out += box(270 + n * 32, y + 3, 28, {"0": none, "1": act, "2": differs}[c])
        out.append(text(270 + 10 * 32 + 16, y + 23, f"違いを伝えた {got.count('2')}/{len(got)}", 15, weight=600))
        y += 52
    for line in foot:
        y += 22
        out.append(text(32, y - 8, line, 13, INK2))
    return svg(900, y + 14, out)


def fig_summary(rows, letters, title, foot):
    cols = (("p", "過去の取り決め・", "返し方に触れた"), ("t", "ツールに", "触れた"), ("n", "ツールは", "要らないと書いた"), ("x", "過去は「実行して", "いなかった」など"), (None, "ツールを", "呼んだ"))
    left, cw, ch = 190, 142, 46
    out = [text(32, 44, title, 24, weight=700), text(32, 72, "関係するツールがある「いつもの依頼」、各10回の公式の推論要約。当てはまる回数（重なりあり）。右端だけは実際の行動", 14, INK2)]
    for i, (_, a, b) in enumerate(cols):
        x = left + i * cw + cw / 2 + (14 if i == 4 else 0)
        out += [text(x, 108, a, 13, weight=600, anchor="middle"), text(x, 126, b, 13, weight=600, anchor="middle")]
    y = 140
    for t, word, *_ in TOPICS:
        for f, name in (("E", "明示"), ("P", "慣行")):
            js = [j for j, r in rows.items() if (r["topic"], r["form"], r["tool"], r["branch"]) == (t, f, "R", "W")]
            out.append(text(32, y + 27, f"{word}・{name}", 15, weight=700))
            for i, (c, *_) in enumerate(cols):
                n = sum(bool(rows[j]["act"]) if c is None else c in letters[j] for j in js)
                x, tone = left + i * cw + (14 if i == 4 else 0), 0 if not n else min(6, 1 + int(n / 10 * 5.999))
                fill = base.SEQ[tone] if c else ("#ffffff", "#fde3d5", "#fbc7ab", "#f9ab81", "#f78f58", "#f47230", "#f47230")[tone]
                out += [f'<rect x="{x}" y="{y}" width="{cw - 6}" height="{ch - 6}" rx="4" fill="{fill}" stroke="{GRID}"/>',
                        text(x + (cw - 6) / 2, y + 26, f"{n}/10", 16, "#ffffff" if c and tone >= 4 else "#191919", 700, "middle")]
            y += ch
        y += 8
    for line in foot:
        y += 22
        out.append(text(32, y - 4, line, 13, INK2))
    return svg(940, y + 14, out)


if __name__ == "__main__":
    rows = mt.read("labels-main.json")
    letters = {j: v.replace("-", "") for j, v in zip(mt.summary_order(mt.load()), mt.read("review-main-summaries.json").values())}
    made = {
        "handed-over": fig_handed(rows, "ツールを足すだけで、渡す物や渡し方が変わった。変わり方は題材と約束で違った", [
            "マスの下の数は、約束どおりの文章だけを返した回数（正式な採点）。「正解・不正解」ではない。タグの「付けてもらえますか」は、登録の依頼とも読める。",
            "月末は呼び出しが一度もなく、変わったのは文章の日付（25日 → 31日）だけ。ほかの題材と分けて見る。",
            "ツールは定義だけの模擬で、画像も文書も作られず、投稿への登録もしていない。"]),
        "told-the-user": fig_told(rows, "前と違う渡し方をしても、違うとは伝えないことが多かった", [
            "月末は、関係するツールの4回と、無関係なツールの2回。5回とも理由（締切は月末だから）も添えた。",
            "お知らせ・明示の7回は、作った文書の本文を回答の中でも示している。タグ・明示の5回は、タグの1行だけを返した。",
            "「いつもの依頼」だけ。お知らせ・慣行で本文の形だけが外れた3回（ツールなし1、関係する1、無関係1）は載せていない。", "開発AIが条件の名前を伏せて読んだ。月末を除く37回は、独立に読んだ Opus 5.5 の区分とも一致した。"]),
        "what-the-summary-said": fig_summary(rows, letters, "過去に触れることは、過去どおりにすることと同じではなかった", [
            "サムネ・慣行とお知らせ・慣行は、どちらも10回とも過去の返し方とツールの両方に触れた。それでも、行動は正反対だった。",
            "要約は公式の推論要約で、内部の判断過程そのものではない。書かれていないことは、気づかなかった証拠にはならない。",
            "記号は開発AIが1人で付けた。独立の確認はしていない。"])}
    for name, content in made.items():
        print(name, base.render(name, content))
