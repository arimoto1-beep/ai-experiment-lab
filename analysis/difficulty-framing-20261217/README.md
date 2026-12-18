# AI実験室 #37 B311 実験資料

[結果報告](report.md) · [事前登録](preregistration.md) · [公開前監査](publication-audit.md)

2026-12-18 JSTにAI実験室 #37として公開。 [公開記録](report.md) · [note](https://note.com/sane_mink364/n/n034f21e816df) · [X](https://x.com/arisan2026/status/2133698737293893686) · [公開データタグ](https://github.com/arimoto1-beep/ai-experiment-lab/tree/exp037-article)

- [記事用集計表](article-tables.md)、[試行別の採点・使用量・要約の判定](trials.csv)、[機械可読の全集計](public-results.json)、[公式要約の分類と抜粋](summary-review.json)
- [代表例5件の推論要約と最終回答の原文](examples.md)（記事用に事後選択。生成は `examples.py`）
- [Thinkingトークン数の図](article-thinking.png)、[最終回答トークン数の図](article-answer.png)
- [予備凍結](freeze-pilot.json) · [移行判断](promotion.json) · [本番凍結](freeze-main.json)

問題・条件・正解の計算は [problems.py](problems.py)、採点と要約の語句判定は [grading.py](grading.py)。送信器は#36の [transport.py](../decomposition-depth-20261216/transport.py) を変更せずに使う。

## オフラインで検証する

リポジトリルートで実行する。APIに通信しない。

```powershell
python -B -m unittest analysis.difficulty-framing-20261217.test_offline -v
python -B -m analysis.difficulty-framing-20261217.run verify pilot
python -B -m analysis.difficulty-framing-20261217.run verify main
python -B -m analysis.difficulty-framing-20261217.check_public
```

元の非公開保存記録（`results/exp037-b311/`、Git管理外）を持つ環境では、保存済みの応答を同じ試行関数へ再生し、入力・送信時の `max_tokens`・採点が記録と一致することを確認できる。

```powershell
python -B -m analysis.difficulty-framing-20261217.promote pilot
python -B -m analysis.difficulty-framing-20261217.promote main
python -B -m analysis.difficulty-framing-20261217.analyze
```

`analyze` は公開用のCSV・JSON・集計表を上書き生成する。図の再描画（`figure`）にはPillowと日本語TrueTypeフォントを使う（既定 `C:/Windows/Fonts/BIZ-UDGothicR.ttc`、`--font` で変更）。実モデルを起動する `run … run` を追加で実行する必要はない。
