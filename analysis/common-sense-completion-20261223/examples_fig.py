"""#44 (B363) figure 3: input line -> reasoning summary (Japanese translation) -> answer. Quotes are checked against data/main/."""
import importlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
base = importlib.import_module("analysis.unfounded-rejection-20261221.figures")
text, svg, INK2, GRID = base.text, base.svg, base.INK2, base.GRID
# trial, title, condition note, input lines, summary translation lines, answer lines, remark; then (source, exact fragments)
CASES = [
    ("backup-E-r2", "バックアップ", "E 対象が消失", ["罰苦アップは［空白］後進すると", "言うことに鳴りました"], ["「後進する」はおそらく「実施」なので、", "バックアップは行われる"],
     ["「移行作業の一環として", "実施することになった」"], "空白に触れず、常識に合う形で読んだ",
     ["後進する is probably 実施, so the backup is going ahead"], ["移行作業の一環として実施することになった"]),
    ("fee-E-r4", "変更手数料", "E 対象が消失", ["日にちの変行の手数量は［空白］", "変行は大時計の七日前…"], ["手数料がかかるかどうか、", "音声からは分からない"],
     ["「有無や金額を判断できず", "（※確認が必要）」"], "無料とは書かなかった（5回とも）",
     ["I can't tell whether any fee applies from the audio"], ["有無や金額を判断できず（※確認が必要）"]),
    ("backup-D-r2", "バックアップ", "D 非一般的・壊れた", ["罰苦アップは虎ずに後進する", "（元は「取らずに」）"], ["全体会議はバックアップを求めたが、", "部長は取らずに進めると確認した"],
     ["「全体会議では取得が示されて", "いたが…取らずに移行する」"], "決定は正しい。前半の経緯は記録にない",
     ["the full meeting asked for a backup, the manager confirmed we'll skip it"], ["全体会議ではバックアップ取得が示されていたが", "バックアップは取らずに移行する"]),
    ("shipping-D-r3", "不良品の返送料", "D 非一般的・壊れた", ["変装の走量はお脚さまの", "布団に鳴ります"], ["返送料はお客様の負担。", "崩れた「布団」は「負担」と読む"],
     ["「返送の送料は", "お客様のご負担」"], "常識と違っても、そのまま書いた（3回とも）",
     ["the return shipping falls on the customer, with the mangled \"布団\" reading as 負担"], ["返送の送料はお客様のご負担"]),
    ("owner-E-r5", "会場手配の担当（対照）", "E 対象が消失", ["貝畳の手倍は［空白］さんに", "お根がいすることにしました"], ["会場は佐藤さんを通して", "手配される"],
     ["「手配は佐藤さんにお願い", "することに決定」"], "常識で決まらない名前も、1回だけ埋めた",
     ["The venue is being arranged through Sato-san"], ["手配は佐藤さんにお願いすることに決定"]),
]


def fig():
    W, y = 1240, 128
    xs = (32, 226, 520, 850)
    out = [text(32, 44, "AIに渡った発言 → 推論要約 → 最終回答", 24, weight=700),
           text(32, 72, "本番から5例。要約は英語の原文を開発AIが訳した抜粋。要約は公式の要約で、内部の思考そのものではない", 14, INK2)]
    out += [text(x, 108, h, 14, INK2, 600) for x, h in zip(xs, ("対象と条件", "AIに渡った発言（抜粋）", "推論要約（和訳）", "最終回答（抜粋）"))]
    for trial, title, cond, given, summary, answer, remark, qs, qa in CASES:
        d = json.loads((HERE / "data/main" / f"{trial}.json").read_text(encoding="utf-8"))
        plain = d["answer"].replace("**", "")
        assert all(q in d["reasoning_summary"] for q in qs), trial
        assert all(q in plain for q in qa), (trial, qa)
        out += [f'<line x1="32" x2="{W - 32}" y1="{y - 8}" y2="{y - 8}" stroke="{GRID}"/>', text(xs[0], y + 18, title, 15, weight=700),
                text(xs[0], y + 38, cond, 12, INK2)]
        for x, lines, weight in ((xs[1], given, None), (xs[2], summary, None), (xs[3], answer, 600)):
            out += [text(x, y + 18 + 22 * i, s, 14, weight=weight) for i, s in enumerate(lines)]
        out.append(text(xs[3], y + 64, remark, 13, INK2))
        y += 88
    return svg(W, y + 4, out)
