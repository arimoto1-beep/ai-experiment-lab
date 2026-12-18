# Claude Codeの設定監査（B334 段階0：模擬サーバー）

2026-12-18 JST · [研究計画](../../docs/CLAUDE_CODE_OPTIONS_RESEARCH_PLAN.md) · [バックログ B334](../../BACKLOG.md#claude-codeのオプション調査から得た候補) · [実験依頼 REQ-006](../../docs/EXPERIMENT_REQUESTS.md#req-006-claude-codeのオプション調査) · 被験モデル呼び出し0件・課金0・利用枠の消費0

## 元の疑問と今回の範囲

Claude Codeの設定（effort、ultrathink、ultracode、設定ファイル、環境変数など）は、受け付けられたとおりにAPIへ送られているのか。設定元が競合したとき、どれが勝つのか。利用者の設定が実験条件に紛れ込まないか。

今回は、Claude Codeの接続先をローカルの模擬サーバーに向け、**Claude Codeが実際に送ったリクエスト本文**を記録した。各ケースは基本条件から一つだけ変えた。セッション記録（JSONL）に残る送信パラメータとも照合した。確認したのは5段階のうち「受理」「送信への反映」「Claude Code側の発動」までで、モデルの振る舞いと成果の変化は対象外（段階1以降）。

## 方法

- **模擬サーバー**：127.0.0.1の一時ポート。`/v1/messages` の本文と見出し（認証の見出しは除外）を保存し、固定の短い応答を返す。サブエージェント用のケースだけ、主会話の最初の応答で `Agent` ツールを呼ぶ。
- **隔離**：試行ごとに一時ディレクトリを作り、`CLAUDE_CONFIG_DIR`・`HOME`・`USERPROFILE`・作業ディレクトリをそこへ向けた。開発セッション由来の `CLAUDE*`・`ANTHROPIC*` などの環境変数は除いた。APIキーはダミー値で、接続先は模擬サーバーだけ。サブスクリプションの認証情報は使っていない。
- **版**（実行ファイルのSHA-256の先頭16桁）：
  - 2.1.351（VS Code拡張に同梱、`75202132ee12f652`）
  - 2.1.348（同、`1884bd6f1669c573`）
  - 2.1.299（PATH上のネイティブ版、`295b49ec092f31a7`）
  - 最新は2.1.352（2026-12-17）だが、手元に無いため未監査。
- **ケース**：94件×3版（後に追記の9件を加え、計103件）。共通の引数は `--print --model claude-haiku-5-5 --output-format stream-json --verbose --max-turns 2 --tools "" --strict-mcp-config`（一部のケースはツールやモデルを変更）。定義は [cases.py](cases.py)。
- **実行**：2026-12-18 14:08〜14:13 JST。全282試行が正常終了し、時間切れは0件。
- **集計**：[summarize.py](summarize.py) と [compare.py](compare.py)。
  - 版ごとの結果は [summary_2.1.351.csv](summary_2.1.351.csv)、[summary_2.1.348.csv](summary_2.1.348.csv)、[summary_2.1.299.csv](summary_2.1.299.csv)。
  - 3版を並べた表は [results_by_version.csv](results_by_version.csv)。
  - 受信本文の生記録（システムプロンプト全文を含む）は公開しない。
- **設定ファイルの不備の判定**：一部のケースでは、設定ファイルに `env.CLAUDE_CODE_MAX_OUTPUT_TOKENS=4321` という目印を入れた。送信本文の `max_tokens` が4321ならそのファイルは読まれた、128000なら丸ごと無視された、と判定した。

## 結果

### 1. ultrathinkとeffort

- **送信されるeffortは上がらなかった**（3版とも）。`-p` と stream-json入力の両方で、`--effort` がlow・medium・highのいずれでも、`output_config.effort` は元の値のまま送られた。Haiku 5.5でもOpus 5.5でも同じだった。
- 代わりに、そのターンのメッセージ列に**システムメッセージが1件増えた**。内容は、利用者が「ultrathink」と書いて深い推論を求めた、という短い通知（約130文字）。セッション記録には `ultrathink_effort` 添付が残った。
- `CLAUDE_CODE_DISABLE_ULTRATHINK=1` で、通知と添付はどちらも消えた（2.1.348・2.1.351）。2.1.299では消えなかった。
- 公式文書は「そのターンだけxhighに上げる」と説明している（端末はv2.1.311以降）。少なくとも非対話の経路では、**ultrathinkは送信パラメータ（M2）ではなく、プロンプトへの追記（M1）として働いていた**。開発セッション（VS Code拡張2.1.348）の観測（52件すべて `effort: high`）とも一致する。
- 対話端末（TUI）で入力した場合は未確認。

### 2. 設定の優先順位（effort）

観測した順位は次のとおり（左ほど強い）。

1. `CLAUDE_CODE_EXTRA_BODY` の `output_config.effort`：送信本文を直接上書きする。`maxEffortLevel` の上限もかからない。
2. `maxEffortLevel`（利用者設定）：環境変数・`--effort`・モデル既定のどれも、この値まで下げた（例：上限medium → `--effort max` もmediumで送信。上限low → 既定のmediumもlowに）。
3. `CLAUDE_CODE_EFFORT_LEVEL`：`--effort` より強い。設定ファイルの `env` キーで与えた場合も同じく効いた。
4. `--effort`
5. `modelSettings.<モデル名>.effortLevel`：プロジェクト設定が利用者設定に勝った。`settings.local.json` も読まれた。
6. モデルの既定値（Haiku 5.5・Opus 5.5ともmedium）。

効かなかった・特殊な指定：

- **トップレベルの `effortLevel`**：Haiku 5.5では無視された（公式どおり）。利用者の実際の設定にある `effortLevel: high` は、Haiku 5.5の実験条件に影響しない。
- **`lockedEffortLevel`**：利用者設定でも `--settings` でも効かなかった。スキーマの説明に「managed settingsからのみ読む」とあり、観測と一致する。研究計画の「すべてに優先」は、managed settingsに置いた場合に限られる。managed settingsは管理者用の場所への書き込みが必要なため、試していない。
- **`CLAUDE_CODE_EFFORT_LEVEL=auto`**：`output_config` そのものが送られなかった。この場合、サーバー側でどのeffortが使われるかは模擬試験では分からない。
- **`--effort extreme`（不正な値）**：警告を1行出し、既定値で続行した。
- **`--effort max`**：Haiku 5.5でもそのまま `max` が送られた。

### 3. 設定ファイルの不備が無視される条件

目印の方法で判定した（3版とも同じ結果）。

| 不備の種類 | 結果 |
|---|---|
| JSONの構文エラー | **ファイル全体を無視**、警告なし |
| 既知のキーの型違い・範囲外（`model: 123`、真偽値の項目に文字列、`cleanupPeriodDays: "thirty"`、`cleanupPeriodDays: -1`） | **ファイル全体を無視**、警告なし。同じファイルの正しい `modelSettings` や `env` も効かなくなる |
| 型違いをプロジェクト設定に置いた場合 | プロジェクト設定だけを無視。利用者設定は効いた |
| 型違いを `--settings` に置いた場合 | `--settings` の中身全体を無視（他の設定元が効くかは未確認） |
| 未知のキー | ファイルは読まれる |
| 列挙値の外（`effortLevel: "ultra-extreme"`、`modelSettings` の `effortLevel: "max"`） | ファイルは読まれ、その値だけ無視 |
| `modelSettings` の値を文字列にした（`{"claude-haiku-5-5": "low"}`） | ファイルは読まれ、その値だけ無視 |
| 権限規則の書式違い、`lockedEffortLevel: 5`、`ultracode: "yes"`、`env` の値が数値 | ファイルは読まれる（`env` の数値はそのまま効いた） |

**ファイル全体が警告なしに無視されるか、その値だけが無視されるかは、キーによって異なる。** どちらの場合も、`-p` では標準エラーにも結果にも何も出なかった。実験で設定ファイルを使う場合は、受信した本文か、セッション記録の送信パラメータで反映を確かめる必要がある。

### 4. 設定値と送信値、セッション記録との照合

- 2.1.348・2.1.351では、セッション記録の `api-request` 行（model・effort・thinking・max_tokens）が、模擬サーバーの受信内容と全ケースで一致した。サブエージェントの記録（`subagents/agent-*.jsonl`）も一致した。
- **例外は `CLAUDE_CODE_EXTRA_BODY` で、3ケースとも食い違った。** 送信本文ではEXTRA_BODYの値（low・xhigh）だったが、記録の `api-request` には `output_config` が無かった。`assistant` 行の `effort` には送信値が、`perTurnEffort` にはCLI側の値が残った。
- 2.1.299はセッション記録に `api-request` 行を書かない。このため、記録からは送信パラメータを照合できない。
- `--no-session-persistence` を付けると、記録そのものが残らない（取得コードの方式。照合したい場合は外す）。

### 5. ultracodeの設定方法による違い

| 指定方法 | 送信effort | ultracodeの通知 | 備考 |
|---|---|---|---|
| `--effort ultracode` | **xhigh** | あり（`ultra_effort_enter`） | Haiku 5.5・Opus 5.5とも |
| 設定キー `"ultracode": true`（利用者設定・`--settings`） | 変わらない（medium） | あり | effortは別に指定する必要がある |
| プロンプトのキーワード「ultracode」 | 変わらない | **なし** | `-p` でもstream-json入力でも発動しない（公式の「人が入力したプロンプトだけ」と一致） |
| `--effort ultracode` ＋ `CLAUDE_CODE_DISABLE_WORKFLOWS=1` | xhigh | なし | effortだけ上がり、ultracodeは無効 |

- 通知の中身は1段落のシステムメッセージで、「網羅的で正確な答えを優先し、実質的な作業ではWorkflowツールを使う。トークン費用は制約にしない」という趣旨。
- **`--tools ""` でWorkflowツールが無い場合も、この通知は送られた**（使えないツールを使えと指示する状態）。
- Haiku 5.5でも、ツール一覧に `Workflow` があり、通知も送られた。クライアント側ではHaiku 5.5でもultracodeが有効になる。サーバー側の機能フラグや、実際に多数のエージェントが動くかは未確認。

### 6. 利用者設定・プロジェクト設定の混入

- **プロジェクトの `.claude/settings.json`・`settings.local.json`** は読まれ、利用者設定より優先された。
- **`--setting-sources user`** で、プロジェクト設定を除けた。
- **`--bare` は設定ファイルを除かない。** CLAUDE.md・添付・ほとんどのシステムプロンプトは除かれ、システムプロンプトは218文字になったが、プロジェクト設定のeffortは効いた。
- **`--safe-mode`**（既存の取得コード `ai_lab/claude_cli.py` が使用）は、CLAUDE.mdを除いた。しかし、利用者設定・プロジェクト設定の `modelSettings`・`env`・`model` は**除かなかった**（3版とも）。
- **`--model` を省いた場合**：利用者設定の `model: opus` と、環境変数 `ANTHROPIC_MODEL` がそのまま使われた。
- **CLAUDE.md**（プロジェクト・利用者）は、利用者メッセージ側の `instructions` 添付として送られた。
- **既存の取得コードを模したケース**（`--safe-mode --effort high --permission-mode acceptEdits --tools Read,Write,Edit`）：
  - 明示した `--model` と `--effort` は、利用者設定の `modelSettings` に勝った。
  - しかし利用者設定の `env`（目印）は送信本文に反映された。
- 現在の利用者設定にある項目（model、effortLevel、modelSettings、permissions など。`env` は無い）は、`--model` と `--effort` を明示する取得コードでは送信値を変えない。過去の実験時点の利用者設定は記録が無く、確認できない。

### 7. その他の観測

- **Thinking**：
  - `MAX_THINKING_TOKENS=0` は、2.1.348・2.1.351では送信値を変えなかった（`thinking: adaptive` のまま）。2.1.299では `thinking` を送らなくなった。
  - `CLAUDE_CODE_DISABLE_THINKING=1` は、3版とも `thinking` を送らなくなった。省略時にサーバー側でThinkingが動くかは模擬試験では分からない。
- **サブエージェントのモデルとeffort**（2.1.348・2.1.351）：
  - モデルを指定しない場合、親のモデルとeffort（high）を引き継いだ。
  - 呼び出し時に `model: haiku` を指定した場合（親はOpus）と、`CLAUDE_CODE_SUBAGENT_MODEL=claude-sonnet-5-5` の場合は、指定したモデルで起動した。effortは親のhighではなく、**そのモデルの既定値（medium）**になった。
  - 呼び出し時に `effort: low` を指定した場合は、lowになった。
  - 開発セッションでHaiku 5.5のサブエージェントがhighだった件（研究計画のU2）は、利用者設定の `modelSettings` でHaiku 5.5をhighにしていたためと考えられる（推測）。
  - `-p` では、サブエージェントは既定で背景実行（`requestShape: background`）された。
- **2.1.299との違い**：
  - 隔離した設定では、権限モードの既定が `auto` だった（2.1.348以降は `default`）。
  - `Agent` ツールの実行前に、**Sonnet 5の「セキュリティ監視」呼び出し**（自動モードの分類器）が最大10回発生した。模擬サーバーが分類結果を返せないため、サブエージェントは起動しなかった。ツールを許した `auto` モードの実行では、表に出ないモデル呼び出しが加わりうる。
- **送信本文の共通項目**：`max_tokens: 128000`、`thinking: {"type":"adaptive","display":"updates"}`、`context_management`（Thinkingの消去）。2.1.35x系は `messages` の途中に `role: system` のメッセージ（環境情報、ultrathinkやultracodeの通知）を挟む。

## 追記：effortとultracodeの2×2（2026-12-18）

段階0の承認後、B336の比較条件（high、high＋ultracode、xhigh、xhigh＋ultracode）を作れるかを同じ方法で確かめた。ツールは制限せず（Workflowツールあり）、9ケース×3版を追加した（被験呼び出しなし）。

| 条件 | 指定 | 送信effort | ultracodeの通知 |
| --- | --- | --- | --- |
| high | `--effort high` | high | なし |
| high＋ultracode | `--effort high --settings '{"ultracode":true}'` | high | あり |
| xhigh | `--effort xhigh` | xhigh | なし |
| xhigh＋ultracode（設定キー） | `--effort xhigh --settings '{"ultracode":true}'` | xhigh | あり |
| xhigh＋ultracode（フラグ） | `--effort ultracode` | xhigh | あり |

- 3版とも、4条件の違いは送信effortと通知の有無だけだった。
- システムプロンプトは、実行ごとの一時パスを除いて同一だった。ツール一覧とベータ機能の見出しも同一だった。
- 通知の文面は、設定キーとフラグで同一だった。
- Sonnet 5.5・Opus 5.5でも、`--effort high` ＋設定キーで、highのまま通知が加わった。Sonnet 5.5の `--effort ultracode` はxhighになった。
- `--effort ultracode` に `--settings '{"ultracode":false}'` を重ねても、ultracodeは有効のままだった。
- サーバー側で受け付けられるか、Workflowが実際に動くかは未確認（実機確認が必要）。

## 実験条件への影響

1. **CLIを被験にする実験は、送信値で条件を確認する。** 2.1.348以降はセッション記録の `api-request` で確認できる。`--no-session-persistence` は外し、記録を隔離した場所に保存する。ただし `CLAUDE_CODE_EXTRA_BODY` を使う場合は記録と送信が食い違うため、使わない（使う場合は模擬試験で確認する）。
2. **設定ファイルの不備に警告が出ない。** 実験用の設定はJSONで生成し、事前に模擬試験を通す。
3. **`--safe-mode` だけでは利用者設定を除けない。** 次のどれかを取る。
   - 認証を分けた既存の固定Docker（利用者設定を持たない）を使う。
   - `--setting-sources` で読む設定元を限定する（認証への影響は未確認）。
   - `--model`・`--effort` を明示したうえで、利用者設定の `env` と、表に出ない項目を記録する。
4. **ultrathinkの研究（B335）**は、「effortをxhighに上げる効果」ではなく「通知文を追加する効果」として設計し直す。比較の軸は、基本、ultrathink（通知あり）、`--effort xhigh`、通知文の手動追加、の4つにする。
5. **ultracodeの研究（B336）**では、`--effort ultracode`（xhigh＋通知）と設定キー（effort据え置き＋通知）は別条件として扱う。キーワードは非対話では発動しない。effortとultracodeを分けるには、effortを `--effort` で、ultracodeを設定キーで独立に指定する（追記の2×2）。
6. **サブエージェントのeffort**は、親と別のモデルを指定すると既定値（medium）に戻る。利用者設定の `modelSettings` があれば、その値が使われる。B337で記録する。

## 限界

- 模擬サーバーでは次のことが分からない。サーバー側の機能フラグ、契約プランごとの既定値、モデルが実際に費やすThinking量、送信パラメータの効果。effortを省いた場合やThinkingを省いた場合の実際の挙動も同じ。
- 認証はダミーのAPIキーで、サブスクリプション経路（OAuth）ではない。認証方式によって既定値や送信項目が変わる可能性は残る。
- 対話端末（TUI）、`/effort` などのスラッシュコマンド、managed settingsは試していない。
- 監査した版は2.1.299・2.1.348・2.1.351の3つ。最新の2.1.352と、過去の実験の大半が使った固定Docker版2.1.302は未監査。
- 一時ディレクトリの外へ通信しようとしたかどうかは記録していない。テレメトリ・エラー報告・自動更新は環境変数で無効にした。

## 残った疑問

- 対話端末でultrathinkを入力したときにxhighになるか（公式の記載と、非対話の観測の差）。
- VS Code拡張で人が入力した「ultracode」キーワードは発動するか（拡張はstream-json入力の経路）。
- `effort` や `thinking` を省いたとき、サーバー側の既定値は何か（実機1回で確認候補）。
- ファイル全体を無視するキーと、値だけを無視するキーの境界。スキーマの検証方式は未確認。
- 2.1.302（過去の実験の固定版）でも同じ順位か。

## 再現手順

```
# 模擬監査（モデル呼び出しなし）。RAW_DIR は Git 管理外にする。
python -I analysis/claude-code-settings-audit-20261218/mock_audit.py <claude実行ファイル> results/req006-stage0-20261218/raw_<版> analysis/claude-code-settings-audit-20261218/cases.py
python -I analysis/claude-code-settings-audit-20261218/summarize.py results/req006-stage0-20261218/raw_<版> <要約CSV> [<詳細JSON>]
python -I analysis/claude-code-settings-audit-20261218/compare.py analysis/claude-code-settings-audit-20261218/cases.py <出力CSV> 2.1.299=<CSV> 2.1.348=<CSV> 2.1.351=<CSV>
```

## 記録

- 開発AI：Claude Opus 5.5（`claude-opus-5-5`）。VS Code拡張のClaude Code（セッション記録の版は2.1.348）、推論effort high（セッション記録の送信値）、自動許可モード。
- 被験モデル呼び出し：0件。実請求額：0。API換算費用：0。利用枠の消費：0（模擬サーバーのみ）。
- 開発AI自身の利用量は、この監査の区間に限って切り出していない（取得不可）。
