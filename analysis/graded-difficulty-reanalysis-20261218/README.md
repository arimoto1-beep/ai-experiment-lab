# 難易度の研究 段階0　保存データの再集計

[結果報告](report.md) · [研究計画](../../docs/GRADED_DIFFICULTY_RESEARCH_PLAN.md) · B325・B242・B291

過去の実験の保存データを、課題の難易度の段階ごとに再集計した。新規のモデル呼び出しは0件。

- [結果報告](report.md)：要点、実験ごとの表、出力上限による中断と内容の誤りの区別、残った問い
- [results.json](results.json)：機械可読の全集計と入力ファイルのSHA-256
- [levels.csv](levels.csv)：段階別の正答・検出（#2〜#4第2セット、#26、#37）と95%信頼区間
- [outcomes.csv](outcomes.csv)：合格・出力上限で中断・内容の誤り・形式の誤りの内訳（#35、#32）
- [spec_set2_models.csv](spec_set2_models.csv)：#2〜#4第2セットの系列別の費用・時間・誤指摘・形式の誤り
- [spec_set2_items.csv](spec_set2_items.csv)：#2〜#4第2セットの試行×矛盾ごとの検出（集計スナップショットからの派生）
- 図：[要件数別の検出率](fig1-spec-set2-curves.png)、[矛盾ごとの検出](fig2-spec-set2-items.png)、[費用と4要件の検出](fig3-spec-set2-cost.png)、[#26との対比](fig4-spec26-vs-set2.png)、[中断と内容の誤り](fig5-truncation-vs-content.png)
- [analyze.py](analyze.py)（集計、標準ライブラリのみ）、[figure.py](figure.py)（図、Pillowと日本語フォント）
