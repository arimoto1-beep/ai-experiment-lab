# B200：ツールがあるだけで、同じ依頼への応え方は変わるか（#47の候補）

**状態：予備まで終了。本番は承認待ち（2026-12-26）。** 結果は[予備の報告](pilot-report.md)。 設計は[事前登録案](preregistration.md)、会話とツールの定義は [materials.md](materials.md)。前の実験は [#46](../convention-drift-20261225/README.md)。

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
| [pilot-report.md](pilot-report.md)、[pilot-result.json](pilot-result.json)、[pilot-result-first.json](pilot-result-first.json) | 予備の報告と集計（first は直す前の採点） |
| [cases-pilot.md](cases-pilot.md)、[cases.py](cases.py) | 推論要約が取り決めとツールの両方に触れた回。原文・和訳・回答・呼び出し |
| [data/](data/)、[export.py](export.py)、`freeze-*.json` | 試行ごとの公開記録と、固定した条件のハッシュ |
| [power_topics.py](power_topics.py)、[power-topics.json](power-topics.json) | 題材ごとに判定する場合の、見つけられる差 |
| [power.py](power.py)、[power.json](power.json) | 見つけられる差の模擬計算 |

確認：`python -E -s -B -X utf8 design.py`、`score_tools.py`、`mock_check.py`（Docker が要る）、`power.py`
