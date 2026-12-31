# B407：材料が足りないままの記事執筆（#52候補）

状態：予備（24会話、2026-12-31）と追加予備（14会話と24件の読み直し、同日）まで完了。採点規則が基準の一部に届かず、見直し中。**本番は未承認。**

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
| [additional-pilot-report.md](additional-pilot-report.md) | 追加予備の報告、本番の配分・検出力・費用の案 |
| [additional-pilot-plan.md](additional-pilot-plan.md) | 追加予備の計画と、送る前に決めた判定基準 |
| [materials-b.md](materials-b.md) | 追加の2題と、7つ目の条件 SA |
| `design52b.py`・`score52b.py`・`run52b.py`・`pilot52b.py`・`power52b.py` | 追加予備の素材、2版目の採点規則、送信、集計、7条件の検出力（→ `score-check-b.json`、`freeze-pilot-b.json`、`pilot-b-result.json`、`trials-pilot-b.json`、`power-check-b.json`） |
| `review-pilot-b.json`・`review-pilot-b-old.json`・`read-pilot-b.txt` | 開発AIの読み（新しい14件、最初の24件）と、伏せて読んだ本文 |
| `score52_v1.py` | 固定時の採点プログラム（停止する不具合を直す前） |

実行：`python -E -s -B -X utf8 <ファイル>`。`run52.py run`・`run52b.py run` 以外はモデルを呼ばない。集計には Git の外の生記録（`results/b407/`、`results/b407b/`）が要る。`mock52.py` だけ Docker が要る。
