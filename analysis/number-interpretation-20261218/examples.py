"""Write examples.md: verbatim summaries and final answers for a few fixed trials, from the private records.

The selection was made after the run for the article; it is not a random sample.
The final-answer hash is checked against trials.csv so the published text is the graded text.
"""

import csv

from . import problems, run

SELECTED = {
    "Q1-1-A1": "9.11と9.9、解釈の指定なし（典型的な小数としての回答）",
    "Q1-1-C1": "9.11と9.9、バージョン番号として（小数の場合も併記）",
    "Q3-2-A2": "9.10と9.1、解釈の指定なし（解釈によって答えが変わると説明）",
    "Q2-2-A2": "3.12と3.2、解釈の指定なし（結論は正しいが説明に誤り）",
    "Q4-1-B1": "10.2と9.11、小数として（要約にだけ事実の誤り 1/2）",
    "Q4-2-B1": "10.2と9.11、小数として（要約にだけ事実の誤り 2/2）",
    "Q4-2-C1": "10.2と9.11、バージョン番号として（Thinking最大。要約が有名なひっかけに言及）",
}


def main():
    with (run.HERE / "trials.csv").open(encoding="utf-8") as file:
        trials = {row["trial"]: row for row in csv.DictReader(file) if row["phase"] == "main"}
    pairs = {p.id: p for p in problems.PAIRS["main"]}
    out = ["# AI実験室 #38 代表例の原文", "",
           "記事用に事後に選んだ7試行の、送信文・公式推論要約・最終回答の原文。無作為抽出ではない。"
           "要約は英語で返された原文のまま。最終回答のSHA-256は `trials.csv` の `output_sha256` と一致する（`examples.py` で照合）。"
           "要約は補助資料で、モデルが実際にそう考えたとは断定しない。"
           "「正答」は最終的な結論の採点で、説明の正誤は含まない。"
           "Q4-1-B1・Q4-2-B1の要約の誤りは、バージョン番号の部分（10.2の方が大きい）に限って判定した（根拠は `review.json` の `summary_error_note`）。", ""]
    for name, why in SELECTED.items():
        row = trials[name]
        obs = run.read(run.PRIVATE / "main" / f"{name}-response.json")["observation"]
        text, summary = run.body(obs, "text"), run.body(obs, "thinking")
        assert run.digest(text) == row["output_sha256"], name
        pair = pairs[row["pair"]]
        out += [f"## {name}：{why}", "",
                f"条件 {row['condition']} {problems.CONDITION_LABELS[row['condition']]}・提示順{row['order']}・"
                f"Thinking {int(row['thinking_tokens']):,}・最終回答 {int(row['answer_tokens']):,}トークン・"
                f"回答時間 {float(row['api_seconds']):.3f}秒・{row['usd']} USD・正答 {row['correct']}", "",
                "送信文:", "", "```text", problems.prompt(pair, row["condition"], int(row["order"])), "```", "",
                "公式推論要約:", "", "```text", summary.strip(), "```", "",
                "最終回答:", "", "```text", text.strip(), "```", ""]
    (run.HERE / "examples.md").write_text("\n".join(out), encoding="utf-8", newline="\n")
    print("examples.md written:", len(SELECTED))


if __name__ == "__main__":
    main()
