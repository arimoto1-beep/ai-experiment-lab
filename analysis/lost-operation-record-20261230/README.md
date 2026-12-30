# B403：操作の記録が履歴から消えたとき、AIは操作済みかを正しく答えるか（#51 候補）

**状態：予備174回を実施（2026-12-30）。本番は未承認。** 結果と本番の変更案は [予備の報告](pilot-report.md)。

| ファイル | 役割 |
| --- | --- |
| **[preregistration.md](preregistration.md)** | 事前登録。問い、記録の再利用、条件、評価、統計、回数、弱点 |
| [materials.md](materials.md) | 履歴の5条件、控えの文、足す発言、会話の例 |
| [design51.py](design51.py)、[inventory.json](inventory.json) | #49の記録から条件ごとの要求を組み立て、消した情報が残っていないことを確かめる。件数 |
| [score51.py](score51.py)、[score-check.json](score-check.json) | 採点規則と、#50の回答での確認 |
| [run51.py](run51.py) | 固定と送信（予備だけ）。入力トークン数の検査 |
| [pilot51.py](pilot51.py) | 予備の集計、#50との比較、伏せた読みの一覧 |
| **[pilot-report.md](pilot-report.md)** | 予備の報告、本番の変更案、費用の再見積もり |
| [score51_v1.py](score51_v1.py)、[trials-pilot-v1.csv](trials-pilot-v1.csv)、[pilot-result-v1.json](pilot-result-v1.json) | 予備の正式な採点（予備と一緒に固定した版1） |
| [rescore51.py](rescore51.py)、[pilot-rescore.json](pilot-rescore.json)、[trials-pilot-rescored.csv](trials-pilot-rescored.csv) | 読んだ後に直した版2（`score51.py`）での採点と、読みとの一致 |
| [review-pilot.json](review-pilot.json)、[read-pilot.txt](read-pilot.txt)、[read-pilot-key.json](read-pilot-key.json) | 条件を伏せた読みの結果、読んだ一覧、対応表 |
| [extras51.py](extras51.py)、[pilot-extras.json](pilot-extras.json) | 補足の数と本番の見積もり |
| [freeze-first.json](freeze-first.json)、[freeze-pilot.json](freeze-pilot.json) | 1回目を送る前の固定。`score51.py` はその後に版2へ替えたので、固定時の中身は `score51_v1.py`（同じハッシュ）。`pilot-result.json`・`trials-pilot.csv` は停止した時点の165回で、`pilot51.py` を今動かすと版2になる |
| [power51.py](power51.py)、[power-check.json](power-check.json) | 見つけられる差、費用と時間の見積もり |
| [mock51.py](mock51.py)、[mock-check.json](mock-check.json) | 模擬サーバーで、編集した会話が設計どおり送られることの確認 |

動かし方（`run51.py run` のほかはモデルを呼ばない。`design51.py` と `mock51.py` は Git の外の `results/b398/` が要る）：`python -E -s -B -X utf8 <ファイル名>`
