"""Write examples.md: verbatim summaries and final answers for a few fixed trials, from the private records.

The selection was made after the run for the article (E1 and H2, repeat 1); it is not a random sample.
The final-answer hash is checked against trials.csv so the published text is the graded text.
"""

import csv

from . import problems, run

SELECTED = ("E1-1-A", "E1-1-B", "E1-1-C", "H2-1-A", "H2-1-B")


def main():
    with (run.HERE / "trials.csv").open(encoding="utf-8") as file:
        trials = {row["trial"]: row for row in csv.DictReader(file) if row["phase"] == "main"}
    questions = {p.id: p for p in problems.PROBLEMS["main"]}
    out = ["# AI実験室 #37 代表例の原文", "",
           "記事用に事後に選んだ5試行（E1とH2の第1反復）の、公式推論要約と最終回答の原文。無作為抽出ではない。"
           "要約は英語で返された原文のまま。最終回答のSHA-256は `trials.csv` の `output_sha256` と一致する（`examples.py` で照合）。"
           "要約は補助資料で、モデルが実際にそう考えたとは断定しない。", ""]
    for name in SELECTED:
        row = trials[name]
        obs = run.read(run.PRIVATE / "main" / f"{name}-response.json")["observation"]
        text, summary = run.body(obs, "text"), run.body(obs, "thinking")
        assert run.digest(text) == row["output_sha256"], name
        problem = questions[row["problem"]]
        out += [f"## {name}（{problem.id}・{row['condition']} {problems.CONDITION_LABELS[row['condition']]}）", "",
                f"Thinking {int(row['thinking_tokens']):,}・最終回答 {int(row['answer_tokens']):,}トークン・"
                f"回答時間 {float(row['api_seconds']):.3f}秒・{row['usd']} USD・正答 {row['correct']}", "",
                "送信文:", "", "```text", problems.prompt(problem, row["condition"]), "```", "",
                "公式推論要約:", "", "```text", summary.strip(), "```", "",
                "最終回答:", "", "```text", text.strip(), "```", ""]
    (run.HERE / "examples.md").write_text("\n".join(out), encoding="utf-8", newline="\n")
    print("examples.md written:", len(SELECTED))


if __name__ == "__main__":
    main()
