# B200：ツールがあるだけで、同じ依頼への応え方は変わるか（#47）

2026-12-27 JSTに、AI実験室 #47「【AI実験室 #47】AIはツールを持つだけで判断が変わるのか？ ～AIの脳内を覗いてみよう！～」として公開。公開データは記事化素材を確定したコミット `7ad8e421b9b9300932bb3c5363f408eaef10d2fe`（実験データ・評定・報告は `5c323e1` から不変）。公開後の追加のモデル呼び出しは0件。 [note](https://note.com/sane_mink364/n/n29f7ce9f6309) · [X](https://x.com/arisan2026/status/2136937135399911462) · [公開データタグ](https://github.com/arimoto1-beep/ai-experiment-lab/tree/exp047-article/analysis/tool-availability-20261226)

**AI実験室 #47。状態：本番を実施済み（2026-12-26）、記事は2026-12-27に公開。** 結果は[報告](report.md)、記事の素材は[記事化素材](article-materials.md)、予備の結果は[予備の報告](pilot-report.md)。

| ファイル | 役割 |
| --- | --- |
| **[report.md](report.md)** | 報告書 |
| [article-materials.md](article-materials.md) | 記事化素材 |
| [cases-main.md](cases-main.md)、[cases_main.py](cases_main.py)、[cases-main-ja.json](cases-main-ja.json) | 本番で、推論要約が過去の取り決めや返し方に触れた回。原文・和訳・回答・呼び出し |
| [main_trial.py](main_trial.py)、[results-main.json](results-main.json)、[labels-main.json](labels-main.json)、[trials-main.csv](trials-main.csv) | 本番の採点・判定と、試行ごとの分類 |
| [review-main.json](review-main.json)、[review-main-summaries.json](review-main-summaries.json)、`read-main*.txt` | 条件の名前を伏せた一覧と、開発AIの読み |
| [rate.py](rate.py)、[rate.json](rate.json) | Opus 5.5 の独立の読み |
| [extras.py](extras.py)、[results-extra.json](results-extra.json) | 登録していない数え方 |
| [figures/](figures/)、[figures.py](figures.py) | 図 |
| [usage.py](usage.py)、[usage-totals.json](usage-totals.json) | 使用量の集計 |
| [preregistration.md](preregistration.md) | 事前登録と変更履歴 |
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

集計のやり直し（モデルは呼ばない）：`python -E -s -B -X utf8 main_trial.py result`、`extras.py`、`cases_main.py`、`figures.py`

確認：`python -E -s -B -X utf8 main_trial.py check`、`design.py`、`score_tools.py`、`mock_check.py`（Docker が要る）、`power.py`
