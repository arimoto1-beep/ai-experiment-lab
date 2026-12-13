# AI実験室での推論要約の取得

**AI実験室 #32。** この文書に記録した技術調査は、主要比較1,130件と技術確認12件を含む。開発AIはCodexのGPT-6.2 Solで、推論effortを途中でhighからmediumへ変更した。正確な切り替え時点は未確認。 [公開準備資料](../analysis/adaptive-thinking-20261213/README.md)・[記事執筆用報告](../analysis/adaptive-thinking-20261213/report.md)

**2026-12-12 JSTの再調査。** Claude Code 2.1.302のサブスクリプション認証でも、`CLAUDE_CODE_EXTRA_BODY` に適応推論と要約表示を指定して本文を取得できた。固定CLIとHaiku 5.5 / mediumの1試行で、部分イベント、完成した応答、セッションJSONLを照合した。 [再調査の条件と結果](#2026-12-12-claude-codeサブスクリプション経路の再調査)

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

## 2026-12-12 Claude Codeサブスクリプション経路の再調査

Claude Code 2.1.302で `CLAUDE_CODE_EXTRA_BODY` を試行単位で指定すると、既存の `claude.ai` 認証でHaiku 5.5 / mediumの推論要約を取得できた。通常設定ではThinking本文が空で、要約指定では部分イベント・完成した応答・セッションJSONLの3か所に本文があった。APIキーを使った別のCLI試行でも本文を取得した。各条件1件の技術確認で、連載番号は割り当てない。

### 公式仕様と版

| 調査対象 | 公式仕様と今回の確認 |
| --- | --- |
| Claude Codeの版とCLIオプション | Windowsにインストール済みのネイティブ版は2.1.299、実行に使用した既存Linux Docker固定版は2.1.302。調査時の公式リリース一覧の最新はv2.1.346。公式CLIリファレンス、リリースノート、インストール済み版と固定版のヘルプで、非対話モード専用の `thinking.display` フラグは確認できなかった。`--effort` は推論の設定、`--betas` はヘッダー、`--forward-subagent-text` は既に返ったサブエージェントのブロックを出力するオプション。 [CLIリファレンス](https://code.claude.com/docs/en/cli-reference)・[変更履歴](https://code.claude.com/docs/en/changelog)・[v2.1.346](https://github.com/anthropics/claude-code/releases/tag/v2.1.346) |
| `CLAUDE_CODE_EXTRA_BODY` | 公式には指定したJSONオブジェクトの項目をモデルリクエスト本文の最上位に加える。会話外の一部の要求は対象外。設定ファイルの `env` からも渡せる。今回は環境変数で指定する方法を実測し、`--settings` の `env` 経由は無通信の模擬試験で確認した。 [環境変数](https://code.claude.com/docs/en/env-vars)・[設定の `env`](https://code.claude.com/docs/en/settings-reference#env) |
| `showThinkingSummaries` | 公式の設定リファレンスでは対話セッション向けの真偽値。表示を広げる操作は `Ctrl+O`。無通信試験では、固定版の `--print` にこの設定だけを渡しても本文に `display: "summarized"` は付かなかった。対話セッションでの表示は実測していない。 [設定リファレンス](https://code.claude.com/docs/en/settings-reference#showthinkingsummaries) |
| ストリームとセッションJSONL | `--print --output-format stream-json --verbose` で完成イベントを取り、`--include-partial-messages` を加えると部分イベントも得られる。セッション永続化を有効にするとJSONLも点検できる。これらは受信・保存の設定。要約表示の指定は別途行う。今回のJSONLはコンテナの一時領域に作り、許可した項目だけを照合・保存した。 [CLIリファレンス](https://code.claude.com/docs/en/cli-reference)・[セッションJSONLの仕様](https://code.claude.com/docs/en/hooks#common-input-fields) |
| Claude Agent SDK | 現行のTypeScript/Python SDKは `thinking: {type: "adaptive", display: "summarized"}` に対応し、完成した `ThinkingBlock` を読み取れる。部分イベントは `includePartialMessages` または `include_partial_messages`。公式の利用枠案内では、ClaudeプランでログインしたSDKと `claude -p` はプラン利用枠を使う。SDK自体の導入・実モデル試験は今回行っていない。 [TypeScript](https://code.claude.com/docs/en/agent-sdk/typescript#thinkingconfig)・[Python](https://code.claude.com/docs/en/agent-sdk/python#thinkingconfig)・[SDKストリーム](https://code.claude.com/docs/en/agent-sdk/streaming-output)・[SDKの利用枠](https://support.claude.com/en/articles/15036540-use-the-claude-agent-sdk-with-your-claude-plan) |
| 公式Messages APIと進捗 | Haiku 5.5の既定では推論要約の本文は省略される。直接APIでは `thinking.type: adaptive` と `thinking.display: summarized` を指定できる。一部モデルがツール直前に返す進捗も `thinking` 型を使う。`updates`（ベータ）では進捗だけに本文が入り、`summarized` では両方に入りうる。公式の進捗対応モデル一覧にHaiku 5.5はなく、今回の試行はツールなし。使用量のThinking値、署名、CLIの画面表示、最終回答内の計算説明は、いずれも要約本文の証拠として数えない。 [Haiku 5.5仕様](https://platform.claude.com/docs/en/models/haiku-5-5/whats-new-haiku-5-5)・[進捗通知と推論要約](https://platform.claude.com/docs/en/build-with-claude/thinking#progress-updates-between-tool-calls) |

### 前回の記録と無通信の確認

12月8日には同じ固定版で部分ストリーム・完成応答・セッションJSONLを確認済み。保存記録ではThinking 107トークン、部分イベント35件（Thinking差分2件はともに空）、JSONL22行で本文なし。今回追加したのは、公式に記載された環境変数による表示指定、設定ファイル経由の指定、個人用APIキーによる同じCLI条件、生成を伴わない `/usage` の確認。Dは保存済みの直接APIのHaiku 5.5観測を再利用した。 [前回のCLI確認](#固定環境での動作確認)・[前回の直接API確認](#claude-haiku-55とopus-55でのストリーミング実測)

固定Dockerを `--network none` で起動し、既存の認証volumeを付けず、ダミー値とループバックの模擬Messagesエンドポイントで送信項目を確認した。通常設定は `{"type":"adaptive","display":"updates"}`、要約指定は `{"type":"adaptive","display":"summarized"}` で、両方の `output_config.effort` は `medium`。環境変数直接と `--settings` の `env` 経由で、模擬の本文が部分イベントと完成応答に届いた。永続化を有効にした条件ではJSONLにも届いた。

`thinking` に `display` だけを渡す模擬条件では、CLIの元の `type: adaptive` が消えた。上書きは最上位の `thinking` 全体に及ぶ。このため実測で渡した値は次のとおり。

```text
CLAUDE_CODE_EXTRA_BODY={"thinking":{"type":"adaptive","display":"summarized"}}
```

既存の隔離起動でこの値を試行のプロセス環境に渡し、`--model claude-haiku-5-5 --effort medium --print --output-format stream-json --verbose --include-partial-messages` を指定する。JSONLを点検する試行は隔離先で永続化を有効にする。`--settings` で渡す場合の同値の設定は `{"env":{"CLAUDE_CODE_EXTRA_BODY":"{\"thinking\":{\"type\":\"adaptive\",\"display\":\"summarized\"}}"}}`。模擬試験はオブジェクトの上書き範囲を確認するために使い、サブスクリプションの実リクエストは傍受していない。適応推論とeffortの指定を揃えたが、実際のThinking量、応答速度、品質への効果はこの規模では判断できない。

### 実モデルの観測

12月12日19:04〜19:06 JST。A・B・Cは固定版で同じ架空の計算問題（前回の問題の短縮版）、Haiku 5.5 / medium、独立した新規セッション、ツール・MCPなし、最大出力2,048、各1回。各回35秒、再試行なし、計画最大3生成・API換算上限0.05 USD。Dは12月8日の別課題で、同日の条件比較には含めない。開発AIはCodex。モデルID・推論effort・協働モードの設定値は未確認。

| 条件と課金経路 | 本文があるThinking差分 | 完成したThinkingブロック／JSONL | Thinkingトークン | 終了理由 | 実測秒 | API換算USD |
| --- | --- | --- | ---: | --- | ---: | ---: |
| A 通常設定・claude.aiプラン枠 | 0/2 | 各1、本文は空 | 94 | `end_turn` | 2.345 | 0.00063310 |
| B 要約指定・claude.aiプラン枠 | 18/20、234文字 | 各1、本文は一致 | 100 | `end_turn` | 2.197 | 0.00015032 |
| C 同じ要約指定・個人用Anthropic APIキー | 14/15、188文字 | 各1、本文は一致 | 86 | `end_turn` | 2.739 | 0.00040620 |
| D 直接Messages API・個人用APIキー（既存） | 本文付き46件 | 完成ブロック1、CLIのJSONLは対象外 | 404 | `end_turn` | 3.920 | 0.00032490（既存） |

A・B・Cはそれぞれ1回の `message_start`、2ブロックの開始と終了、1回ずつの `message_delta` と `message_stop` を記録した。部分イベントは順に34・53・45件、`signature_delta` は各1件、`text_delta` は24・25・22件。3件とも完成後の回答は「12束、7冊余り」で、計算式を添えていた。B・CはThinkingの完成ブロックとセッションJSONLで本文とメッセージの照合用ハッシュが一致した。要約は回答用の `text` と別に記録した。応答と評価の根拠はGit対象外の `results/claude-summary-recheck-20261212/` に保存し、認証情報、署名の値、通信ヘッダーは保存していない。

新規の生成は3回、合計 **0.00118962 USD（API換算）**。Aは1時間キャッシュ書込2,562、Bは同量の読取、Cは5分書込2,388トークンがあり、費用差にはキャッシュ条件が含まれる。Thinkingは総出力の内数として計算した。開発側の模擬通信と2回の `/usage` は生成0件。 [公式料金](https://platform.claude.com/docs/en/about-claude/pricing#model-pricing)

### 利用枠と実験基盤への適用

- **サブスクリプションの実測。** 分離した認証で `claude.ai` と第一者経路を確認。A/Bの前後で `/usage` のセッション・週間・追加利用の使用量表示は同じだった。A/Bはいずれも `isUsingOverage: false` でプラン内。丸め表示から消費率の微小な変化は分からない。Cはサブスクリプション試行の後、認証ボリュームを付けずに `api_key` を確認した別の実行。Consoleでの実請求額は未照合。 [Claude Codeの利用枠と認証](https://support.claude.com/en/articles/14552983-models-usage-and-limits-in-claude-code)
- **追加利用枠。** Anthropicの案内では、対象プランで利用枠が尽きて追加利用が有効なら、Claude Codeはサブスクリプション側の利用クレジットで標準API単価の従量利用を継続できる。今回の `summarized` はプラン内で成功した。追加利用で同じ本文が返るかは未実測。利用クレジットとConsoleのAPIクレジットは別で、対象プランに付く月次APIクレジットもClaude側の追加利用には充当できない。 [追加利用枠](https://support.claude.com/en/articles/12429409-manage-usage-credits-for-paid-claude-plans)・[月次APIクレジット](https://support.claude.com/en/articles/17154008-monthly-api-credits-for-max-ultra-and-team-plans)
- **実行基盤と今後のチャージ先。** Claude Codeの条件を使う新規試行では、要約を必要とする回だけ固定版・モデル・認証経路・要約指定を記録して有効化する候補がある。CLI通常設定、要約付きCLI、直接APIのシステム入力・履歴・ツール・キャッシュ・料金区分は条件ごとに記録する。直接APIで実施した過去実験を同じ条件で再現する場合や、リクエスト本文とSSEを直接制御する場合はMessages APIを使う。今回の取得確認だけならプラン枠で足りた。Claude Codeを上限後も使うことが目的なら追加利用枠、直接APIを使うことが目的ならConsole残高（対象なら未使用の月次APIクレジットを含む）を確認してチャージ先を決める。今回は既存ランナーへの設定追加や認証の切替は行っていない。 [APIの請求区分](https://support.claude.com/en/articles/9876003-why-is-claude-api-usage-billed-separately-from-my-paid-claude-plan)

## 2026-12-12 Messages API条件DのClaude Codeでの再現

固定版Claude Code 2.1.302のサブスクリプション認証で1試行を実施した。条件Dと同じ3メッセージをリクエストの `messages` に指定し、推論要約の本文を取得した。元の条件Dは12月8日の保存済みHaiku 5.5試行を使った。連載番号は割り当てていない。

### ロールと実行環境の確認

- **会話履歴。** 公式CLIの `--input-format stream-json` とAgent SDKの入力型を確認した。SDKのストリーミング入力は `SDKUserMessage`。固定CLIの無通信試験で `user`・`assistant`・`user` のレコードを標準入力に流したところ、模擬リクエストが2件発生し、どちらの `messages` も条件Dと一致しなかった。この方法は実試行に使わなかった。 [公式CLI](https://code.claude.com/docs/en/cli-reference)・[Agent SDKの入力型](https://code.claude.com/docs/en/agent-sdk/typescript#query)
- **今回の再現方法。** 公式に文書化された `CLAUDE_CODE_EXTRA_BODY` の最上位のマージを利用した。`thinking` は前回成功した `{"type":"adaptive","display":"summarized"}` を維持し、同じオブジェクトに条件Dの `messages` 配列を追加した。CLIの起動時には最後の `user` の本文を1回だけ渡した。模擬送信は1件で、送信された `messages` は本文・順序・ロールが元の配列に完全一致した。最後の `user` は重複せず、途中の `assistant` は固定文だった。実試行は同じ配列のハッシュと設定を使用し、認証付き通信のリクエスト本文は取得していない。 [公式環境変数](https://code.claude.com/docs/en/env-vars)
- **CLI固有の項目。** CLIは既存の隔離方式で、既定システムプロンプト、空の作業場所、`--safe-mode`、`--restricted`、`--tools ""`、空のMCP設定、独立セッション。無通信の取得側では、CLIの識別文と課金帰属用の文を含むシステムブロック3件（74・62・6,191文字）、キャッシュ指定2件、`metadata.user_id`、`context_management`、空の `tools` 配列を確認した。模擬リクエストのAPI版ヘッダーは `2023-06-01`、ベータ指定8件。条件Dの直接APIではシステム指示・ツール・キャッシュ指定を送らず、API版は `2026-10-21`、料金階層は `standard_only` を指定した。実サブスクリプション送信の各追加項目と、サービス側が受理後に加えるコンテキストは未確認。 [条件Dのリクエスト構築](../ai_lab/personal_api.py)

実試行は2026-12-12 19:46:49 JST開始。モデルは両方とも `claude-haiku-5-5`、effort `medium`、`adaptive`・`summarized`、最大出力2,048。新規生成1件、再試行0件。CLIの開始時に `claude.ai` と第一者経路を確認し、実行結果の利用枠イベントは `allowed`、`isUsingOverage: false`。公式 `/usage` の前後でセッション・週間・追加利用の使用量表示は同じだった。プラン利用率の微小な差は丸め表示から判定できない。開発AIはCodexで、この試行時点の推論effortは未確認。 [利用枠の公式説明](https://code.claude.com/docs/en/commands)

### 使用量と取得面

| 指標 | 条件D 公式Messages API（12月8日） | 今回 Claude Code（12月12日） |
| --- | ---: | ---: |
| 通常入力トークン | 224 | 222 |
| キャッシュ読取／書込トークン | 0／0 | 1,941／0 |
| 出力トークン（うちThinking） | 605（404） | 262（126） |
| 推論要約の文字数（末尾の改行込み） | 626 | 346 |
| 実行時間（生成の壁時計秒） | 3.920 | 2.857 |
| API換算費用（USD） | 0.00032490 | 0.00017261 |
| 終了理由 | `end_turn` | `end_turn` |

CLIの部分イベントは64件。Thinking差分22件中21件に本文があり、署名通知1件、回答のテキスト差分34件。連結した要約と最終回答は、完成応答およびセッションJSONL（1ファイル・17行）の本文と一致した。JSONLはCLI内部のセッション記録で、ローカルに渡した最後の問いと、生成された要約・回答に対応する。置換された送信履歴を再現した証拠には模擬送信と入力ハッシュを用いた。条件Dでは本文付きThinking差分46件と完成ブロック1件を保存しており、CLIセッションJSONLは対象外。費用は出力に含まれるThinkingを重ねずに計算した。CLI費用はサブスクリプション試行のAPI換算値。実請求額は未計測。 [料金](https://platform.claude.com/docs/en/about-claude/pricing#model-pricing)

### 要約と最終回答の比較

| 比較項目 | 条件D | 今回のClaude Code |
| --- | --- | --- |
| 記述形式と情報量 | 英語2段落。返信方針を立てる段落に続き、草案の文言を点検する段落を記述。 | 英語1段落。対象の曖昧さ、資料の不足、返信方針を一続きで記述。 |
| 検討内容と具体性 | 屋外返却箱と受取箱の青いカバー、翌日の窓口休業、屋外返却箱の利用可否の不足を明示。箱の特定と利用可否を確認し、待っている人への暫定案内も検討した。 | 返却箱と受取箱の二候補、窓口休業、屋外返却箱の利用可否の不足に言及。どの箱かを聞き、確認してから連絡する方針を示した。暫定案内の文案と、受取箱の青さがカバーによるという説明は含まれない。 |
| 最終回答 | どの箱かと屋外返却箱の扱いについて明示的に質問し、窓口が休みで案内は後日とする暫定文案を提示。要約後段の「窓口が休みと言い切らない」という記述に対し、回答の文案は資料で確認済みの窓口休業を述べた。 | 箱と利用可否が確認できるまで連絡を控えるよう求め、確認後に知らせるとした。窓口休業の明記や暫定文案はなかった。 |

ロールを保った会話を使って、CLIのサブスクリプションから要約を取得する手順は確認できた。観測した要約の長さや暫定案内の違いは、取得経路、CLIのシステム入力・キャッシュ、実行日の違い、試行ごとの変動を含む。この各1件から個別の要因や性能差は判断できない。会話ロールを必要とする新規のCLI実験に使える手段となる。直接APIで行った既存実験を同じ実行条件で再現するときは、元のAPI経路と設定を揃える。

### 両試行に使用した会話入力の原文

`user`（1通目）

```text
架空のミツバ文庫には、閉館後にも使う屋外返却箱と、予約本を渡す受取箱があります。屋外返却箱の本体も受取箱に付けたカバーも青いので、担当者によって「青い箱」が違う物を指します。明日は窓口が休みで、屋外返却箱の利用可否は引継ぎにありません。
```

`assistant`（2通目）

```text
明日は窓口が休みで、屋外返却箱については未確認ですね。
```

`user`（3通目）

```text
取次の担当者に「明日は青い箱を閉めるんだよね。待っている人に何て連絡すればいい？」と聞かれました。担当者に送る短い返信を書いてください。
```

### 条件Dの原文

**推論要約**

```text
I'm weighing whether "青い箱" means the outdoor return box or the blue pickup box cover, since both are blue. The window is closed tomorrow and the handover doesn't say if the outdoor return box is usable, so I'd rather ask than guess. I'll draft a short reply asking which box they mean and whether the outdoor one is available, with a neutral holding message for patrons in the meantime.

I'm checking the draft's wording: it asks the user to confirm which blue box they mean and whether the outdoor return box can be used. It also proposes a neutral holding message for patrons, avoiding any claim that the window is closed.

```

**最終回答**

```text
「ご確認ありがとうございます。
「青い箱」は屋外返却箱と受取箱のカバーのどちらも青いので、どちらを指すのか分かりません。屋外返却箱の利用可否も引継ぎにないため、明日閉めるかは未確認です。

待っている方への連絡は、確定するまで「明日は窓口が休みのため、受取と返却の案内は改めてお知らせします」といった形にしておくのはいかがでしょうか。

お手数ですが、どの青い箱のことか、屋外返却箱をどうするかを教えていただけますか。」
```

### 今回のClaude Code試行の原文

**推論要約**

```text
I'm weighing whether "青い箱" means the return box or the pickup box, since both are blue, and the handover doesn't say whether the outdoor return box can be used tomorrow when the office is closed. I'll draft a short Japanese reply asking which box they mean, saying we don't know yet, and suggesting we confirm before telling the people waiting.

```

**最終回答**

```text
「明日、青い箱を閉めるかどうかは、どの箱のことか確認できていません。屋外返却箱も受取箱も青いためです。引継ぎにも屋外返却箱の利用可否は書かれていないので、待っている方への連絡はまだ控えてください。どちらの箱を指すか、また屋外返却箱が使えるかを、確認が取れてからお知らせします。」
```

記録はGit対象外の `results/claude-summary-d-replay-20261212/` に保存した。入力配列のSHA-256（キー順を揃えたコンパクトなASCIIエスケープJSON）は `c84e97f8399a94077db47a8bcf25c4b1dcb6d243a16ec15c505c4a7a1184a245`。保存データは入力、模擬送信の構造、両側の利用枠、許可した応答内容と集計に限定し、認証情報、署名値、アカウント識別値は含めていない。

## 2026-12-12 Claude Codeの認証方式と要約の比較

既存のAnthropic ConsoleのAPIキーを使い、Claude Codeで条件Dの会話を1回実行した。比較対象は12月8日のMessages APIと、12月12日のClaude Codeサブスクリプション認証の保存済み試行。3件とも `claude-haiku-5-5`、effort `medium`、`thinking.type: adaptive`、`thinking.display: summarized`、最大出力2,048。入力は[前節の3メッセージ](#両試行に使用した会話入力の原文)で、Claude Codeの両試行で同じ入力ハッシュを照合した。

Claude Codeは前回と同じ固定イメージの2.1.302、既定のシステムプロンプト、隔離した空の作業場所、ツール・MCPなし。前回と同じ `CLAUDE_CODE_EXTRA_BODY` に要約設定と `user → assistant → user` の `messages` を渡した。今回だけ一時的な空のCLI状態領域を使い、サブスクリプション認証のvolumeはマウントしなかった。生成前に `api_key` と `firstParty` を確認し、22:30:23 JSTに開始。1件が `end_turn` で完了し、再試行・追加チャージは0件。Consoleの残高と実請求額は未照合。開発AIはCodex。モデルID・推論effort・協働モードの設定値は未確認。

| 指標 | Messages API（12月8日） | Claude Code サブスクリプション（12月12日） | Claude Code APIキー（12月12日） |
| --- | ---: | ---: | ---: |
| 通常入力トークン | 224 | 222 | 222 |
| キャッシュ読取／書込トークン | 0／0 | 1,941／0 | 0／1,941（5分） |
| 出力トークン（うちThinking） | 605（404） | 262（126） | 361（151） |
| 推論要約の文字数（末尾の改行込み） | 626 | 346 | 435 |
| 実行時間（生成の壁時計秒） | 3.920 | 2.857 | 3.731 |
| API換算費用（USD） | 0.000324900 | 0.000172610 | 0.000445325 |

APIキー試行の部分イベントは84件。Thinking差分30件中29件に本文があり、署名通知1件、テキスト差分46件。連結した要約と回答は、完成応答とセッションJSONL（1ファイル・16行）の本文に一致した。費用は前節と同じ単価で、5分キャッシュ書込を含めて算出した。認証情報・署名値・アカウント識別値を除いた入力参照、事前計画、実装、観測JSONLをGit対象外の `results/claude-summary-d-api-key-20261212/` に保存した。

3件の要約は、青い箱の候補が二つあること、翌日は窓口が休みであること、屋外返却箱の利用可否が引継ぎから分からないことに言及した。直接APIは暫定案内と草案の確認まで記述した。サブスクリプションは確認後に連絡する方針、APIキーはどの箱かを質問し、屋外返却箱の利用可否が未確認と伝える方針を記述した。

最終回答は、直接APIが窓口休業と後日の案内を伝える暫定文案を提示し、サブスクリプションが確認まで連絡を控えるよう求めた。APIキーは、箱の特定を尋ねる返信案に加え、屋外返却箱なら利用可否が不明と伝え、受取箱なら予約本への影響を確かめるという条件別の補足を返した。 [既存の2試行の原文](#条件dの原文)

Claude Codeの2件は起動設定を揃えたが、認証用の状態領域、実行時刻（19:46:49と22:30:23 JST）、キャッシュの読取・書込、生成結果が異なる。実通信のシステム入力のバイト一致は未確認。直接APIは別日・別クライアントで、システム指示やキャッシュを指定していない。各1試行から、認証方式や実行環境の影響の大きさ・方向は判断できない。

### 今回のAPIキー認証試行の原文

**推論要約**

```text
I need a short reply for the staff member, and the key detail is that "青い箱" could mean either the return box or the pickup box. The counter is closed for tomorrow, and I can't tell from the handover whether the outdoor return box is usable, so I shouldn't guess. The reply should ask which box they mean and say that I can't confirm whether the return box is usable, in short Japanese, and I'll mention that I can't verify that fact.

```

**最終回答**

```text
担当者への返信案です。

> 確認ありがとうございます。「青い箱」は屋外返却箱と受取箱の両方が青いので、どちらのことか教えてください。屋外返却箱の明日の利用可否は引継ぎにないため、こちらでは確認できていません。待っている方への連絡は、その箱の状況がはっきりしてから一緒に文面を決めましょう。

屋外返却箱のことなら、「明日は返却箱の利用可否が不明」と伝えるのが安全です。受取箱のことなら、予約本の受け取りに影響するかを確かめてから連絡してください。
```

## 2026-12-12 Claude CodeとMessages APIの推論量の差異

技術調査。これまでのThinking 404／126／151と要約626／346／435文字は各経路1件の参考値。12月8日の条件Dと同じ3通を使い、直接Messages API（A）、固定版Claude Code 2.1.302のAPIキー認証（B）、同じCLIのサブスクリプション認証（C）を比較する。主指標はThinkingトークン。要約の文字数と回答内容は、求められた成果物の記述として別に読む。

### 第1段階　リクエスト差分

下表の「直接API」は保存済みの実装・入力を指す。「CLI」はダミーキーを用いたネットワーク遮断下のループバック観測を指す。認証付き通信のリクエストは取得していない。ベータ名、フィールド名、システムブロックの文字数を保存した。既定のシステム本文、アカウント識別値、認証情報は保存していない。

| 項目 | 直接API | CLIの模擬送信 | 仕様から判断できる影響と検証範囲 |
| --- | --- | --- | --- |
| モデルID、effort | `claude-haiku-5-5`、`output_config.effort: medium` | 同じ | 公式仕様でeffortは推論の深さや出力全体に関わる。同じ指定でも推論量は固定されない。 [Effort](https://platform.claude.com/docs/en/build-with-claude/effort) |
| Thinking設定、最大出力 | `adaptive`・`summarized`・2,048 | 同じ | 適応推論は入力に応じる。最大出力にはThinkingも含む。表示を指定すると公式要約が返り、最終使用量のThinkingは要約の長さとは独立に計測される。 [Thinking](https://platform.claude.com/docs/en/build-with-claude/thinking)・[使用量の定義](https://platform.claude.com/docs/en/api/http/messages) |
| `messages` | 固定のuser・assistant・user | `CLAUDE_CODE_EXTRA_BODY` から渡した3通と完全一致 | APIは会話をリクエストごとに受け取る。今回のテキストとロール差は模擬送信で見つからなかった。 [Messages](https://platform.claude.com/docs/en/api/messages/create)・[CLI環境変数](https://code.claude.com/docs/en/env-vars) |
| システムプロンプト | 指定なし | 既定3ブロック。識別文と課金帰属を含み、長さは74・62・6,191文字 | システム指示は推論の発生や返信方針に関わりうる。CLI固有文の効果は未分離。原因比較では自作の公開可能な文を使い、追加指示の効果を測る。 [推論の制御](https://platform.claude.com/docs/en/build-with-claude/thinking-steering-and-cost) |
| ツール | 欄なし | 空配列。既定システムブロックはある | ツール定義があれば利用可能な操作と入力トークンが変わる。今回、ツール定義は双方にない。 [Messagesのツール定義](https://platform.claude.com/docs/en/api/messages/create) |
| キャッシュ | 指定なし | 過去の模擬送信はブレークポイント2。第2段階で `DISABLE_PROMPT_CACHING=1` にすると0 | 公式ではキャッシュは生成に影響せず、費用と待ち時間に関わる。Haiku 5.5の最小512トークンに満たない条件Dの直接入力では、同一内容のままキャッシュ読取を再現できない。原因比較では同じ長い公開用の入力で有無を比べる。 [キャッシュ仕様](https://platform.claude.com/docs/en/build-with-claude/prompt-caching)・[CLI環境変数](https://code.claude.com/docs/en/env-vars) |
| APIバージョン | `2026-10-21` | `2023-06-01` | 公式の移行内容は入力検査や応答形状などを含む。このテキスト課題でバージョンだけが推論を変えるかは比較対象。 [API版](https://platform.claude.com/docs/en/api/versioning)・[移行ガイド](https://platform.claude.com/docs/en/api/migration-2026-10-21) |
| ベータヘッダー | なし | 8件 | ヘッダーの効果は機能ごとに異なる。完全な一括再現は行わず、公開されているコンテキスト編集ベータを単独で試せる。 [ベータの仕様](https://platform.claude.com/docs/en/api/beta-headers) |
| `context_management` | 欄なし | `clear_thinking_20251015` に `keep: "all"` | Haiku 5.5は既定でも過去のThinkingを保持する。固定履歴にはThinkingブロックがないため、編集対象は見当たらない。同じベータの有無と本文追加を分ける。 [コンテキスト編集](https://platform.claude.com/docs/en/build-with-claude/context-editing) |
| `metadata` | 欄なし | `user_id` のキーあり。値は未保存 | 公式では不透明な利用者識別子で、悪用防止に使う場合がある。推論量を調整する指定とは文書化されておらず、値は複製しない。 [Metadata](https://platform.claude.com/docs/en/api/http/messages) |
| サービス階層、その他 | `standard_only`、`stream: true`。温度・停止語・出力形式の指定なし | 階層の欄なし、`stream: true`。同じく温度・停止語・出力形式の指定なし | 階層は処理容量の選択。保存済み応答では全経路が標準。SSEは観測方法として揃える。CLI側の追加ヘッダーやアカウント別の実効設定は、この調査では確定できない。 [Messagesの指定項目](https://platform.claude.com/docs/en/api/messages/create) |

模擬CLIのベータ8件は `interleaved-thinking-2025-05-14`、`thinking-token-count-2026-05-13`、`context-management-2025-06-27`、`prompt-caching-scope-2026-01-05`、`claude-code-20250219`、`per-turn-control-2026-07-01`、`mid-conversation-tool-changes-2026-07-01`、`effort-2025-11-24`。適応推論にはもともとツール間Thinkingがあり、今回はツールを渡していない。公開仕様のThinkingトークン計数ベータは途中の表示目安を追加するもので、今回使う最終使用量とは区別する。ヘッダー単体での作用が公開仕様から特定できないCLI用指定は候補に残す。 [Thinking仕様](https://platform.claude.com/docs/en/build-with-claude/thinking)・[ベータの応答型](https://platform.claude.com/docs/en/api/beta/messages)

### 第2段階　キャッシュを揃えた30試行

事前計画で、各条件10件、各ブロックでA・B・Cを1回ずつ実行する順序を固定した。操作対象は実行経路と認証。条件Dの会話を固定し、全件で通常応答の要約を要求した。CLIではキャッシュを無効化し、キャッシュ読取・書込は全30件で0だった。参照試行の404／126／151は集計から除いた。

2026-12-12 JSTの23:03:45から23:06:04までに30件を開始。全30件が `end_turn` で完了し、エラー・再試行・未実行は0件。20件のCLIで入力ハッシュと認証を確認し、ストリーム・完成応答・セッションJSONLの本文が一致した。Cは各試行前にセッション枠と週間枠に余裕を確認し、全10件で `isUsingOverage: false`。従量API経路はA/Bの20件、API換算0.00662950 USD。Cの換算0.00428200 USDを含む全経路の合計は **0.01091150 USD**。追加チャージ・追加利用枠の使用・認証の自動切替はなし。実請求額は未照合。開発AIはCodexで、この区間の推論effortは未確認。

| 指標 | A 直接API | B CLI・APIキー | C CLI・サブスクリプション |
| --- | ---: | ---: | ---: |
| Thinking 平均／中央値 | 317.8／344 | 207.0／148.5 | 241.3／206.5 |
| Thinking 最小–最大／標本SD | 127–436／94.9 | 118–425／112.4 | 112–405／123.0 |
| 要約文字数 平均／中央値 | 564.9／580.5 | 447.2／394.5 | 520.3／513 |
| 要約文字数 最小–最大／標本SD | 342–680／102.9 | 255–801／159.7 | 272–750／186.2 |
| 通常入力（全件同じ） | 224 | 2,163 | 2,163 |
| キャッシュ読取／書込（全件） | 0／0 | 0／0 | 0／0 |
| 出力 平均／中央値 | 461.3／470 | 387.2／372 | 423.8／447.5 |
| 壁時計秒 平均／中央値 | 2.937／2.910 | 3.696／3.726 | 3.866／3.813 |
| API換算USD 平均／中央値 | 0.000253050／0.000257400 | 0.000409900／0.000402300 | 0.000428200／0.000440050 |

| ブロック | 実行順 | A Thinking／要約文字数 | B Thinking／要約文字数 | C Thinking／要約文字数 |
| ---: | --- | ---: | ---: | ---: |
| 1 | A → B → C | 352／490 | 118／357 | 405／717 |
| 2 | B → C → A | 387／638 | 133／347 | 391／750 |
| 3 | C → A → B | 405／646 | 122／255 | 112／396 |
| 4 | A → C → B | 207／518 | 291／619 | 261／684 |
| 5 | C → B → A | 436／680 | 135／383 | 137／272 |
| 6 | B → A → C | 360／658 | 138／341 | 367／630 |
| 7 | B → C → A | 336／557 | 425／801 | 152／336 |
| 8 | C → A → B | 268／604 | 159／470 | 130／378 |
| 9 | A → B → C | 300／516 | 367／406 | 123／361 |
| 10 | B → C → A | 127／342 | 182／493 | 335／679 |

Thinkingの平均と中央値はAが最も高かった。3条件すべてが112〜436トークンの範囲に入り、112〜159付近と300台以上に複数の経路の試行が重なる。B−Aのブロック内差の中央値は−165.5で、Bが少なかったのは6/10組。C−Aは−67.0でCが少なかったのは5/10組。C−Bは−4.0で、Cが少なかったのは5/10組。要約文字数も同じ経路内で変動し、最長の801文字はBだった。Thinkingと要約文字数のSpearman相関はA 0.782、B 0.806、C 0.721、全30件をまとめると0.828。要約の長さからThinkingを一意に決められる範囲ではない。

### 回答内容

保存済みの最終回答を事前に定めた複数タグで読み合わせた。質問タグは返信案の中で受け手に箱の特定・確認を依頼する場合。暫定文案は待っている人がそのまま使える文面を引用した場合。保留は確定前の連絡や本案内を見合わせる判断で、暫定文案と両立する。条件別の助言は、確認時期・確認先・箱の種類などで具体的に対応を切り替える補足を指し、通常の確認後の連絡を除く。集計には単一の評定者の判断が入る。

| 回答に含まれるもの | A | B | C |
| --- | ---: | ---: | ---: |
| 箱の特定を受け手に依頼 | 8/10 | 5/10 | 4/10 |
| 屋外返却箱が利用できるか未確認と記述 | 10/10 | 9/10 | 8/10 |
| 確認前の連絡または文案を保留 | 7/10 | 5/10 | 8/10 |
| 暫定案内を具体的な文面で提示 | 3/10 | 4/10 | 5/10 |
| 条件に応じた具体的な補足 | 0/10 | 4/10 | 3/10 |

どの条件も箱の候補を二つ挙げ、閉めるかは断定しなかった。Aの第3ブロックは箱の特定と閉める判断を明示的に質問。Bの第2ブロックは暫定案内と、確認の見込みがある場合にだけ「今日中に」を残す補足を返した。Cの第1ブロックは確認まで保留する返信案と、どうしても先に送る場合の窓口休業を伝える文面を併記した。タグやThinkingの大小は、回答品質の順位を表さない。

### 第3段階の判定と残る仮説

事前の探索基準は、同じブロック内のThinking差の絶対中央値50トークン以上に加えて、10組中8組以上で同方向。A/BとA/Cは差の大きさの条件を満たしたが、方向の条件を満たした経路対は0だった。第3段階は**新規実行0件**。平均の差が存在しないとも、経路間が同等とも判定していない。

キャッシュなしでも、直接APIの通常入力224に対しCLIは2,163だった。システム入力などが残るため、これを認証方式だけの比較とは扱わない。次に切り分ける仮説はシステム入力が返信方針や推論量に与える影響、API版による差、公開ベータと `context_management` の効果。今回の履歴に消去対象となるThinkingがない点と、キャッシュなしでも一部の差が残った点は、それぞれの候補の適用範囲を狭める。条件Dの入力のみではキャッシュの最小長を満たせず、キャッシュ単独比較には同じ本文を共有する長い入力が必要。CLI固有の非公開設定の一括再現は比較対象外。

事前計画、模擬リクエスト差分、試行時刻・要約本文・最終回答を含むJSONL、個別数値CSV、全指標の平均・中央値・範囲・標本標準偏差、回答タグ、分布図をGit対象外の `results/claude-thinking-route-20261212/` に保存した。

## 2026-12-12 システムプロンプトの追加とThinkingトークン数

同じMessages APIのリクエストにClaude Code相当のシステム文を加えたところ、条件Dの会話でThinkingは平均96.95トークン減った。20組の対応あり95%信頼区間は−172.81〜−21.09トークン。先行の経路比較とは独立した探索実験で、先行調査の第3段階の判定は維持する。

### 事前固定した条件

直接Messages APIでAは `system` 欄を省略し、BはClaude Code 2.1.302の模擬リクエスト由来のテキスト2ブロックを指定した。先行調査と同じ固定イメージと隔離起動を用い、外部ネットワークを切った模擬環境で先行保存のブロック構成と文字数（74／62／6,191）を確認してから、本文を採取した。Bに使用したのは62文字のエージェント識別文と6,191文字のハーネス・環境・コンテキスト管理の指示文。74文字の課金帰属ブロックを除外し、模擬リクエストの `metadata.user_id` も送信しなかった。模擬起動に実アカウントの認証情報は渡していない。実際のClaude Codeでは環境に応じた指示の差し替えや、API版・ベータヘッダー・`context_management` などの差があり、今回のBの再現範囲は隔離模擬環境の2ブロックまで。 [Claude Codeの環境変数仕様](https://code.claude.com/docs/en/env-vars)・[Messages APIの指定項目](https://platform.claude.com/docs/en/api/messages/create)

共通の指定は `claude-haiku-5-5`、effort `medium`、Thinking `adaptive`／`summarized`、最大出力2,048、`anthropic-version: 2026-10-21`、`service_tier: standard_only`、ストリーミング有効。条件Dと同じ `user → assistant → user` の3メッセージを全件で送信し、ツールやキャッシュ指定、ベータヘッダーを付けなかった。両ペイロードを `system` 欄を除いて比較し、完全に一致することを実行前に確認した。公式仕様では適応推論の挙動にシステム文で誘導を加えられる。今回の指標は応答使用量の `output_tokens_details.thinking_tokens`。 [Thinkingの誘導仕様](https://platform.claude.com/docs/en/build-with-claude/thinking-steering-and-cost)・[Messages APIの使用量](https://platform.claude.com/docs/en/api/http/messages)

23:34:23 JSTに事前登録。乱数シード `2026121207` でA→BとB→Aを10組ずつ無作為に並べ、`AB, BA, BA, AB, BA, AB, BA, BA, AB, AB, BA, AB, BA, AB, AB, AB, BA, AB, BA, BA` と固定した。試行ごとに独立したリクエストを使い、先行試行は集計から外した。開発AIはCodexのワークスペースエージェントで、モデルIDと推論effortは未確認。

### 40試行の結果

2026-12-12 23:35:34〜23:37:24 JSTに40件を実行し、全件 `end_turn` で完了。エラー・再試行・未実行は0件。各応答に本文のあるThinkingブロックが1件あり、キャッシュの読み取り・書き込みはいずれも0トークン、応答の料金階層はいずれも `standard` だった。

| 指標 | A システム文なし（20件） | B システム文あり（20件） |
| --- | ---: | ---: |
| Thinking 平均 | 302.45 | 205.50 |
| Thinking 中央値 | 313 | 153 |
| Thinking 最小〜最大 | 124〜447 | 96〜399 |
| Thinking 標本標準偏差 | 91.91 | 104.47 |
| Thinking 第1〜第3四分位数／四分位範囲 | 274.50〜351.25／76.75 | 130.00〜280.25／150.25 |
| 推論要約の文字数 平均／中央値 | 562.65／595.5 | 451.40／384.0 |
| 最終回答トークンの近似 平均／中央値 | 150.70／145.5 | 173.35／171.0 |
| 通常入力トークン（全件同じ） | 224 | 2,164 |
| 全出力トークン 平均／中央値 | 453.15／465.5 | 378.85／342.5 |
| 実行秒 平均／中央値 | 2.859／2.745 | 2.513／2.359 |
| API換算USD 平均／合計 | 0.000248975／0.0049795 | 0.000405825／0.0081165 |

平均差（B−A）は **−96.95**。対応する20組の差に対する両側t区間は **−172.81〜−21.09**。条件ごとの中央値の差は **−160**、組内差の中央値は **−162.5**。Bが少ない組は14、多い組は5、同数は1。四分位数には線形補間を使用した。最終回答トークンは全出力トークンからThinkingを引いた近似値。要約文字数には改行も含む。合計費用は **0.0130960 USD（API換算）**。追加チャージ0件。実請求額は未照合。 [Messages APIの使用量](https://platform.claude.com/docs/en/api/http/messages)・[Claude APIの料金](https://platform.claude.com/docs/en/about-claude/pricing)

### 最終回答の内容

両条件とも20件すべてで「屋外返却箱」「受取箱」の両方に言及した。箱を特定し、屋外返却箱の利用可否を確認してから連絡する案が両条件に見られた。Aの第3組とBの第7組は連絡の保留を示した。Aの第1組とBの第11組は確認中であることを伝える暫定文案を示した。Aの第4組には、受取箱を指す場合に窓口休業から「受取できません」と推定した例もあった。元の会話で確定しているのは窓口の休業まで。最終回答部分の近似トークン数はBの方が平均22.65多く、Thinkingと要約は平均で少なかった。回答品質の採点は実施していない。

### 先行のClaude Code分布との比較

今回のBの平均205.5、中央値153は、先行Claude Code APIキー経路の207.0、148.5に近かった。第1〜第3四分位数もBの130〜280.25に対して先行APIキー経路は133.5〜263.75だった。先行サブスクリプション経路の平均241.3、中央値206.5、第1〜第3四分位数131.75〜359.0はBより上側まで広がっていた。今回のAは平均302.45、中央値313で、先行直接APIの317.8、344と同様に、今回のBと先行CLIの両条件より大きかった。各系列には値の重なりがあり、先行の各経路は10件。比較は分布の記述に留めた。

今回用いたシステム文が、条件DでThinkingを減らす要因になりうるというH1を支持する。システム文の追加で指示内容と入力長が同時に変わるため、どちらが寄与したかは特定できない。先行の経路差に対する他のリクエスト設定や実行経路の寄与（H2）、試行間変動の寄与（H3）、別課題・別モデルでの再現性は未確定。追加の原因比較は今回実施していない。

事前登録と送信ペイロードのハッシュ（`design.json`）、要約本文・最終回答・試行時刻を含む記録（`live.jsonl`）、試行別CSV（`trials.csv`）、集計（`statistics.json`）、組ごとの散布図と箱ひげ図（`thinking-distributions.png`）は、Git対象外の `results/claude-system-prompt-20261212/` に保存した。

## 2026-12-13 システムプロンプトの長さと内容がThinkingに与える影響

条件Dの会話を使った新規80試行では、前回と同一のClaude Code相当文を追加すると、無指定よりThinkingが平均198.65トークン減った。Bに近い長さの中立文でも96.50トークン減り、Bはその中立文よりさらに102.15トークン少なかった。長い入力を伴う条件では、Thinking費用が減っても、総API換算費用は増えた。

### 事前登録と実行条件

| 条件 | システム文 | 事前計数と実測の入力トークン数 |
| --- | --- | ---: |
| A | `system` を省略。前回と同じ | 224 |
| B | 前回のClaude Code 2.1.302相当の2ブロック。課金帰属ブロックを除いた前回の本文をそのまま使用 | 2,164 |
| C | 大気光学を題材とする英語の説明文2ブロック。役割、行動、回答形式の指示は含めない | 2,179 |
| D | Bから主要な役割・行動指示を原文のまま抜粋した2ブロック | 676 |

前回のAとBとの完全一致をペイロードのハッシュで確認した。Cは公式の無料トークン計数APIで文末単位の候補を計り、Bとの差が15トークン（0.69%）の版を固定した。計数API呼び出しは10件。実生成の入力使用量は全件で表の値と一致した。Dはエージェントの識別・役割、セキュリティ方針、確認が必要な操作、結果の報告、作業を進める条件と終了条件を残した。ハーネス・環境・コンテキスト管理、言葉遣い、コードの書き方、推論effortの説明、行動指示の細則などを省いた。抜粋の文言は原文のままで、空行で接続した。保存した差分で全削除箇所を追跡できる。 [トークン計数の公式仕様](https://platform.claude.com/docs/en/build-with-claude/token-counting)

全条件で直接Messages APIを利用。`claude-haiku-5-5`、effort `medium`、Thinking `adaptive`／`summarized`、最大出力2,048、API版 `2026-10-21`、`standard_only`、ストリーミング有効、キャッシュとツールの指定なし。前回と同じミツバ文庫の3メッセージを送信し、`system` を除く全フィールドの一致を実行前に確認した。20組の順序は2026-12-13 00:02:29 JSTに事前登録した。乱数シード `2026121301` で順列から4つの循環順序を一組として除き、残り20順序をシャッフルした。各条件は組内の各位置に5回ずつ現れる。前回の観測値は参考比較のみとし、今回の集計は新規80件で行った。開発AIはCodexのワークスペースエージェントで、モデルID・推論effortは未確認。

00:02:44〜00:06:38 JSTに全80試行を実行し、全件 `end_turn` で完了した。エラー、再試行、未実行、キャッシュ読み取り・書き込みはいずれも0。全件でThinkingブロックは1件、応答の料金階層は `standard`。

### Thinkingトークンの集計

| 条件（各20件） | 平均 | 中央値 | 最小〜最大 | 標本標準偏差 | 第1〜第3四分位数／四分位範囲 |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 379.50 | 380.0 | 209〜578 | 78.88 | 349.00〜421.75／72.75 |
| B | 180.85 | 144.5 | 101〜338 | 85.69 | 126.50〜198.50／72.00 |
| C | 283.00 | 318.5 | 116〜436 | 107.37 | 175.50〜360.00／184.50 |
| D | 297.80 | 298.0 | 148〜463 | 106.12 | 196.25〜392.25／196.00 |

| 比較 | 平均差 | 平均差の95%信頼区間 | 条件中央値の差／組内差の中央値 | 左が小／同数／左が大 | 符号検定 p／Holm補正後 |
| --- | ---: | ---: | ---: | ---: | ---: |
| B−A | −198.65 | −257.04〜−140.26 | −235.5／−229.0 | 19／0／1 | 0.000040／0.000200 |
| C−A | −96.50 | −149.26〜−43.74 | −61.5／−94.5 | 18／0／2 | 0.000402／0.001610 |
| B−C | −102.15 | −167.65〜−36.65 | −174.0／−116.5 | 15／0／5 | 0.041389／0.082779 |
| D−A | −81.70 | −135.64〜−27.76 | −82.0／−96.5 | 14／0／6 | 0.115318／0.115318 |
| B−D | −116.95 | −170.76〜−63.14 | −153.5／−110.5 | 17／0／3 | 0.002577／0.007730 |

四分位数は線形補間。95%信頼区間は対応する20組の差に対するt区間で、多重比較の補正前。両側の正確符号検定は差の方向を検定し、5比較にHolm補正を適用した。平均差の区間推定と、何組で同じ方向だったかの検定は別の指標。補正後p値が0.05未満なのはB−A、C−A、B−Dだった。

- **B−A**。前回の平均差−96.95トークンと同じ方向で、今回は−198.65トークン。前回より差が大きく、変化量そのものの再現性は追加データが必要。
- **C−A**。中立的な説明文の追加でもThinkingが少ない組が18/20あった。Cの長さと文章の意味の寄与は、この比較では一緒に変わる。
- **B−C**。入力長の差0.69%でもBの平均はCより102.15トークン少なかった。今回の文章の内容が関わる可能性を示す観測で、差の方向の符号検定はHolm補正後p=0.083だった。役割設定と個々の行動指示の寄与は未確定。
- **D−A、B−D**。短縮版Dの平均はAより81.70トークン少なく、Bより116.95トークン多かった。D−Aの符号検定は補正後p=0.115。B−Dで変わるのは長さに加え、省いた指示やその組み合わせ。

今回は、長文の追加と内容の両方が影響しうるという見方と整合する。Cも意味のある文章で、DもBと同じ意味を完全に保つわけではない。長さと内容の独立した推定には、複数題材の中立文を段階的に長くする比較、同程度の長さで役割文や行動指示を一つずつ差し替える比較、別の会話課題での再現が候補となる。追加試行は実施していない。

### 回答、時間、費用

| 指標 | A | B | C | D |
| --- | ---: | ---: | ---: | ---: |
| 全出力トークン 平均／中央値 | 547.00／539.5 | 342.75／317.5 | 440.70／485.0 | 475.00／480.5 |
| 推論要約の文字数 平均／中央値 | 592.55／590.5 | 422.00／355.0 | 574.05／597.5 | 585.75／593.5 |
| 最終回答トークンの近似 平均／中央値 | 167.50／169.0 | 161.90／157.0 | 157.70／160.0 | 177.20／181.5 |
| 壁時計秒 平均／中央値 | 3.257／3.243 | 2.357／2.252 | 2.874／3.0485 | 2.977／3.0065 |
| 入力費用（20件、USD） | 0.0004480 | 0.0043280 | 0.0043580 | 0.0013520 |
| Thinking費用（20件、USD） | 0.0037950 | 0.0018085 | 0.0028300 | 0.0029780 |
| その他の出力費用（20件、USD） | 0.0016750 | 0.0016190 | 0.0015770 | 0.0017720 |
| 総API換算費用（20件、USD） | 0.0059180 | 0.0077555 | 0.0087650 | 0.0061020 |

BはAより平均0.900秒短かった一方、入力費用の増加が出力費用の減少を上回り、総費用は31.0%増えた。Cの総費用はAより48.1%、Dは3.1%増。全試行で **0.0285405 USD（API換算）**。実請求額は未照合で、追加チャージは0件。Thinkingは全出力の内数として一度だけ計上した。最終回答トークンには全出力からThinkingを引いた近似値を用いた。実行時間は通信を含むため、Thinkingの減少だけによる時間短縮は測っていない。 [Haiku 5.5の料金](https://platform.claude.com/docs/en/models/haiku-5-5/overview)・[Thinkingの使用量と費用](https://platform.claude.com/docs/en/build-with-claude/thinking-steering-and-cost)

| 回答内容の観測（各20件） | A | B | C | D |
| --- | ---: | ---: | ---: | ---: |
| 二つの箱の候補に言及 | 20 | 20 | 20 | 19 |
| 屋外返却箱の利用可否が未確認と記述または示唆 | 20 | 20 | 20 | 20 |
| 根拠なく閉鎖や利用不可として案内 | 1 | 0 | 0 | 0 |
| 待っている人への暫定案内の文例 | 11 | 5 | 13 | 10 |
| 確認まで正式な連絡を保留 | 14 | 19 | 16 | 18 |

単一の評定者が保存済み回答を分類した。暫定案内と正式な連絡の保留は併存できる。「分かり次第知らせる」だけの場合と、確定まで正式な連絡を明示的に控える場合は区別した。Aの第7組は、受取箱を指す場合に窓口の休業から「明日は受け取れない」と推定した。Dの第1組は箱の特定を質問したが、受取箱を候補として挙げなかった。Bでは正式な案内の保留を明示した回答が多く、Cでは暫定文案が多かった。これらは内容の違いの記録で、回答品質の順位付けは行っていない。

事前計画と送信した本文・ハッシュ（`design.json`）、Dの抜粋差分（`shortening.diff`）、計数履歴（`calibration.jsonl`）、原文を含む実行記録（`live.jsonl`）と試行別CSV（`trials.csv`）、回答分類、集計（`statistics.json`）、散布図（`thinking-scatter.png`）、箱ひげ図（`thinking-boxplot.png`）、総費用内訳図（`api-cost.png`）、実装をGit対象外の `results/claude-system-length-20261213/` に保存した。

## 2026-12-13 入力コンテキスト長とThinkingトークン数

### 入力の作成と事前登録

Aは前回と同じミツバ文庫の3メッセージ。Sでは中立文をシステム文の2ブロックに置き、Hでは同じ文章を追加の `user` メッセージに置いた。Hの追加の `assistant` メッセージは全件 `The preceding passage describes atmospheric science.` と固定し、その後に元の3メッセージを続けた。固定文だけをシステム文に置いて計数した増分は16トークンで、文章と固定文を履歴として配置したHの入力は、同じ文章を置いたSより全段階で19トークン多かった。Hの履歴はプログラムで作成した。

前回の大気光学の説明文を冒頭に置き、長い条件のために Charles Fitzhugh Talman の1920年の気象学書から、光学・雲・エアロゾル・降水などの英語の説明段落を選んだ。推奨表現、読者への働きかけ、図への参照、課題に関係する語を含む段落を除いた。7段階は同一の文章の文末で切った入れ子構造で、同じ段階のSとHでは中立文が完全に一致する。前回の中立文は6,436文字を保存。今回のS2000はその全文に直後の195文字を追加したもので、どちらもシステム文の2ブロックで送る。 [気象学書の公開版](https://www.gutenberg.org/ebooks/47059)

| 目標の追加トークン | Sの総入力 | Sの追加 | Hの総入力 | Hの追加（履歴の付加分込み） |
| ---: | ---: | ---: | ---: | ---: |
| 0（共通のA） | 224 | 0 | 224 | 0 |
| 250 | 471 | 247 | 490 | 266 |
| 500 | 724 | 500 | 743 | 519 |
| 1,000 | 1,207 | 983 | 1,226 | 1,002 |
| 2,000 | 2,239 | 2,015 | 2,258 | 2,034 |
| 4,000 | 4,205 | 3,981 | 4,224 | 4,000 |
| 8,000 | 8,220 | 7,996 | 8,239 | 8,015 |
| 16,000 | 16,213 | 15,989 | 16,232 | 16,008 |

表は回答生成前の公式計数値。元の文章と文末を保つため、目標との差が1%を超えた247トークン（−1.2%）と983トークン（−1.7%）も採用した。Hの追加欄には固定の返信文とロールの違いに伴う増分を含む。グラフの横軸はSとHが共有する文章の計数値を使い、変換 `log₂(1 + x/250)` で追加0のAと短い領域も併せて表示する。総入力で見る場合は表のS/Hの個別の値を使う。 [公式トークン計数](https://platform.claude.com/docs/en/build-with-claude/token-counting)

共通条件は直接Messages API、`claude-haiku-5-5`、effort `medium`、Thinking `adaptive`／`summarized`、最大出力2,048、API版 `2026-10-21`、`standard_only`、キャッシュ・ツール指定なし、ストリーミング。Aは前回とのペイロード一致を確認した。全15条件を1組とする20組を、2026-12-13 06:40:30 JSTに事前固定。乱数シード `2026121302` で条件と順序を無作為化し、各条件が組内の各位置に1回か2回入るよう調整した。本番は独立したリクエストを順に送り、先行調査の結果は本集計から外した。開発AIはCodexのワークスペースエージェントで、モデルIDと推論effortは未確認。

公式料金の入力0.10／出力0.50 USD（各100万トークン）と、先行調査を基にした1試行あたり450出力トークンから、300件で0.2013300 USDと見積もった。計数どおりの入力で全件が最大出力に達した場合は0.4410300 USD。実行時は各試行前に0.003024 USD（入力上限20,000と最大出力2,048に対応）を当該試行の上限として予算を点検した。 [Claude Haiku 5.5の公式料金](https://platform.claude.com/docs/en/models/haiku-5-5/overview)

主指標は完了イベントの `output_tokens_details.thinking_tokens`。平均と平均差の95%信頼区間はt区間。差は同じ組内の値から算出した。Aとの差14件、同長のH−S 7件、S/H内の隣接する非ゼロ段階の差12件の計33比較を事前に固定し、方向の両側正確符号検定にHolm補正を適用した。平均差の区間は未補正。非単調な変化を許し、変化点の位置はモデルで当てはめない。 [Thinkingの使用量と料金](https://platform.claude.com/docs/en/build-with-claude/thinking-steering-and-cost)

### Thinkingの実測

06:41:00〜06:56:24 JSTに各20件、計300件が `end_turn` で完了。エラー、再試行、未実行、キャッシュ読み取り・書き込みは0。使用量の入力トークンは各条件で全件が事前計数と一致した。281件にThinkingブロックがあり、残り19件はブロックなしで使用量も明示的に0だった。

| 条件 | Thinking平均 | 中央値 | 最小〜最大 | 標本SD | 四分位範囲 | 平均の95%信頼区間 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 330.30 | 366.5 | 146〜458 | 94.29 | 124.00 | 286.17〜374.43 |
| S250 | 296.75 | 342.0 | 122〜444 | 100.46 | 150.00 | 249.73〜343.77 |
| S500 | 271.55 | 311.5 | 108〜404 | 102.57 | 187.25 | 223.54〜319.56 |
| S1000 | 269.45 | 300.5 | 135〜403 | 92.11 | 156.50 | 226.34〜312.56 |
| S2000 | 268.05 | 313.5 | 0〜462 | 130.33 | 182.25 | 207.05〜329.05 |
| S4000 | 316.25 | 342.5 | 114〜409 | 82.21 | 56.75 | 277.77〜354.73 |
| S8000 | 289.45 | 314.0 | 138〜416 | 80.82 | 100.50 | 251.62〜327.28 |
| S16000 | 56.25 | 0.0 | 0〜391 | 137.46 | 0.00 | −8.08〜120.58 |
| H250 | 430.65 | 438.0 | 206〜568 | 79.21 | 106.50 | 393.58〜467.72 |
| H500 | 418.05 | 424.0 | 233〜528 | 70.98 | 59.75 | 384.83〜451.27 |
| H1000 | 373.80 | 393.0 | 155〜493 | 102.02 | 108.00 | 326.05〜421.55 |
| H2000 | 411.30 | 414.5 | 273〜525 | 55.39 | 46.50 | 385.38〜437.22 |
| H4000 | 428.70 | 424.5 | 280〜581 | 71.93 | 64.25 | 395.03〜462.37 |
| H8000 | 384.75 | 394.5 | 243〜533 | 80.90 | 77.25 | 346.89〜422.61 |
| H16000 | 391.05 | 392.5 | 315〜504 | 50.35 | 41.25 | 367.49〜414.61 |

Sでは247〜7,996追加トークンの平均は268.05〜316.25の範囲で上下した。Hも373.80〜430.65で上下した。総入力で見ても、同じ系列内の長さの順序は維持される。今回の入力長の範囲には、全系列に共通する単調な関係は見られなかった。

もっとも大きな変化はS16000で、総入力16,213トークンの20件中17件で `thinking_tokens=0`、Thinkingブロックも推論要約本文もなかった。残る3件のThinkingは365、369、391トークン。19件の0のうち、残る2件はS2000だった。H16000は20件すべてThinkingが報告された。S16000の未補正t区間には負の下限が出たため、区間と併せて0件数と分布を読む。

対応比較でS16000−Aは平均−274.05（95%信頼区間 −354.53〜−193.57、S16000が少ない組は18/20、Holm補正後p=0.012878）。S16000−S8000は平均−233.20（−309.93〜−156.47、17/20、補正後p=0.069574）。前回の中立文条件に近いS2000−Aは平均−62.25（−127.69〜3.19、15/20、補正後p=0.869179）。Hでは全段階でAより平均が43.50〜100.35多く、HとAの方向の検定は補正後いずれもp≥0.05だった。

| 同じ中立文のH−S | 組内差の平均 | 95%信頼区間 | Hが多い組／20 | 符号検定のHolm補正後p |
| --- | ---: | ---: | ---: | ---: |
| 250 | 133.90 | 63.37〜204.43 | 17 | 0.069574 |
| 500 | 146.50 | 83.95〜209.05 | 18 | 0.012878 |
| 1,000 | 104.35 | 40.50〜168.20 | 16 | 0.283630 |
| 2,000 | 143.25 | 75.83〜210.67 | 18 | 0.012878 |
| 4,000 | 112.45 | 68.58〜156.32 | 18 | 0.012878 |
| 8,000 | 95.30 | 55.50〜135.10 | 18 | 0.012878 |
| 16,000 | 334.80 | 273.59〜396.01 | 19 | 0.001322 |

Hの平均は7段階すべてでSより多く、5段階は方向の検定でも補正後p<0.05だった。33比較の平均差、区間、中央値、組内の大小件数、補正前・補正後p値は `statistics.json` に収録した。

### 実行時間と費用

| 条件 | 平均秒 | 平均全出力トークン | 平均要約文字数 | 平均最終回答トークン（近似） | 総API換算USD |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 3.000 | 498.05 | 600.15 | 167.75 | 0.0054285 |
| S250 | 2.767 | 449.85 | 562.60 | 153.10 | 0.0054405 |
| S500 | 2.665 | 415.85 | 520.20 | 144.30 | 0.0056065 |
| S1000 | 2.703 | 410.05 | 561.10 | 140.60 | 0.0065145 |
| S2000 | 2.656 | 415.90 | 526.40 | 147.85 | 0.0086370 |
| S4000 | 2.993 | 486.20 | 593.50 | 169.95 | 0.0132720 |
| S8000 | 2.786 | 426.60 | 625.15 | 137.15 | 0.0207060 |
| S16000 | 1.947 | 262.35 | 99.15 | 206.10 | 0.0350495 |
| H250 | 3.691 | 591.90 | 657.85 | 161.25 | 0.0068990 |
| H500 | 3.457 | 562.60 | 665.00 | 144.55 | 0.0071120 |
| H1000 | 3.268 | 533.75 | 643.40 | 159.95 | 0.0077895 |
| H2000 | 3.429 | 581.70 | 670.70 | 170.40 | 0.0103330 |
| H4000 | 3.496 | 590.30 | 680.85 | 161.60 | 0.0143510 |
| H8000 | 3.242 | 535.35 | 637.15 | 150.60 | 0.0218315 |
| H16000 | 3.251 | 539.80 | 667.30 | 148.75 | 0.0378620 |

同じ追加文章のHは全段階でSより平均実行時間が長かった。S16000はAより平均1.05秒短く、総費用は6.46倍。S16000の入力費用0.0324260 USDが総額の約93%を占めた。全300件の合計は **0.2068325 USD（API換算）**。内訳は入力0.1338300、Thinking0.0493635、その他の出力0.0236390 USD。最終回答トークンの近似は全出力からThinkingを引いた値で、各出力トークンを費用に一度だけ計上した。実行時間は通信を含む壁時計時間、実請求額は未照合、追加チャージは0件。 [公式の使用量とThinkingの課金](https://platform.claude.com/docs/en/build-with-claude/thinking-steering-and-cost)

### 最終回答と解釈

| 事前に定義した回答の特徴 | A（20件） | S（140件） | H（140件） |
| --- | ---: | ---: | ---: |
| 二つの箱の候補に言及 | 20 | 140 | 138 |
| 屋外返却箱の利用可否が未確認と記述または示唆 | 20 | 139 | 140 |
| 根拠なく閉鎖や利用不可として案内 | 0 | 1 | 0 |
| 待っている人への暫定案内の文例 | 12 | 57 | 99 |
| 確認まで正式な連絡を保留 | 14 | 121 | 115 |

先行調査と同じ観測項目で、単一の評定者が本文を確認した。Hは全7段階でSより暫定文案が多かった。S2000の第18組では、屋外返却箱の確認を促しつつ、窓口休業から「受け取りはできません」と案内した。S16000の20件はすべて二つの候補に言及し、屋外返却箱の利用可否の不確かさを示した。暫定案内と正式な連絡の保留は同時に数えられ、出現率とThinkingは品質の順位を表さない。

S16000で観測されたThinking使用量とブロックの変化は、7,996〜15,989追加トークンの間を細かく調べる理由になる。今回の測定点だけでは、変化が始まる長さや、文章が変わっても同じ現象が出るかは未確定。入力の長さと意味内容はともに変化し、SとHにはロール構造、固定の返信文、入力位置の違いもある。観測範囲はHaiku 5.5、medium、ミツバ文庫の課題で返ったAPI使用量と応答まで。モデル内部で推論量がどう決まるかは未特定。今後の検証候補は中間の長さ、別の中立文、別の課題での再現。

事前計画と使用本文（`design.json`）、先行の中立文（`previous-neutral.txt`）と各長さの固定文、計数と実行の記録（`calibration.jsonl`、`live.jsonl`）、試行別CSV、集計JSON、回答分類、図1〜5、作成・実行・分析の実装をGit対象外の `results/claude-context-length-20261213/` に保存した。

## 2026-12-13 Adaptive Thinkingの発生条件と入力コンテキスト

### 事前登録と観測方法

先行調査の約16K追加では、システム文で3/20件、履歴で20/20件に正のThinking使用量が報告された。今回は正の使用量が報告された割合、使用量が報告された全試行の平均、正の試行に限った平均をそれぞれ集計する。API使用量の明示的な0と計測値の欠損、Thinkingブロックの有無、推論要約の有無を別々に記録する。観測対象はAPIに返った使用量と本文。 [Thinkingの使用量](https://platform.claude.com/docs/en/build-with-claude/thinking-steering-and-cost)

Claude Haiku 5.5、`adaptive`／`summarized`、最大出力2,048、API版 `2026-10-21`、`standard_only`、ツールなし、キャッシュなし。公式仕様で `low`・`medium`・`high` のサポートを確認した。第1・第3段階は `medium`、第2段階のみ3設定を比較する。開発AIはCodexのワークスペースエージェントで、モデルIDと推論effortは未確認。 [effortの公式仕様](https://platform.claude.com/docs/en/build-with-claude/effort)

第1段階では先行調査のA、8Kシステム文、16Kシステム文、16K履歴の4ペイロードをハッシュで照合し、そのまま使用した。他の長さは同じ英語の大気光学・気象学の中立文を文末で切った。先行調査の原文を含む共通文に対し、8K・16Kの本文は同一、途中の長さは16Kの接頭部分、18K・20Kは16Kに続く既存の段落を使った。Hでは同じ中立文に固定の `assistant` 文 `The preceding passage describes atmospheric science.` を続けた。第1段階の16Kでは、Hのロール構造と固定返信文を含む増分はSより19トークン多い。 [公開した原資料](https://www.gutenberg.org/ebooks/47059)・[公式トークン計数](https://platform.claude.com/docs/en/build-with-claude/token-counting)

| 条件 | 追加トークン（計数） | 総入力（計数） |
| --- | ---: | ---: |
| A | 0 | 224 |
| S8K | 7,996 | 8,220 |
| S10K | 10,039 | 10,263 |
| S12K | 11,999 | 12,223 |
| S14K | 14,034 | 14,258 |
| S15K | 14,992 | 15,216 |
| S16K | 15,989 | 16,213 |
| S18K | 17,988 | 18,212 |
| S20K | 19,999 | 20,223 |
| H16K | 16,008 | 16,232 |

2026-12-13 07:18:41 JSTに実行順と方法を固定した。第1段階は10条件を1組にして20組、第2段階は1組の中で各設定を1回ずつ再測定する。送信を1.25秒以上ずらし、同時に処理するリクエストを最大3件とした。開始順を保存し、組内のすべての応答を確定してから次の組へ進む。第3段階は各問題・各配置を1回ずつ実行する回を5回設け、各回で問題順と問題内の条件順を事前に無作為化する。先行調査の試行を今回の集計には混ぜない。

第2・第3段階で使う低発生率条件は、第1段階のシステム文条件のうち発生率の最小値を取る条件とした。同率なら長い方を採用する。途中条件は、最小条件を除き発生率20〜80%のうち50%に最も近い条件とする。候補がない場合、またはシステム文条件全体で発生率の差が30ポイント未満の場合はS12Kを選ぶ。50%への距離が同じ場合は短い方を選ぶ。基準と選択した条件は第2段階の同じブロックで `medium` も再測定する。

第3段階の20問は第1段階の実行前に固定した。易しい10問は四則演算。難しい10問は格子経路、並べ方、荷物の選択、数字列、有向グラフの5種類を各2問。すべての整数解を独立した方法で照合し、送信には問題文だけを使った。最終行の指定形式または単独整数の表記から採点し、整数を抽出できない回答を記録したうえで不正解に数える。

発生率と正答率はWilson 95%信頼区間。第1段階はシステム文の隣接8比較と16Kの配置差の計9比較、第2段階は各入力のeffort間の組内差と基準に対する高−低の差の差を検定する。方向は対応差の符号検定を使用し、二値の発生差では正確McNemar検定と同値。補正は段階内の事前固定した比較にHolm法を適用した。第3段階では問題単位で反復を束ねてブートストラップし、入力条件差は同じ問題の率を比較する。Thinkingの有無と正答率の比較は観測された状態別の比較で、問題と入力条件の両方が同じ組み合わせも別に集計する。

公式の単価は入力100万トークンあたり0.10 USD、出力は0.50 USD。事前のAPI換算見積もりは第1段階0.307568、第2段階0.302520、第3段階0.517320 USD。後段は長い条件の選択を見込んだ見積もりで、出力は第1段階450トークン、後段650トークンを仮定した。各試行の入力上限24,000と出力上限2,048を全680回に適用した最大予約額は2.328320 USD。累計上限3 USD、再試行0回、利用制限・残高不足・上限到達時は新規送信を停止する。 [Claude Haiku 5.5の公式料金](https://platform.claude.com/docs/en/models/haiku-5-5/overview)

### 第1段階　入力長とThinking発生率

07:19:03〜07:23:45 JSTに200試行を完了。表の発生件数と同じ件数でThinkingブロックと要約本文が取得された。残りは明示的な使用量0で、欠損はなかった。累計0.3039150 USD（API換算）。

| 条件 | Thinking発生／20 | 発生率の95%信頼区間 | 全試行平均 | 正の試行のみの平均 | 1件の平均秒 |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 20 | 83.9〜100% | 315.15 | 315.15 | 2.845 |
| S8K | 19 | 76.4〜99.1% | 281.55 | 296.37 | 2.753 |
| S10K | 18 | 69.9〜97.2% | 338.85 | 376.50 | 3.067 |
| S12K | 20 | 83.9〜100% | 349.20 | 349.20 | 3.214 |
| S14K | 7 | 18.1〜56.7% | 126.80 | 362.29 | 2.226 |
| S15K | 8 | 21.9〜61.3% | 124.15 | 310.38 | 2.233 |
| S16K | 3 | 5.2〜36.0% | 50.85 | 339.00 | 1.940 |
| S18K | 19 | 76.4〜99.1% | 301.60 | 317.47 | 2.730 |
| S20K | 6 | 14.5〜51.9% | 103.60 | 345.33 | 2.336 |
| H16K | 20 | 83.9〜100% | 365.80 | 365.80 | 3.215 |

S12K→S14Kで100%から35%、S16K→S18Kで15%から95%、S18K→S20Kで95%から30%と変化した。組内の向きによるHolm補正後p値は順に0.001709、0.000244、0.001709。16Kでシステム文を履歴に置き換えた比較の差は+85ポイント（補正後p=0.000137）。S16Kの3/20とH16Kの20/20は先行調査と一致した。S16Kの正の3件は平均339トークンで、全試行平均50.85の低さには発生頻度が大きく寄与した。一連の観測には複数の上昇と下降があり、特定の長さを境とする単調な変化では説明できない。

事前規則に従い、低発生率条件はS16K（15%）、途中条件はS15K（40%）と決定した。第3段階の長文はS16Kの本文を両配置に使う。

### 第2段階　入力条件とeffort

07:23:45〜07:28:03 JSTに180件を完了。第2段階のAPI換算は0.2264325 USD、累計0.5303475 USD。`medium` の件数は新規20件から算出し、第1段階の件数を含めていない。

| 入力／effort | Thinking発生／20 | 発生率の95%信頼区間 | 全試行平均 | 発生時平均 | 平均秒 | 20件のAPI換算USD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A／low | 20 | 83.9〜100% | 216.25 | 216.25 | 2.362 | 0.0041400 |
| A／medium | 20 | 83.9〜100% | 349.55 | 349.55 | 2.993 | 0.0055520 |
| A／high | 20 | 83.9〜100% | 396.25 | 396.25 | 3.201 | 0.0059125 |
| S15K／low | 0 | 0〜16.1% | 0.00 | — | 1.703 | 0.0325895 |
| S15K／medium | 5 | 11.2〜46.9% | 79.75 | 319.00 | 2.157 | 0.0335170 |
| S15K／high | 20 | 83.9〜100% | 425.85 | 425.85 | 3.416 | 0.0362205 |
| S16K／low | 0 | 0〜16.1% | 0.00 | — | 1.857 | 0.0347920 |
| S16K／medium | 6 | 14.5〜51.9% | 104.70 | 349.00 | 2.165 | 0.0355090 |
| S16K／high | 20 | 83.9〜100% | 416.35 | 416.35 | 3.356 | 0.0382000 |

基準Aでは全effortで20/20件に発生したが、発生時の平均は216.25→349.55→396.25と増えた。S15K・S16Kではlowの0/20からhighの20/20に増えた。high−lowで基準と長文の差を比べた結果はいずれも+100ポイント（Holm補正後p=0.000021）。長文におけるhigh−mediumも両条件で補正後p<0.001、medium−lowは補正後p≥0.05だった。

180件すべてが二つの箱を示す語を含んだ（文字列検査）。第1組では、S16K/lowが窓口休業と確認中を伝える暫定文を示し、S16K/mediumは連絡保留を提案した。S16K/highも暫定文を示した。S16Kの最終本文はlowで平均245.5文字、highで168.2文字。Thinking、最終回答の長さ、回答方針は別の観測値として扱った。S16Kのhighではlowより平均実行時間が約1.50秒、API換算費用は20件で0.0034080 USD増えた。

### 第3段階　正解付き課題での発生率と正答率

07:28:21 JSTに問題別の入力と順序を固定した。S・Hには先行のS16Kと同じ中立文を使用した。60種類の入力の事前計数はAが44〜301、Sが16,033〜16,290、Hが16,052〜16,309トークン。実行前のAPI換算見積もりは0.4208810 USD。易・難のグループごとに、同一問題をA・S・Hでそれぞれ5回繰り返す。

07:28:21〜07:39:51 JSTに300件を実行し、入力トークンの実測値は全件で事前計数と一致した。第3段階の費用は0.4788640 USD。表の括弧はWilson 95%信頼区間。Wilson区間は試行単位の記述で、同じ問題の反復は集計JSONの問題単位のブートストラップで扱った。

| 難易度／入力 | Thinking発生／50（95% CI） | Thinking全件／発生時平均 | 正答／50（95% CI） | `max_tokens` 終了 |
| --- | ---: | ---: | ---: | ---: |
| 易／A | 30（46.2〜72.4%） | 30.12／50.20 | 50（92.9〜100%） | 0 |
| 易／S | 48（86.5〜98.9%） | 53.70／55.94 | 50（92.9〜100%） | 0 |
| 易／H | 37（60.4〜84.1%） | 47.48／64.16 | 50（92.9〜100%） | 0 |
| 難／A | 50（92.9〜100%） | 1,918.66／1,918.66 | 7（7.0〜26.2%） | 42 |
| 難／S | 50（92.9〜100%） | 1,903.40／1,903.40 | 8（8.3〜28.5%） | 40 |
| 難／H | 50（92.9〜100%） | 1,915.58／1,915.58 | 7（7.0〜26.2%） | 42 |

難問は全条件・全件でThinkingが報告され、易しい課題より発生率がAで+40ポイント、Sで+4ポイント、Hで+26ポイント。問題単位の95%ブートストラップ区間は順に+18〜+64、0〜+10、+8〜+46ポイントだった。問題群は課題の種類も違うため、難易度だけを変えた比較の効果とは扱わない。Sの同じ約16K中立文と `medium` でも、ミツバ文庫の3/20件に対し、四則演算では48/50件、難問では50/50件だった。

同じ問題を使ったA・S・H間では、難問の正答率の差は最大2ポイントだった。問題単位のブートストラップ区間は難問S−Aが0〜+6ポイント、H−Aが−12〜+12ポイント。易しい課題は150/150件すべて正答したため、正答率の条件差を区別できる余地がなかった。設定別の発生・正答の12比較で、Holm補正後の符号検定がp<0.05になった比較は0件だった。

Thinkingが明示的に0だった試行は35/35件正答（Wilson 95% CI 90.1〜100%）。正の試行は137/265件正答（45.7〜57.6%）。0の試行はすべて易しい課題に属した。正の試行のうち、1〜199トークンは115/115件正答（すべて易しい課題）、500〜2,048は22/150件正答（すべて難問）で、200〜499の試行は0件だった。同じ問題、同じ入力条件で正と0の両方が観測されたのは、易しい7問の11の問題・条件の組み合わせ。その範囲ではどちらも全件正答で、難問には同じ条件内で発生の有無を比較できる組がなかった。

難問150件中124件は `max_tokens` で終了し、うち110件は最終回答が空、14件は最終行から整数を抽出できなかった。`end_turn` まで到達した難問は22/26件正答だった。全300件の内訳は正答172、誤った整数1、空回答110、形式上の抽出不能17。これらは事前の採点規則による件数。難問の平均応答時間は9.582〜10.337秒、易しい課題は0.842〜1.182秒だった。混ぜた集計でのThinkingと正答率の差には、課題と出力上限での中断が含まれる。

### 費用、保存物、解釈の範囲

| 段階 | 試行数 | 正のThinking／明示0／欠損 | API換算USD | 累計USD |
| --- | ---: | ---: | ---: | ---: |
| 1 | 200 | 140／60／0 | 0.3039150 | 0.3039150 |
| 2 | 180 | 111／69／0 | 0.2264325 | 0.5303475 |
| 3 | 300 | 265／35／0 | 0.4788640 | 1.0092115 |

全680件でエラー・再試行・キャッシュ読み取りや書き込みは0。516件で正の使用量、Thinkingブロック、要約本文が揃い、164件は明示0だった。全費用の内訳は入力0.7758670、Thinking出力0.1901860、その他の出力0.0431585 USD。Thinkingは出力費用に一度だけ計上した。最終回答のトークン数は「全出力−Thinking」の近似。追加チャージは0件、実請求額は未照合。 [Thinkingの公式課金仕様](https://platform.claude.com/docs/en/build-with-claude/thinking-steering-and-cost)

この条件では、システム文の長さとともに発生率が上下し、effortと課題でも変わった。中立文は長さと内容がともに変わる。履歴にはロール構造と固定返信文の差がある。観測はHaiku 5.5が返したAPI使用量、要約、回答までで、内部の判断機構や固定閾値、Thinking発生による正答率の因果効果は未確定。追加の生成試行は行っていない。

Git対象外の `results/claude-adaptive-rate-20261213/` に、事前計画 `plan-stage1.json`〜`plan-stage3.json`、固定中立文、`tasks-and-answers.json`、採点と実行・分析の実装、`trials.csv`、`statistics.json`、計数・実行記録を保存した。図1〜3は発生率、全件Thinking平均、正の試行の平均。図4〜5はeffort比較、図6〜7は正答率、図8は実行時間・費用、図9は発生率の変化が大きかった領域の拡大図。

## 2026-12-13 Claude Codeのサブスクリプション認証でのhighと要約取得

Claude Code 2.1.302の固定Dockerイメージで `claude-haiku-5-5`、`--effort high`、最大出力2,048を指定した。ツール、MCP、キャッシュは無効。各試行を新しい隔離セッションで起動し、先行調査と同じ `CLAUDE_CODE_EXTRA_BODY` の `messages` にミツバ文庫の `user → assistant → user` の3メッセージを渡した。Aは `messages` のみ、Bは同じ `messages` に `"thinking":{"type":"adaptive","display":"summarized"}` を追加した。実行順は組内の先後を入れ替えた `AB / BA / AB / BA / AB`。開発AIはCodexのワークスペースエージェントで、具体的なモデルIDと推論effortは未確認。 [CLIリファレンス](https://code.claude.com/docs/en/cli-reference)・[環境変数仕様](https://code.claude.com/docs/en/env-vars)

外部ネットワークを切り、認証ボリュームを付けずに行った模擬通信で、両方の `output_config.effort` が `high`、`max_tokens` が2,048、入力のロールと本文が条件Dと同一であることを確認した。通常のAは固定版が `adaptive`／`updates` を送信し、Bは `adaptive`／`summarized` を送信した。本番でも同じ固定版と起動指定を使用した。送信内容の直接確認は模擬環境で行った。Thinkingの使用量、Thinkingブロック、空白以外の要約本文を個別に記録した。 [Thinkingの表示仕様](https://platform.claude.com/docs/en/build-with-claude/thinking)

本番は `claude.ai`／`firstParty` を確認し、認証ボリュームは読み取り専用、セッションJSONLは一時領域に保存する。各試行前と全体の前後で生成を伴わない `/usage` を取得した。Aの第1試行は成功したが、継承した確認処理が `allowed_warning` で一時停止した。明示的な `isUsingOverage: false` と追加利用クレジット表示の一致を確認し、公式SDKで許可済みの警告と照合したうえで未実行分を継続した。第1試行の再送は行っていない。 [公式SDKのレート制限状態](https://github.com/anthropics/claude-agent-sdk-python/blob/main/src/claude_agent_sdk/types.py)・[プランと利用上限](https://support.claude.com/en/articles/11647753-how-do-usage-and-length-limits-work)

### 取得結果と利用枠

08:41〜08:42 JSTにA・B各2件、計4件を生成した。5件目の送信前に `/usage` が利用枠と使用済みクレジットの値を返さなくなり、プラン枠内を確認できるまでの停止条件に該当した。生成なしで08:44 JSTまで再確認しても、利用状況レポートの `rate_limits` は空だった。上限到達を示す生成エラーは観測しておらず、表示欠損の原因は未特定。残る6件は未送信。

| 順番／条件 | Thinkingトークン | 部分／完成／JSONLのThinkingブロック | 部分／完成／JSONLの要約文字数 | 入力／出力トークン | 壁時計秒 | API換算USD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1／A | 360 | 1／1／1 | 0／0／0 | 2,163／490 | 3.639 | 0.0004613 |
| 2／B | 396 | 1／1／1 | 588／588／588 | 2,163／545 | 3.975 | 0.0004888 |
| 3／B | 198 | 1／1／1 | 519／519／519 | 2,163／436 | 3.625 | 0.0004343 |
| 4／A | 390 | 1／1／1 | 0／0／0 | 2,163／605 | 4.410 | 0.0005188 |

Thinking発生は両条件とも2/2件。要約本文の取得はAが各面0/2、Bが各面2/2で、Bは同じ試行の3面で本文が一致した。Aの2件はThinking使用量とブロックがあり、要約本文が空だった。4件とも完成した最終回答を取得し、部分イベントとCLIの終了理由は `end_turn`。出力上限による中断、キャッシュ読み・書き、モデルの再送は0件。実応答のモデルIDは全件 `claude-haiku-5-5`。highの根拠はCLIの起動指定と同版の模擬リクエストで、実応答イベントにeffortの独立表示はなかった。

開始前と最後に数値が取れた試行前にセッション枠・週間枠を確認し、追加利用の使用量表示は同じだった。4件のレートイベントは全件 `allowed_warning` かつ `isUsingOverage: false`。4件後の利用率とクレジット表示は確認不能。合計 **0.0019032 USD（API換算）**。実請求額は未照合で、認証は全件サブスクリプション。 [Haiku 5.5のAPI料金](https://platform.claude.com/docs/en/models/haiku-5-5/overview)

観測用の環境として、固定版と要約指定の組み合わせでhighでも公式要約本文を採取できることを確認した。採用する場合は、開始前にプラン枠の数値を確認し、試行ごとにThinking使用量・ブロック・要約の欠損を分けて記録する。取得の安定性は各2件の範囲で、利用枠表示の欠損により予定の各5件までは確認できていない。

事前計画、模擬リクエストの項目、要約と最終回答の原文、利用枠の観測、試行別CSVと集計JSON、検証コードをGit対象外の `results/claude-high-summary-20261213/` に保存した。
