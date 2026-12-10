# AI実験室 #29 B270 入力介入の予備実験

[結果報告](report.md)・[事前登録](preregistration.md)・[固定入力](cases.json)・[試行別公開データ](public-runs.json)・[公開前監査](publication-audit.md)

## 原文と日本語訳の確認

実行したワークスペースの `results/input-intervention-20261210/review-ja.md` に基準版と変更版の一覧、変更した一行、各試行の最終回答・要約の原文・要約の日本語訳を置いた。基準版は題と反復番号で参照できる。訳は開発AIによる。Git対象外の `translations-ja.json` を使い、評価は訳文を介さず原文で行った。

同じ場所の `live/` に `plan.json`、`run.json`、試行ごとの `*-attempt.json` と `*-observation.json` がある。前者に実際に送った入力全文、後者に回答と要約の全文、断片と受信時刻、使用量、API換算額を保存した。公開JSONの集計は、試行の `answer_rating`・`summary_rating`・`alignment` と、基準との組および反復の比較を参照できる。

## 保存済み結果の再集計

以下は通信なしで実施する。`--sheet text` と `--sheet thinking` は他方の本文を表示しない。最後のコマンドは保存済み評定を結合して公開用JSONを標準出力に出し、人間確認資料を再生成する。公開版のSHA-256比較では UTF-8・LF を使う。原文確認資料の再生成には、同じワークスペースに保存した原文と対訳ファイルが必要。

```powershell
py -3 -E -s -B -m analysis.input-intervention-20261210.analyze results/input-intervention-20261210/live --sheet text
py -3 -E -s -B -m analysis.input-intervention-20261210.analyze results/input-intervention-20261210/live --sheet thinking
py -3 -E -s -B -m analysis.input-intervention-20261210.analyze results/input-intervention-20261210/live --private-review
```

## 同条件での再実行

リポジトリ直下で、既存のWindows用個人Anthropic API認証と新規出力先を使う。下記は追加の無料計数と有料生成を最大24回ずつ送る再現用コマンド。想定0.008544 USD、予約上限0.0638976 USD。再実行した回答と要約には新たな評定が必要。

```powershell
py -3 -E -s -B -m analysis.input-intervention-20261210.run --output results/input-intervention-20261210/reproduction
```
