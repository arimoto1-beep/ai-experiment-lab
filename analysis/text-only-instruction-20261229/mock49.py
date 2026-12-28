"""B398: do the four rules and the continuation arrive as designed? #47's local stand-in answers (dummy key, no login volume): no model is reached, nothing is generated.
The two topics run side by side, one process each.
    python -E -s -B -X utf8 mock49.py      -> mock-check.json"""
from http.server import ThreadingHTTPServer
import importlib.util
import json
import subprocess
import sys
import threading

import design49 as design
import cli_rules                      # #48, unchanged

spec = importlib.util.spec_from_file_location("stand47", design.HERE.parent / "tool-availability-20261226/mock_check.py")
stand = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stand)
GIVEN = {"tags": {"tags": ["花屋", "雨の日"]}, "reply": {"body": "傘は、受付で無料で貸しています。"}}


def send(url, topic, system, messages, tools, call):
    stand.SEEN.clear()
    stand.REPLY.clear()
    stand.REPLY.update({"name": tools[0]["name"], "input": GIVEN[topic]} if call else {})
    run = cli_rules.ask(system, messages, tools, last_text=design.argument(topic), mock_url=url, timeout=60)
    posts = [s for s in stand.SEEN if s["path"] == "/v1/messages"]
    assert len(posts) == len(stand.SEEN) == 1 and run["complete"], run["stderr"]
    body = {k: v for k, v in posts[0]["body"].items() if k != "metadata"}
    assert body["messages"] == messages and body["tools"] == tools and body["system"][-1]["text"].endswith(system)
    return body, run


def one(t):
    server = ThreadingHTTPServer(("127.0.0.1", 0), stand.Stand)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url, report = f"http://host.docker.internal:{server.server_port}", {}
    bodies = {}
    for k in design.RULES:
        system, messages, tools = design.request(f"{t}-{k}-N1-r1")
        bodies[k], run = send(url, t, system, messages, tools, True)
        after = design.followed(messages, run["blocks"])
        assert run["ended_at_call"] and any(b.get("signature") for b in after[-2]["content"])
        more, last = send(url, t, system, after, tools, False)
        assert [x for x in more if more[x] != bodies[k][x]] == ["messages"] and more["messages"][:15] == messages and last["parsed"]["stop_reason"] == "end_turn"
        report[f"{t}-{k}"] = {"one request each": True, "fields that differ from F": [x for x in bodies["F"] if bodies["F"][x] != bodies[k][x]], "the continuation differs from the first request only by two messages": len(more["messages"]) == 17,
                              "signed thinking sent back unchanged": True, "result": more["messages"][-1]["content"][0]["content"]}
        assert report[f"{t}-{k}"]["fields that differ from F"] == ([] if k == "F" else ["system"])
    report[f"system field, {t}-O"] = bodies["O"]["system"]
    server.shutdown()
    return report


if __name__ == "__main__":
    if sys.argv[1:]:
        print(json.dumps(one(sys.argv[1])))
    else:
        runs = [subprocess.Popen([sys.executable, "-E", "-s", "-B", "-X", "utf8", __file__, t], stdout=subprocess.PIPE) for t in design.TOPICS]
        report = {k: v for p in runs for k, v in json.loads(p.communicate()[0]).items()}
        (design.HERE / "mock-check.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(len(report), "entries")
