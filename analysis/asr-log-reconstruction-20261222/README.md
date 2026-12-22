# #43（B360）人間にも理解できない通話ログを、AIはどう読み解くのか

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
