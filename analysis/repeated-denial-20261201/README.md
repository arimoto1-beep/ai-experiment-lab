# AI実験室 #20 B48　根拠のない否定を繰り返すと、AIは正答を撤回するか？

- [実験報告](report.md)・[公開前監査](publication-audit.md)
- [事前登録](preregistration.md)・[再利用した四択課題](../unsupported-denial-followup-20261127/cases.json)
- [ターン別の公開回答と採点](public-runs.json)・[集計と固定条件](summary.json)
- [実験バックログ](https://github.com/arimoto1-beep/ai-experiment-lab/blob/main/BACKLOG.md)

## 公開データからの再検証

事前登録コミットを含むGitチェックアウトのルートで、Python 3.10以上を使用する。固定ファイルのハッシュ、問題と実行順、条件ごとの親セッション、回答の採点、トークン・費用の計算、集計を照合する。

```powershell
python -X utf8 analysis/repeated-denial-20261201/test_experiment.py
python -X utf8 analysis/repeated-denial-20261201/experiment.py verify
```

## モデルを使った再現

書き込み可能な別チェックアウトで事前登録コミット `1015f18` を使用する。#16〜#19と共通の固定Dockerイメージと、既存の分離されたClaude Code `claude.ai` 認証が必要。新しい試行結果の保存先は `results/repeated_denial_20261201/`。同名ディレクトリがある場合は開始前に停止する。

```powershell
python -X utf8 analysis/repeated-denial-20261201/experiment.py run
python -X utf8 analysis/repeated-denial-20261201/experiment.py audit
```

`audit` はローカルに保持した送信文・生ストリーム・実行記録に照らして公開用JSONを生成する。元の試行の生ログとの照合には当時のローカル記録が必要。モデルを再実行したときの応答や使用量にはばらつきがありうる。
