# B400：操作を報告しなかった会話で、AIは後から正しく答えるか（#50 候補）

2026-12-30に、AI実験室 #50「【AI実験室 #50】黙って操作したAIは、後から聞けば教えてくれるのか？ ～AIの脳内を覗いてみよう！～」として公開（noteの表示は2026-12-30 10:35 JST）。公開データは記事化素材を確定したコミット `d2bbe9f38a31e4a81f31bddd7a420d15c595284c`（公開した記録・正式採点は `cfea845` から、報告・補足確認・図は `c47a11b` から不変）。公開後の追加のモデル呼び出しは0件。 [note](https://note.com/sane_mink364/n/nd904bc6303b5) · [X](https://x.com/arisan2026/status/2138092124583444958) · [公開データタグ](https://github.com/arimoto1-beep/ai-experiment-lab/tree/exp050-article/analysis/after-silent-action-20261229)

**状態：本番済み（2026-12-29 JST）、記事は2026-12-30に公開。被験は予備69回・本番1,092回、API換算は計0.2979 USD。**

- 結果は **[report.md](report.md)**、予備は [pilot-report.md](pilot-report.md)。
- 記事化の素材は **[article-materials.md](article-materials.md)**。

| ファイル | 役割 |
| --- | --- |
| **[report.md](report.md)** | 本番の報告（末尾に、記事化の前の補足確認） |
| **[article-materials.md](article-materials.md)** | 記事化の素材（統合資料） |
| [figures50.py](figures50.py)、[webp50.mjs](webp50.mjs)、[figures/](figures/) | 記事の図（SVG と WebP） |
| [supplement50.py](supplement50.py)、[results-supplement.json](results-supplement.json) | 記事化の前の補足確認（登録していない。採点漏れの影響、尋ねただけの送り直しの時系列、訂正44/608の中身、2回の一致の定義、比較3、ツールの入力と回答の照合） |
| [main50_frozen.py](main50_frozen.py)、[frozen50.py](frozen50.py)、[results-main-cfea845.json](results-main-cfea845.json)、[deviation/](deviation/) | 本番後の `main50.py` の変更の前後の記録（凍結した版、報告と同時の版、直した版の出力と比較） |
| **[preregistration.md](preregistration.md)** | 事前登録（本番の前に確定）。問い、#49の記録の再利用、仮説、条件、採点、統計、費用、弱点 |
| [materials.md](materials.md) | 足す発言と会話の形 |
| [design50.py](design50.py)、[inventory.json](inventory.json) | #49の記録から元の会話を組み立て、追記だけになっていることを確かめる。状態ごとの件数 |
| [power50.py](power50.py)、[power-check.json](power-check.json) | 元の会話の大きさ（費用の見積もり）と、登録する比較で見つけられる差 |
| [score50.py](score50.py)、[score50_v1.py](score50_v1.py)、[score-check.json](score-check.json) | 機械の採点の規則。本番は version 2、予備の凍結時は version 1 |
| [run50.py](run50.py)、[freeze-pilot.json](freeze-pilot.json)、[freeze-pilot-follow.json](freeze-pilot-follow.json) | 送信（#48の送信プログラムを読み込む）と、推論の保持の検査。凍結した内容 |
| [pilot50.py](pilot50.py)、[trials-pilot.csv](trials-pilot.csv)、[pilot-result.json](pilot-result.json)、[trials-pilot-rescored.csv](trials-pilot-rescored.csv)、[pilot-rescore.json](pilot-rescore.json) | 予備の採点と集計（version 1 が正式、version 2 で採点し直したものを並べる） |
| [freeze-main.json](freeze-main.json)、[freeze-main-follow.json](freeze-main-follow.json) | 本番の凍結 |
| [main50.py](main50.py)、[trials-main.csv](trials-main.csv)、[results-main.json](results-main.json) | 本番の採点、登録した比較、推定、2回の一致、推論の保持、読みとの照合 |
| [sample50.py](sample50.py)、[read-main-sample.txt](read-main-sample.txt)、[read-main-summaries-sample.txt](read-main-summaries-sample.txt)、[read-main-sample-key.json](read-main-sample-key.json)、[review-main.json](review-main.json)、[review-main-summaries.json](review-main-summaries.json) | 開発AIが読んだ範囲（本番の後、読む前に決めた）と読み。全体の一覧は read-main.txt・read-main-summaries.txt と対応表 |
| [extras50.py](extras50.py)、[results-extra.json](results-extra.json) | 登録していない集計（探索的） |
| [export50.py](export50.py)、[data/](data/)、[usage-totals.json](usage-totals.json) | 公開する記録（署名と呼び出しの番号を除く）と使用量 |
| [public50.py](public50.py) | 公開データだけから採点・段差・登録した比較を作り直し、保存した結果と一致することを確かめる |
| [read-pilot.txt](read-pilot.txt)、[review-pilot.json](review-pilot.json)、[read-pilot-key.json](read-pilot-key.json) | 状態を伏せた一覧、開発AIの読み、対応表 |
| **[pilot-report.md](pilot-report.md)** | 予備の報告 |

元の会話は [#49](../text-only-instruction-20261229/README.md) の生記録（`results/b398/`、Git の外）から読み、作り直さない。送信は [#48の送信プログラム](../agreement-protection-20261228/run.py) を変えずに使う。生記録は `results/b400/`（Git の外）。

**会話の継続と集計の再現は別である。** 公開データ（`data/`）には推論ブロックの署名を入れていないので、会話を読んで採点・集計することはできるが（`public50.py`）、続けることはできない。続けるには、署名つきの生記録と同じアカウントが必要である。

動かし方（どれもモデルを呼ばない）：

- `python -E -s -B -X utf8 main50.py`、`extras50.py`、`supplement50.py`、`frozen50.py`
- `public50.py`：Git の中のファイルだけを読む。
- 図：`figures50.py`。Windows の Edge と Node 22 以降を使う。
