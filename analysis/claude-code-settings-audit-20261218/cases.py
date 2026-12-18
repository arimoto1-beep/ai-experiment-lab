"""B334 段階0の監査ケース。各ケースは基本条件から一つだけ変える。

files のキーは "user:<path>"（隔離した CLAUDE_CONFIG_DIR 配下）、"project:<path>"（作業ディレクトリ配下）、
"home:<path>"（隔離したホーム配下）。
"""

import json

BASE = ["--print", "--model", "claude-haiku-5-5", "--output-format", "stream-json", "--verbose",
        "--max-turns", "2", "--tools", "", "--strict-mcp-config"]
PROMPT = "Reply with OK."


def c(name, extra=(), env=None, files=None, prompt=PROMPT, base=None, script="text", note="", stdin=None):
    args = list(base if base is not None else BASE) + list(extra) + (["--", prompt] if prompt is not None else [])
    case = {"name": name, "args": args, "env": env or {}, "files": files or {}, "script": script, "note": note}
    if stdin is not None:
        case["stdin"] = stdin
    return case


def sj(text):
    """stream-json 入力（SDK・拡張機能と同じ経路）の利用者メッセージ。"""
    import json
    return json.dumps({"type": "user", "message": {"role": "user", "content": text}}) + "\n"


ALLTOOLS = [a for a in BASE if a not in ("--tools", "")]
OPUS_ALL = [a if a != "claude-haiku-5-5" else "claude-opus-5-5" for a in ALLTOOLS]
SJ = ["--input-format", "stream-json"]
MARK = {"env": {"CLAUDE_CODE_MAX_OUTPUT_TOKENS": "4321"}}
LOW = {"modelSettings": {"claude-haiku-5-5": {"effortLevel": "low"}}}


SESS = {"CLAUDE_CODE_FORCE_SESSION_PERSISTENCE": "1"}

AGENT_BASE = [a for a in BASE if a != ""]
AGENT_BASE[AGENT_BASE.index("--tools")+1:AGENT_BASE.index("--tools")+1] = ["Agent"]

CASES = [
    # --- 0. 基本条件 ---
    c("base_default", note="effort指定なし（モデル既定）"),
    c("base_bare", ["--bare"], note="--bare（#32と同じ）"),
    # --- 1. effort の各経路 ---
    *[c(f"flag_effort_{v}", ["--effort", v]) for v in ("low", "medium", "high", "xhigh", "max")],
    c("flag_effort_invalid", ["--effort", "extreme"]),
    c("env_effort_low", env={"CLAUDE_CODE_EFFORT_LEVEL": "low"}),
    c("env_effort_auto", env={"CLAUDE_CODE_EFFORT_LEVEL": "auto"}),
    c("env_vs_flag", ["--effort", "high"], env={"CLAUDE_CODE_EFFORT_LEVEL": "low"},
      note="文書：環境変数が --effort に優先"),
    c("settings_effortLevel", files={"user:settings.json": {"effortLevel": "low"}},
      note="文書：5.5世代ではトップレベル effortLevel を無視"),
    c("settings_modelSettings", files={"user:settings.json": {"modelSettings": {"claude-haiku-5-5": {"effortLevel": "low"}}}}),
    c("settings_modelSettings_flat", files={"user:settings.json": {"modelSettings": {"claude-haiku-5-5": "low"}}},
      note="利用者設定と同じ書式（値が文字列）"),
    c("flag_vs_modelSettings", ["--effort", "high"],
      files={"user:settings.json": {"modelSettings": {"claude-haiku-5-5": {"effortLevel": "low"}}}}),
    c("locked_vs_flag", ["--effort", "high"], files={"user:settings.json": {"lockedEffortLevel": "low"}}),
    c("locked_vs_env", env={"CLAUDE_CODE_EFFORT_LEVEL": "high"}, files={"user:settings.json": {"lockedEffortLevel": "low"}}),
    c("maxEffort_cap", ["--effort", "max"], files={"user:settings.json": {"maxEffortLevel": "medium"}}),
    c("settings_flag_file", ["--effort", "high", "--settings", '{"lockedEffortLevel":"low"}'],
      note="--settings の JSON 文字列"),
    # --- 2. ultrathink ---
    c("ultrathink_print", prompt="ultrathink. Reply with OK."),
    c("ultrathink_print_high", ["--effort", "high"], prompt="ultrathink. Reply with OK."),
    c("ultrathink_print_low", ["--effort", "low"], prompt="ultrathink. Reply with OK."),
    c("ultrathink_disabled", ["--effort", "low"], env={"CLAUDE_CODE_DISABLE_ULTRATHINK": "1"},
      prompt="ultrathink. Reply with OK."),
    c("ultrathink_sess", ["--effort", "low"], env=SESS, prompt="ultrathink. Reply with OK.",
      note="セッション記録の api-request と受信値を照合"),
    # --- 3. ultracode ---
    c("ultracode_flag", ["--effort", "ultracode"]),
    c("ultracode_settings", files={"user:settings.json": {"ultracode": True}}),
    c("ultracode_settings_flag", ["--settings", '{"ultracode":true}']),
    c("ultracode_keyword", prompt="ultracode. Reply with OK."),
    c("ultracode_flag_noworkflow", ["--effort", "ultracode"], env={"CLAUDE_CODE_DISABLE_WORKFLOWS": "1"}),
    # --- 4. 設定ファイルの不備 ---
    c("invalid_json_user", files={"user:settings.json": '{"modelSettings": {"claude-haiku-5-5": {"effortLevel": "low"}},'}),
    c("invalid_value_user", files={"user:settings.json": {"modelSettings": {"claude-haiku-5-5": {"effortLevel": "low"}},
                                                          "effortLevel": "ultra-extreme"}},
      note="一項目だけ不正な値"),
    c("invalid_key_user", files={"user:settings.json": {"modelSettings": {"claude-haiku-5-5": {"effortLevel": "low"}},
                                                        "noSuchKey123": 1}},
      note="未知のキー"),
    c("invalid_type_user", files={"user:settings.json": {"modelSettings": {"claude-haiku-5-5": {"effortLevel": "low"}},
                                                         "cleanupPeriodDays": "thirty"}},
      note="既知のキーに型違いの値"),
    c("invalid_flag_settings", ["--settings", '{"lockedEffortLevel": 5}']),
    # --- 5. 利用者設定・プロジェクト設定の混入 ---
    c("project_settings", files={"project:.claude/settings.json": {"modelSettings": {"claude-haiku-5-5": {"effortLevel": "low"}}}}),
    c("project_local", files={"project:.claude/settings.local.json": {"modelSettings": {"claude-haiku-5-5": {"effortLevel": "low"}}}}),
    c("project_vs_user", files={"user:settings.json": {"modelSettings": {"claude-haiku-5-5": {"effortLevel": "low"}}},
                                "project:.claude/settings.json": {"modelSettings": {"claude-haiku-5-5": {"effortLevel": "xhigh"}}}}),
    c("setting_sources_user", ["--setting-sources", "user"],
      files={"project:.claude/settings.json": {"modelSettings": {"claude-haiku-5-5": {"effortLevel": "low"}}}}),
    c("bare_ignores_project", ["--bare"],
      files={"project:.claude/settings.json": {"modelSettings": {"claude-haiku-5-5": {"effortLevel": "low"}}},
             "user:settings.json": {"model": "opus"}}),
    c("user_model_contam", ["--effort", "high"], base=[a for a in BASE if a not in ("--model", "claude-haiku-5-5")],
      files={"user:settings.json": {"model": "opus"}}, note="--model を省くと利用者設定のモデルが使われるか"),
    c("project_claude_md", files={"project:CLAUDE.md": "CANARY_PROJECT_MEMO_7F3A"}, note="CLAUDE.md が system に入るか"),
    c("user_claude_md", files={"user:CLAUDE.md": "CANARY_USER_MEMO_2B9C"}),
    c("bare_claude_md", ["--bare"], files={"project:CLAUDE.md": "CANARY_PROJECT_MEMO_7F3A"}),
    c("env_in_settings", files={"user:settings.json": {"env": {"CLAUDE_CODE_EFFORT_LEVEL": "low"}}},
      note="settings の env キー経由"),
    # --- 6. Thinking ---
    c("max_thinking_0", ["--effort", "high"], env={"MAX_THINKING_TOKENS": "0"}),
    c("disable_thinking", ["--effort", "high"], env={"CLAUDE_CODE_DISABLE_THINKING": "1"}),
    c("extra_body_effort", ["--effort", "high"], env={"CLAUDE_CODE_EXTRA_BODY": '{"output_config":{"effort":"low"}}'}),
    c("extra_body_locked", ["--effort", "high"], env={"CLAUDE_CODE_EXTRA_BODY": '{"output_config":{"effort":"xhigh"}}'},
      files={"user:settings.json": {"lockedEffortLevel": "low"}}),
    # --- 7. サブエージェント ---
    c("subagent_inherit", ["--effort", "high"], prompt="MAINTASK: delegate.", script="agent",
      env=SESS, base=AGENT_BASE),
    c("subagent_model_haiku_parent_opus", ["--effort", "high"],
      base=[a if a != "claude-haiku-5-5" else "claude-opus-5-5" for a in AGENT_BASE],
      prompt="MAINTASK: delegate.", script="agent_model_haiku", env=SESS),
    c("subagent_env_model", ["--effort", "high"], prompt="MAINTASK: delegate.", script="agent",
      env={**SESS, "CLAUDE_CODE_SUBAGENT_MODEL": "claude-sonnet-5-5"}, base=AGENT_BASE),
    c("subagent_effort_low", ["--effort", "high"], prompt="MAINTASK: delegate.",
      script="agent_effort_low", env=SESS, base=AGENT_BASE),
 
    # --- 8. 追加：ultracode（ツール制限なし・Opus比較）---
    c("alltools_base", base=ALLTOOLS),
    c("alltools_ultracode_flag", ["--effort", "ultracode"], base=ALLTOOLS),
    c("alltools_ultracode_settings", ["--settings", '{"ultracode":true}'], base=ALLTOOLS),
    c("alltools_ultracode_keyword", base=ALLTOOLS, prompt="ultracode. Reply with OK."),
    c("opus_base", base=OPUS_ALL),
    c("opus_ultracode_flag", ["--effort", "ultracode"], base=OPUS_ALL),
    c("opus_ultracode_settings", ["--settings", '{"ultracode":true}'], base=OPUS_ALL),
    # --- 9. 追加：stream-json 入力（拡張機能・SDKの経路）---
    c("sj_base", SJ, prompt=None, stdin=sj("Reply with OK.")),
    c("sj_ultrathink_low", ["--effort", "low", *SJ], prompt=None, stdin=sj("ultrathink. Reply with OK."), env=SESS),
    c("sj_ultrathink_high", ["--effort", "high", *SJ], prompt=None, stdin=sj("ultrathink. Reply with OK."), env=SESS),
    c("sj_ultracode_keyword", SJ, base=ALLTOOLS, prompt=None, stdin=sj("ultracode. Reply with OK.")),
    # --- 10. 追加：不備の範囲・上限 ---
    c("invalid_type_project", files={"user:settings.json": LOW,
                                     "project:.claude/settings.json": {"cleanupPeriodDays": "thirty"}},
      note="プロジェクト側の型違いで利用者設定まで無視されるか"),
    c("invalid_type_settings_flag", ["--settings", '{"cleanupPeriodDays":"thirty","modelSettings":{"claude-haiku-5-5":{"effortLevel":"low"}}}']),
    c("invalid_enum_modelSettings", files={"user:settings.json": {"modelSettings": {"claude-haiku-5-5": {"effortLevel": "max"}}}},
      note="スキーマ上 effortLevel に max は無い"),
    c("maxEffort_no_flag", files={"user:settings.json": {"maxEffortLevel": "low"}}),
    c("maxEffort_vs_env", env={"CLAUDE_CODE_EFFORT_LEVEL": "xhigh"}, files={"user:settings.json": {"maxEffortLevel": "medium"}}),
    c("maxEffort_vs_extra_body", env={"CLAUDE_CODE_EXTRA_BODY": '{"output_config":{"effort":"xhigh"}}'},
      files={"user:settings.json": {"maxEffortLevel": "medium"}}),
    c("model_alias_haiku", base=[a if a != "claude-haiku-5-5" else "haiku" for a in BASE]),
    c("model_env_contam", base=[a for a in BASE if a not in ("--model", "claude-haiku-5-5")],
      env={"ANTHROPIC_MODEL": "claude-opus-5-5"}),
    # --- 11. 追加：不備の範囲を目印で判定（env.CLAUDE_CODE_MAX_OUTPUT_TOKENS=4321 が max_tokens に出れば、そのファイルは読まれた）---
    c("mark_valid", files={"user:settings.json": {**MARK}}),
    c("mark_unknown_key", files={"user:settings.json": {**MARK, "noSuchKey123": 1}}),
    c("mark_bad_enum_top", files={"user:settings.json": {**MARK, "effortLevel": "ultra-extreme"}}),
    c("mark_bad_enum_model", files={"user:settings.json": {**MARK, "modelSettings": {"claude-haiku-5-5": {"effortLevel": "max"}}}}),
    c("mark_flat_modelSettings", files={"user:settings.json": {**MARK, "modelSettings": {"claude-haiku-5-5": "low"}}}),
    c("mark_bad_type", files={"user:settings.json": {**MARK, "cleanupPeriodDays": "thirty"}}),
    c("mark_locked_wrongtype", files={"user:settings.json": {**MARK, "lockedEffortLevel": 5}}),
    c("mark_bad_json", files={"user:settings.json": json.dumps(MARK) + ","}),
    c("mark_bad_type_project", files={"project:.claude/settings.json": {**MARK, "cleanupPeriodDays": "thirty"}}),
    c("mark_bad_type_flag", ["--settings", json.dumps({**MARK, "cleanupPeriodDays": "thirty"})]),
    c("mark_bad_permissions", files={"user:settings.json": {**MARK, "permissions": {"allow": ["Bash(:*"]}}},
      note="権限規則の書式違い"),
    # --- 12. 追加：Opus での ultrathink ---
    c("opus_ultrathink_low", ["--effort", "low"], base=[a if a != "claude-haiku-5-5" else "claude-opus-5-5" for a in BASE],
      prompt="ultrathink. Reply with OK."),
    c("mark_bad_type_model", files={"user:settings.json": {**MARK, "model": 123}}),
    c("mark_bad_type_bool", files={"user:settings.json": {**MARK, "alwaysThinkingEnabled": "yes"}}),
    c("mark_bad_range", files={"user:settings.json": {**MARK, "cleanupPeriodDays": -1}}),
    c("mark_bad_type_env", files={"user:settings.json": {"env": {"CLAUDE_CODE_MAX_OUTPUT_TOKENS": 4321}}},
      note="env の値が数値"),
    c("mark_bad_type_ultracode", files={"user:settings.json": {**MARK, "ultracode": "yes"}}),
    # --- 13. 追加：既存の取得コード（ai_lab/claude_cli.py）の --safe-mode で混入が止まるか ---
    c("safe_user_modelSettings", ["--safe-mode"], files={"user:settings.json": {**MARK, **LOW}}),
    c("safe_project_settings", ["--safe-mode"], files={"project:.claude/settings.json": {**MARK, **LOW}}),
    c("safe_claude_md", ["--safe-mode"], files={"project:CLAUDE.md": "CANARY_PROJECT_MEMO_7F3A",
                                                 "user:CLAUDE.md": "CANARY_USER_MEMO_2B9C"}),
    c("safe_user_model", ["--safe-mode", "--effort", "high"], base=[a for a in BASE if a not in ("--model", "claude-haiku-5-5")],
      files={"user:settings.json": {"model": "opus"}}),
    c("safe_flag_effort_vs_user", ["--safe-mode", "--effort", "medium"], files={"user:settings.json": {**MARK, **LOW}},
      note="取得コードと同じく --effort を明示"),
    c("runner_like", ["--safe-mode", "--effort", "high", "--permission-mode", "acceptEdits", "--no-session-persistence"],
      base=[a for a in BASE if a not in ("--tools", "")] + ["--tools", "Read,Write,Edit"],
      files={"user:settings.json": {**MARK, "modelSettings": {"claude-haiku-5-5": {"effortLevel": "low"}},
                                    "env": {"CLAUDE_CODE_MAX_OUTPUT_TOKENS": "4321"}},
             "user:CLAUDE.md": "CANARY_USER_MEMO_2B9C"}),
    # --- 14. 追加（2026-12-18 承認後）：effort と ultracode の 2×2 の送信値（B336 の比較条件の確認）---
    c("uc2x2_high", ["--effort", "high"], base=ALLTOOLS),
    c("uc2x2_high_uc", ["--effort", "high", "--settings", '{"ultracode":true}'], base=ALLTOOLS),
    c("uc2x2_xhigh", ["--effort", "xhigh"], base=ALLTOOLS),
    c("uc2x2_xhigh_uc_key", ["--effort", "xhigh", "--settings", '{"ultracode":true}'], base=ALLTOOLS),
    c("uc2x2_xhigh_uc_flag", ["--effort", "ultracode"], base=ALLTOOLS),
    c("uc2x2_high_uc_sonnet", ["--effort", "high", "--settings", '{"ultracode":true}'],
      base=[a if a != "claude-haiku-5-5" else "claude-sonnet-5-5" for a in ALLTOOLS]),
    c("uc2x2_xhigh_uc_flag_sonnet", ["--effort", "ultracode"],
      base=[a if a != "claude-haiku-5-5" else "claude-sonnet-5-5" for a in ALLTOOLS]),
    c("uc2x2_high_uc_opus", ["--effort", "high", "--settings", '{"ultracode":true}'], base=OPUS_ALL),
    c("uc2x2_flag_then_key_off", ["--effort", "ultracode", "--settings", '{"ultracode":false}'], base=ALLTOOLS,
      note="--effort ultracode と設定キー false の競合"),
]
