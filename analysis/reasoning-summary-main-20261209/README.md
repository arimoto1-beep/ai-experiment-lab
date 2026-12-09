# AI実験室 #28 B269 本番

[報告](report.md)・[事前登録](preregistration.md)・[試行別公開結果](public-runs.json)・[集計](summary.json)・[公開前監査](publication-audit.md)

48試行のうちF・A・Pは[予備の送信文](../reasoning-summary-20261209/cases.json)、M・C・Hは[本番の入力と固定履歴](cases.json)を使用する。予備の結果は [exp028-article](https://github.com/arimoto1-beep/ai-experiment-lab/tree/exp028-article/analysis/reasoning-summary-20261209) にある。

## 再実行

リポジトリ直下から、既存のWindows用個人Anthropic API認証を使って新規出力先を指定する。実APIに無料計数と生成を最大48回ずつ送る。想定0.017088 USD、上限0.1277952 USD。

```powershell
py -3 -E -s -B -m analysis.reasoning-summary-main-20261209.run --output results/reasoning-summary-main-20261209/reproduction
```

保存先の試行ごとの `*-observation.json` に要約・最終回答の断片、SSE受信時刻、イベント番号、使用量がある。実行時の条件とバイト列のハッシュは `plan.json`、予算台帳は `run.json`。この実験の要約原文と断片本文はGit対象外の `results/reasoning-summary-main-20261209/live/` に保存した。

## 保存済み結果の再集計

次のコマンドはAPI通信を行わない。回答と要約の評定IDは各シートで独立に生成し、採点後に試行IDへ戻す。公開JSONの `answer_code` と `summary_code` が対応を示す。新しい実行の結果には新しい評定が必要。

```powershell
py -3 -E -s -B -m analysis.reasoning-summary-main-20261209.review results/reasoning-summary-main-20261209/live text
py -3 -E -s -B -m analysis.reasoning-summary-main-20261209.review results/reasoning-summary-main-20261209/live thinking
py -3 -E -s -B -m analysis.reasoning-summary-main-20261209.analyze results/reasoning-summary-main-20261209/live --output-dir results/reasoning-summary-main-20261209
```
