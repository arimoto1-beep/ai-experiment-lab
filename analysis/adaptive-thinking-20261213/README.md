# AI実験室 #32　AIの脳内を覗いてみよう！ 推論要約はいつ取れるのか

公開準備中。2026-12-08〜13 JSTに実施した技術調査を、正式な実験#32として登録した。タイトルは記事執筆用の仮題。

- [記事執筆用報告](report.md) ／ [詳細な技術調査記録](../../docs/REASONING_SUMMARY_OBSERVABILITY.md)
- [試行別データ](trials.csv) ／ [集計と統計比較](aggregates.json) ／ [公開用プロンプト・条件・問題と正解](prompts.json) ／ [ファイルハッシュ](manifest.json)
- [公開前監査](publication-audit.md) ／ [オフライン検証コード](verify.py)

### 図

| 比較 | 図 |
| --- | --- |
| 実行経路 | [Thinkingと要約文字数の分布](figures/route-stage2-distributions.png) |
| システム文の追加 | [対応する試行と箱ひげ図](figures/system-thinking-distributions.png) |
| 長さと内容 | [散布図](figures/length-content-thinking-scatter.png)・[箱ひげ図](figures/length-content-thinking-boxplot.png)・[費用](figures/length-content-api-cost.png) |
| 入力長と配置 | [Thinking平均](figures/context-figure1-thinking-mean.png)・[分布](figures/context-figure2-thinking-distributions.png)・[時間](figures/context-figure3-wall-time.png)・[費用](figures/context-figure4-api-cost.png)・[回答内容](figures/context-figure5-answer-content.png) |
| Adaptive Thinking | [発生率](figures/adaptive-01-occurrence.png)・[拡大](figures/adaptive-09-occurrence-zoom.png)・[全件平均](figures/adaptive-02-thinking-all.png)・[発生時平均](figures/adaptive-03-thinking-positive.png)・[effort別発生率](figures/adaptive-04-effort-occurrence.png)・[effort別トークン](figures/adaptive-05-effort-thinking.png)・[正答率](figures/adaptive-06-task-accuracy.png)・[Thinking有無別正答率](figures/adaptive-07-thinking-and-accuracy.png)・[時間と費用](figures/adaptive-08-time-and-cost.png) |

### 再現と検証

リポジトリのルートで `python -B analysis/adaptive-thinking-20261213/verify.py` を実行すると、公開ファイルのハッシュ、件数・費用、公開入力の再構成と元ペイロードのハッシュを照合できる。ネットワークやモデルは使わない。保存済みの私有データが揃う環境で `python -B analysis/adaptive-thinking-20261213/export.py` を実行すると公開表と図を再生成できる。

`prompts.json` はUTF-8文字列のSHA-256で本文を参照する。`messages` の `role` と本文から `content` を復元し、公開可能な `system` ブロックは `{"type":"text","text":...}` を組み立てる。条件、開始順、反復番号はCSVおよび各計画にある。ハッシュはキー順を固定したASCIIエスケープ付きコンパクトJSONに対するSHA-256。Claude Code相当の指示文の全文・短縮版は、ブロックの文字数とハッシュを記録した。この3条件の完全再構成には元の保存済み模擬資料が必要になる。

直接APIの比較は原則 `claude-haiku-5-5`、`adaptive`、`summarized`、最大出力2,048、effort `medium`、`standard_only`、版 `2026-10-21`、独立リクエスト、ツール・キャッシュなし。Adaptiveの第2段階では `low`／`medium`／`high` を指定し、第3段階は固定20題の最終行を整数採点した。正解はリクエストと分離した。長文は自作の英語説明文とTalmanの気象学書の公開段落の接頭部分。 [Project Gutenberg原資料](https://www.gutenberg.org/ebooks/47059)

Claude Codeは固定版2.1.302の隔離した独立セッション、ツール・MCPなし。会話の最後の `user` 本文をCLIに渡し、`CLAUDE_CODE_EXTRA_BODY` の `messages` で元の `user → assistant → user` を保った。Bの要約指定では同じJSONの最上位に `"thinking":{"type":"adaptive","display":"summarized"}` を加える。認証はサブスクリプションとAPIキーの状態を分離し、受信面は `--output-format stream-json --verbose --include-partial-messages` と一時セッションJSONL。模擬送信で入力・effortを照合し、本番のリクエストは傍受していない。 [Claude Code CLI](https://code.claude.com/docs/en/cli-reference)・[環境変数](https://code.claude.com/docs/en/env-vars)

CSVの `cohort` は主要比較と技術確認、`authorization` は従量APIとプラン枠を示す。使用量の空欄は元記録の未取得または非該当、数値の0は観測値。`seconds` は各試行の観測時間で、合計は並行実行・事前確認・待機時間を含む調査全体の経過時間とは異なる。`api_equivalent_usd` は標準単価で換算した額。実請求額は未照合。
