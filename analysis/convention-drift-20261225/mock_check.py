"""B368: what does the CLI send? A local server stands in for the API, so nothing is generated.

    python -E -s -B -X utf8 mock_check.py      -> mock-check.json

Three requests go through the unchanged transport with a dummy key and without the login volume. The server keeps the
bodies and returns a fixed line. Checked: our messages arrive byte for byte with their roles, no tools, no added context.
"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading

import build
import run

SEEN = []


class Stand(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])) or b"{}")
        SEEN.append({"path": self.path.split("?")[0], "version": self.headers.get("anthropic-version"), "beta": self.headers.get("anthropic-beta"), "body": data})
        events = [("message_start", {"message": {"id": "msg_mock", "type": "message", "role": "assistant", "model": data.get("model"), "content": [],
                                                 "stop_reason": None, "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}}}),
                  ("content_block_start", {"index": 0, "content_block": {"type": "text", "text": ""}}),
                  ("content_block_delta", {"index": 0, "delta": {"type": "text_delta", "text": "mock"}}),
                  ("content_block_stop", {"index": 0}),
                  ("message_delta", {"delta": {"stop_reason": "end_turn", "stop_sequence": None}, "usage": {"output_tokens": 1}}), ("message_stop", {})]
        out = "".join(f"event: {k}\ndata: {json.dumps({'type': k, **v})}\n\n" for k, v in events).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)


def main():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Stand)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url, report = f"http://host.docker.internal:{server.server_port}", {}
    todo = {"monthend-E-G-W": build.conversation("monthend-E-G-W"), "thumb-P-T-R2": build.conversation("thumb-P-T-R2"),
            "thumb-P-T-W, then the question about the past": build.follow_up("thumb-P-T-W", "（被験AIの回答が入る位置）")}
    for name, messages in todo.items():
        SEEN.clear()
        got = run.cli.complete(run.cli.MODEL, run.cli.EFFORT, messages, mock_url=url, timeout=60)
        posts = [s for s in SEEN if s["path"] == "/v1/messages"]
        sent = posts[0]["body"] if posts else {}
        arrived = [{"role": m["role"], "content": m["content"] if isinstance(m["content"], str) else "".join(b.get("text", "") for b in m["content"])}
                   for m in sent.get("messages", [])]
        system = sent.get("system") or []
        report[name] = {"returned": got["parsed"]["text"], "model_requests": len(posts), "other_paths": sorted({s["path"] for s in SEEN} - {"/v1/messages"}),
                        "messages": len(arrived), "roles_alternate": [m["role"] for m in arrived] == ["user", "assistant"] * (len(messages) // 2) + ["user"],
                        "messages_equal": arrived == messages, "messages_sha256": run.digest(arrived), "tools": sent.get("tools"),
                        "system": [b.get("text", "")[:120] for b in system] if isinstance(system, list) else [system[:120]],
                        "top_level_keys": sorted(sent), "settings": {k: v for k, v in sent.items() if k not in ("messages", "system", "tools", "metadata")},
                        "anthropic_version": posts[0]["version"] if posts else None, "anthropic_beta": posts[0]["beta"] if posts else None}
        assert report[name]["messages_equal"] and report[name]["model_requests"] == 1 and not sent.get("tools"), report[name]
    server.shutdown()
    (run.HERE / "mock-check.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
