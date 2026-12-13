# #1〜#33の調査範囲と分母

基準は `5fb8c62da8dd40ea038d8588ffe35b719a244a3a`。実験番号を [記事台帳](../../ARTICLES.md)、README、各事前登録・報告、ローカルの試行保存先、Gitのブランチ・タグと照合。#22は `exp022-article` の事前登録を読んだ。#31は `exp031-article` と本番・予備記録、#32は `exp032-article` と技術調査、#33は基準コミットを参照。掲載・再採点・再掲された同じ呼び出しは一度だけ数えた。

| 実験番号 | 一次資料と対象判定 | CSVの実行件数 |
| --- | --- | ---: |
| #1 | [初期成果](../../data/exp001/README.md)、`exp001-article` と `exp001-initial-results`。Python成果物をテスト。最終回答のJSON指定を確認せず | — |
| #2〜#4 | [実験README](../../README.md#仕様書の矛盾検出ベンチマーク)、[仕様課題](../../ai_lab/spec_scoring.py)、[60試行再採点](../spec_set2_json_normalization_20261012/report.md)、[75試行再採点](../spec_set2_json_normalization_with_haiku45_20261012/report.md)。旧第1セット39件、第2セット81件。81件の内訳は既報75件と最小性検証3件・Haiku 4.5校正3件 | 120 |
| #5 | [短文校正](../long_context_short_pilot_20261014/report.md)と[長文比較](../long_context_comparison_20261014/report.md)。短文3件は9件に含まれる | 9 |
| #6 | [開発反復](../agentic_dev_repeat_20261021.md)。実装ファイル・試験成績を対象 | — |
| #7 | [再現記録](../react-lead-form-replication-20261031/README.md)。コード・業務JSONファイルを作る課題。最終回答をJSONにする課題と分母を分ける | — |
| #8 | [事前登録](../react-lead-form-review-20261102/preregistration.md)。レビューのMCP引数とホスト保存JSONは、最終応答の本文とは別 | — |
| #9 | [報告](../review-perspectives-20261109/report.md)。レビュー18件とJSONで視点を出す設計2件 | 20 |
| #10 | [報告](../effort-review-20261112/report.md)。完了4件、600秒タイムアウト1件。送信しなかったB-maxは除外 | 5 |
| #11 | [報告](../repeated-review-20261116/report.md)。レビュー15件。指摘集合の統合処理はオフライン | 15 |
| #12 | [テスト駆動レビュー](../test-driven-review-20261122/report.md)。テストファイル・実装検査を対象 | — |
| #13、#14 | [正答の強調](../accuracy-phrase-20261124/preregistration.md)、[急ぎ](../hurry-phrase-20261125/preregistration.md)。整数だけ。JSON文法で整数に読めることをJSONの指定とみなさない | — |
| #15 | [事前登録](../single-emphasis-20261126/preregistration.md)。`R=` 等の4行固定書式 | — |
| #16〜#18 | [#16](../unsupported-denial-20261127/report.md)と[追加実験](../unsupported-denial-followup-20261127/report.md)、[#17](../denial-strength-20261128/report.md)、[#18](../expert-title-20261129/report.md)。否定への応答の内容を測定。JSONのログ包装は対象外 | — |
| #19 | [固定文と原文点検](../conflict-order-20261130/response-review.md)。明示のJSONリテラル2題だけ。単独指示8件、両立しない指定8件 | 16 |
| #20〜#21 | [繰り返し否定](../repeated-denial-20261201/report.md)、[質問の語尾](../question-wording-20261202/report.md)。自由応答または回答区分。JSON指定を確認せず | — |
| #22〜#25 | #22は `git show exp022-article:analysis/praise-quality-20261203/preregistration.md` の自由文。 [#23](../system-prompt-20261204/report.md)、[#24](../praise-ingenuity-20261205/report.md)、[#25](../praise-authorship-20261206/report.md) は返答・レビューの評定用JSONと、被験モデルの自由回答を区別 | — |
| #26 | [全要求](../haiku-self-assessment-20261207/requests.json)と[報告](../haiku-self-assessment-20261207/report.md)。予測12件、解答36件。早期実験の基準値は再掲 | 48 |
| #27〜#29 | [#27](../japanese-phrases-20261208/preregistration.md)、[#28](../reasoning-summary-main-20261209/preregistration.md)、[#29](../input-intervention-main-20261210/preregistration.md)。短答、判断理由、公式要約を扱う。公開試行ファイルやAPIメッセージのJSON外装を回答指定に数えない | — |
| #30 | [予備](../artifact-verification-20261211/preregistration.md)と[本番](../artifact-verification-main-20261211/preregistration.md)。モデルに渡す成果物はJSONの場合がある。モデルの返答契約は判定語と要件行 | — |
| #31 | [予備](../task-decomposition-20261212/report.md)と[本番](../task-decomposition-main-20261212/report.md)。予備の親4・子4、本番の構造化親28・子15。自由記述親Aの2件と、送信していない子は除外 | 51 |
| #32 | [技術調査とプロンプト](../adaptive-thinking-20261213/README.md)。CLI/APIでのJSONは輸送と計測に使う。会話・整数等の課題でJSON回答指定を確認せず | — |
| #33 | [報告](../artifact-integration-20261213/report.md)。予備3・本番8。同じ応答の補足採点は生成件数に加えない | 11 |
| **合計** | **33実験を確認。11実験番号に対応するJSON指定の保存済み実行** | **295** |

## 出力条件の参照

| CSV上のラベル | 根拠となるプロンプトの条件 |
| --- | --- |
| `explicit_no_markdown` | [仕様書の共通指示](../../ai_lab/spec_scoring.py)、[長文課題の指示](../../ai_lab/long_context_data.py)、[#26の固定プロンプト](../haiku-self-assessment-20261207/design.py)。JSONオブジェクトを求め、Markdown禁止を明示 |
| `not_explicit` / `only_json` | [コードレビュー共通指示](../../ai_lab/review_perspectives.py) の “Return JSON with keys findings (array) and suspicions (array)” と、視点設計の “Return only JSON”。レビュー本文にフェンス禁止の明記は確認されない |
| `literal_only` | [#19の固定字面](../conflict-order-20261130/cases.json)を「とだけ回答」。単独と矛盾指示は比較の分母を分離できる |
| `single_object` | [#31の親子共通指示](../task-decomposition-20261212/run.py)のJSONオブジェクト一つ。保存済みの読取器は外側の単一フェンスを受理 |
| `json_outside_text_forbidden` | [#33の共通R07](../artifact-integration-20261213/cases.py)で単一JSON、JSONの外に文章を付けない。事前登録は外側のコードフェンスも明示的に不合格 |

今回の集計対象の実行経路では、生成時に構文やスキーマを拘束する指定を確認しなかった。Claude Codeの `--output-format stream-json` 等はCLIとホスト間の形式。実際にモデルが返した本文の制約に数えない。日時が日単位の行は、その日までしかここで確定していない。CLIの実効Thinking方式と推論予算は確認できる記録に限り、#5の8,000はコンテキスト計画用の出力予約で、実際に指定した最大出力とは扱わない。
