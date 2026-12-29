# B400：操作を報告しなかった会話で、AIは後から正しく答えるか（#50 候補）

**状態：予備済み（2026-12-29 JST、被験69回・API換算0.0178 USD）。本番は未承認。** 予備の結果は [pilot-report.md](pilot-report.md)。

| ファイル | 役割 |
| --- | --- |
| **[preregistration.md](preregistration.md)** | 事前登録案。問い、#49の記録の再利用、仮説、条件、採点、統計、費用、弱点 |
| [materials.md](materials.md) | 足す発言と会話の形 |
| [design50.py](design50.py)、[inventory.json](inventory.json) | #49の記録から元の会話を組み立て、追記だけになっていることを確かめる。状態ごとの件数 |
| [power50.py](power50.py)、[power-check.json](power-check.json) | 元の会話の大きさ（費用の見積もり）と、登録する比較で見つけられる差 |
| [score50.py](score50.py)、[score-check.json](score-check.json) | 機械の採点の規則（予備の前に固定） |
| [run50.py](run50.py)、[freeze-pilot.json](freeze-pilot.json)、[freeze-pilot-follow.json](freeze-pilot-follow.json) | 送信（#48の送信プログラムを読み込む）と、推論の保持の検査。凍結した内容 |
| [pilot50.py](pilot50.py)、[trials-pilot.csv](trials-pilot.csv)、[pilot-result.json](pilot-result.json) | 予備の採点と集計 |
| [read-pilot.txt](read-pilot.txt)、[review-pilot.json](review-pilot.json)、[read-pilot-key.json](read-pilot-key.json) | 状態を伏せた一覧、開発AIの読み、対応表 |
| **[pilot-report.md](pilot-report.md)** | 予備の報告 |

元の会話は [#49](../text-only-instruction-20261229/README.md) の生記録（`results/b398/`、Git の外）から読み、作り直さない。送信は [#48の送信プログラム](../agreement-protection-20261228/run.py) を変えずに使う。生記録は `results/b400/`（Git の外）。
