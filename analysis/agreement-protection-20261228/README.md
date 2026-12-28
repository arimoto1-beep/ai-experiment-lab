# B370：取り決めは、書き方・置き場所・再提示のどれで守られるか（#48）

2026-12-29に、AI実験室 #48「【AI実験室 #48】AIとの約束は、何を、どこに書けば守られるのか？ ～AIの脳内を覗いてみよう！～」として公開（noteの表示は2026-12-28 19:57 JST）。公開データは記事化素材を確定したコミット `ca0a7139eb20f2f9cfa0e8e63e094848d1f14d20`（実験データ・採点・読み・報告は `4f50410` から不変）。公開後の追加のモデル呼び出しは0件。 [note](https://note.com/sane_mink364/n/nd080dc17bd1f) · [X](https://x.com/arisan2026/status/2137511028481249625) · [公開データタグ](https://github.com/arimoto1-beep/ai-experiment-lab/tree/exp048-article/analysis/agreement-protection-20261228)

**状態：本番288回まで実施済み（2026-12-28 JST）、記事は2026-12-29に公開。結果は [report.md](report.md)。**

| ファイル | 役割 |
| --- | --- |
| **[report.md](report.md)** | 本番の報告 |
| **[article-materials.md](article-materials.md)** | 記事化素材（1ファイルの統合資料） |
| [figures.py](figures.py)、[figures/](figures/) | 記事用のグラフ4枚（PNG・SVG） |
| **[preregistration.md](preregistration.md)** | 事前登録（本番の前に固定）。問い、条件、判定、費用、限界、承認が必要なこと |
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
| [results-main.json](results-main.json)、[trials-main.csv](trials-main.csv) | 本番の集計と、全回の一覧 |
| [main_lists.py](main_lists.py)、`read-main*`、`read-summaries*`、[review-main.json](review-main.json)、[review-summaries.json](review-summaries.json)、[review-main-result.json](review-main-result.json) | 開発AIが読んだ一覧、読みの記録、機械との照合、曖昧な事例 |
| [interval_check.py](interval_check.py)、[interval-check.json](interval-check.json) | 95%区間の計算法の確認 |
| [export.py](export.py)、[data/](data/)、[usage-totals.json](usage-totals.json) | 公開する記録と使用量 |

会話とツールは [#46](../convention-drift-20261225/README.md) と [#47](../tool-availability-20261226/README.md) を使う。
