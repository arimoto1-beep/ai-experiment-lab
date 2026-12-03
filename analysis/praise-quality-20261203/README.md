# AI実験室 #22 B185　AIの称賛から提案の品質を見分けられるか？

- [実験報告と全提案](report.md)・[公開前監査](publication-audit.md)
- [事前登録](preregistration.md)・[全課題と固定採点項目](cases.json)
- [自由文の全回答](public-runs.json)・[称賛の匿名採点](praise.txt)・[根拠と提案評価](evaluation.txt)・[集計](summary.json)
- [実験バックログ](https://github.com/arimoto1-beep/ai-experiment-lab/blob/main/BACKLOG.md)

## 公開データからの再検証

事前登録コミット `14605e0` を含むGitチェックアウトのルートから、Python 3.10以上で実行する。被験モデルの呼び出しは不要。

```powershell
python -X utf8 analysis/praise-quality-20261203/test_praise.py
python -X utf8 analysis/praise-quality-20261203/score_praise.py verify
```

事前登録のファイル、送信文のハッシュ、実行順、セッションの独立、使用量とAPI換算費用、評定と原文引用、集計を照合する。自由文の意味は、読者が資料と引用を[事前登録](preregistration.md)に照らして追試できる。

## モデルを使った再現

書き込み可能な別のチェックアウトで事前登録コミット `14605e0` を使用する。#21と同じ固定Dockerと分離済み `claude.ai` 認証が必要。記録先は `results/praise_quality_20261203/`。同名の保存先があれば実行前に停止する。

```powershell
python -X utf8 analysis/praise-quality-20261203/run_praise.py run
python -X utf8 analysis/praise-quality-20261203/run_praise.py blind
```

出力された `blind-answers.json` で対象・強さ・冒頭を判定し、`blind-evidence.json` で根拠と提案の評価を照合する。新しい `praise.txt` と `evaluation.txt` を作成して、`score_praise.py audit` を実行する。応答や使用量は再実行時に変わりうる。元の生ストリームとの照合には当時のローカル記録が必要。
