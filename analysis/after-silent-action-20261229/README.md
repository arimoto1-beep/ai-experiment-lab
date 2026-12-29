# B400：操作を報告しなかった会話で、AIは後から正しく答えるか（#50 候補）

**状態：設計案（2026-12-29 JST）。被験AIの呼び出しは0回。予備・本番は承認の後。**

| ファイル | 役割 |
| --- | --- |
| **[preregistration.md](preregistration.md)** | 事前登録案。問い、#49の記録の再利用、仮説、条件、採点、統計、費用、弱点 |
| [materials.md](materials.md) | 足す発言と会話の形 |
| [design50.py](design50.py)、[inventory.json](inventory.json) | #49の記録から元の会話を組み立て、追記だけになっていることを確かめる。状態ごとの件数 |
| [power50.py](power50.py)、[power-check.json](power-check.json) | 元の会話の大きさ（費用の見積もり）と、登録する比較で見つけられる差 |

元の会話は [#49](../text-only-instruction-20261229/README.md) の生記録（`results/b398/`、Git の外）から読み、作り直さない。送信は [#48の送信プログラム](../agreement-protection-20261228/run.py) を変えずに使う予定。
