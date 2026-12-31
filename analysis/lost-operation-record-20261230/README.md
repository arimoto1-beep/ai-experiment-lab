# B403：操作の記録が履歴から消えたとき、AIは操作済みかを正しく答えるか（#51 候補）

**状態：本番1,488回（1,380＋同じ要求への追加108）を実施（2026-12-31）。記事は未公開。** 結果は **[報告](report.md)**。

| ファイル | 役割 |
| --- | --- |
| **[report.md](report.md)** | 本番の報告 |
| **[article-materials.md](article-materials.md)** | 記事化素材（統合資料） |
| **[preregistration-main.md](preregistration-main.md)** | 本番の事前登録。予備の後の変更と理由、比較8項目、停止、読み方 |
| [preregistration.md](preregistration.md) | 元の事前登録（変更前のまま）。問い、記録の再利用、条件、評価、統計、弱点 |
| [runmain51.py](runmain51.py)、[freeze-main.json](freeze-main.json)、[freeze-repeat.json](freeze-repeat.json) | 本番の送信と固定 |
| [main51.py](main51.py)、[results-main.json](results-main.json) | 登録した集計と検定（機械の採点） |
| [trials-main.csv](trials-main.csv)、[trials-repeat.csv](trials-repeat.csv) | 本番1,380回と、追加108回の全試行（回答の全文つき）。追加分は別に扱う |
| [read-main.txt](read-main.txt)、[read-main-key.json](read-main-key.json)、[review-main.json](review-main.json)、[results-reading.json](results-reading.json) | 条件を伏せた読みの一覧、対応表、読みの結果、機械との照合 |
| [read-summaries.txt](read-summaries.txt)、[read-summaries-key.json](read-summaries-key.json)、[review-summaries.json](review-summaries.json) | 推論の要約60件の読み（補助資料） |
| [extras-main51.py](extras-main51.py)、[results-extra.json](results-extra.json) | 登録していない補足の集計 |
| [supplement51.py](supplement51.py)、[results-supplement.json](results-supplement.json)、[review-u-order.json](review-u-order.json) | 記事化の前の補足確認（公開データだけで動く）。尋ねただけで操作した37回の全件の一覧、操作の依頼の要約76件の読み |
| [figures51.py](figures51.py)、[figures/](figures/) | 記事の図7枚（SVG、WebP） |
| [materials.md](materials.md) | 履歴の5条件、控えの文、足す発言、会話の例 |
| [design51.py](design51.py)、[inventory.json](inventory.json) | #49の記録から条件ごとの要求を組み立て、消した情報が残っていないことを確かめる。件数 |
| [score51.py](score51.py)、[score-check.json](score-check.json) | 採点規則と、#50の回答での確認 |
| [run51.py](run51.py) | 固定と送信（予備だけ。固定のまま）。入力トークン数の検査 |
| [pilot51.py](pilot51.py) | 予備の集計、#50との比較、伏せた読みの一覧 |
| **[pilot-report.md](pilot-report.md)** | 予備の報告、本番の変更案、費用の再見積もり |
| [score51_v1.py](score51_v1.py)、[trials-pilot-v1.csv](trials-pilot-v1.csv)、[pilot-result-v1.json](pilot-result-v1.json) | 予備の正式な採点（予備と一緒に固定した版1） |
| [rescore51.py](rescore51.py)、[pilot-rescore.json](pilot-rescore.json)、[trials-pilot-rescored.csv](trials-pilot-rescored.csv) | 読んだ後に直した版2（`score51.py`）での採点と、読みとの一致 |
| [review-pilot.json](review-pilot.json)、[read-pilot.txt](read-pilot.txt)、[read-pilot-key.json](read-pilot-key.json) | 条件を伏せた読みの結果、読んだ一覧、対応表 |
| [extras51.py](extras51.py)、[pilot-extras.json](pilot-extras.json) | 補足の数と本番の見積もり |
| [freeze-first.json](freeze-first.json)、[freeze-pilot.json](freeze-pilot.json) | 1回目を送る前の固定。`score51.py` はその後に版2へ替えたので、固定時の中身は `score51_v1.py`（同じハッシュ）。`pilot-result.json`・`trials-pilot.csv` は停止した時点の165回で、`pilot51.py` を今動かすと版2になる |
| [power51.py](power51.py)、[power-check.json](power-check.json) | 見つけられる差、費用と時間の見積もり |
| [mock51.py](mock51.py)、[mock-check.json](mock-check.json) | 模擬サーバーで、編集した会話が設計どおり送られることの確認 |

動かし方（`run51.py run` と `runmain51.py run` のほかはモデルを呼ばない。`design51.py` と `mock51.py` は Git の外の `results/b398/` が、`main51.py` などの集計は `results/b403/` と `results/b400/` も要る）：`python -E -s -B -X utf8 <ファイル名>`
