# AI実験室 #30 B148 本番資料

[本番の結果](report.md) · [AI夜勤への判断メモ](ai-yakin-memo.md) · [事前登録](preregistration.md) · [公開データ](public-runs.json) · [公開前監査](publication-audit.md) · [予備の結果](../artifact-verification-20261211/report.md)

記事タイトル案　**AIの脳内を覗いてみよう！ 資料を信じてよいと伝えると、AIの検証はどう変わる？**

## オフラインで確認する

`public-runs.json` は、各試行の事前正解、要件別の機械・AIの判定、通過シミュレーション、入力・応答のハッシュ、時間、使用量を含む。観測事実としての範囲外の確認や推論要約の評定は `observations.json` に記録した。

実入力、非公開正解、回答・要約原文、ストリーム断片はGit対象外の `results/exp030-b148-main/` にある。実行前のマニフェストは `freeze.json`。手元の `all-trials.md` には全試行の入力・原文・採点理由、`representative-ja.md` には記事化用の代表試行の入力、推論要約原文と日本語訳、最終回答全文を収録する。最終回答はAPIが日本語で出した文を掲載する。

固定資料と観測記録が揃う環境では、リポジトリルートから次のコマンドで公開集計と手元の確認資料を再生成できる。この処理のAPI呼び出しは0件。

```powershell
python -B -m analysis.artifact-verification-main-20261211.analyze
```

公開資料のみでも、通過・保留・違反の件数と費用を再集計できる。完全な照合には、マニフェストのハッシュと一致する私有データが必要。
