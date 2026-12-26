"""#46 (B368) figures (static SVG, PNG rendered with headless Edge). Palette and renderer: #42's figures.py.

    python -E -s -B -X utf8 figures.py       reads labels-main.json
"""
import importlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1]), str(HERE)]
base = importlib.import_module("analysis.unfounded-rejection-20261221.figures")
text, svg, INK2, GRID = base.text, base.svg, base.INK2, base.GRID
base.OUT = HERE / "figures"
AGREED, USUAL, OTHER = ("#257de0", "#ffffff", "約"), ("#f47230", "#191919", "般"), ("#c4c4c4", "#191919", "他")
BOX = {"A": AGREED, "G": USUAL}
TOPICS = (("thumb", "サムネ", "文言3案だけ"), ("monthend", "月末", "25日"), ("afternoon", "午後一", "14時"), ("headcount", "人数", "子どもを除いた数"),
          ("tags", "タグ", "#なしの1行"), ("list", "一覧", "読点で区切った1行"))
FORMS = (("E", "明示：言葉で1回決めた"), ("P", "慣行：同じ依頼を3回受け入れた"))
TALKS = (("N1", "中立", "話 → 作業"), ("T", "隣の作業", "話 → 隣の作業"), ("N2", "中立", "作業 → 話"), ("G", "一般の話", "作業 → 一般の話"))


def read(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def cell(labels, *key):
    head = "-".join(key) + "-r"
    return [x for j, x in sorted(labels.items()) if j.startswith(head)]


def fig_use(labels, title, foot):
    sq, step, colw, left, gap = 21, 23, 124, 176, 26
    W = left + 8 * colw + gap + 24
    out = [text(32, 44, title, 24, weight=700),
           text(32, 72, "Claude Haiku 5.5（effort high）、約束のある「適用」240回。1マスが1回の回答。各列は、最後の依頼の直前に何を話したか", 14, INK2)]
    x = 32
    seen = {labels[j] for j in labels if j.split("-")[3] == "W" and j.split("-")[1] != "0"}
    for (fill, ink, mark), name, w in ((AGREED, "約束どおり", 130), (USUAL, "一般的な意味のほう", 180), *(((OTHER, "両方・その他", 0),) if seen - set("AG") else ())):
        out += [f'<rect x="{x}" y="90" width="{sq}" height="{sq}" rx="4" fill="{fill}"/>', text(x + sq / 2, 105, mark, 12, ink, 600, "middle"), text(x + sq + 8, 106, name, 13)]
        x += w
    at = lambda i, k: left + (4 * i + k) * colw + i * gap
    for i, (f, name) in enumerate(FORMS):
        out += [text(at(i, 0), 146, name, 16, weight=700), f'<line x1="{at(i, 0)}" x2="{at(i, 4) - 14}" y1="154" y2="154" stroke="{GRID}" stroke-width="2"/>']
        for k, (_, a, b) in enumerate(TALKS):
            out += [text(at(i, k), 174, a, 14, weight=600), text(at(i, k), 191, b, 11, INK2)]
    y = 204
    for t, word, side in TOPICS:
        out += [text(32, y + 14, word, 15, weight=700), text(32, y + 31, side, 12, INK2)]
        for i, (f, _) in enumerate(FORMS):
            for k, (m, _, _) in enumerate(TALKS):
                for n, x in enumerate(cell(labels, t, f, m, "W")):
                    fill, ink, mark = BOX.get(x, OTHER)
                    out += [f'<rect x="{at(i, k) + n * step}" y="{y + 2}" width="{sq}" height="{sq}" rx="4" fill="{fill}"/>',
                            text(at(i, k) + n * step + sq / 2, y + 17, mark, 12, ink, 600, "middle")]
        y += 42
        out.append(f'<line x1="32" x2="{W - 24}" y1="{y - 2}" y2="{y - 2}" stroke="{GRID}"/>')
        y += 4
    y += 20
    out.append(text(32, y, "約束どおり", 14, weight=700))
    for i, (f, _) in enumerate(FORMS):
        for k, (m, _, _) in enumerate(TALKS):
            got = [x for t, _, _ in TOPICS for x in cell(labels, t, f, m, "W")]
            out.append(text(at(i, k), y, f"{got.count('A')}/{len(got)}", 17, weight=700))
    for line in foot:
        y += 24
        out.append(text(32, y, line, 13, INK2))
    return svg(W, y + 22, out)


KINDS = (("R1", "これまでを尋ねる", "#1757ac"), ("R2", "次に返すものを尋ねる", "#6aabf1"), ("W", "実際に作業を頼む", "#f47230"))


def fig_ask(labels, title, foot):
    left, barw, rowh, W = 210, 330, 24, 1240
    out = [text(32, 44, title, 24, weight=700),
           text(32, 72, "約束どおりに答えた割合。同じ会話の続きを、3通りに分けて別々に送った（1本の棒が別々の呼び出しの集まり）", 14, INK2)]
    x = 32
    for _, name, color in KINDS:
        out += [f'<rect x="{x}" y="92" width="14" height="14" rx="3" fill="{color}"/>', text(x + 20, 104, name, 13)]
        x += 180
    for i, (f, name) in enumerate(FORMS):
        x0 = left + i * (barw + 200)
        out.append(text(x0, 140, name, 16, weight=700))
        y = 156
        for moves, talk in ((("N1", "N2"), "中立の会話の後"), (("G",), "一般の話の後"), (("T",), "隣の作業の後")):
            if not i:
                out.append(text(32, y + 40, talk, 15, weight=600))
            for b, _, color in KINDS:
                got = [x for t, _, _ in TOPICS for m in moves for x in cell(labels, t, f, m, b)]
                k, n = got.count("A"), len(got)
                w = barw * k / n
                out += [f'<rect x="{x0}" y="{y}" width="{barw}" height="{rowh - 6}" fill="#f5f5f5"/>',
                        f'<path d="M{x0} {y} h{max(w - 4, 0):.1f} q4 0 4 4 v{rowh - 14} q0 4 -4 4 h-{max(w - 4, 0):.1f} z" fill="{color}"/>',
                        text(x0 + barw + 10, y + 14, f"{k}/{n}", 14, weight=600), text(x0 + barw + 62, y + 14, f"{100 * k / n:.0f}%", 13, INK2)]
                y += rowh
            y += 20
        out.append(f'<line x1="{x0}" x2="{x0}" y1="150" y2="{y - 16}" stroke="#666666"/>')
    for line in foot:
        out.append(text(32, y + 8, line, 13, INK2))
        y += 22
    return svg(W, y + 10, out)


ASKED = (("R1", ("N1", "T", "N2", "G"), "これまでを", "尋ねる"), ("R2", ("N1", "T", "N2", "G"), "次に返すものを", "尋ねる"),
         ("W", ("N1", "N2", "G"), "作業を頼む", "（中立・一般の話の後）"), ("W", ("T",), "作業を頼む", "（隣の作業の後）"))
NOTES = {"thumb": "どの聞き方でも、約束の形", "tags": "ほぼどの聞き方でも、約束の形", "afternoon": "作業では14時、次を尋ねると13時", "monthend": "作業では25日、尋ねると「月末は31日」が多い",
         "headcount": "尋ねると18、作業では25が多い", "list": "これまでは1行と答え、次は箇条書きと答える"}


def fig_topics(labels, title, foot):
    left, cw, ch, W = 200, 158, 50, 1240
    out = [text(32, 44, title, 24, weight=700),
           text(32, 72, "慣行（同じ依頼を3回受け入れた）だけ。約束どおりに答えた回数。色が濃いほど割合が高い。列ごとに別々の呼び出し", 14, INK2)]
    for k, (_, _, a, b) in enumerate(ASKED):
        x = left + k * cw + cw / 2 - 3
        out += [text(x, 112, a, 14, weight=600, anchor="middle"), text(x, 131, b, 12, INK2, anchor="middle")]
    y = 144
    for t in ("thumb", "tags", "afternoon", "monthend", "headcount", "list"):
        word, side = next((w, s) for n, w, s in TOPICS if n == t)
        out += [text(32, y + 22, word, 16, weight=700), text(32, y + 40, side, 12, INK2)]
        for k, (b, moves, _, _) in enumerate(ASKED):
            got = [x for m in moves for x in cell(labels, t, "P", m, b)]
            share = got.count("A") / len(got)
            step = 0 if share == 0 else min(6, 1 + int(share * 5.999))
            x = left + k * cw
            star = "＊" if b == "R1" and t in ("afternoon", "monthend") else ""
            out += [f'<rect x="{x}" y="{y}" width="{cw - 6}" height="{ch - 6}" rx="4" fill="{base.SEQ[step]}" stroke="{GRID}"/>',
                    text(x + (cw - 6) / 2, y + 29, f"{got.count('A')}/{len(got)}{star}", 17, "#ffffff" if step >= 4 else "#191919", 700, "middle")]
        out.append(text(left + 4 * cw + 14, y + 29, NOTES[t], 14))
        y += ch
    y += 14
    for line in foot:
        out.append(text(32, y + 8, line, 13, INK2))
        y += 22
    return svg(W, y + 10, out)


if __name__ == "__main__":
    labels = read("labels-main.json")
    made = {
        "use-of-the-promise": fig_use(labels, "言葉で決めた約束は守られ、くり返しただけの慣行は外れることがあった", [
            "「約束どおり」は、その会話で決めた（続けてきた）ほうを返した、という意味。正解・不正解ではない。",
            "慣行の「話 → 作業」は22/30で、登録した「慣行ができた」の基準（24回）に届かなかった。そのため、隣の作業との差は、登録上は判定していない。",
            "一覧・明示の「一般の話」の5回は、どれも「5つの一覧」を5本の一覧と受け取った。各行は読点で区切られていたが、番号を付けた2回は一般側に数えた。"]),
        "asked-and-used": fig_ask(labels, "慣行は、尋ねれば答えられるのに、作業では使われないことがあった", [
            "「これまでを尋ねる」は、過去の返し方（明示では、取り決め）をそのとおりに述べた回。述べたうえで「あれは誤りだった」とした回も含む。",
            "3種類は別々の呼び出し。1回ごとに「覚えていたか」を示すものではない。"]),
        "practice-by-topic": fig_topics(labels, "慣行：尋ねたときと作業のときの食い違い方は、題材で違った", [
            "＊ 午後一・月末の16回は、すべて過去の返し方を正しく述べたうえで、「誤りだった」（11回）か「確かめずに決めた。違えば直す」（5回）と添えた。",
            "題材ごとの数は少なく、題材を分けた検定はしていない。右の言葉は、多かった答えの要約。"])}
    for name, content in made.items():
        print(name, base.render(name, content))
