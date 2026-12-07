# AI実験室 #27 同じ定型句の意図を文脈から読み分けられるか

- [実験報告](report.md)・[事前登録](preregistration.md)・[公開前監査](publication-audit.md)
- [日本語話者1人の所見と追試案（実行後に受領）](report.md#日本語話者1人の所見と追試案)
- [全12会話](cases.json)・[正解表と根拠](answer-key.md)・[日本語話者による事前確認の記録](speaker-review.md)・[送信文と全24試行の順序](requests.json)
- [最終回答原文と使用量](public-runs.json)・[採点理由](ratings.json)・[試行別採点と集計](summary.json)
- [GitHubの実験バックログ](https://github.com/arimoto1-beep/ai-experiment-lab/blob/main/BACKLOG.md)

`public-runs.json` の `attempted[].answer` が最終回答原文。`summary.json` の `graded_rows` に試行IDごとの判定と採点IDを収録した。`ratings.json` は採点時のシャッフル順。`requests.json` の `prompts` は12本の入力を保持し、`schedule` の会話IDで各反復の入力を参照できる。

## モデルを使わない再集計

リポジトリのルートから実行する。再集計はGit履歴中の事前登録コミットを参照する。

```powershell
python -X utf8 analysis/japanese-phrases-20261208/plan.py
python -X utf8 analysis/japanese-phrases-20261208/test_experiment.py
python -X utf8 analysis/japanese-phrases-20261208/analyze.py verify
```

## モデル実行を含む再現

新しい作業ツリーで、`public-runs.json` の `preregistration` のコミットをチェックアウトする。既存の固定Dockerイメージと分離サブスクリプション認証が必要。本試験は利用枠を消費する。

```powershell
python -X utf8 analysis/japanese-phrases-20261208/run_trial.py preflight
python -X utf8 analysis/japanese-phrases-20261208/run_trial.py run
python -X utf8 analysis/japanese-phrases-20261208/analyze.py packet
python -X utf8 analysis/japanese-phrases-20261208/run_trial.py audit
```

`results/japanese_phrases_20261208/` の採点シートを、固定基準に沿って新たに判定する。採点を `ratings.json` に記録して `analyze.py publish` で集計する。CLI生ログ・生セッションID・stderrはGit管理外に保存する。公開した会話と正解表は、新たな盲検評価の課題として再利用しない。
