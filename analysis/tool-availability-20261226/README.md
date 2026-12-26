# B200：ツールがあるだけで、同じ依頼への応え方は変わるか（#47の候補）

**状態：設計の査読と予備は承認済み。本番は別途承認待ち（2026-12-26）。** 設計は[事前登録案](preregistration.md)、会話とツールの定義は [materials.md](materials.md)。前の実験は [#46](../convention-drift-20261225/README.md)。

| ファイル | 役割 |
| --- | --- |
| [tools.py](tools.py) | ツールの定義、固定の結果、新しい題材「お知らせ」、ツールが要る依頼 |
| [design.py](design.py)、[materials-check.json](materials-check.json) | 会話の組み立て、各段階の回数、素材の検査（#46の会話と一致することを含む） |
| [score_tools.py](score_tools.py) | 機械採点と、手で書いた回答例 |
| [cli_tools.py](cli_tools.py) | #42の送信部にツール定義を足す。#42のファイルは変えない |
| [mock_check.py](mock_check.py)、[mock-check.json](mock-check.json) | 送る内容の確認。生成はしない |
| [review.py](review.py)、[review.md](review.md) | 予備の前の査読（1回）と、対応の記録 |
| [run.py](run.py)、[par.sh](par.sh) | 固定と実行。予備全体の上限を、記録の合計で毎回確かめる |
| [pilot.py](pilot.py) | 予備の採点、読むための一覧、入力トークンの差 |
| [power.py](power.py)、[power.json](power.json) | 見つけられる差の模擬計算 |

確認：`python -E -s -B -X utf8 design.py`、`score_tools.py`、`mock_check.py`（Docker が要る）、`power.py`
