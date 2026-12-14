"""Generate the human-readable numeric appendix from public-results.json."""

from . import analyze, run


METHOD_NAMES = {
    "always_direct": "常に直接",
    "always_split": "常に分解",
    "fixed": "固定ルール",
    "judge": "AI事前判断",
    "plan": "AI手順立案後",
    "failure_replay": "直接＋検査不合格時に分解",
}
OUTCOME_NAMES = {
    "direct_sufficient": "直接で十分",
    "decomposition_advantage": "分解が有利",
    "decomposition_needed": "分解が必要",
    "unstable": "反復で優劣未確定",
    "both_below": "両経路未達",
    "cost_time_tradeoff": "費用と時間の優劣が異なる",
    "missing": "欠測",
    "tied": "実質差なし",
}
STEP_NAMES = {
    "direct": "直接",
    "child1": "子1",
    "child2": "子2",
    "merge": "統合",
    "judge": "AI事前判断",
    "plan": "AI手順立案後",
}


def table(lines, headings, rows):
    lines.append("| " + " | ".join(headings) + " |")
    lines.append("| " + " | ".join("---" for _ in headings) + " |")
    lines.extend("| " + " | ".join(map(str, row)) + " |" for row in rows)
    lines.append("")


def money(value):
    return f"{value:.6f}" if value is not None else "算出不能"


def render(data):
    lines = [
        "# AI実験室 #35 記事用集計表", "",
        "[結果報告](report.md) · [試行別CSV](calls.csv) · [経路別CSV](routes.csv) · [リプレイCSV](replays.csv)", "",
        "費用はすべてUSDでAPI換算。方式別費用と時間には、その方式が選んだ工程と判断を含む。"
        "予備の6方式は判断を取得した第1反復の同一枠を比較し、課題・経路の比較は全反復を使う。", "",
    ]
    for phase, result in data.items():
        phase_name = "予備" if phase == "pilot" else "本番"
        totals = result["result"]
        lines += [f"## {phase_name}", "",
                  f"生成送信 {totals['dispatched']}/{run.COUNTS[phase]}、採点 {totals['completed']}、"
                  f"API換算 {totals['estimated_usd']} USD、全体経過 {totals['wall_seconds']:.1f}秒。", ""]
        rows = []
        for case in result["references"]:
            difficulty = {"short": "短い", "dense": "高密度"}[case["difficulty"]]
            layout = {"split": "独立", "shared": "共有在庫"}[case["layout"]]
            rows.append((case["case"], difficulty, layout, f"{case['direct_pass']}/{case['direct_n']}",
                         f"{case['split_pass']}/{case['split_n']}", OUTCOME_NAMES[case["group"]]))
        table(lines, ("課題", "難度", "構造", "直接正式合格", "分解正式合格", "題ごとの観測"), rows)
        rows = []
        methods = result["summary"]["methods"]
        for name in analyze.METHODS:
            row = methods[name]
            rows.append((METHOD_NAMES[name], f"{row['passed']}/{row['n']}", money(row["decision_usd"]),
                         money(row["usd"]), money(row["usd_per_pass"]), f"{row['elapsed_seconds']:.1f}",
                         f"{row['gate_seconds']:.4f}", row["split_used"], row["recovered"]))
        table(lines, ("方式", "正式合格", "判断費用", "総費用", "成功1件", "経過秒合計",
                      "外部検査秒合計", "分解使用", "NGから回収"), rows)
        rows = []
        for name in ("fixed", "judge", "plan"):
            row = methods[name]
            choices = row["choice_counts"]
            rows.append((METHOD_NAMES[name], f"{row['route_accuracy']}/{row['route_accuracy_n']}",
                         row["decidable_case_slots"], choices.get("DIRECT", 0),
                         choices.get("DECOMPOSE", 0), choices.get("HOLD", 0), choices.get("INVALID", 0),
                         row["unnecessary_split"], row["missed_needed"]))
        table(lines, ("選択方式", "判定可能での一致", "判定可能枠", "直接", "分解", "保留", "無効",
                      "不要な分解", "必要分解の見落とし"), rows)
        rows = []
        for step, row in result["summary"]["steps"].items():
            rows.append((STEP_NAMES[step], row["n"], row["input"], row["output"], row["thinking"],
                         row["thinking_missing"], f"{row['summary']}/{row['n']}",
                         f"{row['seconds']:.1f}", money(row["usd"]), row["stop"].get("max_tokens", 0)))
        table(lines, ("段階", "件数", "入力", "総出力", "Thinking", "Thinking欠測", "要約取得",
                      "計数・処理秒", "換算費用", "出力上限中断"), rows)
        rows = []
        for name in analyze.METHODS:
            row = methods[name]
            sensitivity = row["sensitivity_usd_per_pass"]
            rows.append((METHOD_NAMES[name], money(row["usd_per_pass"]), money(sensitivity["0.0008"]),
                         money(sensitivity["0.0023"]), money(sensitivity["0.0031"])))
        table(lines, ("方式", "成功1件・実測", "計画費 +0.0008／分解件", "+0.0023／分解件",
                      "+0.0031／分解件"), rows)
    return "\n".join(lines)


if __name__ == "__main__":
    result = run.read(run.HERE / "public-results.json")
    with (run.HERE / "article-tables.md").open("x", encoding="utf-8", newline="\n") as file:
        file.write(render(result))
