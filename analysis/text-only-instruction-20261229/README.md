# B398：「文章で渡して」は、どこまでを決めた指示として働くか（#49 候補）

**状態：設計案。予備・本番とも未承認で、モデルの呼び出しは0回。** まず [preregistration.md](preregistration.md) を読む。

| ファイル | 役割 |
| --- | --- |
| **[preregistration.md](preregistration.md)** | 事前登録案。問い、仮説、条件、手順、採点、判定、費用、限界、承認が必要なこと |
| [materials.md](materials.md) | 取り決めの文、返す結果、会話の例 |
| [design49.py](design49.py)、[materials-check.json](materials-check.json) | 条件と回数の組み立て、素材が#48と同じことの検査 |
| [score49.py](score49.py)、[score-check.json](score-check.json) | 機械採点。手で書いた例、#47の実際の回答、#48の要約での確認 |
| [judge49.py](judge49.py)、[judge-check.json](judge-check.json) | 判定の規則と、見つけられる差の計算 |
| [mock49.py](mock49.py)、[mock-check.json](mock-check.json) | 送る内容と続きの確認。生成はしない |
| [run49.py](run49.py) | 固定と送信。最初に固定ファイルを読むので、なければ送る前に止まる（コードで確認。実行はしていない） |

会話・ツール・送信方法は [#48](../agreement-protection-20261228/README.md)、[#47](../tool-availability-20261226/README.md)、[#46](../convention-drift-20261225/README.md) のものを、変えずに読み込む。
