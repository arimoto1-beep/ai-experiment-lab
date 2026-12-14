# B130 JSON生成失敗の横断調査

[調査報告](report.md) · [試行別CSV](trials.csv) · [全33実験の確認範囲](coverage.md) · [週刊AI実験室 #2 向けメモ](weekly-brief.md) · [公開前監査](publication-audit.md)

[図1　295試行の読取結果](figures/figure-01-reading.png) · [図2　フェンス除去後の内容評価](figures/figure-02-fence-content.png) · [図3　観測方法の変遷](figures/figure-03-timeline.png)

2026-12-15 JSTにAI実験室 #34として公開。 [公開記録](report.md) · [note](https://note.com/sane_mink364/n/n5377fac6e35c) · [X](https://x.com/arisan2026/status/2132601502527299740) · [公開データタグ](https://github.com/arimoto1-beep/ai-experiment-lab/tree/exp034-article)

## 再検査

Python 3.14.3。リポジトリルートで実施。モデル、CLI、APIへの通信は発生しない。保存済みの原本を読み取るため、元の非公開データを持つ環境と、初期の保存ディレクトリに対する読取権限が必要。調査結果の出力先は新規ファイルを指定する。

```powershell
python -B -m unittest analysis.json-history-20261214.test_recheck -v
python -B -m analysis.json-history-20261214.recheck
python -B -m analysis.json-history-20261214.recheck --output results/b130-recheck-local.csv
```

最初に加工前の回答全体をJSONとして解析する。単一フェンス、フェンスとその外の文章を持つ単一ブロック、限定的な裸のオブジェクト抽出の順に判定する。都合のよい候補を複数のJSONから選んだり、括弧・引用符・値を修復したりしない。重複キーは入れ子も含めて別検出し、通常のパーサーの上書き結果で合格にしない。

## CSV

- `cohort`・`trial_id`・`record`・`evidence` が試行と証拠の照合キー。パスはリポジトリ相対。非公開ソースそのもの、資格情報、セッションIDは含まない。
- `raw_confirmed` は加工前のモデル本文が存在するか。4件の出力断片を含む。`raw_sha256` は選んだ保存済み本文のUTF-8のハッシュ。CLIの包装やSSEイベント全体のハッシュではない。`origin_check` は本文を照合できた層。
- `parse_stage` が読取段階、`structure`・`content` が今回の検査結果、`original_result` が参照した元判定または実行状態。空欄の元判定は該当箇所なし。CSVの `content_scope` を越えた全要件の正しさを保証しない。
- `classes` はA〜Gの複数分類。外装があっても、当時の契約で許されていた場合がある。構文が読めない場合や正解が定義されていない場合は `unknown`。停止理由・effort・要約・使用量の空欄は未確認または非該当。
- `summary_format_note` は公式要約の参照観測。JSON語の検出、代表例の原文との照合、打ち切りを区別する。要約を合否の根拠にしない。

Git管理するのはこの調査で得たメタデータと集計、再検査コード、既公開資料への参照。完全な再検査は、初期ログ、CLIログ、試行別の保存応答、#31・#33の非公開記録を所持する環境で行う。

## 公開データからの図の再生成

Pillow 12.2.0と日本語TrueTypeフォントを使う。図1・図2は公開CSVを集計し、図3の注記は確認済みの時系列に基づく。非公開記録は不要。

```powershell
python -B -m analysis.json-history-20261214.article_figures --font C:/Windows/Fonts/YuGothM.ttc --output results/b130-figures
```
