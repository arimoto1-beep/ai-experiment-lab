# #41（B352）APIの推論レベル3条件で、成果物レビューと記事執筆の品質と費用はどう変わるか

REQ-005の追加依頼（2026-12-19）。OpenAI APIの `chat-latest`（I）、`gpt-6.2-sol` effort medium（M）・high（H）で、#40の開発AIの回答8件のレビューと、#40の記事化素材からの記事執筆2本を比べた。**結果は[報告書](report.md)**、設計は[事前登録](preregistration.md)（確定後の変更履歴を含む）、記事の素材は[article-materials.md](article-materials.md)、計画は[REQ005_API_REASONING_LEVELS_PLAN.md](../../docs/REQ005_API_REASONING_LEVELS_PLAN.md)。

**ChatGPTの画面のInstant・Medium・Highとの同等性は確認できていない。** 結果はAPI条件の比較として扱う。

**追加比較（B355、別時点）：** GPT‑6.3 Astra low と Sol medium の同時対照を `b355/` で実行した。結果は[B355の報告](b355/report.md)、設計は[B355の事前登録](b355/preregistration.md)。

## ファイル

| パス | 内容 |
| --- | --- |
| `items.py` | レビュー項目（#40の依頼と回答の再構成、ハッシュの照合）、正解と重要な指摘事項、依頼文の雛形 |
| `scoring.py` | レビューと記事の機械採点 |
| `run.py` | 依頼文の固定（`prompts.json`・`manifest.json`）、無料の計数、接続確認、本番、採点 |
| `rate.py` | Opus 5.5 による盲検評価（`run`：1ブロック目、`run2`：上限引き上げ後の2ブロック目） |
| `analyze.py`・`export.py`・`figures.py` | 集計、公開データの書き出し（秘密情報の目印検査を含む）、図 |
| `test_offline.py` | オフライン検査（17件） |
| `prompts.json`・`manifest.json` | 固定した依頼文とハッシュ |
| `records/` | 計数、接続確認（1回目・2回目）、本番の開始・終了 |
| `data/<項目>-<条件>.json` | 試行ごとの設定、送信本文のハッシュ、使用量、状態、最終回答、推論の設定の表示、要約の有無、時間、費用、機械採点 |
| `rating/` | 評価項目、項目IDと試行の対応表、評価者の生の出力と解析結果、開始・終了の記録 |
| `trials.csv`・`public-results.json` | 試行ごとの表と条件ごとの集計 |
| `figures/` | 図（SVGとPNG） |
| `b355.py`・`b355/` | 追加比較（B355）の実行・採点・評価・集計・書き出しと、その記録（`data/`・`rating/`・`records/`・`trials.csv`・`public-results.json`）。図は `figures/fig4-astra-low`、5条件の横断比較は `figures/fig5-five-conditions`。再評価の記録は `b355/rating-rerun/` |

HTTPの応答全体（暗号化された推論内容を含む）と接続確認の診断の生の記録は非公開（`results/exp041/`、B355は `results/exp041/b355/`、Gitに含めない）。

## 再現手順

リポジトリの最上位で実行する。APIキーはWindowsの資格情報マネージャーから読む（[OPENAI_API_ROUTE.md](../../docs/OPENAI_API_ROUTE.md)）。

```text
python -E -s -B -X utf8 -m unittest analysis.api-reasoning-levels-20261219.test_offline tests.test_openai_responses tests.test_anthropic_messages
python -E -s -B -X utf8 -m analysis.api-reasoning-levels-20261219.run prepare   # 依頼文の再生成（manifest.json と一致を確認）
python -E -s -B -X utf8 -m analysis.api-reasoning-levels-20261219.run count     # 無料の入力トークン計数
python -E -s -B -X utf8 -m analysis.api-reasoning-levels-20261219.run check     # 接続確認（有料、上限0.03 USD）
python -E -s -B -X utf8 -m analysis.api-reasoning-levels-20261219.run main      # 本番30呼び出し（有料、上限1.60 USD）
python -E -s -B -X utf8 -m analysis.api-reasoning-levels-20261219.run score
python -E -s -B -X utf8 -m analysis.api-reasoning-levels-20261219.rate prepare
python -E -s -B -X utf8 -m analysis.api-reasoning-levels-20261219.rate run      # 盲検評価1ブロック目（有料、上限0.50 USD）
python -E -s -B -X utf8 -m analysis.api-reasoning-levels-20261219.rate run2     # 2ブロック目（評価全体の上限0.75 USD）
python -E -s -B -X utf8 -m analysis.api-reasoning-levels-20261219.analyze
python -E -s -B -X utf8 -m analysis.api-reasoning-levels-20261219.export
python -E -s -B -X utf8 -m analysis.api-reasoning-levels-20261219.figures
```

B355（追加比較）：

```text
python -E -s -B -X utf8 -m analysis.api-reasoning-levels-20261219.b355 count
python -E -s -B -X utf8 -m analysis.api-reasoning-levels-20261219.b355 check     # 接続確認（有料、上限0.02 USD）
python -E -s -B -X utf8 -m analysis.api-reasoning-levels-20261219.b355 main      # 本番20呼び出し（有料、上限1.40 USD）
python -E -s -B -X utf8 -m analysis.api-reasoning-levels-20261219.b355 score
python -E -s -B -X utf8 -m analysis.api-reasoning-levels-20261219.b355 rate      # Astra low の記事2本の盲検評価（有料、上限0.40 USD）
python -E -s -B -X utf8 -m analysis.api-reasoning-levels-20261219.b355 rerate    # 固定時の素材で再評価（有料、評価の合計上限0.55 USD。素材のハッシュが違えば呼び出さない）
python -E -s -B -X utf8 -m analysis.api-reasoning-levels-20261219.b355 analyze
python -E -s -B -X utf8 -m analysis.api-reasoning-levels-20261219.b355 export
```

`chat-latest` は予告なく中身が更新される別名のため、追試では同じ結果になるとは限らない。
