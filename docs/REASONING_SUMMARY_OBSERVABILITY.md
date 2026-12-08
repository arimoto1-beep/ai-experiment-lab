# AI実験室での推論要約の取得

2026-12-08 JST。既存のClaude Code 2.1.302とHaiku 5.5のサブスクリプション環境では、部分イベント、最終回答、使用量、セッションJSONLを照合できた。Thinkingは107トークンで、推論要約の本文は各出力で空だった。公式のMessages APIとAWS Bedrockには要約を要求する設定がある。現行の比較条件を保つため、CLIでは取得状況と使用量の記録を続け、要約本文は対応が確認できた実行経路で必要な実験に限って保存する。

別プロジェクトの既存ログには、Opus 5.5のツール呼び出し直前に本文付きThinkingが残っていた。進捗通知の仕様に整合する観測で、取得できる内容の種類と実行条件に応じて、使う経路を選ぶ。 [別プロジェクトの比較](#別プロジェクトの既存ログ)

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

## 別プロジェクトの既存ログ

2026-12-08 JSTの追加調査。Agentic Evolution Observerの各実行ディレクトリ直下に保存されたstdoutと実行メタデータ、取得コード `observe.py` を読み取り専用で照合した。入れ子の成果物ディレクトリは集計範囲外。51ディレクトリのうちイベントファイルのある50件を採用し、全36,237イベントを解析した。本文・プロンプト・ツール引数・認証情報は転記していない。

| 環境 | stdoutファイル | イベント | Thinkingブロック | 本文あり |
| --- | ---: | ---: | ---: | ---: |
| Observer、Opus 5、Claude Code 2.1.227 | 38 | 21,772 | 1,478 | 0 |
| Observer、Opus 5.5、Claude Code 2.1.227 | 2 | 6 | 0 | 0 |
| Observer、Opus 5.5、Claude Code 2.1.286 | 5 | 5,807 | 353 | 26 |
| Observer、Opus 5.5、Claude Code 2.1.299 | 5 | 8,652 | 541 | 127 |
| AI実験室、Haiku 5.5、Claude Code 2.1.302の既存ログ | 300 | 3,792 | 259 | 0 |
| 同、部分イベントを有効にした前回の確認 | 1 | 44 | 1 | 0 |

Thinkingは完成したassistantイベント内の `message.content[].type == "thinking"` を数え、本文が空白以外の文字を含むものを本文ありとした。モデルと版は保存メタデータと初期化・assistantブロックを照合した。ObserverのOpus 5.5／2.1.227の2件はどちらもエラー終了で、成功した短時間の対照には使えない。Opus 5／2.1.227は37件成功、1件エラー。Opus 5.5／2.1.286・2.1.299の10件はすべて成功し、各ファイルに本文ありと空欄の両方があった。

### 起動と保存の比較

| 項目 | Observer | AI実験室 |
| --- | --- | --- |
| 起動と権限 | 対象リポジトリを作業ディレクトリに、`claude -p <質問> --model <モデル> --permission-mode <モード> --output-format stream-json --verbose`。50件の記録上のモードは `auto`。ツール利用のあるファイルは47件。 | 固定Docker・既存 `claude.ai` 認証でヘッドレス起動。代表的な短文条件は `--safe-mode`、`--restricted`、空のツール・MCPと1ターン。既存300本のうち6本はレビューやテストでツールを利用し、108件のツール呼び出しブロックがあった。 |
| 環境変数とeffort | 現行取得コードは親の環境を継承し、`CLAUDE_CODE_DISABLE_AUTO_MEMORY=1` を上書きする。コマンドに `--effort` はなく、保存メタデータにも指定値・実効値はない。50件の初期化では `apiKeySource=none` だったが、親環境と認証方式は記録されておらず、当時の接続先や契約までは特定できない。 | 実験ランナーが従量課金につながる環境変数を除外し、認証を確認する。前回の確認ではeffortをmediumに指定し、実効値は未報告。 |
| ストリーム | `subprocess.Popen` でstdoutを行単位に読み、イベントを解釈する前に `events.jsonl` へ逐次書き込む。Thinking本文の組み立てや補完は行わない。`--include-partial-messages` の指定はなく、50件に部分イベントは0件。 | 同じ `stream-json` の完成ブロックを保存する。既存300本の部分イベントは0件。前回の1回では部分イベント35件と受信時刻を別途保存した。 |
| セッション | 各起動を新規とする設定で、50件のセッションIDはすべて別。取得コードは再開・分岐・保存停止のフラグを渡さない。記録対象はRun内のstdoutで、CLIのセッションJSONLは別の取得面。 | 独立試行では永続化を止める条件があり、一部の会話実験では再開・分岐を使う。前回の確認だけ一時領域でセッションJSONLを照合した。 |

### 本文ありと空欄が混在した位置

- 利用者提示の1,161イベントのログに一意に一致する実行で、**本文あり18件・空欄79件**を再確認した。本文あり18件すべてが同じassistantメッセージの `tool_use` の直前にあり、そのうち17件は同じメッセージ内で直前に空のThinkingブロックもあった。本文は41〜163文字、中央値80.5文字だった。
- 対象はCLI報告約53分の開発作業で、同じセッション内でツール操作を継続していた。121件の呼び出しブロックがあり、主な内訳はBash 91、WebFetch 8、Read 6、Write 6、Edit 4。コマンド実行、ファイル確認・変更、資料参照を含む。短い質問への1ターン回答と条件が異なる。
- 本文があった10ログ全体でも、**153/153件が同じメッセージのツール呼び出し直前**で、149件は同じメッセージに空のThinkingブロックもあった。空欄のブロックもツールの直前に現れたため、位置だけで空欄側の種類は決められない。本文ありは2.1.286と2.1.299の両方で確認した。

公式仕様ではOpus 5.5が、次のツールに先立つユーザー向けの進捗を独立したThinkingブロックで返す場合がある。公開APIの `display: "updates"` では、進捗の本文だけが表示され、推論ブロックの本文は空になる。`summarized` では進捗と推論要約の両方が同じ型に入りうる。観測した「空のブロック、本文あり、同じメッセージのツール呼び出し」という順序は、進捗通知の仕様と整合する。保存ログに有効な表示設定や本文の種類を示す独立した記録がないため、個々の本文の分類と表示された理由は確定できない。 [進捗通知の公式仕様](https://platform.claude.com/docs/en/build-with-claude/thinking#progress-updates-between-tool-calls)・[Opus 5.5の応答形式](https://platform.claude.com/docs/en/models/opus-5-5/whats-new-opus-5-5)

### AI実験室で切り分ける条件

- Claude Codeの完成ブロックだけで、本文付きThinkingを保存できた事例がある。部分イベントの有無やObserverの書き込み方式だけでは差を説明できない。現行のサブスクリプション経路で同じ観測ができるかは、Observer当時の認証方式を特定できず、モデル・CLI版・ツール・作業内容・権限が異なるため未確認。長時間作業とツール利用は候補条件だが、長いOpus 5のRunやAI実験室のツール利用ログでも本文が空だった。公式の進捗通知の対象一覧にはOpus 5.5があり、Haiku 5.5は挙がっていない。 [Thinkingの対応条件](https://platform.claude.com/docs/en/build-with-claude/thinking#progress-updates-between-tool-calls)
- 取得コードから再利用するのは、stdoutを先に保存する処理と、同一メッセージ内のブロック順を照合する方法。AI実験室のランナーはすでにstdoutを保存するため、まずローカルの構造解析を加えるだけで調べられる。対象リポジトリの差分や未追跡ファイルの複製、`auto` モード、未確認の継承環境は、この観測のために取り込む必要がない。 [既存のCLIランナー](../ai_lab/claude_cli.py)
- 次回に承認された場合の最小確認は、既存の分離サブスクリプション経路とCLI 2.1.302のまま、Opus 5.5・effort明示で架空の複数ファイルを読み取る短い無害な課題を1回だけ実行する案。Readだけを許可し、通常の依頼文で、完成ブロック・同一メッセージID・ツールの順序を採る。本文が空ならその試行の結果として残す。追加比較では、同じ資料でツールの有無、モデル、CLI版のうち一つだけを変える。
- ツール前の進捗に相当する本文を探す段階では、直接APIへの切替を先行させる必要はない。推論要約を明示的に要求し、進捗通知と区別して検証する場合は、公式の表示設定を制御できる経路が必要。今回の調査は既存ログのみで、モデル呼び出し・追加課金は0件。

## 既存の個人用API経路の確認

2026-12-08 JSTの追加調査。利用者が外部のチャットで文章を見かけたのは、経過時間が長いときではなく、会話履歴が長くなったときだった。利用者によれば、文章は入力の複数の解釈を検討するような内容だった。由来は未確認で、今回の対象は正式なAPIレスポンスとして提供される要約とする。

### KCSベンチマークで確認した経路

| 項目 | 確認した範囲 |
| --- | --- |
| 利用プロバイダー | `llm-kcs-benchmark` の実験方針と実装は、Anthropic Messages APIとOpenAI Responses APIを直接利用する。同プロジェクトの保存済み応答には、Claude Haiku 4.5が65件、GPT-4.1 miniが27件、GPT-5.6 Lunaが67件あった。過去の利用を示す記録であり、各モデルの現在のアカウント権限は未確認。 |
| Anthropicの実装 | PythonのAnthropic SDK 0.122.0を使用できる構成。`ANTHROPIC_API_KEY` を環境変数から受け取り、`messages.create` で構造化出力を要求する。固定の最大出力4,096とtemperatureの設定がある。確認したランナーにストリーミングやThinkingの表示指定はない。 |
| 既存データと費用 | Anthropicの保存応答65件に使用量があり、Thinkingブロックは0件。既存ランナーは応答・使用量・経過時間を保存している。今回必要な要約・部分イベント・Thinking内訳の実測には、別の通常回答リクエストが必要。 |
| 認証の再利用 | 個人用として利用者が指定したプロジェクトの経路を調査した。プロセス・Windowsのユーザー・マシン環境に必要なAPIキーを確認できず、プロジェクト直下の環境設定ファイルや仮想環境の起動スクリプトにも設定元を確認できなかった。契約の帰属と現在のモデル権限は未確認。既存のClaude Code認証は別経路。 |

### 公式仕様と動作確認の準備

Haiku 5.5とOpus 5.5は、公式のAnthropic Messages APIで `thinking: {"type":"adaptive","display":"summarized"}` と `output_config.effort` を指定できる。 `stream: true` で受け取るSSEを、メッセージIDとブロック番号で束ねる。 `thinking_delta` と `text_delta` を別に蓄積し、最終使用量からThinkingの内訳を取得する。ツールを渡さず、架空の引継ぎ会話への通常の返答を依頼する。取得された要約は、入力の参照先・別解・回答方針への言及を最終回答と照合するための資料とし、内部思考や作業進捗の全文には相当しない。 [Thinking仕様](https://platform.claude.com/docs/en/build-with-claude/thinking)・[SSE仕様](https://platform.claude.com/docs/en/build-with-claude/streaming)

プロジェクトのSDKを更新せずに確認できるよう、公式ホストへAPI版 `2026-10-21` を指定する一時プログラムをGit管理外に用意した。利用可能なモデルをModels APIで確認し、無料の入力トークン計数で4,096以下と確認できた場合に、各モデル1回、出力上限2,048、effort medium、再試行なしで実行する設計。入力は各16,384トークン分を保守的に予算化し、2モデルの出力上限と合わせて0.1091584 USDを予約する。1回45秒、総作業時間30分以内で、使用量の欠測や予約を超える費用を検出した場合は追加呼び出しを止める。 [API版](https://platform.claude.com/docs/en/api/versioning)・[モデル照会](https://platform.claude.com/docs/en/api/cli/models/retrieve)・[入力トークン計数](https://platform.claude.com/docs/en/build-with-claude/token-counting)・[公式単価](https://platform.claude.com/docs/en/about-claude/pricing)

既存の個人用APIキーを実行環境で確認できず、**今回のAPI呼び出し、モデル使用量、API費用はいずれも0**。架空のSSEイベントを使った通信なしの確認では、要約用ブロック、回答用ブロック、最終Thinking内訳を同じメッセージに対応付けられた。実際の推論要約の取得、入力解釈や複数案への言及、受信時間は未検証。恒久実装では既存CLIの集計を維持し、個人契約を確認したAPI経路だけを明示選択できる形にする。既存の顧客環境、顧客データ、勤務先の認証情報は今回の実行材料に含まれていない。


## Windowsの個人用API認証

2026-12-08 JSTに、個人用APIを実験時に明示選択する小規模なランナーを作成した。従来のClaude Codeのサブスクリプション認証、Docker、既存実験のログ形式と集計は従来どおり。新しい経路の適用範囲は、現在単価を定義したモデルへの短いテキストのAPI呼び出し。

- Windows資格情報マネージャーの汎用資格情報に、現在のWindowsユーザー専用の項目 `ai-experiment-lab/anthropic` と `ai-experiment-lab/openai` を設ける。`CRED_PERSIST_LOCAL_MACHINE` は同じ端末の同じユーザーの後続ログオンで利用できる。実行時は、登録したユーザーと同じWindowsユーザーでランナーを起動する。この環境ではツールの既定サンドボックスと登録ユーザーが異なるため、実測時は承認付きで起動する。 [Windows資格情報のスコープ](https://learn.microsoft.com/windows/win32/api/wincred/ns-wincred-credentialw)
- AIが `pyw -3 -E -s -B -m ai_lab.windows_credentials --register anthropic` または `--register openai` で登録画面を開く。利用者は該当する個人用キーをマスク付き入力欄に入れて「登録・更新」を押す。再発行時も同じ画面で置き換える。登録・読み出しの両方でプロバイダーに合うキー形式を確認する。失効や期限切れはAPIの401で認証拒否として検出し、未登録、形式不一致、権限拒否の403、通信失敗とは別に扱う。401だけから失効と期限切れの内訳は特定できない。 [AnthropicのAPIキー](https://platform.claude.com/docs/en/manage-claude/api-keys)・[APIエラー](https://platform.claude.com/docs/en/api/errors)
- [ランナー](../ai_lab/personal_api.py)は選択したプロバイダーのキーだけをプロセス内で読み出し、`api.anthropic.com` または `api.openai.com` の固定ホストにTLSで送る。ソース、Git、ログ、コマンド引数、環境変数にキーを転記しない。TLS証明書とホスト名を検証し、リダイレクトは拒否する。OpenAI経路はResponses APIの非ストリーミング、標準料金、`store: false` を用いる。今回の実API検証はAnthropicだけを対象とした。 [OpenAI Responses API](https://developers.openai.com/api/reference/resources/responses/methods/create)・[Anthropic API](https://platform.claude.com/docs/en/api/overview)
- 実験の呼び出し回数・米ドル・経過秒を `Limits` で指定し、同じ `PersonalApi` インスタンスで逐次実行する。計数エンドポイントの入力見積もりが4,096トークン以下のとき、入力16,384トークンと指定した最大出力を費用として予約してから生成する。単価は標準料金で、ツール、キャッシュ、追加料金のある処理を使わない。SDKは導入せず、自動再試行は0回。中断や欠測で使用量を確定できない場合は予約を保持して次を停止する。今回の[検証スクリプト](../ai_lab/api_summary_probe.py)は別プロセスで総時間を制限し、生成前に試行記録を書き込む。新たな実験も同じインスタンスで予算を共有し、時間上限を強制する場合はワーカーを外側から終了できる形で起動する。 [Anthropic料金](https://platform.claude.com/docs/en/about-claude/pricing)・[OpenAIモデル料金](https://developers.openai.com/api/docs/models/gpt-6.1-terra)
- Windowsのダミー項目で保存・読み出し・削除を確認した。最初の実測前の計数では、登録時のプロバイダー検査の漏れにより異なるプロバイダー形式の値をAnthropicに1回送ってしまい、HTTP 401で停止した。生成0回、計数無料。プロバイダー検査を登録時と読み出し時に追加し、誤りを通信前に止めるテストを追加した。


## Anthropic個人用APIでの再実行

2026-12-08 JST。準備済みのスクリプトで、Haiku 5.5とOpus 5.5を各1回、合計1 USD、30分以内で確認する手順を再開した。最初のHaiku 5.5の事前確認で、Windows資格情報マネージャーの所定の項目に保存されていた値が、ランナーのAnthropic用形式検査を通らなかった。保存先の更新時刻と形式判定を確認し、API通信を始める前に停止した。キーの発行元や有効性は、このローカル検査からは特定できない。

この再実行で、AnthropicとOpenAIへのAPIリクエストは各0件。モデル生成0回、観測0件、使用トークン0、費用0 USD。ワーカーの停止までの記録は0.014秒。推論要約の有無、本文、生成に要した時間は未観測のため、両モデルとも未実施として扱う。実測に使う保存先へ個人用のAnthropic Consoleキーが登録された後、同じ試行条件で再開できる。


### 登録画面での保存確認

以前の登録ボタンとEnterキーの処理には画面を閉じる操作がなかった。入力は保存処理の前に消去され、捕捉した形式・保存エラーは画面内に表示していた。以前の画面が消えた原因は記録から特定できなかった。

登録画面とランナーは同じ `WindowsCredentials` を使う。Anthropicの保存先は `ai-experiment-lab/anthropic`。修正版では保存先を画面に表示し、書き込み後にランナーと同じ読み出し処理で保存値との一致を確認する。確認が済むと入力欄を消去し、結果を表示して「確認して閉じる」の操作を待つ。形式、書き込み、読み戻しのエラーは画面に表示し、マスク付きの入力を保持する。

Windows上でダミーを使い、画面操作・誤った形式・書き込みエラー・読み戻し不一致・成功表示・明示的な確認操作・ランナーによる同じ保存先からの取得を確認した。画面テスト3件、既存のAPIランナーテスト14件を実施。ダミー保存先は後片付け済みで、API呼び出しは0件。


利用者が新たにClaude Consoleで発行した個人用キーの形式を共有した。旧形式だけを認める検査では、新形式を保存・取得できなかった。登録と読み出しで共有する検査に `sk-ant-usr-` を追加し、従来の `sk-ant-api` も維持した。Windows上で両形式のダミーを画面から保存し、ランナーが同じ保存先から読み出せることを確認した。他プロバイダーとOAuth用のダミーは拒否した。 [同様の形式差を報告したHermesのIssue](https://github.com/NousResearch/hermes-agent/issues/133856)


## Claude Haiku 5.5とOpus 5.5でのストリーミング実測

2026-12-08 21:17:57 JSTに実行。個人用Anthropic Messages APIの版 `2026-10-21`、標準料金、`thinking.type=adaptive`、`display=summarized`、effort `medium`、最大出力2,048トークン、ツールなし。架空の引継ぎ会話について短い返信を依頼した。モデルに思考の説明は依頼していない。Haiku 5.5、Opus 5.5の順で各1回。開発側はCodexで、セッションのモデルIDと推論effortは未確認。 [実行コードと架空の会話](../ai_lab/api_summary_probe.py)・[Thinking設定](https://platform.claude.com/docs/en/build-with-claude/thinking)

両モデルで本文付きThinkingブロック1つと最終回答のテキストブロック1つを受信した。同じ `message_start` と `message_stop` の間で、Thinking本文を `thinking_delta`、回答を `text_delta` として独立に復元した。各試行の記録にはメッセージIDのSHA-256とブロック番号を保存した。両試行とも `stop_reason=end_turn`、ツールブロック0件。 [ストリーミング仕様](https://platform.claude.com/docs/en/build-with-claude/streaming)

| モデル | 入力 | 出力（うちThinking） | 本文付き差分（要約／回答） | 最初の要約／回答 | 生成リクエスト全体 | API換算額 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Claude Haiku 5.5 | 224 | 605（404） | 46／46 | 1.733秒／3.616秒 | 3.920秒 | 0.0003249 USD |
| Claude Opus 5.5 | 224 | 328（114） | 27／45 | 3.392秒／3.395秒 | 4.524秒 | 0.007456 USD |

入力は無料の事前計数でも各224トークンだった。実行全体は事前計数を含めて9.232秒。生成2回、入力448、出力933、うちThinking 518トークン。料金計算は標準単価とAPI応答の入力・出力を使用し、出力に含まれるThinkingを重ねて計上しない。合計 **0.0077809 USD** はAPI換算額で、実請求額は未照合。費用の事前予約は0.1091584 USD、上限は1 USD、再試行0回、OpenAI APIへの呼び出し0件。 [公式単価](https://platform.claude.com/docs/en/about-claude/pricing)・[無料の入力計数](https://platform.claude.com/docs/en/build-with-claude/token-counting)

- **Haiku 5.5**。要約には「青い箱」が屋外返却箱または予約本の受取箱を指す可能性、屋外返却箱の利用可否を確認する方針、利用者に暫定案内を出す方針が含まれた。最終回答では、二つの箱を挙げて確認を求め、案内を後から出すという暫定の文面を提案した。
- **Opus 5.5**。要約には同じ二つの解釈と、「待っている人」が予約本の受取を示唆するという暫定的な読みが含まれた。最終回答では箱と待っている人の両方を確認し、屋外返却箱の利用可否は未確認と伝えた。

この設定で、入力の解釈と回答方針への言及を含む公式の推論要約を2試行で観測した。ツール間の進捗通知を返す `display=updates` とは設定が異なり、今回の呼び出しにツールはない。取得した本文は要約であり、内部思考の全文や、応答に至る検討の網羅性は観測していない。各モデル1回のため、取得率、モデル間の速度差、要約表示自体の時間差は評価していない。既存のClaude Codeのサブスクリプション経路と直接APIには実行条件に差がある。 [推論要約と進捗通知の仕様](https://platform.claude.com/docs/en/build-with-claude/thinking)

実験基盤へ取り込む場合は、直接APIを明示選択した試行で、本文の有無、取得失敗、Thinking内訳を最終回答と同じ試行IDに記録する。本文はGit管理外のログに保存する。今回の技術確認では既存CLIランナー、B269、過去データを更新していない。


## 保存済みの観測と今後の利用

今回の成功分は、Git対象外の `results/personal_api_summary_probe_20261208/live-anthropic-reregistered/` にJSON 6ファイルで保管した。計画1件、送信前の記録2件、観測2件、実行集計1件。観測ファイルは計4,316バイトで、復元した推論要約と最終回答を `content[].type` と `index` で区別できる。同じ応答の識別には `message_sha256` を使い、モデル、使用量、差分数、受信時刻を照合できる。SSEのイベント原文と署名は保存していない。保存済みの本文を対象に、言及された解釈の比率や要約と最終回答の対応を調べるためのローカル再分析は、API呼び出しなしで行える。2件の本文、ブロックの順序、異なるメッセージIDのハッシュ、単価から再計算した費用の整合を確認した。

| 観測ファイル | サイズ | SHA-256 |
| --- | ---: | --- |
| `claude-haiku-5-5-observation.json` | 2,294バイト | `9de33ba6318e892c8c3aadc00340b162f39ae687a73df4c9997778d193fb7900` |
| `claude-opus-5-5-observation.json` | 2,022バイト | `81878ff2d5413a87aea726e56720fa5fe538dd60c41402aeff02bb372408d386` |

- 取得は任意。入力解釈や複数案への言及が実験の問いに関係する場合、事前登録で観測対象とする試行、取得条件、公開範囲を決める。個人用Anthropic APIのランナーでは `include_reasoning_summary=True` を指定した場合だけ要約本文を要求する。ストリーミングでは実測と同じ `analyze_stream` を利用できる。通常のClaude Code経路と既存集計は従来の方式で運用する。 [APIランナー](../ai_lab/personal_api.py)・[実測時のパーサー](../ai_lab/api_summary_probe.py)
- 保存時は、要約本文あり、取得対象だが本文が空またはブロックなし、設定で対象外、モデルや経路が非対応、実行失敗を区別する。推論トークンはAPIが返す使用量として独立に扱う。本文、最終回答、入力は非公開の試行記録に保管し、公開前に機密情報と個人情報を点検する。公開文書には条件、集計、必要なハッシュを示す。 [公開方針](PUBLICATION_POLICY.md)
- 直接APIを選ぶ場合は費用上限と時間上限を設定し、既存のサブスクリプション試行と比較する場合は実行経路の差を記録する。以前のログで本文が空だった試行に要約を後付けすることはできない。新たな実行が必要な場合は別条件として扱う。

### 最終レビューの確認範囲

認証情報は選択したプロバイダーのWindows項目から取得し、固定HTTPSホストへの認証に使う。ランナーはリダイレクトと自動再試行を行わず、回数・時間・予約費用を制限する。従来と新しいAnthropic Consoleキー形式は、画面からの登録とランナー側の読み出しをダミーで確認した。

最終レビューでは登録済みAnthropicキーとの完全一致と、実キーらしい文字列の有無を、Gitの全ローカル参照とreflogから到達する履歴、追跡中の作業ファイル、今回の保存ファイル、関連するローカルセッション記録、PowerShell履歴で調べた。確認範囲で一致は0件。OpenAIのWindows項目は未登録のため、完全一致確認は登録済みのAnthropicキーに限る。初回に異なるプロバイダー形式の値がAnthropicの計数リクエストに送信された事象は、上記の認証経緯に記録した。

最終版の全回帰テストは776件成功、5件スキップ、サブテスト2件成功。通常実行でスキップされたDocker隔離スモークテストは既存のローカルイメージで別実行し、4件成功。Windowsの登録画面テストは単独実行で4件成功し、全体実行でスキップされた新形式のダミーテストも通過した。この最終レビューでのモデル呼び出しは0回。
