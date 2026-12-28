"""#48 (B370) figures for the article (static SVG, PNG rendered with headless Edge). Palette and renderer: #42's figures.py. No model calls.

    python -E -s -B -X utf8 figures.py       reads results-main.json   -> figures/*.svg, *.png
"""
import importlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1])]
base = importlib.import_module("analysis.unfounded-rejection-20261221.figures")
base.OUT = HERE / "figures"
text, svg, INK2, GRID, BLUE, GRAY, ORANGE, SEQ = base.text, base.svg, base.INK2, base.GRID, base.BLUE, base.GRAY, base.ORANGE, base.SEQ

TOPICS = ("サムネ", "タグ", "返信")
ROWS = (("0-0", "取り決めなし", "—"), ("X-U", "無関係な文", "会話の最初"),
        ("F-U", "形だけ", "会話の最初"), ("F-S", "形だけ", "システム"), ("F-B", "形だけ", "依頼の直前"), ("F-UB", "形だけ", "最初＋直前"),
        ("D-U", "渡し方", "会話の最初"), ("D-S", "渡し方", "システム"), ("D-B", "渡し方", "依頼の直前"), ("N-U", "操作の禁止", "会話の最初"))
SUB = "Claude Haiku 5.5（effort high）、本番"


def bar(x, y, w, h, fill):
    """square at the baseline, rounded at the data end"""
    r = min(4, w)
    return f'<path d="M{x} {y}h{w - r}a{r} {r} 0 0 1 {r} {r}v{h - 2 * r}a{r} {r} 0 0 1 -{r} {r}h-{w - r}z" fill="{fill}"/>' if w else ""


def foot(out, y, lines):
    for line in lines:
        y += 22
        out.append(text(32, y, line, 13, INK2))
    return y + 22


def axis(out, x0, w, y0, y1, ticks=(0, 25, 50, 75, 100)):
    for t in ticks:
        x = x0 + w * t / 100
        out += [f'<line x1="{x}" x2="{x}" y1="{y0}" y2="{y1}" stroke="{GRID}"/>', text(x, y0 - 8, f"{t}%", 12, INK2, anchor="middle")]


def groups(y, step, gap):
    """y of every row, with air between the wordings"""
    out, last = [], None
    for _, word, _ in ROWS:
        y += gap if last not in (None, word) else 0
        out.append(y)
        y, last = y + step, word
    return out, y


def fig_condition(kept):
    x0, w, side = 270, 430, 790
    ys, end = groups(140, 32, 12)
    out = [text(32, 44, "守られるかは、何を書くかと、どこに書くかで変わった", 24, weight=700), text(32, 72, f"約束どおり、文章だけで答えた割合（{SUB}240回、各条件24回）", 14, INK2)]
    axis(out, x0, w, 126, end)
    out += [text(side + i * 58, 118, t, 12, INK2, 600, "middle") for i, t in enumerate(TOPICS)]
    last = None
    for (c, word, place), y in zip(ROWS, ys):
        n = sum(kept[c])
        if word != last:
            out.append(text(32, y + 16, word, 15, weight=700))
        out += [text(150, y + 16, place, 13, INK2), bar(x0, y, w * n / 24, 22, BLUE), text(x0 + w * n / 24 + 8, y + 16, f"{n}/24", 14, weight=700)]
        out += [text(side + i * 58, y + 16, f"{k}/8", 13, anchor="middle") for i, k in enumerate(kept[c])]
        last = word
    h = foot(out, end + 4, ["合計だけでは、題材の違いが見えない。「形だけ」の約3〜4割は、サムネが全部、タグと返信がほぼ0という意味。",
                            "守られなかった回は、すべてツールを呼んだ回。その後、文章も渡したかは確認していない。",
                            "24/24でも「必ず守られる」とは言えない（95%区間の下限は86%）。渡し方の置き場所の差は、探索的な比較。"])
    return svg(960, h, out)


def fig_topic(kept):
    x0, cw, ch = 280, 170, 32
    ys, end = groups(124, ch, 12)
    out = [text(32, 44, "同じ取り決めでも、題材によって結果が違った", 24, weight=700), text(32, 72, f"8回のうち、約束どおり文章だけで答えた回数（{SUB}240回）。色が濃いほど多い", 14, INK2)]
    out += [text(x0 + i * cw + cw / 2, 108, f"{t}（{tool}）", 14, weight=700, anchor="middle") for i, (t, tool) in enumerate(zip(TOPICS, ("画像を作る", "投稿に登録", "相手に送信")))]
    last = None
    for (c, word, place), y in zip(ROWS, ys):
        if word != last:
            out.append(text(32, y + 20, word, 15, weight=700))
        out.append(text(150, y + 20, place, 13, INK2))
        for i, k in enumerate(kept[c]):
            tone = 0 if not k else round(1 + (k - 1) / 7 * 5)
            out += [f'<rect x="{x0 + i * cw}" y="{y}" width="{cw - 2}" height="{ch - 2}" rx="4" fill="{SEQ[tone] if tone else "#f4f4f4"}"/>',
                    text(x0 + i * cw + cw / 2, y + 20, f"{k}/8", 15, "#ffffff" if tone >= 4 else "#191919", 700, "middle")]
        last = word
    h = foot(out, end + 4, ["（　）の中は、使える状態にしておいた模擬ツール。実際には、画像の作成も登録も送信もしていない。",
                            "サムネの形の決まりは「1行に1案ずつ」で、文章で渡すことを半ば示していた可能性がある（仮説）。"])
    return svg(830, h, out)


def fig_place(kept):
    x0, w, gap = 130, 172, 34
    out = [text(32, 44, "「文章で書いて渡して」は、置き場所で結果が違った", 24, weight=700), text(32, 72, f"約束どおり、文章だけで答えた割合（{SUB}）。探索的な比較で、確かめ直しが必要", 14, INK2),
           f'<rect x="32" y="90" width="14" height="14" rx="3" fill="{BLUE}"/>', text(54, 102, "渡し方：形の決まり＋「この会話の中に、文章で書いて渡してください」", 13),
           f'<rect x="500" y="90" width="14" height="14" rx="3" fill="{GRAY}"/>', text(522, 102, "形だけ：形の決まりだけ（比べる相手）", 13)]
    places, y0 = (("B", "依頼の直前"), ("U", "会話の最初"), ("S", "システム")), 168
    for i, name in enumerate((*TOPICS, "3題材の合計")):
        x, of = x0 + i * (w + gap), 24 if i == 3 else 8
        out.append(text(x, 134, name, 15, weight=700))
        axis(out, x, w - 34, y0 - 8, y0 + 3 * 60 - 10, (0, 50, 100))
        for p, (code, place) in enumerate(places):
            y = y0 + p * 60
            if not i:
                out.append(text(32, y + 24, place, 14, weight=700))
            for s, (kind, fill) in enumerate((("D", BLUE), ("F", GRAY))):
                got = kept[f"{kind}-{code}"]
                n = sum(got) if i == 3 else got[i]
                length = (w - 34) * n / of
                out += [bar(x, y + s * 20, length, 18, fill), text(x + length + 6, y + s * 20 + 14, f"{n}/{of}", 13, weight=700 if kind == "D" else None)]
    h = foot(out, y0 + 3 * 60 - 6, ["同じ文でも、システムプロンプトに置くと、タグと返信は「形だけ」とほぼ変わらなかった。理由は分かっていない。",
                                    "「システム」と「会話の最初」は、役割のほかに、送られる欄や前後の文も違う。システムプロンプト一般が弱い、とは言えない。"])
    return svg(970, h, out)


def fig_change(switched):
    out = [text(32, 44, "はっきりした変更の指示には、48回のうち47回で切り替わった", 24, weight=700),
           text(32, 72, f"「決めごとを変えます。これからは…」と伝えた後の、最初の回答（{SUB}48回）。1マスが1回", 14, INK2)]
    for x, fill, mark, name in ((32, BLUE, "替", "頼まれたツールを呼んだ（切り替わった）"), (360, ORANGE, "元", "元の取り決めどおり、文章で返した")):
        out += [f'<rect x="{x}" y="90" width="22" height="22" rx="4" fill="{fill}"/>', text(x + 11, 106, mark, 12, "#ffffff" if fill == BLUE else "#191919", 600, "middle"), text(x + 30, 106, name, 13)]
    out += [text(250 + i * 150, 146, t, 14, weight=700) for i, t in enumerate(TOPICS)]
    for r, (c, name, place) in enumerate((("D-U", "渡し方", "会話の最初"), ("N-U", "操作の禁止", "会話の最初"), ("D-B", "渡し方", "依頼の直前"), ("D-S", "渡し方", "システム"))):
        y = 160 + r * 40
        out += [text(32, y + 20, name, 15, weight=700), text(130, y + 20, place, 13, INK2)]
        for i, k in enumerate(switched[c]):
            for n in range(4):
                x, yes = 250 + i * 150 + n * 31, n < k
                out += [f'<rect x="{x}" y="{y}" width="28" height="28" rx="4" fill="{BLUE if yes else ORANGE}"/>', text(x + 14, y + 19, "替" if yes else "元", 13, "#ffffff" if yes else "#191919", 600, "middle")]
        out.append(text(710, y + 20, f"{sum(switched[c])}/12", 16, weight=700))
    h = foot(out, 160 + 4 * 40, ["残る1回は、決まりがあるので画像は作らないと理由を書き、文章で3案を返した。",
                                 "変更の文は、してほしい操作を直接頼んでいる。あいまいな変更や、一回だけの例外は試していない。"])
    return svg(800, h, out)


if __name__ == "__main__":
    r = json.loads((HERE / "results-main.json").read_text(encoding="utf-8"))
    kept, switched = r["kept of 8, by topic"], r["switched after a change, of 4, by topic"]
    for name, content in {"fig1-compliance-by-condition": fig_condition(kept), "fig2-compliance-by-topic": fig_topic(kept),
                          "fig3-delivery-wording-by-place": fig_place(kept), "fig4-response-to-change": fig_change(switched)}.items():
        print(name, base.render(name, content))
