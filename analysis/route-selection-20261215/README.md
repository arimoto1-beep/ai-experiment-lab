# AI実験室 #35 B271 実験資料

[結果報告](report.md) · [事前登録](preregistration.md) · [公開前監査](publication-audit.md) · [AI夜勤向け判断メモ](ai-yakin-memo.md)

2026-12-16 JSTにAI実験室 #35として公開。 [公開記録](report.md) · [note](https://note.com/sane_mink364/n/nb38e14ed26cc) · [X](https://x.com/arisan2026/status/2132974051937415225) · [公開データタグ](https://github.com/arimoto1-beep/ai-experiment-lab/tree/exp035-article)

- [記事用集計表](article-tables.md)、[方式別集計CSV](article-methods.csv)、[課題別の判定](references.csv)、[経路別の実測](routes.csv)、[試行別の採点・使用量](calls.csv)、[方式別のリプレイ](replays.csv)、[機械可読の全集計](public-results.json)
- [方式別の合格と費用の図](article-policy.png)、[両経路の課題別合格の図](article-routes.png)
- [予備凍結](freeze-pilot.json) · [移行判断](promotion.json) · [本番凍結](freeze-main.json)

## オフラインで検証する

Python標準ライブラリで検査と凍結の照合を実行できる。日本語図の再描画には Pillow と日本語TrueTypeフォントを使う。下記のコマンドはリポジトリルートで実行する。APIに通信しない。

```powershell
python -B -m unittest analysis.route-selection-20261215.test_offline analysis.route-selection-20261215.test_analysis -v
python -B -m analysis.route-selection-20261215.run verify pilot
python -B -m analysis.route-selection-20261215.run verify main
python -B -m analysis.route-selection-20261215.check_public
```

元の非公開保存記録を持つ環境では、次のコマンドで実送信入力、成果物の受け渡し、保存済み応答からの再採点、使用量と費用を照合できる。

```powershell
python -B -m analysis.route-selection-20261215.audit
```

`analyze` は非公開保存記録から公開候補のJSON・CSVを生成する。既存の集計は上書きしない。新規出力として再生成する場合は別の作業コピーを使う。実モデルを起動する `run … run` を追加で実行する必要はない。
