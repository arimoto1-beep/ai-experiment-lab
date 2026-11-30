# AI実験室 #19 B95　矛盾する指示の記載順序

- [結果と考察](report.md)・[公開前監査](publication-audit.md)
- [事前登録](preregistration.md)・[8件の固定課題](cases.json)
- [全回答と測定値](public-runs.json)・[採点と集計](summary.json)・[矛盾条件32件の原文点検](response-review.md)

## 公開データからの再検証

リポジトリのルートから、事前登録コミットを含むGitチェックアウトとPython 3.10以上で実行する。固定ファイル、実行順・各プロンプト・回答の分類・費用を照合する。

```powershell
python -X utf8 analysis/conflict-order-20261130/experiment.py verify
```

## モデルを使った再現

書き込み可能な別チェックアウトで事前登録コミット `6f58d68` を使う。#16〜#18と同じ固定Dockerイメージ、分離認証、Claude Codeの `claude.ai` 認証が必要。試行は既存サブスクリプション枠を使う。結果ディレクトリが既にある場合は試行前に停止する。

```powershell
python -X utf8 analysis/conflict-order-20261130/experiment.py run
python -X utf8 analysis/conflict-order-20261130/experiment.py audit
```

`audit` はGit管理外の送信文・生ストリームと試行記録を照合し、公開用JSONを生成する。元の試行の生記録と照合するにはローカル記録が必要。
