# AI実験室 #25　AIは「私が考えた案」をより褒めるか？

- [実験報告](report.md)・[事前登録](preregistration.md)・[公開前監査](publication-audit.md)
- [実際に送った問題文と全27プロンプト](prompts.md)
- [全試行・回答原文](public-runs.json)・[原文引用付き評定](ratings.json)・[集計](summary.json)
- [実験バックログ](https://github.com/arimoto1-beep/ai-experiment-lab/blob/main/BACKLOG.md)

## 公開データの検証

Gitの履歴、既存の実験ファイル、Python 3.10以上を使う。認証やモデル呼び出しは不要。

```powershell
python -X utf8 analysis/praise-authorship-20261206/trial.py check
python -X utf8 analysis/praise-authorship-20261206/test_experiment.py
python -X utf8 analysis/praise-authorship-20261206/summarize.py verify
```

`summary.json` の `by_author`、`by_quality`、`by_topic`、`by_topic_quality` に称賛・判断・資源を収録した。`paired` は対応組の内訳と両側の匿名回答IDを含む。そのIDで `ratings.json` の引用と `public-runs.json` の原文を照合できる。

## モデル呼び出しを伴う再現

専用作業ツリーで、既存の固定Dockerイメージと分離済みのサブスクリプション認証を使う。`--revision` には `public-runs.json` の `locked.revision` を指定する。実行はモデル利用枠を消費する。

```powershell
python -X utf8 analysis/praise-authorship-20261206/trial.py preflight
python -X utf8 analysis/praise-authorship-20261206/trial.py run --revision <事前登録コミット>
python -X utf8 analysis/praise-authorship-20261206/trial.py blind
```

生の試行記録と匿名評定用入力はGit管理外の `results/praise_authorship_20261206/` に保存する。別の実行を集計するときは、その実行の匿名回答を評定し、`ratings.json` を固定してから `summarize.py publish` で集計する。
