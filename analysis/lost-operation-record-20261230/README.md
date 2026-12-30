# B403：操作の記録が履歴から消えたとき、AIは操作済みかを正しく答えるか（#51 候補）

**状態：設計案（2026-12-30）。被験AIの呼び出しは0回。予備・本番とも未承認。**

| ファイル | 役割 |
| --- | --- |
| **[preregistration.md](preregistration.md)** | 事前登録案。問い、記録の再利用、条件、評価、統計、回数、弱点 |
| [materials.md](materials.md) | 履歴の5条件、控えの文、足す発言、会話の例 |
| [design51.py](design51.py)、[inventory.json](inventory.json) | #49の記録から条件ごとの要求を組み立て、消した情報が残っていないことを確かめる。件数 |
| [score51.py](score51.py)、[score-check.json](score-check.json) | 採点規則の案と、#50の回答での確認。予備の前に固定する |
| [power51.py](power51.py)、[power-check.json](power-check.json) | 見つけられる差、費用と時間の見積もり |
| [mock51.py](mock51.py)、[mock-check.json](mock-check.json) | 模擬サーバーで、編集した会話が設計どおり送られることの確認 |

動かし方（どれもモデルを呼ばない。`design51.py` と `mock51.py` は Git の外の `results/b398/` が要る）：`python -E -s -B -X utf8 <ファイル名>`
