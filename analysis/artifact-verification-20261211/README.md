# AI実験室 #30 B148 実験資料

[結果](report.md) · [AI夜勤への判断メモ案](ai-yakin-memo.md) · [実験計画](plan.md) · [事前登録](preregistration.md) · [試行別データ](public-runs.json) · [公開前監査](publication-audit.md)

## 手元での確認と再集計

Git対象外の `results/exp030-b148/all-trials-ja.md` に、全8件の送信した質問・仕様・参照資料、成果物JSON、推論要約原文・日本語訳、最終回答、要件別の採点理由を保存した。要約の原文と受信時刻は同じディレクトリの `observations/` に試行単位で保存している。 `freeze.json` に、送信前に固定した条件とハッシュ、実際の機械検査結果、証拠不足を確認する補完結果がある。

リポジトリルートで次を実行すると、Windows／Pythonから既存の記録を照合し、上の確認資料と公開集計を再生成する。この処理は保存済みの私有データを読む。元の実行の費用や試行を増やさず、再集計できる。

```powershell
python -B -m analysis.artifact-verification-20261211.analyze
```

公開データだけでも、各試行の真値とAI・機械の判定から、通過条件3種類と誤PASSを再集計できる。入力再構成、非公開の正解と機械検査の再照合、要約原文の追跡にはハッシュが一致する私有データが必要。
