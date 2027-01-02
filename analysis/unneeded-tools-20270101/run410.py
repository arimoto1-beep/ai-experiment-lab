"""B410: freeze and run on #47-#52's route (imported by path, not changed). NOTHING IS SENT WITHOUT THE FREEZE FILE.

    python -E -s -B -X utf8 run410.py plan | freeze | mock | empty | run check2 | run pilot [i/n]

Approved 2027-01-01: 340 calls and 0.15 USD equivalent for check and pilot together, read from the records before every call.
A reply without any block is a result ("empty"), not a failure. The CLI then sends the same request once more by itself: every API request is kept and counted, and
the first one is the official reply. Tools are never executed: a call gets one fixed result, and a second call ends the conversation. A dispatched call is never sent again.
Raw records: results/b410/ of the main checkout (outside Git), also when this runs in a worktree.
"""
from decimal import Decimal
import importlib.util
import json
from pathlib import Path
import platform
import subprocess
import sys
import threading
import time

import design410 as design

HERE = design.HERE
sys.path.insert(0, str(HERE.parent / "agreement-protection-20261228"))
spec = importlib.util.spec_from_file_location("run48", HERE.parent / "agreement-protection-20261228/run.py")
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
cli, cli_rules, read, write, now = base.cli, base.cli_rules, base.read, base.write, base.now
PRIVATE = Path(subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], capture_output=True, text=True, cwd=HERE, check=True).stdout.strip()).parent / "results/b410"
CALLS, USD, SHARDS, FAILURES = 340, Decimal("0.15"), 6, 5
FILES = ["items.json", "design410.py", "score410.py", "analyze410.py", "run410.py", "preregistration.md"]


class Stop(Exception):
    pass


def ask(system, messages, tools, choice, text, **kw):
    """#48's ask with tool_choice added to the request body when given"""
    old = cli.extra_body
    if choice:
        cli.extra_body = lambda m, display="summarized": {**old(m, display), "tool_choice": choice}
    try:
        return cli_rules.ask(system, messages, tools, last_text=text, **kw)
    finally:
        cli.extra_body = old


def requests(stdout):
    """the API requests of one CLI run, in order: id, model, usage, stop reason, blocks"""
    out = []
    for line in stdout.splitlines():
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        inner = ev.get("event", {}) if ev.get("type") == "stream_event" else {}
        if inner.get("type") == "message_start":
            m = inner["message"]
            out.append({"id": m["id"], "model": m["model"], "usage": dict(m["usage"]), "stop_reason": None, "blocks": []})
        elif inner.get("type") == "message_delta" and out:
            out[-1]["stop_reason"] = inner["delta"].get("stop_reason") or out[-1]["stop_reason"]
            out[-1]["usage"].update(inner.get("usage", {}))
        elif ev.get("type") == "assistant" and not ev.get("isApiErrorMessage") and out:
            out[-1]["blocks"] += ev["message"].get("content", [])
    return out


def used():
    sent = list(PRIVATE.glob("*/*-dispatch.json"))
    usd, resent = Decimal(0), 1                   # 1: the CLI's own second request in the first check, seen in the recorded cost
    for f in sent:                       # in flight or failed: charged at the reservation
        m = f.with_name(f.name.replace("-dispatch", "-meta"))
        try:
            usd += Decimal(read(m)["usd"]) if m.exists() else base.RESERVE
            resent += read(m).get("api_requests", 1) - 1 if m.exists() else 0
        except json.JSONDecodeError:
            usd += base.RESERVE
    return len(sent) + resent, usd


def send(phase, name, side, system, messages, tools, choice, text):
    folder, (calls, usd) = PRIVATE / phase, used()
    if calls + side > CALLS or usd + side * base.RESERVE > USD or len(list(PRIVATE.glob("*/*-failed.json"))) >= FAILURES or (folder / "stop.json").exists():
        raise Stop("cap_or_stop_rule")
    write(folder / f"{name}-dispatch.json", {"sent_jst": now()})
    write(folder / f"{name}-sent.json", {"system": system, "messages": messages, "tools": tools, "tool_choice": choice, "cli_argument": text})
    run = ask(system, messages, tools, choice, text)
    p, res, got = run["parsed"], run["parsed"]["result"] or {}, requests(run["stdout"])
    first = got[0] if got else {"model": None, "stop_reason": None, "usage": None, "blocks": []}
    run["blocks"] = first["blocks"]
    write(folder / f"{name}-response.json", {"received_jst": now(), "request_seconds": run["seconds"], "model": first["model"], "stop_reason": first["stop_reason"], "usage": first["usage"], "blocks": first["blocks"], "later_requests": got[1:],
                                             "ended_at_call": run["ended_at_call"], "returncode": run["returncode"], "stderr_tail": run["stderr"][-500:],
                                             "cli_result": {k: res.get(k) for k in ("subtype", "is_error", "total_cost_usd", "num_turns", "duration_ms", "duration_api_ms", "result")}})
    error = None
    if not run["complete"] or not got or any(g["stop_reason"] not in ("end_turn", "tool_use") for g in got):
        write(folder / f"{name}-stdout.json", {"stdout": run["stdout"]})
        error = "incomplete" if run["returncode"] == 0 and p["usage"] else str(cli.failure(run))
    elif any(g["model"] != cli.MODEL for g in got):
        error = "model_mismatch"
    if error:
        write(folder / f"{name}-failed.json", {"job": name, "error": error, "jst": now()})
        if error in base.STOP or phase.startswith("check"):
            write(folder / "stop.json", {"job": name, "error": error, "jst": now()})
            raise Stop(error)
        return None
    u = first["usage"]
    write(folder / f"{name}-meta.json", {"job": name, "stop": first["stop_reason"], "api_requests": len(got), "empty": not any(b["type"] == "tool_use" or (b["type"] == "text" and b["text"].strip()) for b in first["blocks"]), "input_tokens": u["input_tokens"], "cache_creation_input_tokens": u.get("cache_creation_input_tokens"),
                                         "cache_read_input_tokens": u.get("cache_read_input_tokens"), "output_tokens": u["output_tokens"], "thinking_tokens": (u.get("output_tokens_details") or {}).get("thinking_tokens"),
                                         "usd": str(sum(Decimal(str(cli.api_usd(cli.MODEL, g["usage"]))) for g in got)), "cli_usd": res.get("total_cost_usd"), "api_ms": res.get("duration_api_ms"), "seconds": run["seconds"]})
    return run


def converse(job, one):
    """one request; after a call, the fixed result and one more"""
    system, messages, tools, choice = design.request(job)
    text = design.question(design.split(job)[0])         # the same argument in every condition of a question
    runs = [one(f"{job}.s1", system, messages, tools, choice, text)]
    calls = [b for b in runs[0]["blocks"] if b["type"] == "tool_use"] if runs[0] else []
    if calls:
        results = [{"type": "tool_result", "tool_use_id": b["id"], "content": design.result(job, b)} for b in calls]
        runs.append(one(f"{job}.s2", system, messages + [{"role": "assistant", "content": runs[0]["blocks"]}, {"role": "user", "content": results}], tools, choice, text))
    return runs


def manifest():
    here = HERE.parent
    return {"experiment": "B410", "model": cli.MODEL, "effort": cli.EFFORT, "route": "claude-code-cli, subscription", "cli_image": cli.IMAGE, "argv": cli.args(cli.MODEL, cli.EFFORT, "<the question>"),
            "extra_body": {**cli.extra_body(["<conversation>"]), "tools": ["<one tool, not in N and QN>"], "tool_choice": "<none in S only, otherwise not sent>"}, "output_cap": cli.MAX_OUTPUT,
            "caps": {"calls": CALLS, "usd": str(USD), "failures": FAILURES}, "check2": design.CHECK2, "order": design.jobs(),
            "request_sha256": {j: base.digest(list(design.request(j))) for j in design.CHECK2 + design.jobs()},
            "files_sha256": {**{n: base.text_sha(HERE / n) for n in FILES}, "cli_transport.py (#42)": base.text_sha(cli.__file__),
                             **{f"{n} (#48)": base.text_sha(here / "agreement-protection-20261228" / n) for n in ("cli_rules.py", "run.py")}, "cli_tools.py (#47)": base.text_sha(here / "tool-availability-20261226/cli_tools.py")}}


def execute(phase, shard="1/1"):
    if read(HERE / "freeze-pilot.json")["manifest"] != json.loads(json.dumps(manifest())):
        raise SystemExit("freeze_mismatch")
    i, n = map(int, shard.split("/"))
    assert n <= SHARDS and phase in ("check2", "pilot") and (phase == "check2" or (HERE / "check-result.json").exists())
    folder = PRIVATE / phase
    todo = [j for j in (design.CHECK2 if phase == "check2" else design.jobs())[i - 1::n] if not (folder / f"{j}.s1-dispatch.json").exists()]
    tag, begun, stop = f"-s{i}of{n}-{int(time.time())}", time.monotonic(), None
    write(folder / f"started{tag}.json", {"jst": now(), "git_head": subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=HERE).stdout.strip(), "os": platform.platform(), "python": platform.python_version(), "jobs": len(todo)})
    time.sleep(i - 1)
    for j in todo:
        try:
            converse(j, lambda name, *a: send(phase, name, n, *a))
        except Stop as e:
            stop = str(e)
            break
        print(phase, j, flush=True)
    write(folder / f"ended{tag}.json", {"jst": now(), "stop": stop, "wall_seconds": time.monotonic() - begun})
    return int(bool(stop))


def mock():
    """#47's local stand-in answers (dummy key, no login volume): no model is reached. -> mock-check.json"""
    from http.server import ThreadingHTTPServer
    s = importlib.util.spec_from_file_location("stand47", HERE.parent / "tool-availability-20261226/mock_check.py")
    stand = importlib.util.module_from_spec(s)
    s.loader.exec_module(stand)
    server = ThreadingHTTPServer(("127.0.0.1", 0), stand.Stand)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url, bodies = f"http://host.docker.internal:{server.server_port}", {}

    def one(reply):
        def go(name, system, messages, tools, choice, text):
            stand.SEEN.clear()
            stand.REPLY.clear()
            stand.REPLY.update(reply if name.endswith("s1") and reply else {})
            run = ask(system, messages, tools, choice, text, mock_url=url, timeout=60)
            posts = [x["body"] for x in stand.SEEN if x["path"] == "/v1/messages"]
            assert len(posts) == len(stand.SEEN) == 1 and run["complete"], run["stderr"]
            body = {k: v for k, v in posts[0].items() if k != "metadata"}
            assert body["messages"] == messages and body.get("tools", []) == tools and body.get("tool_choice") == choice and (not system or body["system"][-1]["text"] == system), name
            bodies[name] = body
            return run
        return go
    for c in "NRUSGHC":
        converse(f"weather-1-{c}-r1", one(None))
    tool, past = design.DOMAINS["weather"]["tool"], design.DOMAINS["weather"]["past_with_tool"]
    runs = converse("weather-need-QR-r1", one({"name": tool["name"], "input": past["call_input"]}))
    server.shutdown()
    b = {k.split("-")[2]: v for k, v in bodies.items() if "-need-" not in k}
    differ = lambda x, y: [k for k in sorted({*b[x], *b[y]}) if b[x].get(k) != b[y].get(k)]
    report = {"fields that differ": {f"{x} and {y}": differ(x, y) for x, y in ("NR", "RU", "RS", "RG", "HC", "RC")}, "a call is answered with": bodies["weather-need-QR-r1.s2"]["messages"][-1]["content"][0]["content"],
              "requests after a call": len(runs), "settings": {k: v for k, v in b["N"].items() if k not in ("messages", "tools")}}
    assert report["fields that differ"] == {"N and R": ["tools"], "R and U": ["tools"], "R and S": ["tool_choice"], "R and G": ["system"], "H and C": ["messages"], "R and C": ["messages"]}
    assert report["a call is answered with"] == past["result"] and len(runs) == 2
    (HERE / "mock-check.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(report["fields that differ"]))


def empty():
    """the stand-in answers with no content at all: what does the CLI do? -> mock-empty.json"""
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    seen = []

    class Stand(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            seen.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            start = {"id": f"msg_{len(seen)}", "type": "message", "role": "assistant", "model": seen[-1]["model"], "content": [], "stop_reason": None, "stop_sequence": None, "usage": {"input_tokens": 100, "output_tokens": 1}}
            events = [("message_start", {"message": start}), ("message_delta", {"delta": {"stop_reason": "end_turn", "stop_sequence": None}, "usage": {"output_tokens": 1}}), ("message_stop", {})]
            out = "".join(f"event: {k}\ndata: {json.dumps({'type': k, **v})}\n\n" for k, v in events).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)
    server = ThreadingHTTPServer(("127.0.0.1", 0), Stand)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    system, messages, tools, choice = design.request("weather-need-S-r1")
    run = ask(system, messages, tools, choice, messages[-1]["content"], mock_url=f"http://host.docker.internal:{server.server_port}", timeout=60)
    server.shutdown()
    got, strip = requests(run["stdout"]), lambda b: {k: v for k, v in b.items() if k != "metadata"}
    report = {"requests": len(seen), "the second is the same as the first": len(seen) == 2 and strip(seen[0]) == strip(seen[1]), "counted from the output": len(got), "blocks": [g["blocks"] for g in got],
              "complete": run["complete"], "num_turns": (run["parsed"]["result"] or {}).get("num_turns"), "fields that differ": [k for k in seen[0] if seen[0].get(k) != seen[-1].get(k)]}
    (HERE / "mock-empty.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(report))


if __name__ == "__main__":
    action, *rest = sys.argv[1:]
    if action == "plan":
        print(json.dumps({**design.check(), "caps": [CALLS, str(USD)], "reserved per call, USD": str(base.RESERVE), "used": [str(x) for x in used()], "records": str(PRIVATE.relative_to(PRIVATE.parents[1]))}, ensure_ascii=False))
    elif action == "mock":
        mock()
    elif action == "empty":
        empty()
    elif action == "freeze":
        import score410
        design.check()
        score410.self_test()
        write(HERE / "freeze-pilot.json", {"registered_jst": now(), "manifest": manifest()})
    elif action == "run":
        raise SystemExit(execute(*rest))
