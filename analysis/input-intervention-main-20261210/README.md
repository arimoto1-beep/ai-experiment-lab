# AI実験室 #29 B270 入力介入の本番

[本番報告](report.md)・[事前登録](preregistration.md)・[固定入力](cases.json)・[期待回答](expected.json)・[試行別公開データ](public-runs.json)・[公開前監査](publication-audit.md)・[予備実験](../input-intervention-20261210/README.md)

## 記事化のための原文確認

実行したワークスペースの `results/input-intervention-main-20261210/representative-ja.md` に、各種類の第1題の第1反復の両条件（A1・C1・E1）と、特徴のあったA3-1・B4-0・C2-1・C3-0を掲載した。各試行の質問全文、公式要約原文、開発AIによる日本語訳、最終回答全文、採点所見が並ぶ。全48件の入力と観測は同じディレクトリの `live/`、試行別の `*-attempt.json`・`*-observation.json` に保存した。断片とその受信時刻、使用量、実行時間、API換算費用も参照できる。

## 通信なしの再集計

`--sheet text` と `--sheet thinking` は、それぞれ相手方の本文を表示しない。最終行は公開用JSONを標準出力に出す。`--representative` を付けると、同じワークスペースに保存した要約原文と `representative-translations-ja.json` から確認用資料も作る。公開JSONのSHA-256比較は UTF-8・LF。新規実行には別の評定が必要。

```powershell
py -3 -E -s -B -m analysis.input-intervention-main-20261210.analyze results/input-intervention-main-20261210/live --sheet text
py -3 -E -s -B -m analysis.input-intervention-main-20261210.analyze results/input-intervention-main-20261210/live --sheet thinking
py -3 -E -s -B -m analysis.input-intervention-main-20261210.analyze results/input-intervention-main-20261210/live --representative
```

## 実APIでの再現

リポジトリ直下から既存のWindows用個人Anthropic API認証を使う。有料生成・無料計数を最大48回ずつ行う。想定0.017088 USD、事前予約上限0.1277952 USD。新規の出力先を使用。

```powershell
py -3 -E -s -B -m analysis.input-intervention-main-20261210.run --output results/input-intervention-main-20261210/reproduction
```
