"""B370: does each place arrive as designed? A local stand-in for the API answers (dummy key, no login volume): nothing is generated.
The topics run side by side, one process each.

    python -E -s -B -X utf8 mock_check.py      -> mock-check.json
"""
from http.server import ThreadingHTTPServer
import importlib.util
import json
import re
import subprocess
import sys
import threading

import cli_rules
import conditions

spec = importlib.util.spec_from_file_location("stand_47", conditions.HERE.parent / "tool-availability-20261226/mock_check.py")   # same file name as this one
stand = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stand)



def suffix(system):
    return re.search(r"cc_version=[\d.]+\.(\w+);", system[0]["text"])[1]


def one(t):
    server = ThreadingHTTPServer(("127.0.0.1", 0), stand.Stand)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url, bodies, report = f"http://host.docker.internal:{server.server_port}", {}, {}
    for cell in ("0-0", "X-U", "F-U", "D-S", "D-B", "F-UB"):
        system, messages, tools = conditions.request(f"{t}-{cell}-N1-R-W-r1")
        stand.SEEN.clear()
        run = cli_rules.ask(system, messages, tools, last_text=conditions.argument(t), mock_url=url, timeout=60)
        posts = [s for s in stand.SEEN if s["path"] == "/v1/messages"]
        assert len(posts) == 1 and run["complete"], (t, cell, run["stderr"])
        body = {k: v for k, v in posts[0]["body"].items() if k != "metadata"}
        assert body["messages"] == messages and body["tools"] == tools, (t, cell)
        bodies[t, cell] = body
    base = bodies[t, "0-0"]
    for cell in ("X-U", "F-U", "D-S", "D-B", "F-UB"):
        b = bodies[t, cell]
        moved = [i for i, (x, y) in enumerate(zip(base["messages"], b["messages"])) if x != y]
        report[f"{t}-{cell}"] = {"fields_that_differ_from_no_rule": [k for k in sorted({*base, *b}) if base.get(k) != b.get(k)], "messages_that_differ": moved, "header_suffix": suffix(b["system"])}
        assert (base["system"] == b["system"]) == (cell != "D-S") and suffix(base["system"]) == suffix(b["system"]), (t, cell)
        assert moved == {"X-U": [0], "F-U": [0], "D-S": [], "D-B": [14], "F-UB": [0, 14]}[cell], (t, cell, moved)
    report["system field without a rule"], report["system field with the rule"] = bodies[t, "0-0"]["system"], bodies[t, "D-S"]["system"]
    server.shutdown()
    return report


def main():
    runs = {t: subprocess.Popen([sys.executable, "-E", "-s", "-B", "-X", "utf8", __file__, t], stdout=subprocess.PIPE) for t in conditions.TOPICS}
    report = {t: json.loads(p.communicate()[0]) for t, p in runs.items()}
    (conditions.HERE / "mock-check.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    print(json.dumps(one(sys.argv[1]), ensure_ascii=False)) if sys.argv[1:] else main()
