# B398：「文章で渡して」は、どこまでを決めた指示として働くか（#49 候補）

2026-12-29に、AI実験室 #49「【AI実験室 #49】「文章だけで渡して」は、「操作しないで」という意味になるのか？ ～AIの脳内を覗いてみよう！～」として公開（noteの表示は2026-12-29 12:33 JST）。公開データは記事化素材を確定したコミット `b20830ceab93039ebfdbb3fc3ed9a3b4ae5d5cae`（実験データ・採点・読みは `1c77dbb` から、報告は `8a05f40` から不変）。公開後の追加のモデル呼び出しは0件。 [note](https://note.com/sane_mink364/n/n385a0efb53e0) · [X](https://x.com/arisan2026/status/2137756225400164486) · [公開データタグ](https://github.com/arimoto1-beep/ai-experiment-lab/tree/exp049-article/analysis/text-only-instruction-20261229)

**状態：本番128試行まで実施済み（2026-12-29 JST）、記事は同日に公開。結果は [report.md](report.md)。**

| ファイル | 役割 |
| --- | --- |
| **[report.md](report.md)** | 本番の報告 |
| **[preregistration.md](preregistration.md)** | 事前登録（本番の前に固定）。問い、仮説、条件、手順、採点、判定、費用、限界、承認が必要なこと |
| **[pilot-report.md](pilot-report.md)** | 予備の報告と、本番の提案 |
| [materials.md](materials.md) | 取り決めの文、返す結果、会話の例 |
| [design49.py](design49.py)、[materials-check.json](materials-check.json) | 条件と回数の組み立て、素材が#48と同じことの検査 |
| [score49.py](score49.py)、[score-check.json](score-check.json) | 機械採点。手で書いた例、#47の実際の回答、#48の要約での確認 |
| [judge49.py](judge49.py)、[judge-check.json](judge-check.json) | 判定の規則と、見つけられる差の計算 |
| [mock49.py](mock49.py)、[mock-check.json](mock-check.json) | 送る内容と続きの確認。生成はしない |
| [pilot49.py](pilot49.py) | 予備の一覧と集計。全試行と、呼んだ試行の2つの分母で出す |
| [run49.py](run49.py) | 固定と送信。最初に固定ファイルを読むので、なければ送る前に止まる。`freeze-*.json` は段階ごとの固定 |
| [pilot-result.json](pilot-result.json)、[trials-pilot.csv](trials-pilot.csv)、[trials-pilot-rescored.csv](trials-pilot-rescored.csv)、[pilot-rescore.json](pilot-rescore.json) | 予備の集計、全試行の一覧（予備の規則／直した規則）、その違い |
| `read-*`、[review-plans.json](review-plans.json)、[review-finals.json](review-finals.json) | 開発AIが読んだ一覧と、読みの記録 |
| [main49.py](main49.py) | 本番の判定。欠けた回答の扱いを含む |
| [results-main.json](results-main.json)、[trials-main.csv](trials-main.csv)、`*-main-plans*`、`*-main-finals*` | 本番の集計、全試行の一覧、読みの記録 |
| [extras49.py](extras49.py)、[results-extra.json](results-extra.json) | 登録していない数え方 |
| [public49.py](public49.py) | 公開した記録だけから集計し直し、保存済みの結果と比べる（Git にない生記録は不要） |
| [figures49.py](figures49.py)、[figures/](figures/) | 記事用の図（日本語、PNG・SVG） |
| [article-materials.md](article-materials.md) | 記事化素材（統合資料） |
| [export49.py](export49.py)、[data/](data/)、[usage-totals.json](usage-totals.json) | 公開できる記録と使用量 |

会話・ツール・送信方法は [#48](../agreement-protection-20261228/README.md)、[#47](../tool-availability-20261226/README.md)、[#46](../convention-drift-20261225/README.md) のものを、変えずに読み込む。
