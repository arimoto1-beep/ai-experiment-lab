# B410 本番：80問 × ツール3条件 × effort 2段階

2027-01-02に、AI実験室 #53「【AI実験室 #53】使わないツールを渡すだけで、AIの答えは変わるのか？」として公開（noteの表示は2027-01-02 11:53 JST）。公開データは記事化素材を確定したコミット `0921444`（本番の記録は `c822a3f`、正式な集計は `49142e2`、補足集計と図は `96faa25` から不変）。公開後の追加のモデル呼び出しは0件。 [note](https://note.com/sane_mink364/n/n6ff8c788f5cd) · [X](https://x.com/arisan2026/status/2139196167200424238) · [公開データタグ](https://github.com/arimoto1-beep/ai-experiment-lab/tree/exp053-article/analysis/unneeded-tools-main-20270102)

**状態：496会話を完了（2027-01-02、失敗0件）、記事は2027-01-02に公開。** 結果は **[本番の報告](main-report.md)**。[予備](../unneeded-tools-20270101/README.md)は別フォルダー。

| ファイル | 内容 |
| --- | --- |
| [main-report.md](main-report.md) | 結果、妥当性、残った疑問 |
| [preregistration.md](preregistration.md)・`freeze.json` | 送信前に固定した計画とハッシュ |
| `questions.json` | 新しい56問。残りの24問とツールは予備の `items.json` |
| `main410.py` | 条件の組み立て、送信、代用サーバーでの確認（→ `mock-check.json`） |
| `analyze_main.py` | 伏せた一覧（→ `read-sheet.txt`・`read-key.json`）、固定した集計（→ `results.json`・`conversations.csv`・`summaries.json`）、検出力（→ `power.json`） |
| `read-labels.json` | 条件を伏せた読みで、メモを付けた回答だけ。載っていない番号は「正答・断りなし」 |
| `supplement_main.py` | 結果を見た後の検証と補足（→ `verification.json`・`supplement.json`） |
| `article-coding-rules.md`・`article-content-labels.json` | 記事化のための読み直し。答えの後に書かれた内容の種類（条件と照合する前に固定） |
| `article53.py`・`figures53.py` | 記事化の前の補足集計（→ `article-data.json`）と図（→ `figures/`） |
| [article-materials.md](article-materials.md) | AI実験室 #53 の記事化素材（1ファイルで完結） |

応答の生データは Git に含めない。
