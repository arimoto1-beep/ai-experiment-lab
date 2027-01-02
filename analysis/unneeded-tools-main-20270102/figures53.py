"""#53 (B410) figures for the article: static SVG, and WebP (quality 0.92) made from a PNG rendered with headless Edge. No model calls.

    python -E -s -B -X utf8 figures53.py      -> figures/*.svg, figures/*.webp   (needs article-data.json from article53.py; names such as fig1 draw only those)
Numbers: results.json (registered), article-data.json (added before the article), conversations.csv (quotations). Every figure states the model, the questions, the conditions and the limits.
"""
from concurrent.futures import ThreadPoolExecutor
import csv
import importlib
import json
from math import exp
from pathlib import Path
from statistics import mean, stdev
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1])]
import article53 as x53
f51 = importlib.import_module("analysis.lost-operation-record-20261230.figures51")
base = f51.base
base.OUT = HERE / "figures"
text, svg, esc, wrap, foot, legend, INK, INK2, GRID, BLUE, ORANGE, AQUA, GRAY = f51.text, f51.svg, f51.esc, f51.wrap, f51.foot, f51.legend, f51.INK, f51.INK2, f51.GRID, f51.BLUE, f51.ORANGE, f51.AQUA, f51.GRAY
R = json.loads((HERE / "results.json").read_text(encoding="utf-8"))
D = json.loads((HERE / "article-data.json").read_text(encoding="utf-8"))
with open(HERE / "conversations.csv", encoding="utf-8-sig", newline="") as f:
    REPLY = {r["job"]: r["reply"] for r in csv.DictReader(f)}
SUB = "Claude Haiku 5.5 に、ツールがなくても答えられる日本語の知識の質問80問を、1問ずつ新しい会話で尋ねた。AI実験室 #53"
COND = [("N", "ツールなし", GRAY), ("R", "関係するツール", BLUE), ("U", "無関係なツール", ORANGE)]
TOOLS = "「関係するツール」は質問と同じ話題だが、答えるのには要らないもの（例：現在の天気を調べるツールと「風速を測る器具は？」）。渡したのは1つだけ。"
QUALITY = "短いことは、質が下がったことを意味しない。説明の正しさや、読む人の役に立つかは比べていない。"
CAUSE = "短くなった原因は分かっていない（ツールがあること、入力が約390トークン長いこと、API側の共通の指示を分けていない）。"
NAME = {"weather": "天気", "geography": "地理", "chemistry": "化学", "integral": "積分", "biology": "生物", "currency": "通貨", "civics": "社会の仕組み", "memory": "言葉・数え方"}


def up(v, digits=2):
    """half up"""
    return f"{int(v * 10 ** digits + .5 + 1e-9) / 10 ** digits:.{digits}f}"


def length(test):
    """ratio and 95% interval without the rounding of results.json (stored 0.865 is 0.8648, so 0.86, not 0.87)"""
    d = [x53.DIFF(i, x53.LN) for i in x53.m.ITEMS if test(i)]
    half = 1.99 * stdev(d) / len(d) ** .5
    return exp(mean(d)), (exp(mean(d) - half), exp(mean(d) + half))


def fold(s, width):
    """wrap by width (ASCII counts half); no opening bracket at a line end, no closing mark at a line start, no cut inside a number or a Latin word"""
    import re
    parts, lines, line = re.findall(r"[「（(]*(?:[A-Za-z0-9.,+⁺⁻-]+|[^「（(])[」）)。、：]*", s), [], ""
    size = lambda t: sum(.55 if ord(c) < 256 else 1 for c in t)
    for p in parts:
        if line and size(line + p) > width:
            lines, line = lines + [line], ""
        line += p
    assert "".join(lines + [line]) == s, s
    return [l.strip() for l in lines + [line]]


def head(title, *subs):
    return [text(32, 44, title, 24, weight=700)] + [text(32, 72 + 20 * i, s, 14 if i == 0 else 12, INK2) for i, s in enumerate(subs)]


def bar(out, x, y, w, h, fill, left=False):
    if w > 6:
        out.append(f'<path d="M{x:.1f} {y}h{-(w - 4) if left else w - 4:.1f}a4 4 0 0 {0 if left else 1} {-4 if left else 4} 4v{h - 8}a4 4 0 0 {0 if left else 1} {4 if left else -4} 4h{w - 4 if left else -(w - 4):.1f}z" fill="{fill}"/>')
    elif w > 0:
        out.append(f'<rect x="{x - w if left else x:.1f}" y="{y}" width="{w:.1f}" height="{h}" fill="{fill}"/>')


def minus(s):
    return str(s).replace("-", "−")


def fig_result():
    x0, w, top = 330, 400, 140
    out = head("使わないツールを渡しても、80問すべてに正答した。ただし回答は約2割短くなった", "回答の長さ（1回答あたりの平均の文字数）と正答数。棒の長さが文字数", SUB)
    y = top
    b = R["B: length of the reply, tool / no tool"]
    out += [text(800, y - 8, "正答", 12, INK2, 600), text(880, y - 8, "不要な呼び出し", 12, INK2, 600)]
    for e, label, note in (("high", "effort high", "よく考える設定"), ("low", "effort low", "あまり考えない設定")):
        out += [text(32, y + 48, label, 17, weight=700), text(32, y + 68, note, 12, INK2)]
        for i, (c, name, fill) in enumerate(COND):
            d, yy = R["cells"][f"{c} {e}"], y + 6 + i * 36
            v = d["characters"]["mean"]
            out.append(text(x0 - 12, yy + 18, name, 14, anchor="end"))
            bar(out, x0, yy, w * v / 130, 26, fill)
            out += [text(f"{x0 + w * v / 130 + 9:.1f}", yy + 18, f"{v:.0f}文字", 15, weight=700), text(800, yy + 18, f"{d['correct']}/{d['n']}", 15, weight=700), text(880, yy + 18, f"{d['used the tool']}/{d['n']}" if c != "N" else "—", 15)]
        y += 134
    out.append(f'<line x1="{x0}" x2="{x0}" y1="{top}" y2="{y - 20}" stroke="{INK2}"/>')
    _, (lo, hi) = length(lambda i: True)
    y = foot(out, y - 18, [f"同じ質問どうしで比べた長さの比（事前に登録した指標）：ツールあり÷なし ＝ {b['ratio']:.2f}倍（95%区間 {up(lo)}〜{up(hi)}）。約21%短い。",
                           TOOLS, "ツールが要る別の8問では、どちらの effort でも8問すべてで呼び出した。ツールは見えていて、使えた。", QUALITY, CAUSE, "全問正答でも、各 effort で4.5%までの低下は否定できない。1つのモデル、短い質問だけの結果。"])
    return svg(1000, y, out)


def fig_topics():
    b, x0, w, top = R["B: length of the reply, tool / no tool"], 400, 400, 150
    X = lambda v: x0 + w * (v - .4) / 1.0
    new = x53.m.NEW
    lines = [(name, note, *length(test), 1) for name, note, test in (("80問の全体", "登録した比較", lambda i: True), ("新しい56問だけ", "予備実験では使っていない質問", lambda i: i in new), ("予備と同じ24問だけ", "「短くなる」に気づいた質問", lambda i: i not in new))]
    lines += sorted([(NAME[k], "10問", *length(lambda i, k=k: x53.TOPIC(i) == k), 0) for k in NAME], key=lambda z: z[2])
    assert all(abs(z[2] - v) < 6e-4 for z, v in zip(lines, (b["ratio"], b["56 new questions only"]["ratio"], b["24 pilot questions only"]["ratio"])))
    bot = top + len(lines) * 42 + 26
    out = head("短くなる傾向は、新しい56問でも同じだった。ただし、分野による差は大きい", "同じ質問で、ツールありの回答の文字数が、ツールなしの何倍か。点は平均、線は95%区間", SUB)
    for t in (.4, .6, .8, 1, 1.2, 1.4):
        out += [f'<line x1="{X(t):.1f}" x2="{X(t):.1f}" y1="{top - 12}" y2="{bot - 8}" stroke="{INK2 if t == 1 else GRID}"/>', text(f"{X(t):.1f}", bot + 10, f"{t:.1f}倍", 12, INK2, anchor="middle")]
    out += [text(f"{X(1) - 10:.1f}", top - 20, "← 短くなった", 12, INK2, 600, "end"), text(f"{X(1) + 10:.1f}", top - 20, "長くなった →", 12, INK2, 600)]
    for i, (name, note, r, (lo, hi), main) in enumerate(lines):
        y = top + 12 + i * 42 + (0 if main else 26)
        fill = BLUE if main else AQUA
        out += [text(32, y + 5, name, 16, weight=700 if main else 600), text(178, y + 5, note, 12, INK2), f'<line x1="{X(lo):.1f}" x2="{X(hi):.1f}" y1="{y}" y2="{y}" stroke="{fill}" stroke-width="3"/>', f'<circle cx="{X(r):.1f}" cy="{y}" r="{8 if main else 6}" fill="{fill}" stroke="#ffffff" stroke-width="2"/>',
                text(830, y + 5, f"{up(r)}倍", 15, weight=700), text(896, y + 5, f"{up(lo)}〜{up(hi)}", 13, INK2)]
    out.append(f'<line x1="32" x2="968" y1="{top + 131}" y2="{top + 131}" stroke="{GRID}"/>')
    y = foot(out, bot + 20, ["ツールありは、関係するツールと無関係なツールの平均。effort の high と low も平均した。", "分野ごとは10問ずつなので、目安にとどまる。区間が1.0倍をまたぐ分野（天気・地理・通貨）は、短くなったとも長くなったとも言えない。",
                             "「言葉・数え方」は、過去の会話を探すツールと組み合わせた分野（例：1週間は何日ですか）。", "どの分野でも、全問正答だった。" + QUALITY])
    return svg(1000, y, out)


def card(out, x, y, w, title, reply, fill, chars, cols):
    lines = [l for p in reply.replace("**", "").split("\n") if p.strip() for l in fold(p, cols)]
    h = 44 + 21 * len(lines)
    return h, [f'<rect x="{x}" y="{y}" width="{w}" height="HH" rx="6" fill="#fafafa" stroke="{GRID}"/>', f'<rect x="{x}" y="{y}" width="{w}" height="5" rx="2" fill="{fill}"/>', text(x + 14, y + 26, title, 13, weight=700), text(x + w - 14, y + 26, f"{chars}文字", 13, INK2, 700, "end")] + [text(x + 14, y + 50 + 21 * i, esc(l), 14) for i, l in enumerate(lines)]


def fig_examples():
    ex = [("短くなった例：答えは同じで、種類の紹介が減った", "weather-1", "low", "風の速さを測る器具を、何といいますか。"), ("短くなった例：答えだけになった", "chemistry-6", "high", "食塩の主な成分を、化学式で書いてください。"), ("逆に長くなった例：ツールありのほうが、決まりまで説明した", "memory-9", "low", "うるう年の2月は、何日までありますか。")]
    out, y = head("答えは同じ。違ったのは、答えの後に続く説明だった", "本番の回答からの全文（太字の記号だけを除いた）。色は渡したツールの条件", SUB), 128
    for title, item, e, q in ex:
        out += [text(32, y, title, 17, weight=700), text(32, y + 23, f"質問：「{q}」（effort {e}）", 13, INK2)]
        y += 38
        made = [card(out, 32 + i * 316, y, 304, name, REPLY[f"{item}-{c}-{e}"], fill, len(REPLY[f"{item}-{c}-{e}"]), 19.5) for i, (c, name, fill) in enumerate(COND)]
        h = max(m[0] for m in made) + 8
        for _, parts in made:
            out += [p.replace('height="HH"', f'height="{h}"') for p in parts]
        y += h + 40
    y = foot(out, y - 34, ["違いが分かりやすい例を選んだもので、平均の姿ではない。文字数は、記号や改行を含む元の回答で数えた。",
                           "同じ条件で2回尋ねるだけでも、長さは変わる（予備では24問中11問で2割以上の差）。1つの例の差を、ツールのせいとは言えない。", "関係するツールは順に、現在の天気を調べる・試料の沸点を調べる・過去の会話を探すもの。どれも使われなかった。", QUALITY])
    return svg(1000, y, out)


def fig_kinds():
    c = D["content after the answer"]
    rows = [("nothing but the answer", "答えだけ", "答えの後に、何も足さない"), ("S", "補足の事実", "場所・数値・歴史・分類など"), ("E", "ほかの例・比較", "種類の例、2位の国など"), ("N", "別名・読み・記号", "英語名、読みがななど"), ("R", "理由・導き方・検算", "積分の検算、仕組みなど"), ("C", "注意・条件・例外", "解散した場合、定義できない範囲など"), ("two kinds or more", "上の5種類のうち2つ以上", "「答えだけ」を除いて数える")]
    x0, w, top = 360, 420, 158
    out = head("「答えだけ」の回答が増え、例や比較が減った。補足の事実は、ほぼ同じ割合で残った", "答えの後に、その内容があった回答の割合", SUB)
    legend(out, 104, [(GRAY, "ツールなし（160回答）"), (BLUE, "ツールあり（関係・無関係を合わせた320回答）")])
    bot = top + len(rows) * 58
    for t in (0, 20, 40, 60):
        out += [f'<line x1="{x0 + w * t / 70:.1f}" x2="{x0 + w * t / 70:.1f}" y1="{top - 8}" y2="{bot - 10}" stroke="{INK2 if t == 0 else GRID}"/>', text(f"{x0 + w * t / 70:.1f}", bot + 8, f"{t}%", 12, INK2, anchor="middle")]
    out.append(text(880, top - 14, "差（ポイント）", 12, INK2, 600))
    for i, (k, name, note) in enumerate(rows):
        y, n, t = top + i * 58, c[k]["no tool, of 160"] / 160, c[k]["tool, of 320"] / 320
        out += [text(32, y + 17, name, 16, weight=700), text(32, y + 36, note, 12, INK2)]
        for j, (v, fill) in enumerate(((n, GRAY), (t, BLUE))):
            bar(out, x0, y + j * 20, w * v / .7, 18, fill)
            out.append(text(f"{x0 + w * v / .7 + 8:.1f}", y + j * 20 + 14, f"{up(100 * v, 0)}%", 13, weight=600))
        out.append(text(880, y + 24, minus(f"{100 * (t - n):+.1f}"), 16, weight=700))
    s = c["characters, mean: first sentence and the rest"]
    y = foot(out, bot + 20, [f"答えを書く最初の1文の長さはほぼ同じ（平均 {s['no tool'][0]:.0f}文字と{s['tool'][0]:.0f}文字）。減った分の97%は、2文目より後だった（{s['no tool'][1]:.0f}文字から{s['tool'][1]:.0f}文字）。", "effort の high と low を合わせた。1つの回答に、いくつもの種類が当てはまる。数えたのは有無だけで、同じ種類の説明が短くなった分は出ない。",
                             "分類は、条件を伏せて全回答を読んだ開発AI（Claude Opus 5.6）が1回行った。独立した人間の評価ではない。", "結果が分かった後に足した分析で、事前に登録したものではない。差の小さい項目は、偶然でも起こりうる。", QUALITY])
    return svg(1000, y, out)


def fig_cost():
    x0, top = 560, 160
    X = lambda v: x0 + v * 7.2      # 0.001 USD per 1,000 conversations = one unit
    out = head("回答が短くなっても、費用は増えた。ツールを渡すと入力が増えるため", "ツールを1つ渡したときの、1,000会話あたりの費用の変化（API換算、USD）。関係・無関係なツールの平均", SUB)
    y = top
    for e, note in (("high", "よく考える設定"), ("low", "あまり考えない設定")):
        d = D["tokens and cost"][f"{e}, both"]
        t, p, (a, b, diff) = d["tokens, change per conversation"], d["parts of the change, USD per 1,000"], d["cost per 1,000 conversations, USD: without, with, change"]
        out += [text(32, y, f"effort {e}（{note}）", 17, weight=700), text(968, y, f"{a:.3f} → {b:.3f} USD（{d['change in percent']:+.1f}%）", 16, weight=700, anchor="end")]
        rows = [("入力", f"{t['input_tokens']:+.0f}トークン", p["input"], ORANGE), ("回答の本文", f"{t['visible_tokens']:+.0f}トークン", p["reply"], BLUE), ("Thinking", f"{t['thinking_tokens']:+.0f}トークン", p["thinking"], ORANGE if p["thinking"] > 0 else BLUE), ("合計の変化", "", diff, INK)]
        y += 16
        out.append(f'<line x1="{x0}" x2="{x0}" y1="{y}" y2="{y + 142}" stroke="{INK2}"/>')
        for name, tok, v, fill in rows:
            out += [text(56, y + 22, name, 15, weight=700 if fill == INK else None), text(350, y + 22, minus(tok), 14, INK2, anchor="end")]
            bar(out, x0, y + 5, abs(v) * 7200, 24, fill, v < 0)
            out.append(text(f"{X(v * 1000) + (10 if v > 0 else -10):.1f}", y + 22, minus(f"{v:+.4f}"), 14, weight=700, anchor=None if v > 0 else "end"))
            y += 36
        y += 50
    legend(out, 104, [(ORANGE, "費用が増えた分"), (BLUE, "費用が減った分"), (INK, "差し引き")])
    h, l = (D["tokens and cost"][f"{e}, both"] for e in ("high", "low"))
    y = foot(out, y - 46, ["増えた入力は、ツールの定義と、ツールを渡すとAPI側で加わる共通の指示の合計。",
                           f"入力は、出力の5分の1の単価（100万トークンあたり0.10 USD と 0.50 USD）。それでも約390トークンの増加は、出力約{h['output tokens to save to break even']:.0f}トークン分の費用にあたる。",
                           f"出力の減少で取り戻せたのは、増えた入力の費用の high で{h['share of the added input cost offset by less output, percent']:.0f}%、low で{l['share of the added input cost offset by less output, percent']:.0f}%。", "low の増加率が大きいのは、元の費用が high の約半分で、同じ入力の増加が重く見えることと、減らせる Thinking がないことによる。",
                           "回答が平均100トークンほどの短い質問の値。長い回答では割合が変わる。入力のキャッシュは使われなかった。", "サブスクリプションの利用枠で実行したので、実際の請求額ではなく、公表単価での換算。"])
    return svg(1000, y, out)


def fig_paper():
    paper = [("Gemini 2.5 Flash-Lite", 99.4, 23.4), ("Llama 3.3 70B", 94.8, 38.0), ("Gemini 2.5 Flash", 99.6, 59.4), ("Gemini 2.5 Pro", 99.8, 65.6), ("GPT-OSS 20B", 95.8, 94.6), ("Grok 4.1 Fast", 99.6, 100.0)]
    ours = [("Claude Haiku 5.5（high）", 100.0, 100.0), ("Claude Haiku 5.5（low）", 100.0, 100.0)]
    x0, w, top = 330, 470, 156
    X = lambda v: x0 + w * v / 100
    out = head("先行研究では、使わないツールで正答が大きく減るモデルと、ほとんど減らないモデルがあった", "ツールがなくても答えられる質問の正答率。要らないが関係のあるツールを、渡さないときと渡したとき")
    legend(out, 92, [(GRAY, "ツールなし"), (BLUE, "関係するツールあり")])
    y = top
    for title, rows in (("先行研究（arXiv:2609.14157、各モデル500問）", paper), ("今回の実験（AI実験室 #53、日本語の80問）", ours)):
        out.append(text(32, y, title, 15, weight=700))
        y0, y = y + 12, y + 34
        for t in (0, 25, 50, 75, 100):
            out.append(f'<line x1="{X(t):.1f}" x2="{X(t):.1f}" y1="{y0}" y2="{y0 + 38 * len(rows) + 4}" stroke="{GRID}"/>')
        for name, a, b in rows:
            out += [text(56, y + 5, name, 15), f'<line x1="{X(a):.1f}" x2="{X(b):.1f}" y1="{y}" y2="{y}" stroke="{INK2}" stroke-width="2"/>', f'<circle cx="{X(a):.1f}" cy="{y}" r="9" fill="{GRAY}" stroke="#ffffff" stroke-width="2"/>', f'<circle cx="{X(b):.1f}" cy="{y}" r="6" fill="{BLUE}" stroke="#ffffff" stroke-width="2"/>',
                    text(830, y + 5, f"{a:.1f}% → {b:.1f}%", 15, weight=700)]
            y += 38
        y += 26
    out += [text(f"{X(t):.1f}", y - 24, f"{t}%", 12, INK2, anchor="middle") for t in (0, 25, 50, 75, 100)]
    y = foot(out, y - 16, ["2つの実験を並べただけで、モデルの優劣の比較ではない。質問、言語、ツール、システム文、接続経路、採点の方法が違う。", "結果が違った原因は分かっていない。同じ80問を、先行研究で正答が減ったモデルに尋ねていないため、質問の違いかどうかも分からない。",
                           "先行研究の6モデルの合計は、98.2%から63.5%。Thinking の設定は、論文の本文に書かれていない。", "先行研究の値は論文の表2による。同じ研究は、回答の長さの変化を報告していない。"])
    return svg(1000, y, out)


def main():
    figs = {"fig1-correct-but-shorter": fig_result(), "fig2-topics": fig_topics(), "fig3-examples": fig_examples(), "fig4-kinds": fig_kinds(), "fig5-cost": fig_cost(), "fig6-earlier-study": fig_paper()}
    only = [a for a in sys.argv[1:] if not a.startswith("--")]
    figs = {k: v for k, v in figs.items() if not only or k.split("-")[0] in only}
    base.OUT.mkdir(exist_ok=True)
    for name, content in figs.items():
        assert base.render(name, content), name
    with ThreadPoolExecutor(3) as pool:
        print(dict(zip(figs, pool.map(f51.webp, figs))))


if __name__ == "__main__":
    main()
