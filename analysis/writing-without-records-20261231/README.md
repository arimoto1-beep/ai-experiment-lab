# B407：材料が足りないままの記事執筆（#52候補）

状態：設計案。被験AI・評価AIの呼び出しは0回。予備・本番は未承認。

| ファイル | 内容 |
| --- | --- |
| [preregistration.md](preregistration.md) | 設計と事前登録案 |
| [materials.md](materials.md) | 依頼文、模擬ツール、10題の正解資料、実例 |
| `projects52.py`・`design52.py` | 題材、条件、会話の組み立てと検査（→ `inventory.json`、`materials.md`） |
| `score52.py` | 採点の規則、読み取りの依頼文、自己検査（→ `score-check.json`） |
| `power52.py` | 登録する検定と検出力（→ `power-check.json`） |
| `mock52.py` | 送信内容の確認。模擬サーバーだけを使う（→ `mock-check.json`） |

実行：`python -E -s -B -X utf8 <ファイル>`。どれもモデルを呼ばない。`mock52.py` だけ Docker が要る。
