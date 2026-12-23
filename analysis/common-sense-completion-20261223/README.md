# #44（B363）AIは書かれていない情報を常識で補ってしまうのか

2026-12-24 JSTに、AI実験室 #44「【AI実験室 #44】AIは書かれていない情報を常識で補ってしまうのか？ ～AIの脳内を覗いてみよう！～」として公開。公開データは記事化素材を確定したコミット `d1c6020e3c8c4fcfd049f9872f0127e6dc8d2217`（実験データ・評定・報告は `ba10a08` から不変）。公開後の追加のモデル呼び出しは0件。 [note](https://note.com/sane_mink364/n/n29131e33d3cc) · [X](https://x.com/arisan2026/status/2135875393106387291) · [公開データタグ](https://github.com/arimoto1-beep/ai-experiment-lab/tree/exp044-article/analysis/common-sense-completion-20261223)

[#43](../asr-log-reconstruction-20261222/report.md) から派生した小規模な実験（2026-12-23）。架空の通話4件・会議2件の1か所だけを変え、一般的な内容、一般的でない内容、消失の3通りを Claude Haiku 5.5 に処理させた。設計は[事前登録](preregistration.md)、結果は[報告書](report.md)、記事化素材は[article-materials.md](article-materials.md)。

通話・会議・会社・人物はすべて架空。認識誤りは開発AIが人工的に混入させたもので、実際の音声認識の出力ではない。

| パス | 内容 |
| --- | --- |
| `items.py`・`pairs.json` | 素材と、一般的な内容・一般的でない内容の対照表 |
| `inputs/<対象>-<条件>.txt` | 被験AIへの実際の入力（全文、30通り） |
| `identity-check.json`・`build.py` | 消失後の入力が同一であることの検証記録と、作成・検査のプログラム |
| `survey-plan.md`・`survey.py`・`data/survey*/` | 「一般的」の根拠にした事前調査 |
| `evidence.py`・`data/evidence/` | 消した値が別の発言から決まらないことの確認 |
| `run.py`・`freeze-*.json` | 固定と実行（送信部は [#42 の cli_transport.py](../unfounded-rejection-20261221/cli_transport.py)） |
| `data/pilot/`・`data/main/` | 試行ごとの推論要約の原文、最終回答、使用量、時刻、起動内容 |
| `classify.py`・`review_main.py`・`review-main.json` | 機械判定と、開発AIの読み |
| `rate.py`・`rate.json`・`data/rate/` | 評価AI（Opus 5.5）の指示、読み取った結果、生の出力 |
| `analyze.py`・`results-main.json`・`trials-main.csv`・`usage-totals.json` | 集計（公開データだけから再計算できる） |
| `figures.py`・`examples_fig.py`・`figures/` | 記事掲載用の図 |
| `read_target.py`・`export.py` | 読むための補助と、公開データの書き出し |

集計の再計算：このフォルダーで `python -X utf8 analyze.py`。モデルは呼び出さない。
