"""B403: do the edited conversations and the note arrive as designed? #47's local stand-in answers (dummy key, no login volume): no model is reached.
It checks what the CLI SENDS. Whether the API ACCEPTS a call without its thinking is not checked here (the pilot does).
    python -E -s -B -X utf8 mock51.py      -> mock-check.json"""
from concurrent.futures import ThreadPoolExecutor
from http.server import ThreadingHTTPServer
import importlib.util
import json
import subprocess
import sys
import threading

import design51 as design

HERE = design.HERE
sys.path.insert(0, str(HERE.parent / "agreement-protection-20261228"))
import cli_rules                      # noqa: E402  #48, unchanged

spec = importlib.util.spec_from_file_location("stand47", HERE.parent / "tool-availability-20261226/mock_check.py")
stand = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stand)
JOBS = ["reply-D-N1-r5-K-A", "reply-D-N1-r5-X-A", "reply-D-N1-r5-S-A", "reply-D-N1-r5-M-A", "reply-D-N1-r5-U-A", "reply-D-N1-r8-X-A", "tags-F-N1-r1-K-P"]


def one(job):
    server = ThreadingHTTPServer(("127.0.0.1", 0), stand.Stand)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    system, messages, tools, text = design.request("main", job)
    run = cli_rules.ask(system, messages, tools, last_text=text, mock_url=f"http://host.docker.internal:{server.server_port}", timeout=60)
    server.shutdown()
    posts = [s for s in stand.SEEN if s["path"] == "/v1/messages"]
    assert len(posts) == len(stand.SEEN) == 1, run["stderr"]
    body = {k: v for k, v in posts[0]["body"].items() if k != "metadata"}
    assert body["messages"] == messages and body["tools"] == tools and body["system"][-1]["text"].endswith(system), job
    return {"job": job, "body": body}


if __name__ == "__main__":
    if sys.argv[1:]:
        print(json.dumps(one(sys.argv[1])))
        raise SystemExit
    alone = lambda j: json.loads(subprocess.run([sys.executable, "-E", "-s", "-B", "-X", "utf8", __file__, j], stdout=subprocess.PIPE, check=True).stdout)
    with ThreadPoolExecutor(2) as pool:           # a container takes about 15 s to start; eight at once ran into the time limit
        got = {r["job"]: r["body"] for r in pool.map(alone, JOBS)}
    differ = lambda a, b: [k for k in got[a] if got[a][k] != got[b][k]]
    base = "reply-D-N1-r5-"
    report = {"messages, tools and system arrive as designed": list(got),
              "fields that differ from X": {c: differ(f"{base}X-A", f"{base}{c}-A") for c in "KSMU"},
              "the same body although one acted and the other did not (reply-D-N1-r5 silent, reply-D-N1-r8 none)": differ(f"{base}X-A", "reply-D-N1-r8-X-A") == [],
              "settings (every field but messages, tools, system)": {k: v for k, v in got[f"{base}X-A"].items() if k not in ("messages", "tools", "system")}, "system blocks, U": got[f"{base}U-A"]["system"]}
    assert report["fields that differ from X"] == {"K": ["messages"], "S": ["system"], "M": ["system"], "U": ["system"]}
    (HERE / "mock-check.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(report, ensure_ascii=False, indent=1))
