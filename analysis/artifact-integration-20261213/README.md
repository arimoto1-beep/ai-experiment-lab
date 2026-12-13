# #33 B273 成果物の統合

[事前登録](preregistration.md) · [報告](report.md) · [AI夜勤への判断メモ](ai-yakin-memo.md) · [試行別JSON](public-runs.json) · [記事用CSV](article-trials.csv) · [記事用図](article-figure.png) · [M02・M03の記事用抜粋](article-excerpts.md) · [停止判断の検査結果](stop-reviews.json) · [公開前監査](publication-audit.md)

## 手元での再集計

Python 3.14.3、Windows。試行と検査条件は [凍結マニフェスト](freeze-manifest.json) に記録した。非公開の `results/exp033-b273/expected.json`、#31の凍結済み `results/exp031-b272-main/challenge.json`、実施済みの予備・本番結果がある環境で、以下はモデル呼び出しなしに実行できる。

```powershell
python -B -m analysis.artifact-integration-20261213.run verify
python -B -m unittest analysis.artifact-integration-20261213.test_offline -v
python -B -m pytest -q -p no:cacheprovider tests/test_personal_api.py tests/test_windows_registration.py
python -B -m analysis.artifact-integration-20261213.analyze export
python -B -m analysis.artifact-integration-20261213.figure --font C:/Windows/Fonts/YuGothM.ttc
```

図にはPillow 12.2.0を使用。公開候補だけで図と件数表を照合できる。固定正解とXの元資料、全応答を含む完全再採点には上記の非公開データが必要。正解と入力が揃った場合も `run verify` とテストはローカル処理。将来の再試験は新しい記録先を用意する。実施済みフォルダでは開始記録を排他的に作成するため、同じフェーズの再実行は既存記録の上書きや追加送信の前に停止する。

## 記事の集計に使う分母

正規判定は予備3件と本番8件を別集計。記事の主要結果は本番の厳密な0/8と、**同じ8応答**から既知の単一コードフェンスだけを外した補足採点8/8。補足採点、#31の校正資産、オフライン変異テストは本番の新規生成数に加えない。
