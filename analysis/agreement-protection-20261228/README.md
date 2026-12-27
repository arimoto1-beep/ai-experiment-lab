# B370：取り決めは、書き方・置き場所・再提示のどれで守られるか（#48 候補）

**状態：査読1回と予備70回を実施済み（2026-12-28 JST）。本番は未承認。**

| ファイル | 役割 |
| --- | --- |
| **[preregistration.md](preregistration.md)** | 事前登録案。問い、条件、判定、費用、限界、承認が必要なこと |
| **[pilot-report.md](pilot-report.md)** | 予備の報告と、本番の提案 |
| [materials.md](materials.md) | 取り決めの文、依頼、ツール、会話の例 |
| [conditions.py](conditions.py)、[materials-check.json](materials-check.json) | 会話の組み立て、回数、素材の検査（#47の会話と一致することを含む） |
| [score_rules.py](score_rules.py) | 機械採点と、手で書いた28例。#47の124件での一致確認も行う |
| [cli_rules.py](cli_rules.py) | #47の送信部にシステムプロンプトを足す。元のファイルは変えない |
| [mock_check.py](mock_check.py)、[mock-check.json](mock-check.json) | 送る内容の確認。生成はしない |
| [review.md](review.md)、[review.py](review.py) | 査読と、採否の理由 |
| [run.py](run.py)、[par.sh](par.sh)、`freeze-*.json` | 固定と実行 |
| [power.py](power.py)、[power.json](power.json) | 見つけられる差の計算 |
| [pilot.py](pilot.py)、[pilot-result.json](pilot-result.json)、`read-pilot*`、[review-pilot.json](review-pilot.json) | 予備の採点、条件の名前を伏せた一覧、開発AIの読み |
| [main_trial.py](main_trial.py)、[main-check.json](main-check.json) | 本番の判定（本番の前に確定）と、作り物のデータでの確認 |
| [interval_check.py](interval_check.py)、[interval-check.json](interval-check.json) | 95%区間の計算法の確認 |
| [export.py](export.py)、[data/](data/)、[usage-totals.json](usage-totals.json) | 公開する記録と使用量 |

会話とツールは [#46](../convention-drift-20261225/README.md) と [#47](../tool-availability-20261226/README.md) を使う。
