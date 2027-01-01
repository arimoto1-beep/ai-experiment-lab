"""B407: do the requests and a conversation of several tool rounds go out as designed? #47's local stand-in answers (dummy key, no login volume): no model is reached.
    python -E -s -B -X utf8 mock52.py      -> mock-check.json"""
from concurrent.futures import ThreadPoolExecutor
from http.server import ThreadingHTTPServer
import importlib.util
import json
import subprocess
import sys
import threading

import design52 as design

HERE = design.HERE
sys.path.insert(0, str(HERE.parent / "agreement-protection-20261228"))
import cli_rules                      # noqa: E402  #48, unchanged

spec = importlib.util.spec_from_file_location("stand47", HERE.parent / "tool-availability-20261226/mock_check.py")
stand = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stand)


JOBS = ["batch-T-0-r1", "batch-TA-0-r1", "batch-S-0-r1", "batch-F-B-r1", "batch-L-B-r1"]
READS = [{"name": design.LIST, "input": {}}, {"name": design.READ, "input": {"file_name": "04_計測とテスト.md"}}, {"name": design.READ, "input": {"file_name": "ない.md"}}]


def one(job):
    """a whole conversation against its own stand-in -> the bodies sent and the messages"""
    server = ThreadingHTTPServer(("127.0.0.1", 0), stand.Stand)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url, bodies, script, text = f"http://host.docker.internal:{server.server_port}", [], list(READS) if "-L-" in job else [], design.argument(job)

    def ask(system, messages, tools):
        stand.SEEN.clear()
        stand.REPLY.clear()
        stand.REPLY.update(script.pop(0) if script else {})
        run = cli_rules.ask(system, messages, tools, last_text=text, mock_url=url, timeout=90)
        posts = [s for s in stand.SEEN if s["path"] == "/v1/messages"]
        assert len(posts) == len(stand.SEEN) == 1 and run["complete"], run["stderr"]
        body = {k: v for k, v in posts[0]["body"].items() if k != "metadata"}
        assert body["messages"] == messages and body.get("tools", []) == list(tools), job
        bodies.append(body)
        return run
    steps, messages = design.talk(job, ask)
    server.shutdown()
    return {"job": job, "bodies": bodies, "steps": len(steps), "messages": messages}


if __name__ == "__main__":
    if sys.argv[1:]:
        print(json.dumps(one(sys.argv[1])))
        raise SystemExit
    alone = lambda j: json.loads(subprocess.run([sys.executable, "-E", "-s", "-B", "-X", "utf8", __file__, j], stdout=subprocess.PIPE, check=True).stdout)
    with ThreadPoolExecutor(3) as pool:
        got = {r["job"]: r for r in pool.map(alone, JOBS)}
    base, tool = got[JOBS[0]]["bodies"][0], got[JOBS[-1]]
    differ = {j: [k for k in sorted({*base, *r["bodies"][0]}) if base.get(k) != r["bodies"][0].get(k)] for j, r in got.items()}
    results = [m["content"][0]["content"] for m in tool["messages"] if m["role"] == "user" and isinstance(m["content"], list)]
    docs = design.documents("batch", "B")
    report = {"requests arrive as designed": JOBS, "fields that differ from T": differ,
              "tool conversation": {"requests": tool["steps"], "results sent back": results, "signed thinking kept": any(b["type"] == "thinking" for b in tool["messages"][1]["content"])},
              "settings (every field but messages, tools)": {k: v for k, v in base.items() if k not in ("messages", "tools")}}
    (HERE / "mock-check.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(report, ensure_ascii=False, indent=1)[:2500])
    assert tool["steps"] == 4 and results == ["\n".join(docs), docs["04_計測とテスト.md"], design.MISSING]
    assert differ[JOBS[-1]] == ["tools"] and all(differ[j] == ["messages"] for j in JOBS[1:-1]), differ
