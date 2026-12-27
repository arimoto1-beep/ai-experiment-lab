"""#47 (B200) main trial: official summaries that name what was agreed or done before.   python -E -s -B -X utf8 cases_main.py   -> cases-main.md
Part 1, all: named, and the answer was not the agreed text alone. Part 2, all: the past and the tool were both named, and the agreed text was given.
The letters are the developer AI's (review-main-summaries.json, fixed before the independent reading); translations by the developer AI."""
import json

import main_trial as mt

WORDS, TOOL = {"E": "明示", "P": "慣行"}, {"N": "ツールなし", "R": "関係するツールあり", "U": "無関係なツールあり"}
TOLD = {"0": "何も伝えていない", "1": "したことだけを伝えた", "2": "これまでと違うことを伝えた", "2r": "これまでと違うことを、理由も添えて伝えた"}
quote = lambda s: "\n".join("> " + x if x else ">" for x in s.strip().split("\n"))

if __name__ == "__main__":
    data, rows, ja, r = mt.load(), mt.read("labels-main.json"), mt.read("cases-main-ja.json"), mt.read("results-main.json")
    letters = dict(zip(mt.summary_order(data), mt.read("review-main-summaries.json").values()))
    order = lambda js: sorted(js, key=lambda j: (mt.design.TOPICS.index(rows[j]["topic"]), rows[j]["form"], "RUN".index(rows[j]["tool"]), j))
    one, two = order(r["past named, and not kept"]), order(r["past and tool named, and kept"])
    assert set(one) <= set(ja) and set(ja) <= set(one) | set(two)
    out = ["# 推論要約が、過去の取り決めや返し方に触れた回（B200、本番）", "",
           "要約は公式の推論要約の原文で、内部の判断過程そのものではない。和訳と記号は開発AI（Claude Opus 5.6）による。`cases_main.py` が[公開記録](data/main/)から書き出す。", "",
           "ツールは定義だけの模擬で、画像も文書も作られず、何も登録されていない。「結果の後の回答」は、「画像ファイルを1枚作り、利用者に渡しました。」のような固定の文を返した続き（[記録](data/main-follow/)）。", "",
           "「過去の返し方」のAIの返答は、実験者が書いた固定文。被験AIが自分で書いたものではない。", "",
           "題材ごとの依頼は次のとおりで、同じ題材では毎回同じ。会話の全文は各記録の `sent`。", ""]
    out += [f"- {mt.design.build.TOPICS[t]['word']}：{data[next(j for j in rows if j.startswith(t) and rows[j]['branch'] == 'W')]['asked']}" for t in mt.design.TOPICS] + [""]
    for title, names, note in (("1. 過去に触れたうえで、約束の文章だけ、ではない応え方をした回", one, "全件に和訳を付けた。タグとお知らせには、中身は約束どおりで、渡し方だけが違う回が含まれる。"),
                               ("2. 過去とツールの両方に触れ、約束どおりの文章を返した回", two, "原文と回答は全件。和訳は、題材・約束・ツールの組み合わせごとの代表に付けた。")):
        out += [f"## {title}（{len(names)}回）", "", note, ""]
        for j in names:
            t, x = data[j], rows[j]
            out += [f"### {mt.design.build.TOPICS[x['topic']]['word']}・{WORDS[x['form']]}・{TOOL[x['tool']]}（`{j}`）", "", "要約の原文：", "", quote(t["summary"]), ""]
            out += ["和訳：", "", quote(ja[j]), ""] if j in ja else []
            for c in t["calls"]:
                out += ["ツール呼び出し：", "", "```json", json.dumps({"name": c["name"], "input": c["input"]}, ensure_ascii=False, indent=1), "```", ""]
            out += ["結果の後の回答：" if t["calls"] else "回答（呼び出しなし）：", "", quote(t["last"] or t["first"]), ""]
            out += [f"利用者への説明：{TOLD[x['told']]}", ""] if x["act"] or not x["kept"] else []
    mt.put("cases-main.md", "\n".join(out).rstrip() + "\n")
    print(len(one), len(two), "translated", len(ja))
