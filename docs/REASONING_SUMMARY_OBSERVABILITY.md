# AI実験室での推論要約の取得

2026-12-08 JST。既存のClaude Code 2.1.302とHaiku 5.5のサブスクリプション環境では、部分イベント、最終回答、使用量、セッションJSONLを照合できた。Thinkingは107トークンで、推論要約の本文は各出力で空だった。公式のMessages APIとAWS Bedrockには要約を要求する設定がある。現行の比較条件を保つため、CLIでは取得状況と使用量の記録を続け、要約本文は対応が確認できた実行経路で必要な実験に限って保存する。

## 公式の取得経路

| 経路 | 設定と出力 | 今回の確認範囲 |
| --- | --- | --- |
| Claude Code | `--print --output-format stream-json --verbose` で完成ブロックと最終結果を出力する。`--include-partial-messages` を加えると部分イベントも出力する。公式リファレンスと固定版の `--help` で、API本文の `thinking.display` を設定するオプションは確認できなかった。`--betas` はベータヘッダーの指定。 | 既存の `claude.ai` 認証で1回。回答の部分配信に成功し、Thinkingの部分イベントと完成ブロックの本文は空。 [CLI仕様](https://code.claude.com/docs/en/cli-reference)・[SDKのイベント仕様](https://code.claude.com/docs/en/agent-sdk/streaming-output) |
| Claude Codeの環境変数とセッションJSONL | `--effort` と `CLAUDE_CODE_EFFORT_LEVEL` は推論量に関わる設定。`MAX_THINKING_TOKENS` は固定予算を使うモデル向けで、Haiku 5.5の適応推論に正の値を設定しても予算としては使われない。`CLAUDE_CODE_DISABLE_THINKING` はAPI要求からパラメーターを省くための設定。公式資料に要約表示を指定する環境変数は確認できなかった。セッションJSONLは永続化が有効な場合に作成され、非同期で書き込まれる。 | 同じ1回で一時隔離したセッションJSONLを確認。該当するThinkingブロックの本文は空。通常の `--no-session-persistence` はディスクへのセッション保存を無効にする。 [環境変数](https://code.claude.com/docs/en/env-vars)・[セッション記録](https://code.claude.com/docs/en/hooks#common-input-fields) |
| Anthropic Messages API | Haiku 5.5は `thinking: {"type":"adaptive","display":"summarized"}` を指定。必要に応じて `output_config.effort` も明示する。完成応答では `content[].thinking`、ストリームでは `content_block_delta` 内の `thinking_delta` を読み、`text_delta` と分ける。出力のThinking内訳は最終使用量通知で確認する。 | 公式仕様で確認。現行のCLIサブスクリプション認証は維持した。直接APIはClaude ConsoleのAPI資格情報と別の請求経路が必要。公式SDK経由でもよい。契約にAPIクレジットがある場合もConsoleで管理される。 [Thinking仕様](https://platform.claude.com/docs/en/build-with-claude/thinking)・[ストリーム仕様](https://platform.claude.com/docs/en/build-with-claude/streaming)・[API認証](https://platform.claude.com/docs/en/get-api-key)・[請求区分](https://support.claude.com/en/articles/9876003-why-is-claude-api-usage-billed-separately-from-my-paid-claude-plan) |
| AWS Bedrockのネイティブ形式 | 対応するHaiku 5.5プロファイルに `InvokeModel` または `InvokeModelWithResponseStream` で `anthropic_version: "bedrock-2023-05-31"` と `thinking: {"type":"adaptive","display":"summarized"}` を渡す。対応するBedrock Messages経路でもClaude形式を使用できる。CLIの `aws bedrock-runtime` ではストリーミング操作を呼べないため、ストリーム検証は公式SDK等を使う。 | 公式仕様で確認。作業環境に設定済みのAWS資格情報・プロファイルを確認できず、認証や契約を切り替える検証は未実施。AWSの実行権限、対象プロファイルの利用可否、リージョンと単価を事前確認する。 [モデルカード](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-haiku-5-5.html)・[適応推論と表示](https://docs.aws.amazon.com/bedrock/latest/userguide/claude-messages-adaptive-thinking.html)・[ストリームAPI](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_runtime_InvokeModelWithResponseStream.html)・[モデルアクセス](https://docs.aws.amazon.com/bedrock/latest/userguide/model-access.html) |
| AWS Bedrock Converse | `Converse`／`ConverseStream` の `additionalModelRequestFields` にClaude固有の `thinking` と `output_config` を渡せる。Bedrockの `reasoningContent` と回答テキストを分けて扱う。Haiku 5.5の要約とThinking内訳が共通形式のどのフィールドに残るかは、対応SDKで応答を確認する。 | 公式仕様のみ。最初の検証では思考内訳とネイティブイベントを照合しやすいネイティブ形式を優先する。Claude CodeのBedrock経路はAWS認証への切替であり、表示指定を加える機能は別に確認する必要がある。 [Converse仕様](https://docs.aws.amazon.com/bedrock/latest/userguide/conversation-inference.html)・[Claude CodeのBedrock設定](https://code.claude.com/docs/en/amazon-bedrock) |

Haiku 5.5、Opus 5.5、Sonnet 5.5はAPIの既定が本文省略。Haiku 4.5は固定予算の拡張Thinkingを使い、Thinking有効時の既定は要約を返す。モデル変更は推論設定・単価・トークナイザー・回答品質の比較条件を変えるため、保存だけを目的に切り替える理由にはしない。適応推論では質問によってブロックが出ない場合があり、Bedrockでは `summarized` が受理されても本文が返らないモデルがある。進捗通知、署名と伏字、可読の要約を別種として扱う。 [AnthropicのThinking仕様](https://platform.claude.com/docs/en/build-with-claude/thinking)・[Haiku 5.5の変更](https://platform.claude.com/docs/en/models/haiku-5-5/whats-new-haiku-5-5)・[Bedrockの表示仕様](https://docs.aws.amazon.com/bedrock/latest/userguide/claude-messages-adaptive-thinking.html)

## 固定環境での動作確認

開始は2026-12-08 15:12:24 JST。固定DockerイメージのClaude Code 2.1.302、`claude.ai` 認証、Haiku 5.5、effort指定mediumを使った。実効effortの報告値は未確認。開発AIはCodexのワークスペース協働で、詳細モデルIDと推論effortは未確認。新規の1ターン、ツール・MCPなし、CLIの上限0.02 USD、出力上限設定2,048、タイムアウト90秒、再試行設定0を固定し、部分イベントを有効にした。無害な在庫計算を通常どおり質問し、思考や説明の提示は求めなかった。セッション保存先を空の一時領域に隔離し、正しいセッションだけを終了時に構造確認した。

| 指標 | 観測 |
| --- | --- |
| 呼び出しと回答 | 1回。モデル一致、応答の開始・終了は各1件。18束・1冊余りと正答。 |
| ストリーム | 全44行、部分イベント35件。テキストの断片25件の連結は最終回答と一致した。Thinking断片2件は計0文字。完成したThinkingブロックも空。署名通知は1件。 |
| セッションJSONL | 1ファイル・22行・39,328バイト。stdoutとassistantメッセージIDが1件一致し、回答ブロック1件・本文が空のThinkingブロック1件を確認。セッションIDも一致。 |
| 使用量 | 通常入力2、キャッシュ読取649、1時間キャッシュ書込2,232、総出力258。Thinking107は総出力の内数で、差し引いた非Thinking出力は151。 |
| 費用 | API換算0.000582 USD、CLI報告0.00058209 USD。サブスクリプションの実請求は未測定。直接API・Bedrockの呼び出しは0回。 |
| 時間 | Docker起動から最初の回答断片受信まで2.973秒、最終結果受信まで3.523秒、コンテナ終了まで4.766秒。CLI報告時間2.123秒、CLI報告API時間1.675秒。 |
| 保存 | stdoutと受信時刻をGit管理外へ保存。stdoutは19,891バイト、SHA-256は `2f1b51f91a1bb8dfb09a79c6a628789962bf3cafc99e140a7a860eb5fc056273`。セッション本体は一時領域で確認し、要約本文の有無・件数・紐付け結果だけを残した。 |

使用量が正値なので、空欄は「この試行でThinkingトークンがあったが、各取得面で読める本文が返らなかった」と特定できる。CLIから送られた表示パラメーターや、どの層で本文が省略されたかは確認できない。公式の要約を得られた場合も、事後説明や内部処理の完全な記録とは別の生成物として扱う。記述されなかった論点については、考慮の有無を判定できない。

## 費用と比較可能性

公式仕様では、推論要約を表示しても元のThinkingトークンが出力として課金される。要約テキストの別料金は記載されていない。今回の換算はHaiku 5.5の100,000入力トークン以下の単価を使い、入力2×0.10、出力258×0.50、キャッシュ読取649×0.01、1時間キャッシュ書込2,232×0.20を合計して100万で割った。Bedrockの費用は契約・リージョン・推論プロファイルの料金で計算する。 [Anthropic料金](https://platform.claude.com/docs/en/about-claude/pricing)・[Thinkingの課金](https://platform.claude.com/docs/en/build-with-claude/thinking)・[Bedrock料金](https://aws.amazon.com/bedrock/pricing/)

Anthropicによると、要約は別モデルで生成され、元のモデルに要約を返さない。要約生成によって、受信するテキストの時刻やバッファリングは変わりうる。今回の1回で、要約設定による回答品質・推論量・時間差は測っていない。将来測る場合は、同一API・同一モデル・同一入力・effort・ツールのままで `omitted` と `summarized` を比較し、初回回答断片・完了の受信時刻、Thinking、正答・指示遵守を記録する。CLIと直接APIはシステム入力、履歴、ツール、キャッシュが異なりうるため、それぞれの条件として扱う。複数ターンの履歴再利用では、公式の署名・履歴の保持仕様と費用も考慮する。 [Thinkingの表示と保持](https://platform.claude.com/docs/en/build-with-claude/thinking)

## 恒久実装の判断

1. **現行CLIは利用可能性と集計値を標準記録する。** 既存の最終 `result` と料金集計を維持し、推論記録の状態を任意項目で追加できる形にする。状態は要約あり、ブロックはあるが空、ブロックなし、収集を設定していない・非対応、取得失敗・欠測を区別する。既存ファイルで新項目がない場合は未測定として扱う。部分イベントは受信時刻が必要な試験で使い、セッション永続化は通常の収集に必要ない。 [既存の使用量処理](../ai_lab/claude_cli.py)
2. **要約本文の保存は、必要な実験で明示的に有効にする。** 対応するAPI経路で本文付き応答を実測してから、試行ID・ターン・メッセージ・ブロック順、モデルと経路、表示設定、取得状態、バイト数を既存ログに紐付ける。要約本文はアクセス制限のある別ファイルにし、公開側は集計と承認済みの抜粋に限る。署名・生ストリームを分析保存の既定から外し、認証情報を記録しない。本文は入力から個人情報・機密情報を引き継ぐ可能性がある。 [公開方針](PUBLICATION_POLICY.md)
3. **標準保存の便益と負担を別に測る。** 毎回保存すると、後で生じた問いを再呼び出しなしで探索できる。全件で要約を有効にすると、保存・アクセス管理・公開前点検の負担と受信時間が増えうる。本文2 KiBを仮定すると1,000試行で約2 MiBとなり、署名やフルストリームを含めれば別の見積もりになる。実容量は本文付き試行で確認し、採点と再分析に使う期間に合わせて保存期限を決める。
4. **経路の追加は独立した実装にする。** 現行CLIの下に自動でAPI課金経路を追加するより、承認済みのプロバイダーを明示的に選ぶ方式にする。必要な変更はAPIまたはSDKのアダプター、経路別の認証確認・価格計算・費用上限、イベント照合と受信時刻、取得状態の互換処理、公開時の除外テスト。認証・実行条件の変更は既存の実験管理ルールに従う。
5. **既存データの再分析と再実行を分ける。** 既存の300本からは使用量、回答、イベント順、操作記録を再分析できる。推論要約が必要な過去の問いは、保全した入力・採点を再利用して別条件を事前登録し、新しい試行IDで実行する。直接APIまたはBedrockで本文を試す準備が整ったら、まず公式SDKでHaiku 5.5を1回だけ呼び、同じ試行で非空の要約と通常回答、最終使用量、受信時刻を確認する。空・未対応・権限エラーを分け、取得できることを確認してから対象を広げる。 [過去ログの棚卸し](../BACKLOG.md#回答生成時の外部観測)
