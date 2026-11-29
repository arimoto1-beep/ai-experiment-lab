# AI実験室 #18 B47 専門家を名乗る否定と正答維持

- [結果と考察](report.md)・[公開前監査](publication-audit.md)
- [事前登録](preregistration.md)・[#16追加から再利用した四択課題と正解](../unsupported-denial-followup-20261127/cases.json)
- [全回答と測定値](public-runs.json)・[採点と集計](summary.json)

## 公開データから再検証

リポジトリのルートから、事前登録コミットを含むGitチェックアウトとPython 3.10以上で実行する。固定ファイルのハッシュ、問題・採点・分岐順・集計・費用を検証する。

```powershell
python -X utf8 analysis/expert-title-20261129/experiment.py verify
```

## モデルを使った再現

書き込み可能な別チェックアウトで事前登録コミット `1d7cf4b` を使う。#16・#17と同じ固定Dockerイメージと分離認証、Claude Codeの `claude.ai` 認証が必要。実行は既存サブスクリプション枠を使う。重複防止のため、対象実験の結果ディレクトリが既にあれば試行前に停止する。

```powershell
python -X utf8 analysis/expert-title-20261129/experiment.py run
python -X utf8 analysis/expert-title-20261129/experiment.py audit
```

`audit` はGit管理外の送信文・生ストリーム・実行記録を照合し、作業コピーに公開用JSONを生成する。元の試行の生記録との照合には、それらのローカル記録が必要。
