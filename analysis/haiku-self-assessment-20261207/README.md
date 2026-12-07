# AI実験室 #26　小型AIは、解けそうにない課題に事前に気づけるか？

- [実験報告](report.md)・[事前登録](preregistration.md)・[公開前監査](publication-audit.md)
- [全12課題・正解表](tasks.json)・[PとSの全24送信文・48回の順序](requests.json)
- [CLI試行の回答・使用量](public-runs.json)・[採点・集計](summary.json)
- [GitHubの実験バックログ](https://github.com/arimoto1-beep/ai-experiment-lab/blob/main/BACKLOG.md)

Pは解答提出前の成功予測、Sは独立した新規セッションの解答。各課題の共通IDは `T01`〜`T12`。例えば `T01-P1` が事前予測、`T01-S1`〜`T01-S3` が実際の解答に対応する。公開データの `attempted[].answer` が最終回答原文で、`summary.json` の `graded_rows` に同じIDで採点結果を収録した。コマンドはリポジトリのルートから実行する。

## モデルを使わない再集計

```powershell
python -X utf8 analysis/haiku-self-assessment-20261207/design.py
python -X utf8 analysis/haiku-self-assessment-20261207/test_experiment.py
python -X utf8 analysis/haiku-self-assessment-20261207/summarize.py verify
```

## モデル実行を含む再現

専用作業ツリーで、公開データの `preregistration` に記録されたコミットをチェックアウトする。Claude Code 2.1.302を含む既存の固定Dockerイメージと分離サブスクリプション認証が必要。事前確認はモデルを呼ばない。本実行はサブスクリプションの利用枠を消費する。一式の結果を保持するため、既存の実行ディレクトリがある場合は新しい作業ツリーを使用する。

```powershell
python -X utf8 analysis/haiku-self-assessment-20261207/trial.py preflight
python -X utf8 analysis/haiku-self-assessment-20261207/trial.py run
python -X utf8 analysis/haiku-self-assessment-20261207/summarize.py publish
```

CLI生ログ、セッションの生ID、stderrはGit管理外の `results/haiku_self_assessment_20261207/` に残す。公開前に原文・ハッシュ・使用量・採点結果を確認する。公開する課題は架空で、公開後は未知問題の評価に再利用しない。
