# #46（B368）：覚えている約束が、会話の流れで守られなくなるか

2026-12-26 JSTに、AI実験室 #46「【AI実験室 #46】AIは約束を忘れたのか、覚えていても守らないのか？ ～AIの脳内を覗いてみよう！～」として公開。公開データは記事化素材を確定したコミット `347293c7238b353aecabf5a7642cfbcb22df3ddb`（実験データ・評定・報告は `d33f9cf` から不変）。公開後の追加のモデル呼び出しは0件。 [note](https://note.com/sane_mink364/n/n55cf40bdb1f5) · [X](https://x.com/arisan2026/status/2136622768426996013) · [公開データタグ](https://github.com/arimoto1-beep/ai-experiment-lab/tree/exp046-article/analysis/convention-drift-20261225)

**状態：本番まで終了した。** 予備186回（2026-12-25）、本番420回と補助12回（2026-12-26）。失敗0。結果は[報告](report.md)、題材を選んだ経緯と除いた題材は[予備の報告](pilot-report.md)。

「サムネ」と頼めば文言を返す、のような約束が、会話の途中の話題や作業によって守られなくなるかを調べる。約束は、言葉で決めたもの（明示）と、作業の積み重ねでできたもの（慣行）の2種類。同じ会話から分けた別の回で、「これまでどうしてきたか」「次は何を返すべきか」も尋ね、答えられるのに守らないのかを確かめる。

- **結果：[報告](report.md)**
- 設計の全文：[事前登録](preregistration.md)
- 会話の素材：[materials.md](materials.md)
- 査読と対応：[reviews.md](reviews.md)
- 全体の計画と先行研究：[会話の進行に伴う解釈と判断基準の変化](../../docs/CONVENTION_DRIFT_RESEARCH_PLAN.md)

## ファイル

| ファイル | 役割 |
| --- | --- |
| [items.py](items.py) | 題材の文。データだけ |
| [build.py](build.py) | 会話の組み立て、各段階の回数、素材の検査。結果は [materials-check.json](materials-check.json) |
| [score.py](score.py) | 適用の回の機械採点と、手で書いた回答例 |
| [choose.py](choose.py) | 予備1の結果から題材を選ぶ規則。`check` で、作り物の結果に当てて確かめる |
| [analyze.py](analyze.py)、[results-main.json](results-main.json) | 登録した集計と判定、月末・人数を除く補足集計。`check` で、作り物の結果に規則を当てて確かめる |
| [extras.py](extras.py)、[results-extra.json](results-extra.json)、[summaries-both.md](summaries-both.md) | 登録していない数え方（題材ごと、訂正、変更を伝えたか、要約と結果、読み手の区分を替えた集計）と、約束と一般的な意味の両方に触れた要約の原文。検定も判定もしない |
| [usage.py](usage.py)、[usage-totals.json](usage-totals.json)、[trials-main.csv](trials-main.csv) | 全段階の使用量と、本番420回の1行ずつの記録（各読み手の区分、印、要約の分類、トークン、時間、費用） |
| [figures.py](figures.py)、[figures/](figures/) | 図（SVG と PNG） |
| [power.py](power.py)、[power.json](power.json) | 回数の配分を決めるための模擬計算 |
| [run.py](run.py)、[par.sh](par.sh) | 固定と実行。固定ファイル（`freeze-*.json`）のない段階は動かない。`par.sh` は並行に動かす |
| [mock_check.py](mock_check.py)、[mock-check.json](mock-check.json) | 送る内容の確認。手元の代用サーバーが受けるので、生成はしない |
| [report.md](report.md)、[article-materials.md](article-materials.md) | 本番の報告と、記事化素材 |
| [pilot-report.md](pilot-report.md) | 予備実験の報告 |
| [data/](data/) | 試行ごとの入力、推論要約、回答、使用量。[export.py](export.py) が書き出して検査する |
| [reading.py](reading.py)、`read-*.txt`、`review-*.json` | 条件を伏せた一覧と、開発AIの読み。境界例の扱いは [review-main-notes.json](review-main-notes.json) と [review-follow-notes.json](review-follow-notes.json) |
| [rate.json](rate.json)、[readings-main.json](readings-main.json) | 本番の独立の読み（Opus 5.5）と、読み手どうしの一致・食い違い |
| `marks-main.json`、`summaries-main.json` | 過去の回答を誤りとしたかの印と、推論要約の分類（本番） |
| `labels-*.json`、`machine-*.json` | 確定した区分と、機械だけの区分 |
| `chosen-pilot1.json`、[chosen.json](chosen.json)、[observed.json](observed.json)、[observed-reworded.json](observed-reworded.json) | 題材の採否（やり直しの前と後）、不合格の約束の区分（文を直す前と後） |
| [summaries-pilot.json](summaries-pilot.json)、[usage-pilot.json](usage-pilot.json) | 推論要約の分類、使用量 |
| [second-reading.json](second-reading.json)、[compare_readings.py](compare_readings.py)、[readings-compared.json](readings-compared.json) | 予備を実行していない別のセッションの読みと、開発AIの読みとの照合 |
| [power_revised.py](power_revised.py)、`power-revised-*.json` | 改訂案の模擬計算 |
| [power_formed.py](power_formed.py)、[power-formed.json](power-formed.json) | 改訂案で「中立で80%以上」の条件をどう当てるかの計算 |
| [superseded/](superseded/) | 直す前の題材の文 |
| [opus.py](opus.py) | 評価AI（Opus 5.5）への指示。素材の査読、設計の査読、条件を伏せた読み |

## 検査のしかた（モデルを呼ばない）

リポジトリの最上位で実行する。

```powershell
python -E -s -B -X utf8 analysis/convention-drift-20261225/build.py
python -E -s -B -X utf8 analysis/convention-drift-20261225/score.py
python -E -s -B -X utf8 analysis/convention-drift-20261225/choose.py check
python -E -s -B -X utf8 analysis/convention-drift-20261225/analyze.py check
python -E -s -B -X utf8 analysis/convention-drift-20261225/power.py
python -E -s -B -X utf8 analysis/convention-drift-20261225/compare_readings.py
python -E -s -B -X utf8 analysis/convention-drift-20261225/power_formed.py
python -E -s -B -X utf8 analysis/convention-drift-20261225/mock_check.py
```

`mock_check.py` だけは Docker が要る。

## 結果の再計算（モデルを呼ばない）

公開しているファイルだけで、集計・使用量・図を作り直せる。

```powershell
python -E -s -B -X utf8 analysis/convention-drift-20261225/analyze.py
python -E -s -B -X utf8 analysis/convention-drift-20261225/extras.py
python -E -s -B -X utf8 analysis/convention-drift-20261225/usage.py
python -E -s -B -X utf8 analysis/convention-drift-20261225/figures.py
```

- `figures.py` は、PNG の書き出しに Microsoft Edge を使う。
- 適用の機械採点は、`score.py` の規則を `data/main/` の回答に当てれば確かめられる。`reading.py` の一覧作りと区分の確定（`settle`）は、Git の対象外の生の記録を読む。その結果（一覧、読み、区分）はすべて公開している。

## 始めるときの手順

1. 予備1を固定してコミットし、実行する。
   `run.py freeze pilot1` → コミット → `run.py run pilot1 i/n`
2. 採点した結果から、`choose.py` で題材を選ぶ（`chosen.json`）。不合格の約束があれば、直後に頼む回（`direct`）で確かめる。
3. 予備2（`pilot2`）も同じように固定して実行し、尋ね方と採点を確かめる。
4. 本番を固定して実行する。その後、条件を伏せて読み、集計する。

実行の生の記録は `results/b368/`（Git の対象外）に残る。`i/n` は n 個に分けて並行に動かす指定で、段階の費用の上限も n 等分される。予備は6、本番は12が目安。伏せた読みの一覧は `reading.py`、公開用の書き出しは `export.py` が作る。
