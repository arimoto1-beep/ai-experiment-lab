# Claude Codeのオプション調査と実験計画

2026-12-18 JST · [バックログ](../BACKLOG.md#claude-codeのオプションと実行設定) · [実験依頼 REQ-006](EXPERIMENT_REQUESTS.md#req-006-claude-codeのオプション調査) · 状態：棚卸し・分類・既存バックログとの照合・段階計画。**2026-12-18に計画承認**（承認時の方針を[承認時の方針](#承認時の方針2026-12-18)に反映）。段階0-1の[設定監査](../analysis/claude-code-settings-audit-20261218/README.md)（B334）と段階0-2の[利用枠の再分析](../analysis/usage-window-reanalysis-20261218/README.md)（B338）を実施済み。被験モデル呼び出し0件

## 元の疑問と範囲

**きっかけ。** Claude Codeに「ultracode」という設定があることを利用者が知った。

**本質的に知りたいこと。** Claude Codeが備えるオプションが、AIの推論能力、作業能力、品質、実行時間、トークン消費、費用、サブスクリプションの利用枠にどう影響するか。推論量や呼び出すAIの数が多い設定ほど優れているという前提は置かない。品質を保って費用や時間を減らす設定、品質を下げる設定、追加費用に見合わない設定も同じ重みで探す。

**今回の範囲。** 最新のClaude Codeを対象にした全オプションの棚卸し、分類、設定が効く仕組みと優先順位の整理、既存バックログとの照合、未検証事項の一覧、段階的な実験計画まで。被験モデルを使う実験は行っていない。開発AIが調査に使った呼び出し（公式文書の取得）は被験試行ではなく、[開発側の記録](#開発aiと調査の記録)に分けて記す。既存の研究順序（#38以降の予定、REQ-001〜005、B325の段階）は変更しない。

**今回の対象外。** 管理者向けポリシー（組織での配布・制限）、他社クラウド経由（Bedrock・Vertex・Foundry）の差、IDE・デスクトップ・Web版の画面差、プラグイン・MCPの個別機能。これらは項目の存在だけを[一覧](claude-code-options/settings_keys.csv)に残した。

**期待する活用先。** AI実験室の被験条件の固定（CLIで実験するときに、意図しない設定の混入や送信値のずれを防ぐ）、AI夜勤（REQ-001）での経路・モデル・effortの選択、開発でのClaude Codeの使い方の判断材料。

## 調査条件と版

| 項目 | 記録 |
| --- | --- |
| 調査日時 | 2026-12-18 JST（公式資料の取得日も同日。資料に更新日の表示はなかった） |
| 最新版 | 公式変更履歴の最新は **2.1.352（2026-12-17）** |
| 手元の版 | PATH上のネイティブ版 **2.1.299**（2026-10-14導入。#13・#32の時点と同じ）。VS Code拡張に同梱の **2.1.348**（このセッションの記録上の版）と **2.1.351**（導入済み、未使用）。#32の隔離Docker固定版は **2.1.302** |
| 主な照合対象 | 2.1.351の `--help`、2.1.351同梱の設定スキーマ（`claude-code-settings.schema.json`、188項目、SHA-256 `d5a8f087…1760`。2.1.348同梱版と項目名は同一）、2.1.299の `--help`、公式文書（下表）、2.1.351本体に含まれる文字列、手元のセッション記録 |
| 対象モデル | `claude-haiku-5-5`（基本）。機能差の確認に `claude-sonnet-5-5`・`claude-opus-5-5`・`claude-fable-5-2` |

公式資料（[文書索引](https://code.claude.com/docs/llms.txt)の英語版230ページから、関係する次のページを読んだ）：[モデル設定](https://code.claude.com/docs/en/model-config)・[CLIリファレンス](https://code.claude.com/docs/en/cli-reference)・[コマンド](https://code.claude.com/docs/en/commands)・[環境変数](https://code.claude.com/docs/en/env-vars)・[設定と優先順位](https://code.claude.com/docs/en/settings)・[動的ワークフロー](https://code.claude.com/docs/en/workflows)・[並列エージェント](https://code.claude.com/docs/en/agents)・[サブエージェント](https://code.claude.com/docs/en/sub-agents)・[エージェントチーム](https://code.claude.com/docs/en/agent-teams)・[advisor](https://code.claude.com/docs/en/advisor)・[/goal](https://code.claude.com/docs/en/goal)・[コンテキスト](https://code.claude.com/docs/en/context-window)・[プロンプトキャッシュ](https://code.claude.com/docs/en/prompt-caching)・[fast mode](https://code.claude.com/docs/en/fast-mode)・[Code Mode](https://code.claude.com/docs/en/code-mode)・[機能の提供範囲](https://code.claude.com/docs/en/feature-availability)・[費用](https://code.claude.com/docs/en/costs)・[ステータスライン](https://code.claude.com/docs/en/statusline)・[監視（OpenTelemetry）](https://code.claude.com/docs/en/monitoring-usage)・[非対話モード](https://code.claude.com/docs/en/headless)・[変更履歴](https://code.claude.com/docs/en/changelog)・[利用枠のヘルプ記事](https://support.claude.com/en/articles/14552983-models-usage-and-limits-in-claude-code)。

**読めた範囲の制約。** 変更履歴は2.1.326〜2.1.352を原文で確認し、**2.1.299〜2.1.325は未確認**。モデル設定のページは中間部分が要約でしか取れず、その部分（effortの対応表の一部、自動圧縮の既定値、「ultracodeが使える条件」の節）は原文で再確認が必要。監視のページは前半のみ原文。利用枠のヘルプ記事と費用のページには、5時間枠・週間枠の数値やプラン別の差は記載がなかった。

**情報の確かさの区分。** 以下では次の4つを区別する。**公式**＝公式文書・`--help`・同梱スキーマ。**観測**＝手元の記録で確認した事実。**非公式**＝本体に含まれる文字列など公開仕様でないもの（仕様の根拠にしない）。**未確認**＝上記で確かめられないもの。

## 成果物

| 成果物 | 内容 |
| --- | --- |
| [設定キー全188項目](claude-code-options/settings_keys.csv) | 型、選択肢、スキーマ上の非推奨、仕組みの分類、実験との関連度（A 直接・B 条件として固定・記録・C 間接）、登録先。実験に関わる58項目に注記。残りは認証・管理、MCP・プラグイン、遠隔・更新、表示に大分類 |
| [CLIフラグ全89項目](claude-code-options/cli_flags.csv) | 2.1.299・2.1.351の `--help` と公式CLIリファレンスでの掲載有無、分類、登録先 |
| [再生成スクリプト](claude-code-options/make_inventory.py) | 上の2表を、同梱スキーマと `--help` の出力から再生成する。公式の説明文は転載しない |
| 本文書 | 仕組みの分類、主要オプションの詳細、依存関係と優先順位、有効性の5段階、廃止・変更、未確認事項、既存バックログとの対応、段階計画 |

環境変数（公式一覧で約430件）とスラッシュコマンド（約130件）は、実験に関わるものを[主要オプション](#主要オプションの詳細)に挙げ、全件は公式ページを正本とした。

**`--help` と公式資料の差。** `--max-turns`・`--system-prompt-file`・`--append-system-prompt-file`・`--advisor`・`--permission-prompt-tool`・`--teammate-mode`・`--append-subagent-system-prompt` など19件は公式リファレンスにあるが `--help` に表示されない。逆に `--brief`・`--file` は `--help` にあるが公式リファレンスに見当たらない。`--effort` の `--help` は `low〜max` だけを示すが、公式リファレンスは `ultracode` も値として挙げる。**`--help` だけでは棚卸しが漏れる。**

## 設定が効く仕組み

同じ名前の「設定」でも、効き方が異なる。実験では、操作した設定がどの経路で効くかを先に決め、その経路で反映を確かめる。

| 区分 | 何が変わるか | 主な例 | 反映を確かめる方法 |
| --- | --- | --- | --- |
| M1 プロンプト | モデルに渡す文章 | システムプロンプトの置換・追記、`--bare`、出力スタイル、言語、git手順、`ultrathink` の注記（観測：`ultrathink_effort` という添付が記録された）、ワークフローの規模の目安 | 模擬サーバーで受けた本文、セッション記録の添付 |
| M2 APIパラメータ | リクエストの値 | `output_config.effort`、`thinking`（`type`・`display`）、`max_tokens`、モデルID、ベータヘッダー、`CLAUDE_CODE_EXTRA_BODY`、キャッシュTTL、fast modeの速度 | セッション記録の `api-request`（観測：送信パラメータが残る）、模擬サーバー |
| M3 Claude Code側の処理 | 実行の制御 | 自動圧縮、ターン・予算の上限、再試行、タイムアウト、出力の切り詰め、利用上限での待機 | 圧縮・停止のイベント、終了理由 |
| M4 AI呼び出し回数 | 追加の呼び出し | サブエージェント、動的ワークフロー（ultracode）、エージェントチーム、advisor、`/goal` の判定、圧縮要約、進捗要約、次の入力の予測、自動許可の判定、WebFetchの要約 | 呼び出しごとの記録（`querySource`）、サブエージェントの記録ファイル |
| M5 使用モデル | 応答するモデル | `--model`、別名、`opusplan`、代替モデル、安全判定での自動切替、サブエージェントのモデル、背景処理の小型モデル、advisor | 各応答の `model`、サブエージェントの記録の `model` |
| M6 コンテキスト | 入る情報の量と構成 | CLAUDE.md、自動メモリ、スキル一覧、MCPツールの遅延読込、1M窓、自動圧縮の窓、ツール出力の上限、システムプロンプトの固定 | `/context`、入力トークン、模擬サーバーの本文 |
| M7 ツール・権限・環境 | できる操作 | `--tools`、許可・拒否、権限モード、サンドボックス、`--restricted`、作業ツリー、Code Mode | 初期化イベントのツール一覧、拒否の記録 |
| M8 計測・記録 | 観測できる情報（挙動は変えない想定） | `--output-format stream-json`、`--forward-subagent-text`、OpenTelemetry、セッション記録の保持日数 | — |

一つの設定が複数に当たることがある。例えば ultracode はM3・M4（呼び出し回数）に加え、`--effort ultracode` で起動するとeffortもxhighにする（M2、公式）。

## 主要オプションの詳細

列は、設定方法・値と既定・条件（対応モデル・プラン・認証・対話と `-p`）・仕組み・期待される効果（公式の説明）・検証の必要性。出典は特記がなければ上記の公式ページ。

### 推論量・Thinking

| オプション | 設定方法・値・既定 | 条件 | 仕組み | 期待される効果と検証 |
| --- | --- | --- | --- | --- |
| **effort** | `/effort`、`--effort`、`CLAUDE_CODE_EFFORT_LEVEL`、`modelSettings.<model>.effortLevel`、`effortLevel`、スキル・エージェントの `effort`。値は `low`・`medium`・`high`・`xhigh`・`max`、`/effort` と環境変数は `auto`（送らない）も。**Haiku 5.5・Sonnet 5.5・Opus 5.5・Fable 5.2の既定はmedium**、Opus 4.7はxhigh | Haiku 5.5はlow〜maxの5段階すべて対応（公式の表）。`max` はセッション限りで設定ファイルに保存できない。5.5世代では最上位の `effortLevel` は無視され `modelSettings` が使われる。`-p` でも `/effort` が使える（2.1.205以降） | M2 | 推論の深さと費用の調整。**AI実験室の標準（high）はCLIの既定（medium）と異なる**ため、CLI実験では必ず明示する。xhigh・maxのHaikuでの効果は未測定（B02） |
| **ultrathink** | プロンプトに `ultrathink` と書く。`CLAUDE_CODE_DISABLE_ULTRATHINK=1` で無効（2.1.316以降） | 端末・VS Codeのチャット・デスクトップのローカルCode tabで、そのターンだけxhighに上げる（2.1.311以降、他は2.1.316以降）。セッションのeffortは変えない。「think」「think hard」はキーワードではない。`-p` での扱いは公式に記載がない。本体の文字列（非公式）には、ultracode・ultraplan・ultrareview・ultrathinkは「ターンの実行を変えるので利用者だけが入力できる」とある | M1・M2 | そのターンの推論を深くする。**観測**：このセッションでは `ultrathink_effort` の添付が記録されたが、確認した送信パラメータは全件 `effort: high`（確認時点23回、後の集計で25回）で、xhighは0回だった（[未確認事項 U1](#未確認事項と公式仕様との差)）。B335 |
| **Thinkingの有効・無効** | `alwaysThinkingEnabled`、`Alt+T`、`MAX_THINKING_TOKENS=0`、`CLAUDE_CODE_DISABLE_THINKING=1`、`CLAUDE_CODE_DISABLE_ADAPTIVE_THINKING=1` | Haiku 5.5・Sonnet 5.5・Opus 5.5・Fableは常に適応推論で、**Claude CodeではThinkingを止められない**（公式）。`DISABLE_THINKING` はパラメータを省くだけで、既定で考えるモデルは考えうる。`DISABLE_ADAPTIVE_THINKING` はOpus 4.6・Sonnet 4.6のみ | M2 | #13（B01）の「CLIで切替できない」を公式記載で裏付けた。直接APIでは `thinking: disabled` を受け付けるという#13の確認と食い違う（U6） |
| **Thinkingの表示・要約** | `showThinkingSummaries`、`CLAUDE_CODE_EXTRA_BODY` で `display` 指定（#32） | 観測：主会話は `thinking.display: "updates"`、文書取得のサブエージェントは `"omitted"` で送られていた | M2・M8 | #32では通常設定で要約本文が空、要約指定で取得。表示の違いでThinking量が変わるかは未確認（B295） |
| **出力上限** | `CLAUDE_CODE_MAX_OUTPUT_TOKENS` | 観測：主会話 `max_tokens` 128000、サブエージェントは8192と128000の両方 | M2 | #35・#32では上限での中断が失敗の多くを占めた（B02） |
| **リクエスト本文の追加** | `CLAUDE_CODE_EXTRA_BODY`（JSONを最上位に合成） | `lockedEffortLevel` の固定も効かない（公式）。2.1.352で「Thinkingを切る指定で全プロンプトが失敗」が修正された | M2 | #32で要約取得と会話履歴の再現に使用。CLIの表示上のeffortと送信値を食い違わせうるため、使う場合は送信値で記録する |

### ultracode・動的ワークフロー

| オプション | 設定方法・値・既定 | 条件 | 仕組み | 期待される効果と検証 |
| --- | --- | --- | --- | --- |
| **ultracode（セッション）** | `/effort ultracode`（`off` で解除。`on`・`off` は2.1.284以降）、`claude --effort ultracode`（**effortもxhighにする**、2.1.203以降）、設定 `"ultracode": true`（セッション単位。`--settings` などで渡す） | ワークフロー機能が有効で、モデルが対応していること。公式の別ページは「xhigh非対応のモデルでは使えない」と記載（Haiku 5.5はxhigh対応）。effortの上限は効くがultracodeは切れない。非公式の文字列には「Anthropicによる緊急停止」「effortを環境変数で固定するとultracodeは切れたまま」がある | M3・M4（`--effort` 経由ではM2も） | effortを変えずに、Claudeが自分で多数のサブエージェントを動かすワークフローを常に使う。B336 |
| **ultracodeキーワード** | プロンプトに `ultracode` と書く（そのプロンプトだけ）。「ワークフローを使って」等の自然文も同意として扱われる。`workflowKeywordTriggerEnabled: false` で無効 | **人が入力したプロンプトだけで発動し、`-p` の文面・スケジュール実行では発動しない**（公式）。`-p` ではWorkflowツールの許可規則が別に必要 | M3・M4 | 非対話の自動実行ではキーワードで比較できない。設定キーか対話実行で操作する（B336） |
| **ワークフロー機能** | `enableWorkflows`・`disableWorkflows`・`CLAUDE_CODE_DISABLE_WORKFLOWS`・`/config`。`/workflows` で進行の確認・一時停止・中止・再開 | 有料プラン・APIで利用可。Proは `/config` で有効化。JavaScriptの台本で `agent()`・`parallel()`・`pipeline()` を使う。1回の実行で `agent()` 1,000回まで、同時実行の既定16（`CLAUDE_CODE_WORKFLOW_MAX_CONCURRENT_AGENTS` で1〜256）。25体超か予測1.5Mトークン超で「Large workflow」の警告（助言のみ） | M3・M4 | 失敗時は該当エージェントが `null` になり継続しうる。停滞は自動で5回まで再起動。利用上限では対話・サブスクリプション・自動継続ありの条件でのみ一時停止し、`-p` では失敗する（公式） |
| **規模の目安** | `workflowSizeGuideline`：`small`（5体未満）・`medium`（10体未満）・`large`（50体未満）・`unrestricted`。既定medium、Proはsmall | 上限ではなくClaudeへの助言 | M1・M4 | 目安が守られるか、規模で品質・費用がどう変わるか（B336） |
| **エージェントチーム** | `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1`、`teammateMode` | 実験的機能で既定は無効。**`-p` とAgent SDKでは起動しない**。計画モードの仲間がいると通常の約7倍のトークン（公式） | M4 | 自動計測が難しく、B336の後段候補に留める |

### サブエージェント・並列実行

| オプション | 設定方法・値・既定 | 仕組み | 要点 |
| --- | --- | --- | --- |
| **起動** | Claudeが依頼文と各エージェントの `description` から判断。名前の指定・`@` 指定・`--agent`・`/subtask`（フォーク）・`/batch`・`/simplify` でも起動 | M4 | 起動の条件は公式にも定量的な記載がない。止めるには `permissions.deny` の `Agent`、`--disallowedTools Agent`。2.1.345で計画モードのExplore・Planの使用はClaudeの判断に変更（B337） |
| **組み込みの種類** | general-purpose・Explore・Plan（親のモデル）、statusline-setup（Sonnet）、claude-code-guide・web-fetch（Haiku） | M5 | 観測：このセッションのweb-fetch 10件は全件 `claude-haiku-5-5`、記録に `modelNotNamed: true`・`spawnDepth: 1` |
| **モデルの決まり方** | ①Claudeが呼び出し時に渡す `model` ②定義の `model`（`inherit` を含む）③`CLAUDE_CODE_SUBAGENT_MODEL` ④親のモデル。`CLAUDE_CODE_SUBAGENT_MODEL_FORCE=1` で①②を無視（フォークは除く） | M5 | 2.1.339で「頼まれずに親より高いモデルを選ぶことを減らした」。利用者の明示なしにどのモデルが選ばれるかは観測対象（B337） |
| **effortの決まり方** | `CLAUDE_CODE_EFFORT_LEVEL` ＞ 呼び出し時の `effort` ＞ 定義の `effort`。指定がなければ、環境変数→親の指定→`CLAUDE_CODE_SUBAGENT_EFFORT`。どれもなければ親と同じモデルのときだけセッションのeffort | M2 | 観測：Haikuのサブエージェントが `effort: high` で送られた。親（Opus）と別モデルなのでセッションのeffortは適用されないはずで、利用者設定の `modelSettings` によるものと推測（U2） |
| **上限** | 同時実行（`CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS`。公式文書は「少なくとも20」、変更履歴2.1.349は既定を64へ）、入れ子の深さ（`CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH` 既定3）、`maxTurns`（定義ごと）、停滞のタイムアウト（`CLAUDE_ASYNC_AGENT_STALL_TIMEOUT_MS` 既定10分） | M3 | ultracode中は同時実行の上限が適用されない（公式）。暴走防止の外部上限として使う（B339） |
| **フォーク** | 既定で有効（2.1.302以降）。`CLAUDE_CODE_FORK_SUBAGENT=0` で無効 | M4・M6 | 親の会話とキャッシュを引き継ぐため、新規のサブエージェントより安いと公式は説明 |
| **その他** | 定義の `tools`・`isolation: worktree`・`background`・`omitClaudeMd`・`experimental.cacheTtl`・`autoCompactWindow`、`--append-subagent-system-prompt`、`CLAUDE_CODE_DISABLE_EXPLORE_PLAN_AGENTS`、`CLAUDE_AGENT_SDK_DISABLE_BUILTIN_AGENTS`（`-p` で組み込み全種を除去）、背景エージェント（`--bg`・`claude agents`）、`CLAUDE_CODE_MAX_TOOL_USE_CONCURRENCY` | M4・M6・M7 | 子は親の会話履歴を受け取らず、最終報告だけが親のコンテキストに戻る（公式） |

### モデル選択

| オプション | 要点 |
| --- | --- |
| `--model`・`/model`・`ANTHROPIC_MODEL`・`model`・`ANTHROPIC_DEFAULT_MODEL` | 優先は `/model` ＞ `--model` ＞ `ANTHROPIC_MODEL` ＞ 設定 ＞ `ANTHROPIC_DEFAULT_MODEL`。再開したセッションは保存されたモデルを使う。別名はAPIで `haiku`＝Haiku 5.5、`sonnet`＝Sonnet 5.5、`opus`＝Opus 5.5、`fable`＝Fable 5.2。**サブスクリプションの各プランとAnthropic APIでの既定はOpus 5.5**（公式文書の要約部分。Foundryなど一部の経路は異なる） |
| `opusplan` | 計画モードはOpus、実行はSonnet |
| `--fallback-model`・`fallbackModel` | 過負荷時に最大3モデルまで順に切替。そのターンだけ |
| `switchModelsOnFlag`・`CLAUDE_CODE_DISABLE_REFUSAL_FALLBACK` | 安全分類器の判定時に別モデルへ切替（2.1.345で暗号解析の判定時にFable 5.2→5.1、Opus 5.5→Opus 5） |
| `ANTHROPIC_DEFAULT_HAIKU_MODEL` | 背景処理（セッション題名、`/goal` の判定など）にも使われる |
| **advisor**（`/advisor`・`--advisor`・`advisorModel`） | 実験的。作業の要所で上位モデルに全会話を見せて助言を受ける。Haiku 5.5が主モデルなら上位モデルを助言役にできる。呼ぶ時期はClaudeが決め、回数の上限設定はない。サブエージェントも引き継ぐ。サブスクリプションでは利用枠に算入（B87） |
| **fast mode**（`/fast`・`fastMode`） | Fable 5.2・Opus 5.5・Opus 5のみ、最大2.5倍速で単価が高い。サブスクリプションでは使用量クレジットだけで課金。**Haiku非対応で、実験では `CLAUDE_CODE_DISABLE_FAST_MODE=1` を固定**（実験保留の理由は[対応表](#既存バックログとの対応)） |

### コンテキスト管理

| オプション | 要点 |
| --- | --- |
| 自動圧縮の窓（`/autocompact`・`--autocompact`・`autoCompactWindow`・`modelSettings.<model>.autoCompactWindow`・`CLAUDE_CODE_AUTO_COMPACT_WINDOW`・`CLAUDE_AUTOCOMPACT_PCT_OVERRIDE`） | 優先は環境変数 ＞ フラグ ＞ 設定（管理設定を含む）。最小100K。Haiku 5.5など1Mモデルの既定 `auto` は約400Kで、約367Kで圧縮（公式の要約部分。2.1.334で段階的に展開中と記載） |
| 圧縮の無効化・時期（`DISABLE_AUTO_COMPACT`・`DISABLE_COMPACT`・`autoCompactEnabled`・`idleCompaction`・`precomputeCompactionEnabled`・`CLAUDE_CODE_IDLE_COMPACT_MIN_TOKENS`） | 放置中や再開時にも圧縮が走る。事前計算は追加の呼び出し |
| `/compact`・`/clear`・`/context`・`/rewind` | 圧縮後は会話を要約し、CLAUDE.mdや自動メモリを再読込（公式） |
| 1M窓（`CLAUDE_CODE_DISABLE_1M_CONTEXT`・`CLAUDE_CODE_MAX_CONTEXT_TOKENS`） | Haiku 5.5は全プランで1M。100Kトークン超のプロンプトは単価が上がる |
| 最初から入る情報（CLAUDE.md・自動メモリ・スキル一覧・MCPツール名・環境情報） | `CLAUDE_CODE_DISABLE_CLAUDE_MDS`、`claudeMdExcludes`、`CLAUDE_CODE_DISABLE_AUTO_MEMORY`、`skillListingBudgetFraction`、`ENABLE_TOOL_SEARCH`、`--exclude-dynamic-system-prompt-sections`、`--system-prompt-snapshot`、`bashOutputMaxChars`、`CLAUDE_CODE_FILE_READ_MAX_OUTPUT_TOKENS`、`MAX_MCP_OUTPUT_TOKENS` |

### システムプロンプトと指示

`--system-prompt(-file)`（置換）、`--append-system-prompt(-file)`（追記）、`--bare`（＝`CLAUDE_CODE_SIMPLE=1`。最小のプロンプトとツール。**OAuthを読まずAPIキーが必要**）、`CLAUDE_CODE_SIMPLE_SYSTEM_PROMPT`（短いシステムプロンプト。未知のモデル名では既定で短い版）、`--safe-mode`、`outputStyle`、`language`、`includeGitInstructions`・`CLAUDE_CODE_DISABLE_GIT_INSTRUCTIONS`、`CLAUDE_CODE_ATTRIBUTION_HEADER`。#32ではClaude Code相当のシステム文がThinkingを減らした（B295）。#23はシステムプロンプト全体を比較した（B196）。

### 実行時間・費用・利用量・停止

| オプション | 要点 |
| --- | --- |
| `--max-turns`・`CLAUDE_CODE_MAX_TURNS` | ターン上限（`-p` 専用、既定なし）。既存の実験基盤は10を指定 |
| `--max-budget-usd` | 換算費用の上限（`-p` 専用）。サブエージェント分も数える。**単価表による推計で請求額ではない**。CLIの換算はHaikuにOpusの単価を使った前例がある（2026-10-10、版は未記録で2.1.299より前。保存済みの2.1.299・2.1.302では `costBasis: list` で一致） |
| `/goal` | 条件を満たすまで自律的に続ける。判定は小型モデルが毎ターン行い、判定の分も課金。達成・不可能・回復不能なエラー・進展なし（数ターン続けてツール未使用）で止まる。**ターン数や時間の上限は組み込まれていない**（条件文に書く） |
| タイムアウト・再試行（`API_TIMEOUT_MS` 10分、`CLAUDE_CODE_MAX_RETRIES` 10、`CLAUDE_CODE_RETRY_WATCHDOG`、`BASH_DEFAULT_TIMEOUT_MS` 2分、`CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS` 10分） | 再試行や背景作業の待機は時間と呼び出しを増やす |
| `autoContinueAtUsageLimit` | 利用上限で解除を待って自動再開。**実験では無効にする**（意図せず次の枠を消費するため） |
| キャッシュ（`promptCacheTtl`・`subagentPromptCacheTtl`・`CLAUDE_CODE_PROMPT_CACHE_TTL`・`ENABLE_PROMPT_CACHING_1H`・`FORCE_PROMPT_CACHING_5M`・`DISABLE_PROMPT_CACHING*`） | サブスクリプションの利用上限内では主会話1時間・それ以外5分、APIキーでは両方5分が既定。モデル切替・fast mode切替・ツール増減・圧縮・版更新でキャッシュが無効になる。Haiku 5.5ではeffortを変えてもキャッシュを保つ（公式） |
| `/usage`（`/cost`・`/stats` は別名）・`/insights` | サブスクリプションでは利用枠と内訳（スキル・サブエージェント・MCP別）。金額は単価表による推計 |
| `modelPricing` | 表示・上限判定に使う単価を上書き（請求ではない） |

### 観測・記録

| 取得面 | 取れる情報 | 注意 |
| --- | --- | --- |
| `--output-format json`・`stream-json` | 最終結果の `usage`・`total_cost_usd`・モデル別内訳、`system/init` のモデル・ツール、`system/api_retry`、`permission_denials`。**観測**：保存済みの結果には `rate_limit_event` があり、`unifiedWindows.five_hour`・`seven_day` の `utilization`（小数2桁）と `resetsAt`、`isUsingOverage` が入っていた | 利用率は1%単位で、1試行ごとの変化は捉えにくい |
| セッション記録（`~/.claude/projects/<作業場所>/<id>.jsonl`） | **観測**：`api-request` 行に送信パラメータ（`model`・`max_tokens`・`thinking`・`output_config.effort`・`context_management`）と `querySource`・版、`assistant` 行に `usage`（Thinkingトークン、1時間・5分のキャッシュ書込を含む）と `effort`・`perTurnEffort`、添付（`ultrathink_effort` など）、サブエージェントは `subagents/agent-*.jsonl` と `*.meta.json`（種類・モデル・`modelNotNamed`・`spawnDepth`）。`cleanupPeriodDays`（既定30日）で削除 | 記録の書式は公開仕様ではない。実際に通信した本文と一致するかは未確認（U17）。`--no-session-persistence` では残らない。認証やアカウントの識別子を含むため公開しない |
| ステータスライン（対話のみ） | `rate_limits.five_hour`・`seven_day` の `used_percentage`、`effort.level`（スキル・サブエージェント・ultrathinkで上げた値は含まない）、`thinking.enabled`、`prompt_cache` の命中率、`cost.total_cost_usd` | `-p` では使えない |
| OpenTelemetry（`CLAUDE_CODE_ENABLE_TELEMETRY=1`） | `claude_code.llm_request` スパンに `model`・`effort`・`agent_id`・`query_source`・トークン・`ttft_ms`・`stop_reason`。費用・トークンの指標 | 自分の収集先にだけ送る構成にする。プロンプト本文は既定で含まれない |
| `--forward-subagent-text`・`--debug-file`・`CLAUDE_CODE_EMIT_SESSION_STATE_EVENTS` | サブエージェントの本文とThinking、デバッグ記録、状態遷移 | — |

### ツール・権限・実行環境

`--tools`（`""` で全停止）、`--allowedTools`・`--disallowedTools`、`--permission-mode`（`default`・`acceptEdits`・`plan`・`auto`・`dontAsk`・`bypassPermissions`）、`--permission-prompts none`、`--restricted`（評価向け：コード実行ツールを外し、利用者・プロジェクト設定を読まない）、`--strict-mcp-config`、`--setting-sources`、`--settings`、`sandbox`、`--worktree`。**Code Mode**（`CLAUDE_CODE_EXPERIMENTAL_CODE_MODE=1`）は実験的機能で、ツール呼び出しをJavaScriptでまとめる。Haiku 5.5対応だが対話端末のみ。

### プロンプト内の特殊な語・記号

| 語・記号 | 働き |
| --- | --- |
| `ultrathink` | そのターンをxhighに（公式）。上記の観測と食い違い |
| `ultracode` | そのプロンプトをWorkflowツールへ（公式）。人が入力した場合のみ |
| `ultraplan`・`/ultraplan` | 削除済み。計画モードを使う（公式） |
| `ultrareview`・`/code-review ultra` | クラウドの複数エージェントによるコードレビュー（Pro・Max・Ultraは3回無料、以降は課金）。手元のモデル設定の実験とは別物 |
| `/` | コマンドとスキル。`--disable-slash-commands` で無効 |
| `!` | シェルコマンドの直接実行（`respondToBashCommands` で応答の有無） |
| `@` | ファイル・エージェントの指定（`CLAUDE_CODE_DISABLE_FILE_MENTIONS`） |

### 実験的機能・プレビュー

エージェントチーム（実験的、既定無効）、Code Mode（実験的）、advisor（実験的）、agent view・背景セッション（プレビュー）、fast mode のOpus 5（プレビュー）、channels（プレビュー）。サーバー側の機能フラグで段階的に展開される機能があり（自動圧縮の既定窓など）、`CLAUDE_CODE_DISABLE_FEATURE_FLAGS` で取得を止めると一部機能が使えなくなる（公式）。**同じ版でも、アカウントや時期で挙動が違いうる。**

## 依存関係と優先順位

### 一般則

設定ファイルは **管理設定 ＞ `--settings` ＞ プロジェクトのローカル ＞ プロジェクト ＞ 利用者** の順で優先する（公式）。配列（`permissions.allow` など）は上書きでなく結合。環境変数は独立した層ではなく、キーごとに優先が決まる（例：`ANTHROPIC_MODEL` はどの設定ファイルの `model` より優先）。CLIフラグもキーごと（`--model` は両方より優先）。**`-p` では検証に失敗した設定ファイルが警告なしに無視される**（`--help`）。

### 個別の優先順位

| 対象 | 優先順位（左が強い） | 例外・上限 |
| --- | --- | --- |
| effort | `CLAUDE_CODE_EFFORT_LEVEL` ＞ セッション中の選択（`/effort`・`/model`） ＞ `--effort` ＞ `modelSettings`・`effortLevel` ＞ モデルの既定 | `lockedEffortLevel` は**managed settingsに置いた場合だけ**すべてに優先（スキーマ記載。利用者設定・`--settings` では効かないことを段階0で確認）。`maxEffortLevel` と組織の上限は低い方が勝つ（利用者設定の上限も環境変数・フラグ・既定に効いた）。`EXTRA_BODY` は上限も含めて送信値を上書きする。スキル・エージェントの `effort` は実行中だけ。段階0の観測は[設定監査](../analysis/claude-code-settings-audit-20261218/README.md) |
| モデル | `/model` ＞ `--model` ＞ `ANTHROPIC_MODEL` ＞ `model` ＞ `ANTHROPIC_DEFAULT_MODEL` | 再開時は保存モデル。代替・安全判定による切替 |
| サブエージェントのモデル | 呼び出し時の指定 ＞ 定義（`inherit` 含む） ＞ `CLAUDE_CODE_SUBAGENT_MODEL` ＞ 親 | `_FORCE=1` で前の2つを無視 |
| サブエージェントのeffort | 環境変数 ＞ 呼び出し時 ＞ 定義 ＞ 親の指定 ＞ `CLAUDE_CODE_SUBAGENT_EFFORT` ＞ 同じモデルならセッションの値 | フォーク・チームは別規則 |
| キャッシュTTL | `FORCE_PROMPT_CACHING_5M` ＞ 区分の環境変数 ＞ 区分の設定 ＞ サブエージェント定義 ＞ `ENABLE_PROMPT_CACHING_1H` ＞ 既定 | 使用量クレジットでは1hが無視される |
| 自動圧縮の窓 | 環境変数 ＞ `--autocompact` ＞ 設定 | 最小100K |
| ultracode | `--effort ultracode`（xhighも設定）、`/effort ultracode`（effortは現状維持）、設定キー（セッション単位） | ワークフロー無効・非対応モデルでは不可。段階0：キーワードは `-p`・stream-json入力では発動しない。Haiku 5.5でもクライアント側で有効になった |

### 同じ動作を指す別名・重複

`--bare` ≡ `CLAUDE_CODE_SIMPLE=1`、`--safe-mode` ≡ `CLAUDE_CODE_SAFE_MODE=1`、`--dangerously-skip-permissions` ≡ `--permission-mode bypassPermissions`、`/cost` ≡ `/stats` ≡ `/usage`、`/release-notes` → `/changelog`、`disableWorkflows` ≡ `CLAUDE_CODE_DISABLE_WORKFLOWS`、`disableBundledSkills` ≡ `CLAUDE_CODE_DISABLE_BUNDLED_SKILLS`、`--forward-subagent-text` ≡ `CLAUDE_CODE_FORWARD_SUBAGENT_TEXT`、`--max-turns` ≒ `CLAUDE_CODE_MAX_TURNS`（フラグ優先）、`promptCacheTtl` ≒ `CLAUDE_CODE_PROMPT_CACHE_TTL`（環境変数優先）、`DISABLE_GROWTHBOOK` ≒ `CLAUDE_CODE_DISABLE_FEATURE_FLAGS`、`additionalMarketplaces` ≡ `extraKnownMarketplaces`。

実質的に近い指定：`--effort ultracode` ≒ `--effort xhigh` ＋ `"ultracode": true`。`ultrathink` ≒ そのターンだけ `xhigh` ＋ 注記（公式の記載。段階0の非対話の観測では注記だけで、effortは変わらなかった）。`CLAUDE_CODE_EXTRA_BODY` の `output_config`・`thinking` は、effortやThinkingの設定をClaude Codeの処理を経ずに上書きしうる。**同じ値を別経路で指定したとき送信値が一致するか**は、B334で確認する。

### 実験で混入しうる設定

- **利用者の設定**：この環境の利用者設定は既定モデル `fable`、`effortLevel: high`、`modelSettings` でHaiku 5.5とOpus 5.5に `high` を保存している。CLIの被験試行にそのまま入ると、既定（medium）と異なる値で走る。隔離した設定ディレクトリか `--setting-sources` で除外し、`--model`・`--effort` を明示する。**`--safe-mode`・`--bare` では設定ファイルは除かれない**（段階0）。
- **CLAUDE.md・自動メモリ・スキル・MCP**：作業場所によって入るコンテキストが変わる。
- **機能フラグと段階的展開**：同じ版でも、サーバー側の設定で既定値が変わりうる。
- **自動更新**：試行の途中で版が変わる。`DISABLE_AUTOUPDATER=1` と固定版を使う。

## 設定の有効性の5段階

| 段階 | 判定の根拠 |
| --- | --- |
| L1 項目が存在する | 公式文書・`--help`・同梱スキーマ |
| L2 値が受理される | エラーがない、`/effort status`・`/status` の設定元、`system/init` のモデル、ステータスラインの `effort.level`。**`-p` では不正な設定が警告なしに無視されるため、L2だけでは不十分** |
| L3 実行に反映される | セッション記録の `api-request` の送信パラメータ、OpenTelemetryの `llm_request` の `effort`、模擬サーバーが受けた本文 |
| L4 機能が発動する | Workflowツールの呼び出し、サブエージェントの記録、`ultrathink_effort` の添付、advisorの「Advising」、圧縮の記録 |
| L5 成果・費用が変わる | 段階的な比較実験（本計画の段階1以降） |

現時点の到達：

| オプション | L1 | L2 | L3 | L4 | L5 |
| --- | --- | --- | --- | --- | --- |
| `--effort`（low〜max） | 公式 | #10・#32で受理 | #32の模擬試験とセッション記録で `output_config.effort` を確認（high・medium） | — | #10（2課題各1回）、#32（Thinking発生率）。xhigh・maxはHaikuで未測定 |
| `ultrathink` | 公式 | 観測（添付の記録） | **effortは変わらない**（段階0、3版・`-p`・stream-json・VS Code拡張） | 注記のシステムメッセージが追加される（段階0） | 未測定 |
| ultracode | 公式・スキーマ | 段階0（`--effort ultracode`・設定キー） | 段階0：`--effort ultracode` はxhigh、設定キーはeffort据え置き | 段階0：通知が追加される。キーワードは非対話で発動せず。Workflowの実際の呼び出しは未確認 | 未測定 |
| `MAX_THINKING_TOKENS=0`（Haiku 5.5） | 公式（効かないと記載） | — | 段階0：2.1.348以降は送信値不変、2.1.299は `thinking` を省略 | — | — |
| `CLAUDE_CODE_EXTRA_BODY` | 公式 | #32 | #32・段階0（送信本文を上書き。**セッション記録と食い違う**） | #32（要約取得） | #32 |
| サブエージェントのモデル選択 | 公式 | — | 観測（記録の `model`）。段階0：別モデル指定でeffortはそのモデルの既定に戻る | 観測（このセッションで10件） | 未測定 |
| `--max-budget-usd`・`--max-turns` | 公式 | 既存基盤で `--max-turns` を使用 | 未確認 | 打ち切りの発生は未集計 | — |

## 廃止・変更された設定

公式の変更履歴（2.1.326〜2.1.352を原文確認）と文書から：

- **削除**：`ultraplan`・`/ultraplan`、`/design-login`・`/design consent`・`/design revoke`（2.1.349）、`CLAUDE_CODE_ENABLE_XAA` ほか（2.1.352）、`teammateDefaultModel`（2.1.234）、`CLAUDE_CODE_MAX_SUBAGENTS_PER_SESSION`（2.1.224）、`TASK_MAX_OUTPUT_LENGTH`（2.1.277）、`CLAUDE_CODE_CONNECT_TIMEOUT_MS`（2.1.186）、`--enable-auto-mode`（2.1.111）。`/agents` は操作画面から案内文だけに。
- **改名・別名**：`/release-notes` → `/changelog`（2.1.345）、`claude login`・`logout` → `claude auth`（2.1.345）、`--remote` → `--cloud`。
- **効果なし・非推奨**：`taskOutputMaxChars`、`includeCoAuthoredBy`、`keybindingFlavor`、`feedbackDrafts`、`subagentStatusLine`、`disableArtifact`（スキーマで非推奨）、`CLAUDE_CODE_ENABLE_AUTO_MODE`、`ANTHROPIC_SMALL_FAST_MODEL`。5.5世代での最上位の `effortLevel`。
- **意味・既定の変更**：`/effort ultracode` は2.1.284より前はxhighに設定していた。既定モデルは2.1.280より前、ProとTeam StandardでSonnet 5だった。自動圧縮の既定窓を約400Kへ（2.1.334、段階的展開）。サブエージェントの同時実行の既定20→64（2.1.349）。計画モードでExplore・Planを使うかをClaudeが判断（2.1.345）。フォークを既定で有効（2.1.302）。サブエージェントのモデル選択で高いモデルを選びにくく（2.1.339）。ワークフローのエージェントが利用上限の解除後に最初からやり直す不具合の修正（2.1.352）。

2.1.299〜2.1.325の変更は未確認。AI実験室の過去のCLI実験（2.1.299・2.1.302）と比べる場合は、この区間の変更を確認してから行う。

## 未確認事項と公式仕様との差

| ID | 内容 | 確かめる方法 | 段階0の結果（2026-12-18） |
| --- | --- | --- | --- |
| U1 | `ultrathink` でxhighになるか。公式は2.1.316以降のVS Codeでxhighと記載。このセッション（2.1.348、VS Code）では添付は記録されたが、送信パラメータは全件 `high` | B334段階0 | **解消（非対話）**：送信値は不変。注記のシステムメッセージが1件増える。記録と送信は一致。対話端末は未確認 |
| U2 | Haikuのサブエージェントが `high` で送られた理由 | B334段階0 | **ほぼ解消**：別モデルを指定したサブエージェントはそのモデルの既定（medium）になる。利用者設定の `modelSettings`（Haiku high）によると考えられる（推測） |
| U3 | Haiku 5.5でultracodeが使えるか | B334段階0・1 | **一部解消**：クライアント側ではWorkflowツールと通知が有効。サーバー側と実際の動作は段階1 |
| U4 | `-p` での `--effort ultracode` と `--settings '{"ultracode":true}'` の扱い | B334段階0 | **解消**：前者はxhigh＋通知、後者は通知のみ。キーワードは発動しない |
| U5 | `-p` で `ultrathink` が効くか | B334段階0 | **解消**：注記は入るがeffortは変わらない |
| U6 | Haiku 5.5のThinking無効化 | 直接APIの技術確認、CLIは模擬試験 | **一部**：`CLAUDE_CODE_DISABLE_THINKING=1` で `thinking` を送らない。省略時のサーバー側の挙動は未確認 |
| U7 | `-p --effort max` が送信値maxになるか | B334段階0 | **解消**：Haiku 5.5でも `max` で送られる |
| U8 | 利用枠の重み。公式に数値がない | B338段階0、段階1 | **未解消**：既存記録の解像度では推定できない（1%あたり換算$0.0055〜0.086）。週間枠の1%は5時間枠の約6〜11%分（仮説） |
| U9 | ワークフローのエージェントのeffort | B334・B336 | 未確認（実際のワークフロー起動が必要） |
| U10 | `workflowSizeGuideline` が守られるか | B336 | 未確認 |
| U11 | サブエージェントの同時実行の既定 | 必要時に模擬試験 | 未確認 |
| U12 | 2.1.299〜2.1.325の変更内容 | 変更履歴の原文 | 未確認（段階0-4） |
| U13 | 機能フラグによる段階的展開の影響 | 版・日時・アカウント種別を記録 | 未確認 |
| U14 | `-p` で不正な設定が無視されること | B334段階0 | **解消**：構文エラーと既知キーの型違い・範囲外でファイル全体を警告なしに無視。未知キー・列挙値外は値だけ無視 |
| U15 | `--max-budget-usd` の超過幅と換算単価 | B339 | 一部：保存済み851件（2.1.299・2.1.302）ではCLIの換算額と研究室の計算の比が中央値1.00。Opus単価の前例は2.1.299より前 |
| U16 | `-p` での `/usage` の出力と、`rate_limit_event` が出る頻度 | B338段階0・1 | **一部解消**：イベントは開始時と利用率（1%単位）が変わったときだけ出る。`/usage` は未確認 |
| U17 | セッション記録の `api-request` が実際の通信内容と一致するか | B334段階0 | **解消**：2.1.348・2.1.351で一致。`EXTRA_BODY` だけ食い違う。2.1.299は記録なし |
| U18 | モデル設定ページの要約でしか読めなかった部分 | 原文の再取得 | 未確認（段階0-4） |

## 既存バックログとの対応

| 依頼の観点 | 既存の観測・候補 | 区分と登録先 |
| --- | --- | --- |
| effortの各設定値による違い | B02（#10：コードレビュー2課題各1回。#35：出力上限で中断）、B22、B03、#32のlow・medium・highのThinking発生率、B325の段階3（low・medium・high） | **B02を拡充**（xhigh・maxとCLIの既定medium、CLIとAPIの送信値の一致）。B325段階3にxhigh・maxを加える案を記録（順序は変えない） |
| ultrathinkの効果 | なし。B70は考え方を指示する自然文とeffortの比較で、製品のキーワードによるパラメータ変更ではない | **新規B335**。B70と関連 |
| ultracodeの効果 | なし。#31・#35・#36は直接APIでの分解・統合 | **新規B336**。B20・B208・B88と関連 |
| 各設定の組み合わせ | — | 個別の差が出た設定だけを後段で組み合わせる（B335・B336の後段）。新規IDは付けない |
| Adaptive Thinkingとの関係 | B295（#32）、B01（#13：CLIで切替不可） | **B295・B01を拡充**（表示モード、xhigh・maxでの発生、公式記載による無効化不可） |
| サブエージェントの起動条件 | B74（委任ツールの説明で不要な委任を減らせるか、保留） | **新規B337**（既定での起動の観測）。B74は説明文を操作する後続比較として維持 |
| サブエージェントのモデル選択 | B87（難所だけ上位モデル）、B210 | **B337**で観測。advisorは**B87を拡充** |
| AIによる自律的な作業分解 | B208（#36）、B271（#35）、B272（#31） | **B208を拡充**（ultracode・`/batch` など製品の分解機能を、直接APIの分解と同じ課題で比べる後段） |
| 自律的な検証・再試行 | B64・B65・B89、B117、B105 | ワークフローの相互検証はB336、`/goal` の判定はB339で扱う。新規IDは付けない |
| 停止条件と暴走の可能性 | なし（既存基盤は `MAX_TURNS=10` とタイムアウトで防止） | **新規B339** |
| コンテキスト消費への影響 | B14・B252・B289、#32（システム文の長さと配置） | **B289を拡充**（自動圧縮の窓と圧縮前後の品質）。消費量はB336・B337で記録 |
| 5時間枠・週間枠への影響、キャッシュ・コンテキスト長・圧縮と利用枠、リセット前後 | なし。保存済み結果851件（うち2.1.302が842件）に利用率の記録 | **新規B338** |
| 設定の受理と発動の区別、優先順位の競合 | #13（設定可否の確認でゲート不成立）、#32（模擬試験で送信値を確認） | **新規B334** |
| バージョンによる変化 | B121（同じモデルID・設定の日間変動）、B201 | **B121を拡充**（CLIの版・機能フラグを時系列の要因として記録）。再監査はB334 |
| システムプロンプト関連（`--bare`・短いシステムプロンプト・置換） | B196（#23）、B200 | **B196を拡充** |
| 品質と費用対効果（8.4の7観点） | B20・B205・B210・B213、[費用対効果の設計](COST_EFFECTIVENESS.md) | 個々の比較の評価軸として使う。新規IDは付けない |
| 難易度を段階的に変える研究 | B325〜B332 | **B325を拡充**（下がり始めた段階で、effort xhigh・maxとultracodeが回復させるか） |
| 人の介入を減らせる設定 | B203、B339 | B336・B339で介入回数を記録 |
| fast mode | — | **調査対象に含め、実験は保留**。Haiku非対応で、サブスクリプションでは使用量クレジットのみで課金される。Opus・Fableでの実験は、費用と利用枠の見積もりを確認してから判断する |
| Code Mode | — | **調査対象に含め、実験は保留**。Haiku 5.5対応だが対話端末専用で、非対話の自動計測ができない。B88（並列読み込み）・B336の比較候補として記録 |
| エージェントチーム | — | **B336の後段**（実験的機能、`-p` で起動しない、約7倍のトークン） |
| 出力上限 | B02（#35） | B02に含む |

新規はB334〜B339の6件。いずれも既存IDと操作する変数が異なる（Claude Code製品の設定・キーワード・自動起動・利用枠・停止）ため独立に登録した。fast modeとCode Modeは新規IDを付けず、調査対象として実験保留にした（理由は上表）。

## 承認時の方針（2026-12-18）

2026-12-18に利用者が研究計画を承認し、次の方針を加えた。

- **被験モデル**：Haiku 5.5を基本とする。Haikuで使えない機能はSonnet・Opusも実験候補とし、実施は利用枠と費用の見積もりを確認してから判断する。
- **fast modeとCode Mode**：調査対象から外さず、現時点では実験保留として記録する。
- **実行環境**：別ターミナルから毎回手動で実行する方式は、人の作業時間を増やすためできる限り避ける。既存の安全制限を保ったまま自動実行できる隔離方法を調査する（今回は調査のみ。安全制限の解除と新しい認証経路の追加は行わない）。
- **利用枠の停止条件**：5時間枠50%で一律に止める案はやめ、実験開始時の利用状況、実験による追加消費の見積もり、通常の開発作業に残す利用枠から、実験ごとに停止条件を決める。具体的な決め方は段階0の利用枠の再分析（B338）を踏まえて定める。
- **段階0**：設定監査（B334）は模擬サーバーで被験モデル呼び出しなしに行う。優先する確認は、ultrathinkとeffortの関係、設定の優先順位、設定ファイルの不備が無視される条件、設定値と送信値の一致、ultracodeの設定方法による違い、利用者設定・プロジェクト設定の混入。セッション記録の送信パラメータと模擬サーバーの受信内容を照合する。利用枠の再分析（B338）は保存済み842件で、モデル・effort・入出力・Thinking・キャッシュ・API換算費用との関係、5時間枠と週間枠の違い、リセット前後の挙動を調べる。相関だけで利用枠の算出方法を確定しない。
- 既存の研究順序、過去の実験結果と公開タグは変更しない。大規模な実験基盤は作らない。

### 段階0の結果の承認（2026-12-18）

利用者が段階0の結果を承認し、次の方針を加えた。

- **実験条件の記録**：今後のClaude Codeを使う実験では、指定した設定値、実際に送られたパラメータ、利用者設定・プロジェクト設定の影響、サブエージェントごとのモデルとeffort、Claude Codeの版を、可能な範囲で記録する（[実験条件の記録](#実験条件の記録)）。過去の実験は、保存済み記録から実行条件を確認できるかを検討した。**過去の結果が無効だという判断はせず、大規模な再調査や再実験は始めない。**
- **利用枠の記録**：Claude Maxを使う実験では、利用枠の消費を可能な範囲で継続して記録する。契約プラン、実行日時、解除時刻、他の作業による消費の混入を考慮する。利用率の反映の遅れは**未検証の仮説**として扱う（[利用枠の記録](#利用枠の記録)）。
- **ultracodeの比較条件**：high、high＋ultracode、xhigh、xhigh＋ultracodeの4条件を研究候補に加え、effortの効果とultracodeの効果を分けて評価する（段階2-2）。
- **自動実行環境**：既存のDocker環境を使う方針で、調査は完了とする。実際の環境更新（新しい版のイメージ作成）は、CLIを被験にする実験の開始時に行う。
- 既存の研究順序、既存実験の結果と公開タグは変更しない。新規の被験モデル呼び出しは行わない。段階0の結果を週刊AI実験室 #2の素材に加える。

## 段階的な実験計画

### 共通の方針

- **基本条件**：Haiku 5.5、effort `high`（AI実験室の標準。CLIの既定mediumと異なるため明示）、CLIは固定版、利用者設定を読まない隔離した設定、`--tools` を明示、`--output-format stream-json --verbose`、セッション記録は隔離した場所に保存。fast mode無効、`autoContinueAtUsageLimit` 無効、自動更新無効。基本条件から**一度に一つの設定だけ**を変え、差が出た設定だけを後段で組み合わせる。
- **課題**：簡単な課題と複雑な課題を両方用意する。推論は#32の固定問題とB326の生成器（段数）を再利用し、作業は隠しテスト付きの小さな模擬リポジトリ（#30・#33の外部検査の方式）を使う。品質は機械採点を優先し、AIの自己申告は照合の対象にする。
- **記録**：版、日時（JST）、認証種別、送信パラメータ（セッション記録）、応答したモデル、入力・出力・Thinking・キャッシュ読み書きのトークン、API換算費用（`ai_lab` の単価表で計算し、CLIの換算額は参考）、壁時計時間、ツール呼び出し数、サブエージェント・ワークフローのエージェント数とモデル、再試行、終了理由、利用率（`rate_limit_event` の前後）、人の介入。取得できない項目は「取得不可」とする。
- **3つの指標を混同しない**：トークン数、API換算費用、サブスクリプションの利用率は別々に記録し、相互に換算しない。

### 実験条件の記録

Claude Codeを使う実験（被験・開発のどちらでも、条件として報告するもの）では、可能な範囲で次を記録する。取得できない項目は「取得不可」とし、推測で補わない。

| 項目 | 記録の方法 | 段階0で分かった注意 |
| --- | --- | --- |
| 指定した設定値 | 実行コマンドの引数、渡した環境変数の名前と値（秘密を除く）、`--settings` の内容、生成した設定ファイルのハッシュ | 設定ファイルの不備は警告なしに無視されるため、指定しただけでは反映を示さない |
| 実際に送られたパラメータ | セッション記録の `api-request`（2.1.348以降）の model・`output_config.effort`・thinking・max_tokens。記録は隔離した場所に保存し、`--no-session-persistence` は付けない | `CLAUDE_CODE_EXTRA_BODY` を使うと記録と送信が食い違う。2.1.299は記録しない。必要なら同じ引数で模擬サーバーの事前確認を行う |
| 利用者設定・プロジェクト設定の影響 | 読み込まれうる設定元（利用者・プロジェクト・ローカル・`--settings`・managed）ごとに、ファイルの有無、ハッシュ、キー名の一覧。`--setting-sources` を使った場合はその値。CLAUDE.mdの有無 | `--safe-mode`・`--bare` では設定ファイルを除けない。固定Docker＋認証volumeでは利用者設定を持たない |
| サブエージェントごとのモデルとeffort | `subagents/agent-*.meta.json`（agentType・model・spawnDepth）と、同じフォルダの `api-request` の送信値 | 別のモデルを指定すると、effortはそのモデルの既定（または `modelSettings`）になる |
| Claude Codeの版 | `system/init` の `claude_code_version`、実行ファイルまたはイメージのハッシュ、自動更新の無効化 | 版によって送信項目・既定の権限モード・表に出ない呼び出しが変わる |

**過去の実験の実行条件の確認可能性**（2026-12-18、保存済み記録851件の件数集計。新しい実行なし）

| 項目 | 固定Docker（842件、2.1.302） | 手元のCLI（9件、2.1.299） |
| --- | --- | --- |
| 版・モデル・権限モード・ツール | `system/init` で確認できる | 同左 |
| 指定したeffort | 実験の記録（`progress.json` など）または文書で確認できる（記録なし9件） | 結果フォルダ名で確認できる |
| 実際に送られたeffort | **取得不可**（セッション記録を保存しない設定）。`per_turn_effort_active` の有無だけ残る | 取得不可 |
| 利用者設定の影響 | 認証volumeに `settings.json` は無く、イメージに `CLAUDE_*` の環境変数も無い（2026-12-18時点）。実行当時のvolumeの状態は記録が無い | 手元の利用者設定を読む経路。当時の設定は記録が無い |
| サブエージェント | `result` の `subagent_stats`（2.1.302）と `modelUsage` のモデル別内訳 | `modelUsage` |

送られたeffortを過去に遡って確かめる手段としては、2.1.302の固定イメージに同じ引数を与え、模擬サーバーで送信値を確認する方法がある（被験呼び出しなし）。必要が生じたときの候補として記録し、今回は行わない。

### 利用枠の記録

Claude Max（サブスクリプション）を使う実験では、可能な範囲で次を継続して記録する。

- **契約と環境**：契約プラン（Max 5x・20xなど）、プランや期間限定措置の変更日、認証方式、CLIの版。プランは記録に含まれないため、利用者の申告を日付つきで残す（未申告なら「不明」）。
- **実行日時**：試行の開始・終了（UTCとJST）、各 `rate_limit_event` の受信時刻。
- **利用率と解除時刻**：各イベントの5時間枠・週間枠の `utilization` と `resetsAt`、`status`、`overageStatus`、`isUsingOverage`。実験の開始時と終了時の値。
- **消費量**：リクエストごとのモデル、入力・出力・Thinking、キャッシュの読み書き（5分・1時間）、主会話以外の呼び出し（サブエージェント、分類器など）。
- **他の作業による混入**：同じアカウントでの開発セッション・対話利用の時間帯。実験中に開発AIが待機した区間と、呼び出した時刻。開始時の利用率が0でない場合は、それ以前の利用があったと記す。
- **未検証の仮説として残すもの**：利用率の反映の遅れ（0%のまま約5分続いた後に12%へ一度に上がった例は、遅れでも他の利用の混入でも説明できる）、5時間枠の開始時刻の決まり方、週間枠と5時間枠の比。

記録の結果は実験ごとの報告に載せ、B338の集計に加える。

### 実行環境（段階0で調査、2026-12-18に調査完了）

**方針**：既存の固定Docker＋分離した認証volumeを使う。新しい版のイメージ作成などの環境更新は、CLIを被験にする実験の開始時に行う。

既存の取得コードは、Claude Codeのセッション内から起動された場合に被験実行を拒否する（入れ子実行の防止）。開発AIがClaude Codeになったため、CLIを被験にする段階では次のどれかが必要になる。

1. 利用者が別のターミナルで、用意した実行スクリプトを起動する（承認時の方針により、人の作業時間を増やすため**できる限り避ける**）。
2. 隔離Dockerの固定版を2.1.35x系で新たに作る（#32の固定版2.1.302は、ultrathinkのxhigh化（2.1.311以降）より古い）。
3. 段階0の模擬試験だけは模擬サーバーを相手にするため課金も利用枠もない。#32と同じ方法で、開発AIが実行できる。

既存の安全制限を保ったまま自動実行できる隔離方法を段階0で調査する。安全制限の解除や新しい認証経路の追加は行わない。

**調査結果（2026-12-18、調査のみ。設定・認証は変更していない）**

| 方式 | 安全制限との関係 | 利用者設定の混入 | 評価 |
| --- | --- | --- | --- |
| A. 既存の固定Docker＋分離した認証volume（`ai-lab-claude-auth`）を、開発AIがコマンドとして起動 | 既存の方式のまま。コンテナは開発セッションの環境変数を引き継がない（`-e` で渡すものだけ）。読み取り専用・権限削除・認証はvolumeだけ | 認証volumeには `settings.json` が無く、イメージの環境変数にも `CLAUDE_*` は無い（ファイル名・変数名だけ確認） | **推奨**。今の固定版は2.1.302。2.1.35x系を使うには、版を指定してイメージを作り直す（版とイメージIDを記録） |
| B. 手元のCLIを、環境変数を除いた子プロセスで起動 | 入れ子実行の防止（`ai_lab/claude_cli.py`）を外すことになり、今回は不可 | 利用者設定・プロジェクト設定が入る。`--safe-mode` では除けない（段階0） | 不採用 |
| C. 手元のCLI＋隔離した設定ディレクトリ | 認証情報を別の場所へ写す必要があり、新しい認証の扱いになる | 混入は無い | 今回は不可 |
| D. Windowsのタスクスケジューラーなど、セッション外から起動 | 起動経路は増えるが認証は同じ。システム設定の変更を伴う | Bと同じ | 不採用 |
| E. クラウドの定期実行・リモート実行 | 別の実行環境と認証になる | — | 対象外 |

Aで開発AIが実行する場合の注意：

- **開発セッション自身も同じ利用枠を使う。** 長いコマンドの実行中、開発AIは待機してモデルを呼ばない。この待機の区間と、開発AIの呼び出しの時刻を記録し、利用率の変化から切り分ける。
- **セッション記録の保存先。** 認証volumeに `api-request` の記録を書かせないよう、記録用のtmpfsかvolumeを分ける方法を、段階1の前に模擬サーバーで確かめる（未確認）。
- 外部への通信は、今の方式（`--network bridge`）のまま。宛先の制限は今回は加えない。


認証は、利用枠を測る区間でサブスクリプション（Max）、換算費用の照合でCLIのAPIキー経路（#32で実績）を使う。新しい認証経路は使わない。

### 外部からの強制停止

- 試行ごとの壁時計の上限と、時間切れ時のプロセスツリーの強制終了（既存の取得コードの方式）。
- `--max-turns`、`--max-budget-usd`、`CLAUDE_CODE_WORKFLOW_MAX_CONCURRENT_AGENTS=4`、`CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS`、`CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH=2`、`workflowSizeGuideline: small`。
- 試行の間に停止ファイルの有無を確認し、あれば次の試行を開始しない。試行は一つずつ実行し、並列にしない。
- 利用枠の監視：各試行の `rate_limit_event` を読み、**実験ごとに事前登録した停止条件**（下記）に達したら停止。`status` が `allowed` 以外、または `isUsingOverage: true` なら即停止。
- 背景セッションは使わない（`--bg` 不使用）。終了時に残ったプロセスを確認する。

### 実験ごとの停止条件の決め方

5時間枠50%で一律に止める案に代えて、実験ごとに次の値を事前登録する。

1. **開始時の利用状況** `U0`・`W0`：最初の試行の `rate_limit_event` の5時間枠・週間枠の利用率と、それぞれの解除時刻。
2. **追加消費の見積もり** `E5`・`E7`：パイロットまたは類似の既存記録から見積もる。段階0の再分析では、1%あたりの換算費用が枠によって$0.0055〜0.086とばらついた。見積もりには**ばらつきの不利な側**（1%あたり$0.0055）を使う。週間枠は `E5` の約0.17倍を上限側の見積もりにする（仮説に基づく暫定値）。
3. **開発作業に残す量** `R5`・`R7`：利用者が決める。既定案は、5時間枠は解除まで残り時間に応じて30〜50%、週間枠は30%。
4. **停止条件**：
   - 開始前に `U0 + E5 > 1 − R5` なら、5時間枠の解除まで開始を延ばす。週間枠も同様。
   - 実行中は、`U − U0 ≥ 1.5 × E5`（見積もり超過）、`U ≥ 1 − R5`、`W − W0 ≥ 1.5 × E7`、`W ≥ 1 − R7` のどれかで停止する。
   - 5時間枠が途中で解除されたら、`U0` を新しい枠の値に取り直す。
5. **遅れへの備え**：利用率が一度に上がる例（0%のまま約5分続いた後に12%）があった。反映の遅れは未検証の仮説だが、判定は試行ごとに行い、停止までに1試行の超過を許容する。上の値は事前登録と報告に記録する。


### 段階0　モデル呼び出しなし

| 番号 | 内容 | 登録先 | 分かること |
| --- | --- | --- | --- |
| 0-1 | **設定監査**（**2026-12-18実施**、[設定監査](../analysis/claude-code-settings-audit-20261218/README.md)）。模擬サーバーで、effortの各値と競合（環境変数・フラグ・設定・`modelSettings`）、`ultrathink`（対話相当と `-p`）、`--effort ultracode`・`"ultracode": true`、`MAX_THINKING_TOKENS=0`、`DISABLE_THINKING`、`EXTRA_BODY`、不正な設定値を一つずつ与え、受けた本文とセッション記録の送信パラメータを照合する。模擬サーバーがAgentツールの呼び出しを返す台本で、サブエージェントのモデルとeffortも確認する | B334 | U1〜U5・U7・U9・U14・U17の多く。どの設定が送信値に届くか |
| 0-2 | **利用枠の再分析**（**2026-12-18実施**、[利用枠の再分析](../analysis/usage-window-reanalysis-20261218/README.md)）。保存済みの851件（2.1.302の842件は2026-10-21〜12-08、2.1.299の9件は10-14）で、同じ5時間枠内の試行の順序と `utilization` の変化、試行のトークン・モデルを対応づけ、1%の変化に要したトークン量の幅をモデル別に推定する | B338 | 利用枠の観測の解像度と、追加実験に必要な規模 |
| 0-3 | **既存結果の整理**。#10・#32のeffort別の結果、#32のCLI経路と直接APIの差を、本計画の基本条件と比べられる形で要約する | B02・B295 | 再実行しなくてよい比較の範囲 |
| 0-4 | 変更履歴2.1.299〜2.1.325とモデル設定ページの原文の再確認 | B334・B121 | U12・U18 |

段階0-1は#32の模擬試験と同じ方法で、開発AIが実行できる。ただし、Claude Codeのセッション内から起動したCLIは挙動が変わりうる（例：公式の環境変数一覧によると、別のセッション内で起動した場合は `CLAUDE_CODE_FORCE_SESSION_PERSISTENCE=1` がないとセッション記録を保存しない）。子プロセスから入れ子を示す環境変数を除き、隔離した `CLAUDE_CONFIG_DIR` を使い、その条件を記録する。模擬サーバーではサーバー側の機能フラグやプランごとの既定が再現されないため、段階1で実機の送信値と照合する。

### 段階1　小規模な実測（Haiku 5.5）

| 番号 | 比較 | 規模の目安 | 上限 |
| --- | --- | --- | --- |
| 1-1 | **実機の送信値の確認**（B334）。段階0-1で重要だった設定だけを、サブスクリプション経路で各1回、短い固定の問いで実行し、セッション記録の送信値を照合 | 約10試行 | API換算0.1米ドル |
| 1-2 | **ultrathink**（B335）。A 基本（high）、B 同じ文面に `ultrathink`、C `--effort xhigh`、D `ultrathink` を含むがキーワードを無効化。易しい問題と難しい問題（#32の固定問題、またはB326の段数4・16）×4条件×5回。ツールなし | 40試行 | API換算0.5米ドル |
| 1-3 | **利用枠の実測**（B338）。段階0-2で推定した解像度に応じて、同じ短い課題をモデル（Haiku・Sonnet）またはeffortだけ変えて連続実行し、利用率の変化を比べる。規模は0-2の結果で決める | 0-2の後に決定 | 5時間枠の増加0.10まで |

段階0で、`-p` とstream-json入力ではultrathinkが**effortを変えず、注記のシステムメッセージを加えるだけ**だと分かった。このため1-2の条件Dは「キーワードを無効化して語だけ残す」に加えて「`--effort high` のまま注記と同じ文を手で加える」も候補にし、語そのもの・注記・effortの効果を分ける。対話端末でxhighになるかは別に確かめる（利用者の起動が必要なため、実施は判断を仰ぐ）。

### 段階2　エージェント作業

| 番号 | 比較 | 規模の目安 | 上限 |
| --- | --- | --- | --- |
| 2-1 | **サブエージェントの自動起動**（B337）。小さな修正、複数ファイルの検索、ファイル横断の点検の3課題を、既定設定のまま各3回。起動の有無・種類・モデル・effort・トークン・品質を記録 | 9試行 | API換算1米ドル |
| 2-2 | **effortとultracodeの2×2**（B336）。2-1と同じ3課題で、A high、B high＋ultracode、C xhigh、D xhigh＋ultracodeの4条件、各2回。effortの効果（A対C、B対D）、ultracodeの効果（A対B、C対D）、組み合わせの効果を分ける | 24試行 | 実施前に見積もり（目安：API換算6米ドル） |
| 2-3 | **停止条件**（B339）。終わらない課題に `--max-turns 5`、`--max-budget-usd 0.05`、不可能な条件の `/goal` を与え、超過したターン・費用・時間を測る。先に模擬サーバーで確かめ、実機は各1回 | 実機3試行 | API換算0.3米ドル |

2-2の4条件は、次の指定で作る。模擬サーバーで送信内容を確かめた（[設定監査の追記](../analysis/claude-code-settings-audit-20261218/README.md#追記effortとultracodeの22026-12-18)、被験呼び出しなし）。

| 条件 | 指定 | 送信effort | ultracodeの通知 |
| --- | --- | --- | --- |
| A high | `--effort high` | high | なし |
| B high＋ultracode | `--effort high --settings '{"ultracode":true}'` | high | あり |
| C xhigh | `--effort xhigh` | xhigh | なし |
| D xhigh＋ultracode | `--effort xhigh --settings '{"ultracode":true}'`（`--effort ultracode` と送信内容は同じ） | xhigh | あり |

- 4条件の違いは、送信effortと通知の有無だけだった。システムプロンプト、ツール一覧（Workflowを含む）、ベータ機能の見出しは同じだった（3版、Haiku 5.5）。
- `--effort ultracode` に設定キー `false` を重ねても、ultracodeは有効のままだった。条件Dは設定キーで作り、BとDの指定方法を揃える。
- **対応するモデル**：xhighとultracodeの両方に対応すると公式にあるのは、xhigh対応のモデル。クライアント側では、Haiku 5.5・Sonnet 5.5・Opus 5.5のいずれも4条件を同じ形で送った。サーバー側で受け付けられるか、実際にWorkflowが動くかは、段階1-1の実機確認（各1回）で確かめる。
- 課題が小さいと、ultracodeでもワークフローを使わずに済ませうる（通知は「会話的・些細な依頼は単独で」とする）。ワークフローの起動回数を記録し、起動しなかった試行も除かずに報告する。

Haiku 5.5でultracodeが使えない場合は、Sonnet 5.5・Opus 5.5を候補とし、費用と利用枠の見積もりを確認してから実施を判断する（Sonnetの単価はHaikuの数十倍）。

### 段階3　差が出たものの追加検証

- effort（low〜max）×ultracodeなど、段階1・2で差が出た設定の組み合わせ。
- B325の段階課題で下がり始めた段階に、effort xhigh・max、ultrathink、ultracodeを当てる。
- Sonnet・Opusでの再現、エージェントチーム、advisor（B87）、自動圧縮の窓（B289）。
- 成功1件あたりの費用・時間・利用率で、品質を保って費用を減らす設定と、費用に見合わない設定を判定する（B20・B210）。

Sonnet・Opusを含む段階、1実験でAPI換算5米ドルを超える段階、並列実行は、事前に費用と利用率の増加を見積もって承認を得る。

### 小規模に始める候補と推奨順序

| 順 | 候補 | 被験呼び出し | 理由 |
| --- | --- | --- | --- |
| 1 | 段階0-1 設定監査（B334） | 0 | 後の全比較の前提。「設定したのに効いていない」比較を防ぐ。U1（ultrathink）を最初に解消できる |
| 2 | 段階0-2 利用枠の再分析（B338） | 0 | 既存データで答えられる範囲と、利用枠の観測の解像度が分かる |
| 3 | 段階1-2 ultrathink（B335） | 40 | 安く、依頼の中心の一つ。段階0の結果で実行方法を決める |
| 4 | 段階2-1 サブエージェントの自動起動（B337） | 9 | ultracodeの比較の対照になる |
| 5 | 段階2-2 effortとultracodeの2×2（B336） | 24 | 依頼のきっかけ。対照と停止の仕組みを確かめてから行う |
| 6 | 段階2-3 停止条件（B339） | 3 | 長い自律実行を任せる前の安全確認 |

この順序は本研究の中での目安で、既存の研究順序（REQ-001〜005、B325の段階、記事番号）は変更しない。

## 開発AIと調査の記録

- **開発AI**：Claude Code（VS Code拡張、セッション記録上の版2.1.348）、モデル `claude-opus-5-5`、送信パラメータ上のeffort `high`、利用者のプロンプトから `ultrathink` の添付が記録された（送信値は上記U1のとおりhigh）。権限モードはauto。サブスクリプション認証。
- **文書の取得**：組み込みのweb-fetchサブエージェントを10件起動（いずれも `claude-haiku-5-5`、送信値effort `high`）。取得結果の一部はページ全文ではなく要約で、本文中ではその範囲を明記した。
- **使用量（途中集計、本文書の作成前の時点）**：主会話 出力40,133（うちThinking 24,608）・キャッシュ読取6,055,300・キャッシュ書込271,813トークン。サブエージェント10件 出力400,428（うちThinking 261,768）・キャッシュ読取1,285,400・キャッシュ書込1,146,248トークン。API換算は主会話約4.2米ドル、サブエージェント約0.3〜0.4米ドル（キャッシュ書込の期間の内訳で幅）。サブスクリプションの範囲で、実請求はない。利用率の変化は記録していない。
- **被験モデル呼び出し**：0件。
- **段階0（2026-12-18）**：開発AIは同じ（Claude Opus 5.5、effort high、自動許可モード）。設定監査は模擬サーバーとダミーのAPIキーで実施し、版は2.1.299・2.1.348・2.1.351。利用枠の再分析は保存済み記録の読み直しだけ。どちらも被験モデル呼び出し0件、実請求0。認証volumeはファイル名の一覧だけを読み取り専用で確認した（中身は読んでいない）。
- **手元の記録の扱い**：セッション記録は、項目名と送信パラメータの値、件数だけを集計した。本文、認証・アカウントの識別子、他プロジェクトの内容は公開資料に含めていない。保存済み結果（`results/`、Git管理外）は件数だけを数えた。
