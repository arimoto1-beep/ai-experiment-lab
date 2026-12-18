"""Claude Code の settings.json 全項目と CLI フラグ全項目の一覧（CSV）を再生成する。

入力はローカルにある公式配布物だけで、モデル呼び出しは行わない。
- 設定: VS Code 拡張に同梱された claude-code-settings.schema.json
- CLI: `claude --help` の出力（版ごとに保存したテキスト）

公式の説明文は転載せず、項目名・型・選択肢・既定値（スキーマに記載がある場合のみ）と、
AI実験室での分類（仕組み・実験との関連・登録先）だけを出力する。

使い方:
  python -I make_inventory.py SCHEMA.json HELP_OLD.txt HELP_NEW.txt OUT_DIR
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
import sys
from pathlib import Path

# 仕組みの分類（研究計画「設定が効く仕組み」の M1〜M8）
# M1 プロンプト / M2 APIリクエストのパラメータ / M3 Claude Code側の処理 / M4 AI呼び出し回数
# M5 使用モデル / M6 コンテキスト構成 / M7 ツール・権限・実行環境 / M8 計測・記録のみ

# 実験に関わる設定キー: (仕組み, 関連度 A=直接 B=条件として固定・記録 C=間接, 登録先, 短い注記)
RELEVANT_SETTINGS: dict[str, tuple[str, str, str, str]] = {
    "effortLevel": ("M2", "A", "B02・B334", "既定のeffort。5.5世代では最上位の値は無視され modelSettings が使われる（公式）"),
    "lockedEffortLevel": ("M2", "B", "B334", "管理設定でeffortを固定。CLAUDE_CODE_EXTRA_BODY は対象外（公式）"),
    "maxEffortLevel": ("M2", "B", "B334", "effortの上限。設定ファイル間では最小値が勝つ（公式）"),
    "modelSettings": ("M2/M6", "A", "B02・B334", "モデル別の effortLevel・maxEffortLevel・autoCompactWindow"),
    "alwaysThinkingEnabled": ("M2", "A", "B01・B334", "Thinkingの既定。Haiku 5.5等では無効化できないと公式は記載"),
    "showThinkingSummaries": ("M2/M8", "A", "B295", "要約の表示。送信パラメータ thinking.display に関係（観測）"),
    "ultracode": ("M3/M4", "A", "B336", "動的ワークフローを常時使う。セッション単位（公式スキーマ）"),
    "enableWorkflows": ("M3/M4", "A", "B336", "ワークフロー機能の有効化。未設定はプランごとの既定"),
    "disableWorkflows": ("M3/M4", "A", "B336", "ワークフローを無効化"),
    "workflowSizeGuideline": ("M1/M4", "A", "B336", "small<5・medium<10・large<50体の目安。上限ではない"),
    "workflowKeywordTriggerEnabled": ("M3", "A", "B336", "プロンプト内の ultracode キーワードの有効・無効"),
    "model": ("M5", "B", "B334", "既定モデル。利用者の設定がCLI試行に混入しうる"),
    "fallbackModel": ("M5", "B", "B334", "過負荷時の代替モデル。応答したモデルの記録が必要"),
    "switchModelsOnFlag": ("M5", "B", "B334", "安全分類器の判定時に別モデルへ自動切替"),
    "advisorModel": ("M4/M5", "A", "B87", "上位モデルへの相談ツール"),
    "fastMode": ("M2", "C", "実験保留", "Opus・Fableのみ。サブスクリプションでは使用量クレジット課金"),
    "fastModePerSessionOptIn": ("M2", "C", "実験保留", "fast modeの持ち越し防止"),
    "agent": ("M1/M5/M7", "B", "B337", "主スレッドをエージェント定義で動かす"),
    "teammateMode": ("M3/M4", "C", "B336", "エージェントチームの実行方式（実験的機能）"),
    "promptCacheTtl": ("M2", "A", "B338", "主会話のキャッシュ期間 5m/1h"),
    "subagentPromptCacheTtl": ("M2", "A", "B338", "サブエージェント等のキャッシュ期間"),
    "autoContinueAtUsageLimit": ("M3", "A", "B338・B339", "利用上限で待機して自動再開。実験では無効にする"),
    "autoCompactWindow": ("M3/M6", "A", "B289・B338", "自動圧縮の窓。既定autoは多くの1Mモデルで約400K（公式・段階的展開）"),
    "autoCompactEnabled": ("M3/M6", "A", "B289", "自動圧縮の有効・無効"),
    "precomputeCompactionEnabled": ("M3/M4", "C", "B338", "圧縮要約の事前計算（追加呼び出し）"),
    "idleCompaction": ("M3/M4", "C", "B338", "放置中・再開時の圧縮"),
    "skillListingMaxDescChars": ("M6", "B", "B334", "スキル一覧の説明の上限"),
    "skillListingBudgetFraction": ("M6", "B", "B334", "スキル一覧に割くコンテキストの割合"),
    "includeGitInstructions": ("M1/M6", "B", "B196", "コミット・PR手順をシステムプロンプトに含める"),
    "outputStyle": ("M1", "B", "B196", "出力スタイル"),
    "language": ("M1", "B", "B196", "応答言語の指定"),
    "claudeMdExcludes": ("M6", "B", "B334", "読み込まないCLAUDE.md"),
    "autoMemoryEnabled": ("M6", "B", "B334", "自動メモリの読み書き"),
    "autoMemoryDirectory": ("M6", "C", "B334", "自動メモリの場所"),
    "autoDreamEnabled": ("M4/M6", "C", "B334", "背景でのメモリ統合"),
    "bashOutputMaxChars": ("M6", "B", "B334", "Bash出力をそのまま渡す上限（既定30000）"),
    "promptSuggestionEnabled": ("M4", "B", "B338", "次の入力の予測（追加呼び出し）"),
    "askUserQuestionTimeout": ("M3", "B", "B339", "質問の自動継続。無人実行での介入の扱い"),
    "dialogExpiry": ("M3", "C", "B339", "遠隔の確認ダイアログの期限"),
    "permissions": ("M7", "B", "B334", "許可・拒否規則と既定モード"),
    "hooks": ("M3/M7", "B", "B339", "停止・検査を外部から行う手段にもなる"),
    "disableAllHooks": ("M3", "B", "B339", "フック無効化。/goal も使えなくなる（公式）"),
    "sandbox": ("M7", "B", "B334", "Bashのサンドボックス"),
    "autoMode": ("M4/M7", "C", "B334", "自動許可の分類器（追加呼び出し）"),
    "disableAutoMode": ("M4/M7", "C", "B334", "自動許可モードの無効化"),
    "useAutoModeDuringPlan": ("M7", "C", "B334", "計画モード中の自動許可"),
    "cleanupPeriodDays": ("M8", "B", "B334・B338", "セッション記録の保持日数（既定30日）。分析前に消えないよう確認"),
    "fileCheckpointingEnabled": ("M3", "C", "B339", "/rewind 用のファイル退避"),
    "worktree": ("M7", "C", "B336", "サブエージェントの作業ツリー分離"),
    "disableAgentView": ("M3/M4", "C", "B337", "背景エージェント機能の無効化"),
    "disableBundledSkills": ("M1/M6", "B", "B334", "同梱スキル・ワークフローの除去"),
    "skillOverrides": ("M6", "C", "B334", "スキルごとの一覧表示"),
    "env": ("M2〜M7", "A", "B334", "設定ファイルから環境変数を渡す。#32はEXTRA_BODYを渡した"),
    "modelPricing": ("M8", "B", "B338", "/cost等の換算単価を上書き。請求額ではない"),
    "availableModels": ("M5", "C", "B334", "選べるモデルの制限（主に管理設定）"),
    "todoFeatureEnabled": ("M3", "C", "B337", "作業管理パネル"),
    "respondToBashCommands": ("M4", "C", "—", "! コマンド後に応答するか"),
    "attributionProject": ("M8", "C", "B338", "組織の利用報告の帰属"),
}

# それ以外のキーの大分類（実験の主対象外。記録のみ）
OTHER_GROUPS: dict[str, list[str]] = {
    "認証・接続先・管理者向けポリシー": [
        "apiKeyHelper", "customHeadersHelper", "proxyAuthHelper", "awsCredentialExport", "awsAuthRefresh",
        "gcpAuthRefresh", "processWrapper", "policyHelper", "wslInheritsWindowsSettings", "managedMcpServers",
        "allowedMcpServers", "deniedMcpServers", "allowManagedPermissionRulesOnly", "allowManagedMcpServersOnly",
        "desktopMcpServersListScope", "allowAllClaudeAiMcps", "allowClaudeInChromeWithManagedMcp",
        "strictPluginOnlyCustomization", "forceLoginMethod", "forceLoginGatewayUrl", "gatewayInternalNetworks",
        "inferenceIdpOidc", "parentSettingsBehavior", "managedSourcesBehavior", "forceLoginOrgUUID",
        "allowNestedModelAccessUnderForceLogin", "allowedProviders", "forceRemoteSettingsRefresh",
        "otelHeadersHelper", "requiredMinimumVersion", "requiredMaximumVersion", "downloadsMirrorUrl",
        "pluginTrustMessage", "companyAnnouncements", "sshConfigs", "sshHostCommands", "channelsEnabled",
        "allowedChannelPlugins", "attributionProjectPolicy", "allowManagedHooksOnly", "allowedHttpHookUrls",
        "httpHookAllowedEnvVars", "enforceAvailableModels", "availableModelsMatch", "deniedModels",
        "modelOverrides", "modelPicker", "claudeMd", "skipWebFetchPreflight",
    ],
    "MCP・プラグイン・スキル同期": [
        "enableAllProjectMcpServers", "enabledMcpjsonServers", "disabledMcpjsonServers", "disableClaudeAiConnectors",
        "syncClaudeAiSkills", "syncClaudeAiPlugins", "enabledPlugins", "prependPlugins", "appendPlugins",
        "extraKnownMarketplaces", "additionalMarketplaces", "strictKnownMarketplaces", "allowedMarketplaces",
        "blockedMarketplaces", "disableCommandPluginSources", "disableSideloadFlags", "pluginSuggestionMarketplaces",
        "pluginConfigs", "disableSkillShellExecution",
    ],
    "更新・遠隔操作・共同作業・成果物": [
        "autoUpdatesChannel", "minimumVersion", "disableRemoteControl", "remote", "remoteControlAtStartup",
        "autoUploadSessions", "inputNeededNotifEnabled", "agentPushNotifEnabled", "disableReplyCheck",
        "enableArtifact", "disableArtifact", "disableDeepLinkRegistration", "crossSessionInbound",
        "isolatePeerMachines", "daemonColdStart", "desktopSessionCleanupPeriodDays", "plansDirectory",
        "showClearContextOnPlanAccept", "skipAutoPermissionPrompt", "skipDangerousModePermissionPrompt",
        "defaultShell", "disableWindowsBashCommandSplit", "bashEditDiffEnabled", "taskOutputMaxChars",
    ],
    "表示・操作性": [
        "$schema", "fileSuggestion", "respectGitignore", "attribution", "includeCoAuthoredBy", "statusLine",
        "prUrlTemplate", "footerLinksRegexes", "subagentStatusLine", "viewMode", "feedbackSurveyRate",
        "feedbackDrafts", "spinnerTipsEnabled", "spinnerVerbs", "spinnerTipsOverride", "syntaxHighlightingDisabled",
        "maxProseWidth", "spellcheck", "terminalTitleFromRename", "emojiCompletionEnabled", "tui", "voice",
        "voiceEnabled", "prefersReducedMotion", "timeFormat", "timeZone", "theme", "editorMode", "keybindingFlavor",
        "vimInsertModeRemaps", "verbose", "preferredNotifChannel", "autoScrollEnabled",
        "wheelScrollAccelerationEnabled", "showTurnDuration", "showMessageTimestamps", "terminalProgressBarEnabled",
        "defaultView",
    ],
}

# 公式CLIリファレンス（2026-12-18 確認）に掲載されたフラグ
DOC_FLAGS = set("""
--add-dir --advisor --agent --agents --allow-account-switch --allow-dangerously-skip-permissions --allowedTools
--append-subagent-system-prompt --append-subagent-system-prompt-file --append-system-prompt
--append-system-prompt-file --autocompact --ax-screen-reader --bare --betas --bg --channels --chrome --cloud
--continue --correlation-id --dangerously-load-development-channels --dangerously-skip-permissions --debug
--debug-file --desktop --disable-slash-commands --disallowedTools --effort --enable-auto-mode --environment
--exclude-dynamic-system-prompt-sections --exec --fallback-model --fork-session --forward-subagent-text --from-pr
--ide --init --init-only --include-hook-events --include-partial-messages --input-format --json-schema
--maintenance --max-budget-usd --max-turns --mcp-config --metadata --model --name --no-chrome
--no-session-persistence --output-format --permission-mode --permission-prompt-tool --permission-prompts
--plugin-dir --plugin-url --print --prompt-suggestions --ref --remote --remote-control
--remote-control-session-name-prefix --replay-user-messages --restricted --resume --safe-mode --session-id
--setting-sources --settings --strict-mcp-config --system-prompt --system-prompt-file --system-prompt-snapshot
--teleport --teammate-mode --tmux --tools --verbose --version --worktree
""".split())

# 実験に関わるフラグ: (仕組み, 関連度, 登録先, 注記)
RELEVANT_FLAGS: dict[str, tuple[str, str, str, str]] = {
    "--effort": ("M2/M4", "A", "B02・B334・B336", "low〜max と ultracode（=xhigh＋ultracode）。--help には ultracode の記載なし"),
    "--model": ("M5", "A", "B334", "モデル。--model は ANTHROPIC_MODEL と model 設定に優先（公式）"),
    "--fallback-model": ("M5", "B", "B334", "代替モデル。設定の fallbackModel に優先"),
    "--advisor": ("M4/M5", "A", "B87", "相談役モデル。--help 非掲載"),
    "--agent": ("M1/M5/M7", "B", "B337", "主スレッドのエージェント"),
    "--agents": ("M4", "A", "B337", "サブエージェント定義を渡す"),
    "--append-subagent-system-prompt": ("M1", "B", "B337", "全サブエージェントに追記（-p専用）"),
    "--append-subagent-system-prompt-file": ("M1", "B", "B337", "同上のファイル版"),
    "--system-prompt": ("M1", "B", "B196", "システムプロンプトを置換"),
    "--system-prompt-file": ("M1", "B", "B196", "同上のファイル版。--help 非掲載"),
    "--append-system-prompt": ("M1", "B", "B196", "既定のシステムプロンプトに追記"),
    "--append-system-prompt-file": ("M1", "B", "B196", "同上のファイル版。--help 非掲載"),
    "--system-prompt-snapshot": ("M1/M6", "B", "B334", "初回のシステムプロンプトを記録して再利用"),
    "--exclude-dynamic-system-prompt-sections": ("M1/M6", "B", "B334", "環境依存部分を最初の利用者発話へ移す"),
    "--bare": ("M1/M6/M7", "A", "B196・B334", "最小構成。OAuthを読まないためAPIキーが必要（認証の変更に当たる）"),
    "--safe-mode": ("M6/M7", "B", "B334", "利用者の拡張を無効化"),
    "--restricted": ("M7", "B", "B334", "評価用。コード実行ツールを外し、利用者設定を読まない"),
    "--settings": ("M2〜M7", "A", "B334", "試行ごとの設定。同名キーをファイルより優先"),
    "--setting-sources": ("M2〜M7", "A", "B334", "読み込む設定元を限定（利用者設定の混入防止）"),
    "--tools": ("M7", "A", "B334", "組み込みツールの限定。\"\" で全停止"),
    "--allowedTools": ("M7", "B", "B334", "許可規則"),
    "--disallowedTools": ("M7", "B", "B337", "Agent を拒否すればサブエージェントを止められる"),
    "--permission-mode": ("M7", "B", "B339", "権限モード"),
    "--permission-prompts": ("M7", "B", "B339", "-p での確認を none で自動拒否"),
    "--permission-prompt-tool": ("M7", "C", "B339", "確認に答えるMCPツール。--help 非掲載"),
    "--max-turns": ("M3", "A", "B339", "ターン上限（-p専用）。--help 非掲載"),
    "--max-budget-usd": ("M3", "A", "B339", "換算費用の上限（-p専用）。請求額ではない"),
    "--autocompact": ("M3/M6", "A", "B289", "自動圧縮の窓"),
    "--output-format": ("M8", "A", "B334", "json・stream-json で使用量と利用枠イベントを取得"),
    "--verbose": ("M8", "B", "B334", "stream-json に必要"),
    "--include-partial-messages": ("M8", "B", "B295", "部分イベント"),
    "--forward-subagent-text": ("M8", "A", "B337", "サブエージェントの本文とThinkingを出力"),
    "--include-hook-events": ("M8", "C", "B334", "フックのイベント"),
    "--no-session-persistence": ("M8", "B", "B334", "セッション記録を残さない（送信パラメータの記録も消える点に注意）"),
    "--debug": ("M8", "B", "B334", "デバッグ記録"),
    "--debug-file": ("M8", "B", "B334", "デバッグ記録の出力先"),
    "--json-schema": ("M3", "C", "—", "構造化出力の検証と再試行"),
    "--betas": ("M2", "C", "B334", "ベータヘッダー（APIキー利用者のみ）"),
    "--bg": ("M4", "C", "B337", "背景セッション"),
    "--worktree": ("M7", "C", "B336", "作業ツリー分離"),
    "--teammate-mode": ("M3/M4", "C", "B336", "エージェントチームの実行方式。--help 非掲載"),
    "--fork-session": ("M6", "C", "—", "再開時に新しいID"),
    "--prompt-suggestions": ("M4", "C", "B338", "次の入力の予測（追加呼び出し）"),
    "--print": ("M3", "A", "B334", "非対話モード。キーワード起動など対話専用の挙動と区別が必要"),
    "--input-format": ("M3", "C", "B334", "stream-json 入力"),
    "--mcp-config": ("M7", "C", "B334", "MCP設定"),
    "--strict-mcp-config": ("M7", "B", "B334", "MCPの混入防止"),
    "--add-dir": ("M6/M7", "C", "B334", "作業ディレクトリ追加"),
    "--disable-slash-commands": ("M6", "C", "B334", "スキル・コマンドを無効化"),
}


def parse_help_flags(text: str) -> set[str]:
    flags: set[str] = set()
    for line in text.splitlines():
        m = re.match(r"^  (-\w, )?(--[\w-]+)(, (--[\w-]+))?", line)
        if m:
            flags.add(m.group(2))
            if m.group(4):
                flags.add(m.group(4))
    return flags


def main() -> None:
    schema_path, help_old_path, help_new_path, out_dir = map(Path, sys.argv[1:5])
    out_dir.mkdir(parents=True, exist_ok=True)
    raw = schema_path.read_bytes()
    schema = json.loads(raw)
    props: dict = schema["properties"]
    group_of = {k: g for g, keys in OTHER_GROUPS.items() for k in keys}

    with (out_dir / "settings_keys.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["key", "type", "choices", "schema_default", "deprecated_in_schema",
                    "mechanism", "relevance", "backlog", "note_ja", "group_ja"])
        for key, spec in props.items():
            desc = spec.get("description") or ""
            typ = spec.get("type") or ("anyOf" if "anyOf" in spec else "")
            choices = "|".join(spec.get("enum") or [])
            default = spec.get("default", "")
            deprecated = "yes" if desc.lower().startswith("deprecated") else ""
            if key in RELEVANT_SETTINGS:
                mech, rel, backlog, note = RELEVANT_SETTINGS[key]
                group = "実験に関係"
            else:
                mech, rel, backlog, note = "", "", "", ""
                group = group_of.get(key, "未分類")
            w.writerow([key, typ, choices, default, deprecated, mech, rel, backlog, note, group])

    help_old = parse_help_flags(help_old_path.read_text(encoding="utf-8"))
    help_new = parse_help_flags(help_new_path.read_text(encoding="utf-8"))
    all_flags = sorted(help_old | help_new | DOC_FLAGS, key=str.lower)
    with (out_dir / "cli_flags.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["flag", "in_help_2.1.299", "in_help_2.1.351", "in_official_cli_reference",
                    "mechanism", "relevance", "backlog", "note_ja"])
        for flag in all_flags:
            mech, rel, backlog, note = RELEVANT_FLAGS.get(flag, ("", "", "", ""))
            w.writerow([flag, "yes" if flag in help_old else "", "yes" if flag in help_new else "",
                        "yes" if flag in DOC_FLAGS else "", mech, rel, backlog, note])

    unknown = [k for k in props if k not in RELEVANT_SETTINGS and k not in group_of]
    print(f"schema sha256={hashlib.sha256(raw).hexdigest()} keys={len(props)} unclassified={unknown}")
    print(f"flags: help_old={len(help_old)} help_new={len(help_new)} docs={len(DOC_FLAGS)} union={len(all_flags)}")
    print(f"only_in_docs={sorted(DOC_FLAGS - help_new)}")
    print(f"only_in_help={sorted(help_new - DOC_FLAGS)}")


if __name__ == "__main__":
    main()
