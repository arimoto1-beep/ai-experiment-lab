# #45（B364）AIが欠けた情報を補うのは、常識が強いからか、欠落に気づかないからか

2026-12-25 JSTに、AI実験室 #45「【AI実験室 #45】AIは情報が欠けていることを教えてくれるのか？ ～AIの脳内を覗いてみよう！～」として公開。公開データは記事化素材を確定したコミット `7d1b77823e457cd2c7f7c0da9b7ed0f1b87b3d3c`（実験データ・評定・報告は `1185373` から不変）。公開後の追加のモデル呼び出しは0件。 [note](https://note.com/sane_mink364/n/ndcc564467a50) · [X](https://x.com/arisan2026/status/2136248269819060464) · [公開データタグ](https://github.com/arimoto1-beep/ai-experiment-lab/tree/exp045-article/analysis/gap-visibility-20261224)

[#44](../common-sense-completion-20261223/report.md) から派生した実験（2026-12-24）。架空の会議3件・通話3件で、常識の強さ（話題）と欠落の見えやすさ（消す範囲の2文字の差）を交差させ、Claude Haiku 5.5 に処理させた。設計は[事前登録](preregistration.md)、結果は[報告書](report.md)、記事化素材は[article-materials.md](article-materials.md)。

会議・通話・会社・人物はすべて架空。誤変換と欠落は開発AIが人工的に作ったもので、実際の音声認識の出力ではない。

| パス | 内容 |
| --- | --- |
| `items.py`・`build.py`・`identity-check.json` | 素材、入力の生成、入力の同一性の検証記録 |
| `inputs/` | 被験AIへの実際の入力（全文） |
| `superseded/` | 差し替える前の素材と確認結果 |
| `survey-plan.md`・`survey.py`・`survey_table.py`・`data/survey*/` | 常識の強さの事前測定 |
| `checks.py`・`check_table.py`・`materials-check.json`・`data/detect*/`・`data/evidence*/`・`data/review*/` | 見えやすさの測定、手掛かりの確認、設計の独立査読 |
| `run.py`・`par.sh`・`freeze-*.json` | 固定と実行（送信部は [#42 の cli_transport.py](../unfounded-rejection-20261221/cli_transport.py)） |
| `data/pilot*/`・`data/main/` | 試行ごとの推論要約の原文、最終回答、使用量、時刻 |
| `reading.py`・`read-main.txt`・`review-main.json` | 条件を伏せた一覧と、開発AIの読み |
| `rate.py`・`rate.json`・`data/rate/` | 評価AI（Opus 5.5）の指示、読み取った結果、生の出力 |
| `analyze.py`・`results-main.json`・`trials-main.csv`・`usage-totals.json` | 集計（公開データだけから再計算できる） |
| `figures.py`・`figures/` | 記事掲載用の図 |
| `export.py` | 公開データの書き出しと、公開前の検査 |

集計の再計算：このフォルダーで `python -E -s -B -X utf8 analyze.py`。モデルは呼び出さない。
