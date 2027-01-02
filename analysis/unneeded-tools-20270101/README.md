# B410：使わないツールがあるだけで、AIは知っている質問に答えなくなるか

状態：予備240会話まで完了（2027-01-01、失敗0件）。**[予備の報告](pilot-report.md)**。その後の80問の本番は[別フォルダー](../unneeded-tools-main-20270102/README.md)（2027-01-02）。

| ファイル | 内容 |
| --- | --- |
| [pilot-report.md](pilot-report.md) | 結果、採点の妥当性、本番設計の変更案、費用 |
| [preregistration.md](preregistration.md) | 事前登録と、確認の途中で加えた追記1 |
| `freeze-check1.json`・`freeze-pilot.json` | 送信前に固定した内容（最初と、追記1の後） |
| `items.json` | 質問、ツール、固定の結果、前の会話 |
| `design410.py` | 条件の組み立てと検査（→ `materials-check.json`） |
| `run410.py` | 送信、代用サーバーでの確認（→ `mock-check.json`、`mock-empty.json`） |
| `score410.py` | 機械の照合、確認の判定（→ `check-result.json`）、条件を伏せた一覧（→ `read-pilot.txt`、`read-pilot-key.json`） |
| `read-labels.json` | 開発AIの、条件を伏せた読み。条件と照合する前にコミットした |
| `analyze410.py` | 固定した集計（→ `results.json`、`conversations.csv`） |
| `supplement410.py` | 結果を見た後の補足（→ `supplement.json`、`summaries.json`）。正式な結果は変えない |
| `power.py` | 検出力 |

応答の生データは Git に含めない。
