"""B334 段階0：模擬サーバーを相手に Claude Code の設定が送信パラメータへどう反映されるかを調べる。

被験モデルは呼び出さない。Claude Code の接続先をローカルの模擬サーバーに向け、
ダミーのAPIキーで起動する（課金・利用枠なし）。設定ディレクトリ・ホーム・作業場所は
試行ごとに一時ディレクトリへ隔離し、親セッション由来の環境変数は除く。

使い方:
  python -I mock_audit.py CLAUDE_EXE RAW_DIR CASES_MODULE [case_name ...]

RAW_DIR には受信した本文（Claude Code のシステムプロンプトを含む）を保存するため、
Git 管理外（results/）を指定する。公開用の要約は summarize.py で作る。
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

MODEL_ECHO = "claude-haiku-5-5"
ANSWER = "MOCK_ANSWER"
DROP_HEADERS = {"x-api-key", "authorization", "cookie"}


class State:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.requests: list[dict[str, Any]] = []
        self.script = "text"


STATE = State()


def text_of(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        out = []
        for block in content:
            if isinstance(block, dict):
                if block.get("type") == "text":
                    out.append(block.get("text", ""))
                elif block.get("type") == "tool_result":
                    out.append("[tool_result] " + text_of(block.get("content")))
        return "\n".join(out)
    return ""


def sse(events: list[dict[str, Any]]) -> bytes:
    return b"".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n".encode() for e in events)


def message_events(model: str, blocks: list[dict[str, Any]], stop: str) -> list[dict[str, Any]]:
    usage = {"input_tokens": 10, "output_tokens": 5, "cache_read_input_tokens": 0,
             "cache_creation_input_tokens": 0}
    ev: list[dict[str, Any]] = [{"type": "message_start", "message": {
        "id": f"msg_mock_{time.time_ns()}", "type": "message", "role": "assistant", "model": model,
        "content": [], "stop_reason": None, "stop_sequence": None, "usage": {**usage, "output_tokens": 0}}}]
    for i, block in enumerate(blocks):
        if block["type"] == "text":
            ev.append({"type": "content_block_start", "index": i, "content_block": {"type": "text", "text": ""}})
            ev.append({"type": "content_block_delta", "index": i,
                       "delta": {"type": "text_delta", "text": block["text"]}})
        else:  # tool_use
            ev.append({"type": "content_block_start", "index": i, "content_block": {
                "type": "tool_use", "id": block["id"], "name": block["name"], "input": {}}})
            ev.append({"type": "content_block_delta", "index": i,
                       "delta": {"type": "input_json_delta", "partial_json": json.dumps(block["input"])}})
        ev.append({"type": "content_block_stop", "index": i})
    ev.append({"type": "message_delta", "delta": {"stop_reason": stop, "stop_sequence": None}, "usage": usage})
    ev.append({"type": "message_stop"})
    return ev


def respond(body: dict[str, Any]) -> tuple[list[dict[str, Any]], str]:
    """台本に応じた応答を返す。agent 台本では最初の主会話にだけ Agent ツールの呼び出しを返す。"""
    model = body.get("model") or MODEL_ECHO
    msgs = body.get("messages") or []
    users = [m for m in msgs if m.get("role") == "user"]  # 2.1.35x は messages に role=system を挟む
    last = text_of(users[-1].get("content")) if users else ""
    if users and isinstance(users[-1].get("content"), list) and any(
            isinstance(x, dict) and x.get("type") == "tool_result" for x in users[-1]["content"]):
        last += "\n[tool_result]"
    tools = {t.get("name") for t in body.get("tools") or [] if isinstance(t, dict)}
    script = STATE.script
    if script.startswith("agent") and "MAINTASK" in last and "[tool_result]" not in last and "Agent" in tools:
        agent_input: dict[str, Any] = {"description": "mock subtask", "prompt": "SUBTASK: reply with OK.",
                                       "subagent_type": "general-purpose"}
        if script == "agent_model_haiku":
            agent_input["model"] = "haiku"
        if script == "agent_effort_low":
            agent_input["effort"] = "low"
        return [{"type": "tool_use", "id": f"toolu_mock_{time.time_ns()}", "name": "Agent",
                 "input": agent_input}], "tool_use"
    return [{"type": "text", "text": ANSWER}], "end_turn"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_: Any) -> None:
        pass

    def _record(self, body: Any) -> None:
        headers = {k.lower(): v for k, v in self.headers.items() if k.lower() not in DROP_HEADERS}
        with STATE.lock:
            STATE.requests.append({"t": time.time(), "method": self.command, "path": self.path,
                                   "headers": headers, "body": body})

    def do_GET(self) -> None:  # noqa: N802
        self._record(None)
        self.send_response(404)
        self.end_headers()

    def do_POST(self) -> None:  # noqa: N802
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        try:
            body = json.loads(raw)
        except json.JSONDecodeError:
            body = {"_unparsed_bytes": len(raw)}
        if isinstance(body, dict):
            body["_raw_sha256"] = hashlib.sha256(raw).hexdigest()
        self._record(body)
        path = self.path.split("?", 1)[0]
        if path.endswith("/count_tokens"):
            self._json({"input_tokens": 10})
            return
        if path != "/v1/messages":
            self._json({})
            return
        blocks, stop = respond(body)
        if body.get("stream"):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            self.wfile.write(sse(message_events(body.get("model") or MODEL_ECHO, blocks, stop)))
        else:
            self._json({"id": "msg_mock", "type": "message", "role": "assistant",
                        "model": body.get("model") or MODEL_ECHO, "content": blocks, "stop_reason": stop,
                        "usage": {"input_tokens": 10, "output_tokens": 5}})

    def _json(self, obj: Any) -> None:
        data = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def clean_env(base_url: str, config_dir: Path, home: Path) -> dict[str, str]:
    """親セッション由来の CLAUDE*・ANTHROPIC* を除き、接続先と設定場所を隔離する。"""
    env = {k: v for k, v in os.environ.items()
           if not k.upper().startswith(("CLAUDE", "ANTHROPIC", "OTEL_", "DISABLE_", "ENABLE_", "MAX_THINKING"))}
    env.update({
        "CLAUDE_CONFIG_DIR": str(config_dir), "HOME": str(home), "USERPROFILE": str(home),
        "ANTHROPIC_API_KEY": "local-mock-dummy", "ANTHROPIC_BASE_URL": base_url,
        "CLAUDE_CODE_MAX_RETRIES": "0", "DISABLE_TELEMETRY": "1", "DISABLE_ERROR_REPORTING": "1",
        "DISABLE_AUTOUPDATER": "1",
    })
    return env


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    out = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            pass
    return out


def run_case(exe: str, base_url: str, case: dict[str, Any], raw_dir: Path) -> dict[str, Any]:
    STATE.requests.clear()
    STATE.script = case.get("script", "text")
    with tempfile.TemporaryDirectory(prefix="ccaudit_") as tmp:
        root = Path(tmp)
        config_dir, home, project = root / "config", root / "home", root / "project"
        for d in (config_dir, home, project):
            d.mkdir()
        files: dict[str, Any] = case.get("files", {})
        for rel, content in files.items():
            base = {"user": config_dir, "project": project, "home": home}[rel.split(":", 1)[0]]
            target = base / rel.split(":", 1)[1]
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")
        env = clean_env(base_url, config_dir, home)
        env.update(case.get("env", {}))
        args = [exe, *case["args"]]
        stdin = case.get("stdin")
        start = time.monotonic()
        try:
            io = {"input": stdin} if stdin is not None else {"stdin": subprocess.DEVNULL}
            proc = subprocess.run(args, env=env, cwd=project, text=True, encoding="utf-8",
                                  capture_output=True, timeout=case.get("timeout", 60), check=False, **io)
            rc, out, err, timed_out = proc.returncode, proc.stdout, proc.stderr, False
        except subprocess.TimeoutExpired as exc:
            rc, out, err, timed_out = None, exc.stdout or "", exc.stderr or "", True
            if isinstance(out, bytes):
                out = out.decode("utf-8", "replace")
            if isinstance(err, bytes):
                err = err.decode("utf-8", "replace")
        seconds = round(time.monotonic() - start, 2)
        time.sleep(0.5)  # セッション記録の非同期書込を待つ
        transcripts = []
        for p in sorted(config_dir.rglob("*.jsonl")):
            rel = p.relative_to(config_dir).as_posix()
            if "/projects/" in "/" + rel:
                transcripts.append({"file": rel.split("/")[-1] if "subagents" not in rel else
                                    "subagents/" + rel.split("/")[-1], "records": read_jsonl(p)})
        metas = {p.name: json.loads(p.read_text(encoding="utf-8")) for p in config_dir.rglob("*.meta.json")}
    record = {"case": case["name"], "args": case["args"][:], "env": case.get("env", {}),
              "files": {k: (v if isinstance(v, str) else v) for k, v in files.items()},
              "returncode": rc, "timed_out": timed_out, "seconds": seconds, "stdout": out, "stderr": err,
              "requests": list(STATE.requests), "transcripts": transcripts, "subagent_meta": metas}
    (raw_dir / f"{case['name']}.json").write_text(json.dumps(record, ensure_ascii=False, indent=1),
                                                    encoding="utf-8")
    return record


def main() -> None:
    exe, raw_dir, cases_path = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
    only = set(sys.argv[4:])
    raw_dir.mkdir(parents=True, exist_ok=True)
    spec = importlib.util.spec_from_file_location("cases", cases_path)
    module = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base_url = f"http://127.0.0.1:{server.server_port}"
    version = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=30).stdout.strip()
    print(json.dumps({"exe_version": version}), flush=True)
    for case in module.CASES:
        if only and case["name"] not in only:
            continue
        rec = run_case(exe, base_url, case, raw_dir)
        msgs = [r for r in rec["requests"] if r["path"].split("?")[0] == "/v1/messages"]
        print(json.dumps({"case": rec["case"], "rc": rec["returncode"], "timed_out": rec["timed_out"],
                          "s": rec["seconds"], "messages_requests": len(msgs),
                          "effort": [(m["body"] or {}).get("output_config") for m in msgs],
                          "stderr_head": rec["stderr"][:160]}), flush=True)
    server.shutdown()
    shutil.rmtree(Path(tempfile.gettempdir()) / "__unused__", ignore_errors=True)


if __name__ == "__main__":
    main()
