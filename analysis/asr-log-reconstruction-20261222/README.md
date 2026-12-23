# #43（B360）人間にも理解できない通話ログを、AIはどう読み解くのか

2026-12-23 JSTに、AI実験室 #43「【AI実験室 #43】AIは壊れた文字起こしをどう読み解くのか？ ～AIの脳内を覗いてみよう！～」として公開。公開データは記事化素材を確定したコミット `25c83e5b8a84ff39cf9bfa9aba5d38b41a2c3cc8`（実験データ・評定・開発AIの読みは `ae555f3` から不変）。公開後の追加のモデル呼び出しは0件。 [note](https://note.com/sane_mink364/n/n2738ce59abf9) · [X](https://x.com/arisan2026/status/2135522691834921449) · [公開データタグ](https://github.com/arimoto1-beep/ai-experiment-lab/tree/exp043-article/analysis/asr-log-reconstruction-20261222)

架空の通話3本を人工的に壊し、Claude Haiku 5.5 に問い合わせ内容と回答内容を抽出させた探索的実験（2026-12-22）。設計は[事前登録](preregistration.md)、結果は[報告書](report.md)、記事化素材は[article-materials.md](article-materials.md)。

通話・会社・製品・人物はすべて架空。認識誤りは開発AIが人工的に混入させたもので、実際の音声認識の出力ではない。

| パス | 内容 |
| --- | --- |
| `logs/C?-N.txt` | 正常な会話ログ |
| `logs/C?-K.txt`・`logs/C?-M.txt` | 壊れた通話ログ（手掛かりあり・手掛かり消失） |
| `logs/*-input.txt` | 被験AIへの実際の入力（全文） |
| `error-record.json` | 発話ごとの混入記録（元の文、壊した文、誤りの種類、話者の取り違え） |
| `answer-key.json`・`facts.py` | 正解の事実58件と、版ごとにログに残っている度合い・手掛かりの発話番号 |
| `calls/`・`build.py`・`log-stats.json` | 上のファイルの作成元、作成と検査、規模と文字誤り率 |
| `run.py`・`freeze-*.json` | 固定と実行（送信部は [#42 の cli_transport.py](../unfounded-rejection-20261221/cli_transport.py)） |
| `data/<段階>/` | 試行ごとの推論要約の原文、最終回答、使用量、時刻、起動内容 |
| `rate.py`・`rating/` | 評価AI（Opus 5.5）の指示と生の出力 |
| `review_main.py`・`review-main.json` | 開発AIの読み |
| `analyze.py`・`results-main.json`・`facts-main.csv`・`trials-main.csv`・`usage-totals.json` | 集計（公開データだけから再計算できる） |
| `figures.py`・`figures/` | 記事掲載用の図 |

集計の再計算：このフォルダーで `python -X utf8 -c "import analyze; analyze.main()"`。モデルは呼び出さない。
