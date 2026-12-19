# AI実験室 #38 B318 実験資料

[結果報告](report.md) · [事前登録](preregistration.md) · [公開前監査](publication-audit.md)

2026-12-19 JSTにAI実験室 #38として公開。 [公開記録](report.md) · [note](https://note.com/sane_mink364/n/nfdd7ca219f1c) · [X](https://x.com/arisan2026/status/2134089889964871762) · [公開データタグ](https://github.com/arimoto1-beep/ai-experiment-lab/tree/exp038-article)

- [記事用集計表](article-tables.md)、[試行別の採点・使用量・照合](trials.csv)、[機械可読の全集計](public-results.json)、[開発AIによる回答・要約の照合](review.json)
- [代表例7件の推論要約と最終回答の原文](examples.md)（記事用に事後選択。生成は `examples.py`）
- [各条件の答えの図](article-answers.png)、[Thinkingトークン数の図](article-thinking.png)
- 予備: [凍結（3回目の実行時）](freeze-pilot.json) · 移行判断 [1回目](promotion-v1.json)・[2回目](promotion-v2.json)・[3回目（採用）](promotion.json) · 開発AIの読み取り [1回目](pilot-review-v1.json)・[2回目](pilot-review-v2.json)・[3回目](pilot-review.json)
- 本番: [凍結](freeze-main.json)

問題・条件・正解の計算は [problems.py](problems.py)、答えの取り出しと採点、要約の語句判定は [grading.py](grading.py)。送信器は#36の [transport.py](../decomposition-depth-20261216/transport.py) を変更せずに使う。

## オフラインで検証する

リポジトリルートで実行する。APIに通信しない。

```powershell
python -B -m unittest analysis.number-interpretation-20261218.test_offline -v
python -B -m analysis.number-interpretation-20261218.run verify main
python -B -m analysis.number-interpretation-20261218.check_public
```

予備の凍結表は予備3回目の実行時の規則（commit `7fc8ba9`）に対応し、その後に答えの取り出し規則を直したため、現行ファイルでの `run verify pilot` は一致しない（[事前登録の追記3](preregistration.md)）。

元の非公開保存記録（`results/exp038-b318/`、Git管理外）を持つ環境では、保存済みの応答を同じ試行関数へ再生し、入力・送信時の `max_tokens`・採点が記録と一致することを確認できる。

```powershell
python -B -m analysis.number-interpretation-20261218.promote main
python -B -m analysis.number-interpretation-20261218.analyze
python -B -m analysis.number-interpretation-20261218.examples
```

`analyze` は公開用のCSV・JSON・集計表を上書き生成する。図の再描画（`figure`）にはPillowと日本語TrueTypeフォントを使う（既定 `C:/Windows/Fonts/BIZ-UDGothicR.ttc`、`--font` で変更）。実モデルを起動する `run … run` を追加で実行する必要はない。
