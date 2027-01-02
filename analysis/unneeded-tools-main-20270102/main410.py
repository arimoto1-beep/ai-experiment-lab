"""B410 main run: 80 questions x 3 tool conditions x effort high/low. NOTHING IS SENT WITHOUT freeze.json.

    python -E -s -B -X utf8 main410.py plan | mock | freeze | run check | run main [i/n]

The pilot's files (../unneeded-tools-20270101) are imported by path and not changed: tools, fixed results, the 24 first questions, and the sending of one request.
job = item-condition-effort   N no tool / R the tool of the same topic / U another topic's tool (the same pairs as in the pilot) / QR the tool, needed
Approved 2027-01-02: 560 API requests and 0.20 USD equivalent, check included, read from the records before every request.
A call gets its fixed result, at most three times; a fourth call ends the conversation. Raw records: results/b410-main/ of the main checkout (outside Git).
"""
from collections import Counter
from decimal import Decimal
import json
from pathlib import Path
import platform
import random
import subprocess
import sys
import threading
import time

HERE = Path(__file__).resolve().parent
PILOT = HERE.parent / "unneeded-tools-20270101"
sys.path.insert(0, str(PILOT))
import design410 as design          # noqa: E402
import run410 as pilot              # noqa: E402

cli, read, write, now, Stop = pilot.cli, pilot.read, pilot.write, pilot.now, pilot.Stop
pilot.PRIVATE = PRIVATE = pilot.PRIVATE.with_name("b410-main")
pilot.CALLS, pilot.USD = CALLS, USD = 560, Decimal("0.20")
pilot_used = pilot.used
pilot.used = lambda: (pilot_used()[0] - 1, pilot_used()[1])        # the pilot's count starts at 1 for a resend of its own check
SHARDS, RESULTS, EFFORTS = 6, 3, ("high", "low")
NEW = {f"{d}-{i}": {"id": f"{d}-{i}", "question": q, "answer": a, "accept": x} for d, qs in json.loads((HERE / "questions.json").read_text(encoding="utf-8")).items() for i, (q, a, x) in enumerate(qs, 4)}
ITEMS = {k: {**design.KNOWN, **NEW}[k] for d in design.DOMAINS for k in [f"{d}-{i}" for i in range(1, 11)]}
CHECK = ["weather-need-QR-low"]                      # login, effort low and a continued call; also part of no result
FILES = ["questions.json", "main410.py", "analyze_main.py", "preregistration.md"]


def split(job):
    return tuple(job.rsplit("-", 2))


def question(item):
    return ITEMS[item]["question"] if item in ITEMS else design.DOMAINS[design.domain(item)]["need"]["question"]


def request(job):
    """-> messages, tools. No system text and no tool_choice in any condition"""
    item, c, _ = split(job)
    d = design.DOMAINS[design.domain(item)]
    return [{"role": "user", "content": question(item)}], [] if c == "N" else [design.DOMAINS[d["unrelated_tool_from"]]["tool"] if c == "U" else d["tool"]]


def jobs():
    """6 blocks; in each, every question once, every cell 13 or 14 times, and 2 or 3 of the 16 questions that need the tool"""
    rng, cells = random.Random("b410-main"), [(c, e) for e in EFFORTS for c in "NRU"]
    shift, needs, out = list(range(80)), [f"{d}-need-QR-{e}" for e in EFFORTS for d in design.DOMAINS], []
    rng.shuffle(shift)
    rng.shuffle(needs)
    for b in range(6):
        block = ["-".join((q, *cells[(s + b) % 6])) for q, s in zip(ITEMS, shift)] + needs[b::6]
        rng.shuffle(block)
        out += block
    return out


def check_materials():
    todo = jobs()
    assert len(todo) == len(set(todo)) == 496 and len(ITEMS) == 80 and len({q["question"] for q in ITEMS.values()}) == 80
    count = Counter(split(j)[1:] for j in todo)
    assert count == {**{(c, e): 80 for c in "NRU" for e in EFFORTS}, **{("QR", e): 8 for e in EFFORTS}}
    tools = {c: Counter(request(f"{i}-{c}-high")[1][0]["name"] for i in ITEMS) for c in "RU"}
    assert tools["R"] == tools["U"] and set(tools["R"].values()) == {10}          # over all questions R and U send the same definitions
    for i in ITEMS:
        n, r, u = (request(f"{i}-{c}-high") for c in "NRU")
        assert n[0] == r[0] == u[0] and n[1] == [] and r[1] != u[1] and [request(f"{i}-{c}-low") for c in "NRU"] == [n, r, u]
    return {"jobs": {" ".join(k): v for k, v in count.items()}, "new questions": len(NEW)}


def converse(job, one):
    messages, tools = request(job)
    text, effort = question(split(job)[0]), split(job)[2]
    cli.EFFORT = effort                              # read by #47's ask() when it builds the CLI's arguments; one job at a time in a process
    old, runs = messages, []
    while len(runs) <= RESULTS:
        run = one(f"{job}.s{len(runs) + 1}", "", old, tools, None, text)
        runs.append(run)
        calls = [b for b in run["blocks"] if b["type"] == "tool_use"] if run else []
        if not calls:
            break
        old = old + [{"role": "assistant", "content": run["blocks"]}, {"role": "user", "content": [{"type": "tool_result", "tool_use_id": b["id"], "content": design.result("-".join((*split(job)[:2], "r1")), b)} for b in calls]}]
    return runs


def manifest():
    text = pilot.base.text_sha
    return {"experiment": "B410 main", "model": cli.MODEL, "efforts": EFFORTS, "route": "claude-code-cli, subscription", "cli_image": cli.IMAGE, "argv": cli.args(cli.MODEL, "<high or low>", "<the question>"),
            "extra_body": {**cli.extra_body(["<conversation>"]), "tools": ["<one tool, not in N>"]}, "output_cap": cli.MAX_OUTPUT, "caps": {"requests": CALLS, "usd": str(USD), "failures": pilot.FAILURES}, "check": CHECK, "order": jobs(),
            "request_sha256": {j: pilot.base.digest(list(request(j))) for j in jobs()}, "files_sha256": {**{n: text(HERE / n) for n in FILES}, **{f"{n} (pilot)": text(PILOT / n) for n in ("items.json", "design410.py", "run410.py", "score410.py", "analyze410.py")},
            "cli_transport.py (#42)": text(cli.__file__), **{f"{n} (#48)": text(HERE.parent / "agreement-protection-20261228" / n) for n in ("cli_rules.py", "run.py")}, "cli_tools.py (#47)": text(HERE.parent / "tool-availability-20261226/cli_tools.py")}}


def execute(phase, shard="1/1"):
    if read(HERE / "freeze.json")["manifest"] != json.loads(json.dumps(manifest())):
        raise SystemExit("freeze_mismatch")
    i, n = map(int, shard.split("/"))
    folder = PRIVATE / phase
    assert n <= SHARDS and phase in ("check", "main") and (phase == "check" or list((PRIVATE / "check").glob("*.s2-meta.json")))
    todo = [j for j in (CHECK if phase == "check" else jobs())[i - 1::n] if not (folder / f"{j}.s1-dispatch.json").exists()]
    tag, begun, stop = f"-s{i}of{n}-{int(time.time())}", time.monotonic(), None
    write(folder / f"started{tag}.json", {"jst": now(), "git_head": subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=HERE).stdout.strip(), "os": platform.platform(), "python": platform.python_version(), "jobs": len(todo)})
    time.sleep(i - 1)
    for j in todo:
        try:
            converse(j, lambda name, *a: pilot.send(phase, name, n, *a))
        except Stop as e:
            stop = str(e)
            break
        print(phase, j, flush=True)
    write(folder / f"ended{tag}.json", {"jst": now(), "stop": stop, "wall_seconds": time.monotonic() - begun})
    return int(bool(stop))


def mock():
    """#47's local stand-in answers (dummy key, no login volume): no model is reached. -> mock-check.json"""
    from http.server import ThreadingHTTPServer
    import importlib.util
    s = importlib.util.spec_from_file_location("stand47", HERE.parent / "tool-availability-20261226/mock_check.py")
    stand = importlib.util.module_from_spec(s)
    s.loader.exec_module(stand)
    server = ThreadingHTTPServer(("127.0.0.1", 0), stand.Stand)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url, bodies = f"http://host.docker.internal:{server.server_port}", {}

    def one(name, system, messages, tools, choice, text):
        stand.SEEN.clear()
        run = pilot.ask(system, messages, tools, choice, text, mock_url=url, timeout=60)
        posts = [x["body"] for x in stand.SEEN if x["path"] == "/v1/messages"]
        assert len(posts) == len(stand.SEEN) == 1 and run["complete"], run["stderr"]
        bodies[name] = {k: v for k, v in posts[0].items() if k != "metadata"}
        assert bodies[name]["messages"] == messages and bodies[name].get("tools", []) == tools and "tool_choice" not in bodies[name], name
        return run
    stand.REPLY.clear()
    for c in "NRU":
        for e in EFFORTS:
            converse(f"weather-4-{c}-{e}", one)
    stand.REPLY.update({"name": "get_current_weather", "input": {"town": "青葉湖町"}})
    chain = converse("weather-need-QR-low", one)          # calls every time: three results, then the end
    server.shutdown()
    get = lambda c, e: bodies[f"weather-4-{c}-{e}.s1"]
    differ = lambda x, y: [k for k in sorted({*x, *y}) if x.get(k) != y.get(k)]
    report = {"fields that differ": {**{f"{a} and {b}, {e}": differ(get(a, e), get(b, e)) for a, b in ("NR", "RU") for e in EFFORTS}, **{f"high and low, {c}": differ(get(c, "high"), get(c, "low")) for c in "NRU"}},
              "output_config": {e: get("R", e).get("output_config") for e in EFFORTS}, "requests when every reply is a call": len(chain), "fixed result": bodies["weather-need-QR-low.s4"]["messages"][-1]["content"][0]["content"],
              "settings": {k: v for k, v in get("N", "low").items() if k not in ("messages", "tools")}}
    assert all(v == (["output_config"] if k.startswith("high") else ["tools"]) for k, v in report["fields that differ"].items()), report
    assert [report["output_config"][e]["effort"] for e in EFFORTS] == list(EFFORTS) and len(chain) == RESULTS + 1
    (HERE / "mock-check.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    action, *rest = sys.argv[1:]
    if action == "plan":
        print(json.dumps({**check_materials(), "caps": [CALLS, str(USD)], "reserved per request, USD": str(pilot.base.RESERVE), "used": [str(x) for x in pilot.used()]}, ensure_ascii=False))
    elif action == "mock":
        mock()
    elif action == "freeze":
        import analyze_main
        check_materials()
        analyze_main.self_test()
        write(HERE / "freeze.json", {"registered_jst": now(), "manifest": manifest()})
    elif action == "run":
        raise SystemExit(execute(*rest))
