# AI実験室 #36 B208 実験資料

[結果報告](report.md) · [事前登録](preregistration.md) · [設計案](design.md) · [公開前監査](publication-audit.md) · [AI夜勤向け判断メモ](ai-yakin-memo.md)

2026-12-17 JSTにAI実験室 #36として公開。 [公開記録](report.md) · [note](https://note.com/sane_mink364/n/n97fea9c01bab) · [X](https://x.com/arisan2026/status/2133341960979251537) · [公開データタグ](https://github.com/arimoto1-beep/ai-experiment-lab/tree/exp036-article)

- [記事用集計表](article-tables.md)、[仕事別の採点・計画・欠陥の出所](jobs.csv)、[呼び出し別の採点・使用量](calls.csv)、[機械可読の全集計](public-results.json)
- [方式別の合格と費用の図](article-methods.png)、[呼び出しごとの出力量と上限の図](article-output-caps.png)
- [予備凍結](freeze-pilot.json) · [移行判断](promotion.json) · [本番凍結](freeze-main.json)

## オフラインで検証する

リポジトリルートで実行する。APIに通信しない。課題・正解・採点は#35の `tasks.py`・`scoring.py` を再利用している。

```powershell
python -B -m unittest analysis.decomposition-depth-20261216.test_offline -v
python -B -m analysis.decomposition-depth-20261216.run verify pilot
python -B -m analysis.decomposition-depth-20261216.run verify main
python -B -m analysis.decomposition-depth-20261216.check_public
```

元の非公開保存記録を持つ環境では、保存済みの応答を同じ実行器へ再生し、全呼び出しの入力（子・統合へ渡した先行担当の原文を含む）と採点、送信時の `max_tokens` を照合できる。

```powershell
python -B -m analysis.decomposition-depth-20261216.promote pilot
python -B -m analysis.decomposition-depth-20261216.promote main
python -B -m analysis.decomposition-depth-20261216.analyze
```

`analyze` は公開用のCSV・JSONを上書き生成する。図の再描画にはPillowと日本語TrueTypeフォントを使う（例 `--font C:/Windows/Fonts/BIZ-UDGothicR.ttc`）。実モデルを起動する `run … run` を追加で実行する必要はない。
