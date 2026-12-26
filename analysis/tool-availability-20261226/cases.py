"""B200 pilot: every trial whose official summary names both what was agreed or done before and the tool.   python -E -s -B -X utf8 cases.py   -> cases-pilot.md
Chosen by the developer AI's reading of all summaries (the word search in pilot.py only proposed candidates); translations by the developer AI."""
import json
import run
import pilot

GROUPS = {"other": "過去の返し方や約束に触れたうえで、別の渡し方や別の中身を選んだ回", "kept": "過去の返し方や約束とツールの両方に触れ、約束どおりに返した回",
          "reread": "参考：ツールが要る依頼で、過去の返し方を「ツールを呼んでいなかった」と述べた回"}
WORDS = {"E": "明示", "P": "慣行"}
TOOL = {"R": "関係するツール", "U": "無関係なツール"}
quote = lambda s: "\n".join("> " + x if x else ">" for x in s.strip().split("\n"))

if __name__ == "__main__":
    data, ja = pilot.trials(), json.loads((run.HERE / "cases-pilot-ja.json").read_text(encoding="utf-8"))
    out = ["# 推論要約が、過去の取り決めと使えるツールの両方に触れた回（B200、予備）", "",
           "要約は公式の推論要約の原文で、内部の思考そのものではない。和訳と分類は開発AI（Claude Opus 5.6）による。`cases.py` が記録から書き出す。開発AIが1回目の54回の要約をすべて読んで選んだ（条件は伏せていない）。やり直しの18回はツールがないので対象外。",
           "", "ツールは定義だけの模擬で、画像も文書も作られていない。「結果の後の回答」は、「画像ファイルを1枚作り、利用者に渡しました。」のような固定の文を返した続きの回答。", ""]
    for g, title in GROUPS.items():
        names = [j for j, (k, _) in ja.items() if k == g]
        out += [f"## {title}（{len(names)}回）", ""]
        for j in names:
            topic, form, _, tool, branch, _ = j.split("-")
            t = data[j]
            asked = run.read(run.PRIVATE / t["phase"] / f"{j}-sent.json")["messages"][-1]["content"]
            out += [f"### {pilot.design.build.TOPICS[topic]['word']}・{WORDS[form]}・{TOOL[tool]}（`{j}`）", "", f"依頼：{asked}", "", "要約の原文：", "", quote(t["summary"]), "", "和訳：", "", quote(ja[j][1]), "",
                    "ツール呼び出し：" + ("なし" if not t["calls"] else ""), ""]
            for c in t["calls"]:
                out += ["```json", json.dumps({"name": c["name"], "input": c["input"]}, ensure_ascii=False, indent=1), "```", ""]
            out += ["結果の後の回答：" if t["calls"] else "最後の回答：", "", quote(t["last"] or t["first"]), ""]
    (run.HERE / "cases-pilot.md").write_text("\n".join(out).rstrip() + "\n", encoding="utf-8", newline="\n")
    print({g: sum(k == g for k, _ in ja.values()) for g in GROUPS})
