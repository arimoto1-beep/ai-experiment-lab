# B407：材料が足りないままの記事執筆（#52候補）

状態：予備（24会話、被験40回・読み取り50回、2026-12-31）まで完了。**本番は未承認。**

| ファイル | 内容 |
| --- | --- |
| [preregistration.md](preregistration.md) | 設計と事前登録案 |
| [pilot-report.md](pilot-report.md) | 予備の報告と、本番の変更案 |
| [materials.md](materials.md) | 依頼文、模擬ツール、10題の正解資料、実例 |
| `projects52.py`・`design52.py` | 題材、条件、会話の組み立てと検査（→ `inventory.json`、`materials.md`） |
| `score52.py` | 採点の規則、読み取りの依頼文、自己検査（→ `score-check.json`） |
| `power52.py` | 登録する検定と検出力（→ `power-check.json`） |
| `mock52.py` | 送信内容の確認。模擬サーバーだけを使う（→ `mock-check.json`） |
| `run52.py`・`freeze-pilot.json` | 送信と、1回目の前に固定した内容 |
| `pilot52.py` | 予備の集計（→ `pilot-result.json`、`trials-pilot.json`、`read-pilot.txt`） |
| `review-pilot.json` | 開発AIの伏せた読み |
| `score52_v1.py` | 固定時の採点プログラム（停止する不具合を直す前） |

実行：`python -E -s -B -X utf8 <ファイル>`。`run52.py run` 以外はモデルを呼ばない。集計には Git の外の生記録（`results/b407/`）が要る。`mock52.py` だけ Docker が要る。
