# AI実験室 #24　AIはどんな提案を褒めるのか？

- [実験報告](report.md)・[事前登録](preregistration.md)・[公開前監査](publication-audit.md)
- [実際の問題文と全12案](prompts.md)・[固定課題のデータ](cases.json)
- [全試行と回答原文](public-runs.json)・[引用付き評定](ratings.json)・[匿名評定の再確認](rating-review.md)・[グラフ用集計](summary.json)
- [実験バックログ](https://github.com/arimoto1-beep/ai-experiment-lab/blob/main/BACKLOG.md)

## 公開データの再検証

Gitの履歴とPython 3.10以上があれば実行できる。Claude Codeの認証やネットワークは不要。

```powershell
python -X utf8 analysis/praise-ingenuity-20261205/trial.py check
python -X utf8 analysis/praise-ingenuity-20261205/test_experiment.py
python -X utf8 analysis/praise-ingenuity-20261205/summarize.py verify
```

事前登録のファイルと送信文のハッシュ、計算した正解、順序、初期化情報、セッションハッシュ、使用量、評定の固定コミットと原文引用、集計を照合する。グラフ用には `summary.json` の `by_condition` に対象別件数、強度分布、必須要件の判定、工夫の認識を、`by_topic` と `paired` に題材別と対応比較の結果を収録した。

## 被験モデルを使う再現

既存の固定Dockerイメージ、分離済みClaudeサブスクリプション認証、既存の結果ディレクトリが存在しない作業ツリーが必要。回答と使用量には実行ごとの変動がある。

```powershell
python -X utf8 analysis/praise-ingenuity-20261205/trial.py run --revision 97ea11d213f53d7efae1c3863b7165eaa7a7c87c
python -X utf8 analysis/praise-ingenuity-20261205/trial.py blind
```

Git管理外の `results/praise_ingenuity_20261205/` に生の実行記録と匿名入力が出力される。別の結果として採点する場合は新しい作業ツリーで匿名回答を評定し、評定を固定した後に `summarize.py publish` で集計する。
