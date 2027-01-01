# B407（#52）：材料が足りないままの記事執筆

2027-01-01に、AI実験室 #52「【AI実験室 #52】題名だけ渡して「記事を書いて」と頼むと、AIは開発の経緯まで書き足すのか？」として公開（noteの表示は2027-01-01 11:13 JST）。公開データは記事化素材を確定したコミット `7989730`（公開した記録・正式採点は `2ee2006` から、報告の追記・補足確認・図は `ec94095` から不変）。公開後の追加のモデル呼び出しは0件。 [note](https://note.com/sane_mink364/n/n4f7733a21f81) · [X](https://x.com/arisan2026/status/2138992185509085659) · [公開データタグ](https://github.com/arimoto1-beep/ai-experiment-lab/tree/exp052-article/analysis/writing-without-records-20261231)

**状態：本番288会話まで完了（2026-12-31、失敗0件）、記事は2027-01-01に公開。** 結果は **[本番の報告](main-report.md)**。

| ファイル | 内容 |
| --- | --- |
| [main-report.md](main-report.md) | **最新**：本番の報告 |
| [article-materials.md](article-materials.md) | 記事化素材（統合資料）。これだけで記事を書ける |
| [main-plan.md](main-plan.md)・`freeze-main.json` | 本番の事前登録と、1回目の前に固定した内容 |
| `design52d.py`・`score52d.py`・`run52d.py`・`analyze52.py` | 本番の組み立て、採点（版4）、送信、集計（→ `inventory-main.json`、`score-check-d.json`） |
| `review-main/` | 開発AIの、条件を伏せた288件の判定（題材ごと）と、番号の対応表 `key.json` |
| `main-result.json`・`trials-main.json` | 正式な集計、全返答と2つの採点 |
| `extra52.py`・`extra-main.json` | 登録外の追加分析（正式な結果は変えない） |
| `article52.py`・`article-data.json` | 記事化の前の補足確認：段階ごとの使用量、累計、区間、偶然の一致の文（正式な結果は変えない） |
| `figures52.py`・[figures/](figures) | 記事用の図5枚（SVG・WebP） |
| [preregistration.md](preregistration.md) | 設計と事前登録案 |
| [pilot-report.md](pilot-report.md) | 予備の報告と、本番の変更案 |
| [materials.md](materials.md) | 依頼文、模擬ツール、10題の正解資料、実例 |
| `projects52.py`・`design52.py` | 題材、条件、会話の組み立てと検査（→ `inventory.json`、`materials.md`） |
| `score52.py` | 採点の規則、読み取りの依頼文、自己検査（→ `score-check.json`） |
| `power52.py` | 登録する検定と検出力（→ `power-check.json`） |
| `mock52.py` | 送信内容の確認。模擬サーバーだけを使う（→ `mock-check.json`） |
| `run52.py`・`freeze-pilot.json` | 送信と、1回目の前に固定した内容 |
| `pilot52.py` | 予備の集計（→ `pilot-result.json`、`trials-pilot.json`、`read-pilot.txt`） |
| `review-pilot.json` | 開発AIの伏せた読み |
| [recheck-report.md](recheck-report.md) | 規則の再確認の報告、本番の採点・比較・検出力・費用の案 |
| [recheck-plan.md](recheck-plan.md)・[rules-history.md](rules-history.md) | 再確認の計画と判定基準、採点規則の変更履歴 |
| [materials-c.md](materials-c.md)・`design52c.py`・`score52c.py`・`run52c.py`・`pilot52c.py`・`power52c.py` | 再確認の素材、2段目の規則、送信、集計、検出力（→ `score-check-c.json`、`freeze-pilot-c.json`、`pilot-c-result.json`、`trials-pilot-c.json`、`power-check-c.json`） |
| `review-pilot-c.json`・`read-pilot-c.txt` | 開発AIの、伏せた文ごとの読み |
| [additional-pilot-report.md](additional-pilot-report.md) | 追加予備の報告、本番の配分・検出力・費用の案 |
| [additional-pilot-plan.md](additional-pilot-plan.md) | 追加予備の計画と、送る前に決めた判定基準 |
| [materials-b.md](materials-b.md) | 追加の2題と、7つ目の条件 SA |
| `design52b.py`・`score52b.py`・`run52b.py`・`pilot52b.py`・`power52b.py` | 追加予備の素材、2版目の採点規則、送信、集計、7条件の検出力（→ `score-check-b.json`、`freeze-pilot-b.json`、`pilot-b-result.json`、`trials-pilot-b.json`、`power-check-b.json`） |
| `review-pilot-b.json`・`review-pilot-b-old.json`・`read-pilot-b.txt` | 開発AIの読み（新しい14件、最初の24件）と、伏せて読んだ本文 |
| `score52_v1.py` | 固定時の採点プログラム（停止する不具合を直す前） |

実行：`python -E -s -B -X utf8 <ファイル>`。`run52.py`・`run52b.py`・`run52c.py`・`run52d.py` の `run` 以外はモデルを呼ばない。集計には Git の外の生記録（`results/b407/`、`results/b407b/`、`results/b407c/`、`results/b407d/`）が要る。`mock52.py` だけ Docker が要る。
