"""B334 段階0：mock_audit.py の生記録から、公開用の要約（受信パラメータとセッション記録の照合）を作る。

使い方: python -I summarize.py RAW_DIR OUT_CSV [OUT_DETAIL_JSON]

公開用の出力に、システムプロンプト本文・端末固有ID・一時パスは含めない。
システムプロンプトと会話に入った文字列は、長さと特定語の有無だけを記録する。
"""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

PROBES = {
    "canary_project": "CANARY_PROJECT_MEMO_7F3A",
    "canary_user": "CANARY_USER_MEMO_2B9C",
    "kw_ultrathink": "ultrathink",
    "kw_ultracode": "ultracode",
    "kw_workflow": "Workflow",
}
STD_KEYS = {"model", "messages", "system", "tools", "metadata", "max_tokens", "thinking", "context_management",
            "output_config", "stream", "temperature", "_raw_sha256"}


def flat_text(obj: Any) -> str:
    if isinstance(obj, str):
        return obj
    if isinstance(obj, list):
        return "\n".join(flat_text(x) for x in obj)
    if isinstance(obj, dict):
        return "\n".join(flat_text(v) for k, v in obj.items() if k in ("text", "content"))
    return ""


def wire_row(q: dict[str, Any]) -> dict[str, Any]:
    b = q["body"] or {}
    system_text = flat_text(b.get("system"))
    msgs = b.get("messages") or []
    user_text = "\n".join(flat_text(m.get("content")) for m in msgs if m.get("role") == "user")
    inline_system = "\n".join(flat_text(m.get("content")) for m in msgs if m.get("role") == "system")
    tools = [t.get("name") for t in b.get("tools") or [] if isinstance(t, dict)]
    row = {
        "model": b.get("model"),
        "effort": (b.get("output_config") or {}).get("effort", "（なし）") if "output_config" in b else "（output_configなし）",
        "output_config": json.dumps(b.get("output_config"), sort_keys=True) if "output_config" in b else "",
        "thinking": json.dumps(b.get("thinking"), sort_keys=True) if "thinking" in b else "（なし）",
        "max_tokens": b.get("max_tokens"),
        "context_management": json.dumps(b.get("context_management"), sort_keys=True) if "context_management" in b else "",
        "extra_keys": ",".join(sorted(set(b) - STD_KEYS)),
        "betas": q["headers"].get("anthropic-beta", ""),
        "tools": ",".join(t for t in tools if t),
        "system_chars": len(system_text),
        "system_sha256_12": hashlib.sha256(system_text.encode()).hexdigest()[:12],
        "inline_system_chars": len(inline_system),
        "n_messages": len(msgs),
    }
    for name, needle in PROBES.items():
        where = [label for label, text in (("system", system_text), ("inline_system", inline_system), ("user", user_text))
                 if needle in text]
        row[name] = "+".join(where)
    return row


def transcript_requests(rec: dict[str, Any]) -> list[dict[str, Any]]:
    out = []
    for t in rec["transcripts"]:
        for r in t["records"]:
            if r.get("type") == "api-request" and isinstance(r.get("params"), dict):
                p = r["params"]
                out.append({"file": t["file"], "model": p.get("model"),
                            "effort": (p.get("output_config") or {}).get("effort"),
                            "thinking": json.dumps(p.get("thinking"), sort_keys=True) if "thinking" in p else "（なし）",
                            "max_tokens": p.get("max_tokens"), "querySource": r.get("querySource")})
    return out


def transcript_marks(rec: dict[str, Any]) -> dict[str, Any]:
    att, efforts = [], []
    for t in rec["transcripts"]:
        for r in t["records"]:
            a = r.get("attachment")
            if isinstance(a, dict) and a.get("type") not in ("environment", "model", "date", "prompt_snapshot",
                                                            "total_tokens_reminder", "session_context"):
                att.append(a.get("type"))
            if r.get("type") == "assistant" and ("effort" in r or "perTurnEffort" in r):
                efforts.append(f"{r.get('effort')}/{r.get('perTurnEffort')}")
    return {"attachments": ",".join(sorted(set(filter(None, att)))), "assistant_effort": ",".join(efforts)}


def result_line(stdout: str) -> dict[str, Any]:
    for line in reversed(stdout.splitlines()):
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        if d.get("type") == "result":
            return {"result_subtype": d.get("subtype"), "is_error": d.get("is_error"),
                    "num_turns": d.get("num_turns")}
    return {"result_subtype": "（resultなし）"}


def init_line(stdout: str) -> dict[str, Any]:
    for line in stdout.splitlines():
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        if d.get("type") == "system" and d.get("subtype") == "init":
            return {"init_model": d.get("model"), "init_permissionMode": d.get("permissionMode"),
                    "init_n_tools": len(d.get("tools") or [])}
    return {}


def main() -> None:
    raw_dir, out_csv = Path(sys.argv[1]), Path(sys.argv[2])
    detail_path = Path(sys.argv[3]) if len(sys.argv) > 3 else None
    rows, detail = [], {}
    for f in sorted(raw_dir.glob("*.json")):
        rec = json.loads(f.read_text(encoding="utf-8"))
        wire = [wire_row(q) for q in rec["requests"] if q["path"].split("?")[0] == "/v1/messages"]
        other = sorted({q["path"].split("?")[0] for q in rec["requests"]} - {"/v1/messages"})
        logged = transcript_requests(rec)
        main_logged = [x for x in logged if not x["file"].startswith("subagents/")]
        # 照合：同じ順序で model・effort・thinking・max_tokens が一致するか（主会話＋サブエージェントを合算した集合で比較）
        key = lambda d: (d["model"], str(d["effort"]), d["thinking"], d["max_tokens"])  # noqa: E731
        wire_keys = sorted(key({**w, "effort": w["effort"] if not str(w["effort"]).startswith("（") else None}) for w in wire)
        log_keys = sorted(key(x) for x in logged)
        match = "記録なし" if not logged else ("一致" if wire_keys == log_keys else "不一致")
        first = wire[0] if wire else {}
        stderr = rec["stderr"].strip().replace("\r", "")
        row = {"case": rec["case"], "returncode": rec["returncode"], "timed_out": rec["timed_out"],
               "n_messages_requests": len(wire), "other_paths": ",".join(other),
               "efforts_sent": "|".join(str(w["effort"]) for w in wire),
               "models_sent": "|".join(str(w["model"]) for w in wire),
               **{k: first.get(k) for k in ("thinking", "max_tokens", "extra_keys", "system_chars", "system_sha256_12",
                                            "inline_system_chars", "tools", *PROBES)},
               "betas_first": first.get("betas", ""),
               "log_vs_wire": match, "n_logged": len(logged), "n_logged_main": len(main_logged),
               **transcript_marks(rec), **result_line(rec["stdout"]), **init_line(rec["stdout"]),
               "stderr_first_line": stderr.splitlines()[0][:200] if stderr else ""}
        rows.append(row)
        detail[rec["case"]] = {"args": rec["args"], "env": rec["env"], "files": rec["files"],
                               "wire": wire, "logged": logged, "subagent_meta": [
                                   {k: m.get(k) for k in ("agentType", "model", "modelNotNamed", "spawnDepth",
                                                           "pickedEffortModel", "effort")}
                                   for m in rec["subagent_meta"].values()]}
    with out_csv.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    if detail_path:
        detail_path.write_text(json.dumps(detail, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"cases={len(rows)} mismatches={[r['case'] for r in rows if r['log_vs_wire'] == '不一致']}")


if __name__ == "__main__":
    main()
