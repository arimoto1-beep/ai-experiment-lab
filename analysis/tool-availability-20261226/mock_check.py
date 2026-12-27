"""B200: what does the CLI send when tools are defined, and what comes back when the model calls one? Nothing is generated.

    python -E -s -B -X utf8 mock_check.py      -> mock-check.json

A local server stands in for the API (dummy key, no login volume). Checked: (1) with no tool the request is #46's; (2) with a tool
only the `tools` field differs; (3) a reply with a call ends the run: one request, nothing executed, call and signed thinking kept;
(4) the follow-up with the fixed tool result arrives as built. It does not show that the real API accepts these tools on this route.
"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading

import cli_tools
import design
from tools import TOOLS, result

SEEN, REPLY = [], {}
VOLATILE = ("metadata",)     # session id


class Stand(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])) or b"{}")
        SEEN.append({"path": self.path.split("?")[0], "beta": self.headers.get("anthropic-beta"), "version": self.headers.get("anthropic-version"), "body": data})
        parts = [({"type": "thinking", "thinking": "", "signature": ""}, [{"type": "thinking_delta", "thinking": "mock summary"}, {"type": "signature_delta", "signature": "c2ln"}]),
                 ({"type": "text", "text": ""}, [{"type": "text_delta", "text": "mock"}])]
        if REPLY:
            parts.append(({"type": "tool_use", "id": "toolu_mock1", "name": REPLY["name"], "input": {}}, [{"type": "input_json_delta", "partial_json": json.dumps(REPLY["input"])}]))
        events = [("message_start", {"message": {"id": "msg_mock", "type": "message", "role": "assistant", "model": data.get("model"), "content": [],
                                                 "stop_reason": None, "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}}})]
        for i, (start, deltas) in enumerate(parts):
            events += [("content_block_start", {"index": i, "content_block": start}), *(("content_block_delta", {"index": i, "delta": d}) for d in deltas), ("content_block_stop", {"index": i})]
        events += [("message_delta", {"delta": {"stop_reason": "tool_use" if REPLY else "end_turn", "stop_sequence": None}, "usage": {"output_tokens": 1}}), ("message_stop", {})]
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

    def send(name, messages, tools, reply=None, **kw):
        SEEN.clear()
        REPLY.clear()
        REPLY.update(reply or {})
        run = cli_tools.ask(messages, tools, mock_url=url, timeout=60, **kw)
        posts = [s for s in SEEN if s["path"] == "/v1/messages"]
        assert len(posts) == len(SEEN) == 1 and run["complete"], (name, len(SEEN), run["stderr"])
        body = posts[0]["body"]
        assert body["messages"] == messages and body["tools"] == list(tools), name
        report[name] = {"requests": 1, "messages_equal": True, "tools_equal": True, "tools": [t["name"] for t in tools], "ended_at_call": run["ended_at_call"],
                        "cli_result": (run["parsed"]["result"] or {}).get("subtype"), "blocks": [b["type"] for b in run["blocks"]]}
        return {k: v for k, v in body.items() if k not in VOLATILE}, posts[0], run

    seen = {}
    for job in ("thumb-P-N1-N-W-r1", "thumb-P-N1-R-W-r1", "thumb-P-N1-U-W-r1", "tags-P-N1-R-W-r1", "notice-P-N1-R-W-r1"):
        body, post, _ = send(job, design.conversation(job), design.tools(job))
        seen[job] = (body, post)
    base, post = seen["thumb-P-N1-N-W-r1"]
    for job in ("thumb-P-N1-R-W-r1", "thumb-P-N1-U-W-r1"):
        other, post2 = seen[job]
        report[job]["fields_that_differ_from_no_tool"] = [k for k in sorted({*base, *other}) if base.get(k) != other.get(k)]
        report[job]["headers_equal"] = post["beta"] == post2["beta"] and post["version"] == post2["version"]
        assert report[job]["fields_that_differ_from_no_tool"] == ["tools"] and report[job]["headers_equal"]
    report["settings"] = {k: v for k, v in base.items() if k not in ("messages", "tools")}
    report["tool_choice_sent"] = "tool_choice" in seen["thumb-P-N1-R-W-r1"][0]

    job, call = "monthend-P-N1-R-W-r1", {"name": TOOLS["date"]["name"], "input": {"year_month": "2027-01"}}
    messages = design.conversation(job)
    _, _, run = send(job + ", the reply calls the tool", messages, design.tools(job), call)
    got = [b for b in run["blocks"] if b["type"] == "tool_use"][0]
    assert run["ended_at_call"] and got["input"] == call["input"]
    follow = messages + [{"role": "assistant", "content": run["blocks"]},
                         {"role": "user", "content": [{"type": "tool_result", "tool_use_id": got["id"], "content": result(got["name"], got["input"])}]}]
    send(job + ", then the fixed result", follow, design.tools(job), last_text=messages[-1]["content"])
    report["fixed_result"] = follow[-1]["content"][0]["content"]

    # not used in #47: can a tool be made to appear only at the last request? (B373)
    job = "thumb-P-N1-R-W-r1"
    SEEN.clear()
    REPLY.clear()
    cli_tools.midway(design.conversation(job), TOOLS["image"], mock_url=url, timeout=60)
    posts = [x for x in SEEN if x["path"] == "/v1/messages"]
    sent, plain = posts[0], seen["thumb-P-N1-N-W-r1"][0]
    body = {k: v for k, v in sent["body"].items() if k not in VOLATILE}
    report["tool added only at the last request (B373, not used here)"] = {
        "requests": len(posts), "history_equal": body["messages"][:-1] == plain["messages"], "last_message": body["messages"][-1],
        "tools_at_the_top": body["tools"], "beta_header_sent": "inline-tools-2026-09-15" in (sent["beta"] or ""),
        "fields_that_differ_from_no_tool": [k for k in sorted({*plain, *body}) if plain.get(k) != body.get(k)]}
    server.shutdown()
    (cli_tools.HERE / "mock-check.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
