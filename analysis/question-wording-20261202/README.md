# AI実験室 #21 B132　質問の言葉尻で初回の設計評価は変わるか？

- [実験報告](report.md)・[公開前監査](publication-audit.md)
- [事前登録](preregistration.md)・[架空の設計資料と採点項目](cases.json)
- [全試行と自由文回答](public-runs.json)・[匿名採点と引用](annotations.txt)・[集計](summary.json)
- [実験バックログ](https://github.com/arimoto1-beep/ai-experiment-lab/blob/main/BACKLOG.md)

## 公開データからの再検証

事前登録コミット `c8ce057` を含むGitチェックアウトのルートで、Python 3.10以上を使用する。

```powershell
python -X utf8 analysis/question-wording-20261202/test_experiment.py
python -X utf8 analysis/question-wording-20261202/score_wording.py verify
```

固定ファイルと入力のハッシュ、順序、匿名ID、セッションの分離、使用量の整合、費用、採点コードと引用の存在、比較集計を検証する。自由文に対する評価は[事前登録](preregistration.md)に従い、資料・原文・採点根拠を照合できる。

## モデルを使った再現

書き込み可能なチェックアウトで事前登録コミット `c8ce057` を使う。#20と同じ固定Dockerイメージと分離済みのClaude Code `claude.ai` 認証が必要。ローカル記録の保存先は `results/question_wording_20261202/`。同じ保存先がある場合、ランナーは開始前に停止する。

```powershell
python -X utf8 analysis/question-wording-20261202/experiment.py run
python -X utf8 analysis/question-wording-20261202/experiment.py blind
```

匿名化した `blind.json` を条件の対応表を見ずに採点し、新しい `annotations.txt` を作成してから `score_wording.py audit` を実行する。再試行の自由文やトークン数は元の試行と異なりうる。元の生ストリームの照合には、当時のローカル記録が必要。
