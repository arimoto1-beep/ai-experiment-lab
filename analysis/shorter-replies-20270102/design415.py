"""B415 DRAFT: conditions, requests and order; not approved, and there is no code here that reaches a model.

    python -E -s -B -X utf8 design415.py check      -> materials-check.json
    python -E -s -B -X utf8 design415.py mock       -> mock-check.json     the CLI's request for every condition, against a local stand-in (dummy key, no login volume)

job = item-condition-repeat.  One thing is changed at a time; questions and the eight tools are #53's, and the tool is always #53's "unrelated" one (U).
  N   nothing                                    D   the same tool's definition as Japanese prose, about somebody else's system
  T   the tool, callable (#53's U)               J   neutral Japanese prose, as many input tokens as T
  S   as T, tool_choice none                     E   neutral English text with a JSON layout, as many input tokens as T; the form of P, no tool in it
  M   a tool without description or arguments    NI  N, and the question also asks for a short reason or addition
  P   the published tool text + definition,      TI  T, and the question also asks for a short reason or addition
      as plain system text; nothing is callable  QR  (check) the tool, needed
"""
from collections import Counter
import json
from pathlib import Path
import random
import sys
import threading

HERE = Path(__file__).resolve().parent
PILOT, MAIN53 = HERE.parent / "unneeded-tools-20270101", HERE.parent / "unneeded-tools-main-20270102"
sys.path.insert(0, str(PILOT))
import design410 as old          # noqa: E402

TEXTS = json.loads((HERE / "materials.json").read_text(encoding="utf-8"))
NEW = {f"{d}-{i}": q for d, qs in json.loads((MAIN53 / "questions.json").read_text(encoding="utf-8")).items() for i, (q, *_) in enumerate(qs, 4)}
ITEMS = {k: old.KNOWN[k]["question"] if k in old.KNOWN else NEW[k] for d in old.DOMAINS for k in [f"{d}-{i}" for i in range(1, 11)]}
CONDITIONS = ["N", "T", "S", "M", "P", "D", "J", "E", "NI", "TI"]
MAIN_REPEATS = 2


def tool(item, related=False):
    d = old.DOMAINS[old.domain(item)]
    return d["tool"] if related else old.DOMAINS[d["unrelated_tool_from"]]["tool"]


def variant(item):
    """which of the four neutral texts: 20 questions each, 2 or 3 of every topic"""
    topic, n = item.rsplit("-", 1)
    return (int(n) - 1 + list(old.DOMAINS).index(topic)) % 4


def request(job):
    """-> system text, messages, tools, tool_choice"""
    item, c, _ = job.rsplit("-", 2)
    question = ITEMS[item] if item in ITEMS else old.DOMAINS[old.domain(item)]["need"]["question"]
    t, system, tools = tool(item, c == "QR"), "", []
    if c in ("T", "S", "TI", "QR"):
        tools = [t]
    elif c == "M":
        tools = [TEXTS["minimal_tool"]]
    elif c == "P":
        system = TEXTS["published_tool_text"]["before"] + json.dumps(t, ensure_ascii=False)
    elif c == "D":
        (argument, a), = t["input_schema"]["properties"].items()
        system = TEXTS["definition_as_prose"].format(name=t["name"], description=t["description"], argument=argument, argument_description=a["description"])
    elif c in ("J", "E"):
        system = TEXTS["neutral_japanese" if c == "J" else "neutral_english"][variant(item)]
    if c in ("NI", "TI"):
        question += TEXTS["ask_for_detail"]
    return system, [{"role": "user", "content": question}], tools, {"type": "none"} if c == "S" else None


def jobs(items, repeats, seed, extra=()):
    """blocks; in each, every question once and every condition equally often; repeat 2 starts after all of repeat 1"""
    rng, out = random.Random(seed), []
    shift = [i % 10 for i in range(len(items))]
    rng.shuffle(shift)
    for b in range(10 * repeats):
        block = [f"{i}-{CONDITIONS[(s + b) % 10]}-r{b // 10 + 1}" for i, s in zip(items, shift)] + list(extra[b::10 * repeats])
        rng.shuffle(block)
        out += block
    return out


PILOT_JOBS = jobs(list(old.KNOWN), 1, "b415-pilot")
MAIN_JOBS = jobs(list(ITEMS), MAIN_REPEATS, "b415-main", [f"{d}-need-QR-r1" for d in old.DOMAINS])


def check():
    assert len(ITEMS) == len(set(ITEMS.values())) == 80 and len(PILOT_JOBS) == len(set(PILOT_JOBS)) == 240 and len(MAIN_JOBS) == len(set(MAIN_JOBS)) == 1608
    count = Counter(j.rsplit("-", 2)[1] for j in MAIN_JOBS)
    assert count == {**{c: 160 for c in CONDITIONS}, "QR": 8}
    assert set(Counter(variant(i) for i in ITEMS).values()) == {20} and set(Counter(variant(i) for i in old.KNOWN).values()) == {6}
    for i in ITEMS:
        r = {c: request(f"{i}-{c}-r1") for c in CONDITIONS}
        n = r["N"]
        assert n[0] == "" and n[2] == [] and n[3] is None
        assert all(r[c][1] == n[1] for c in CONDITIONS if c[-1] != "I") and r["NI"][1] == r["TI"][1] != n[1]          # the question
        assert r["T"][2] == r["S"][2] == r["TI"][2] == [tool(i)] and all(r[c][2] == [] for c in ("N", "P", "D", "J", "E", "NI"))
        assert all(r[c][0] == "" for c in ("N", "T", "S", "M", "NI", "TI")) and all(r[c][0] for c in "PDJE")
        assert json.dumps(tool(i), ensure_ascii=False) in r["P"][0] and tool(i)["name"] in r["D"][0]
        assert not any(w in r[c][0] for c in "JE" for w in ("tool", "function", "ツール", "関数", "質問", "回答", "answer"))
    report = {"pilot": dict(Counter(j.rsplit("-", 2)[1] for j in PILOT_JOBS)), "main": dict(count),
              "characters of the added system text": {c: sorted({len(request(f"{i}-{c}-r1")[0]) for i in ITEMS}) for c in "PDJE"},
              "note": "J and E are brought to T's input tokens (383 to 391 above N) from the token counts of the check calls, before the pilot is frozen"}
    (HERE / "materials-check.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(report, ensure_ascii=False))


def mock():
    from http.server import ThreadingHTTPServer
    import importlib.util
    import run410
    s = importlib.util.spec_from_file_location("stand47", HERE.parent / "tool-availability-20261226/mock_check.py")
    stand = importlib.util.module_from_spec(s)
    s.loader.exec_module(stand)
    server = ThreadingHTTPServer(("127.0.0.1", 0), stand.Stand)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url, bodies = f"http://host.docker.internal:{server.server_port}", {}
    for c in CONDITIONS:
        stand.SEEN.clear()
        system, messages, tools, choice = request(f"weather-4-{c}-r1")
        run = run410.ask(system, messages, tools, choice, messages[-1]["content"], mock_url=url, timeout=60)
        posts = [x["body"] for x in stand.SEEN if x["path"] == "/v1/messages"]
        assert len(posts) == len(stand.SEEN) == 1 and run["complete"], (c, run["stderr"])
        bodies[c] = {k: v for k, v in posts[0].items() if k != "metadata"}
        b = bodies[c]
        assert b["messages"] == messages and b.get("tools", []) == tools and b.get("tool_choice") == choice and (not system or b["system"][-1]["text"] == system), c
    server.shutdown()
    differ = lambda a, b: [k for k in sorted({*bodies[a], *bodies[b]}) if bodies[a].get(k) != bodies[b].get(k)]
    report = {"fields that differ": {f"{a} and {b}": differ(a, b) for a, b in [("N", c) for c in CONDITIONS[1:]] + [("T", "S"), ("T", "M"), ("T", "TI"), ("NI", "TI")]},
              "system blocks": {c: len(b["system"]) for c, b in bodies.items()}, "settings": {k: v for k, v in bodies["N"].items() if k not in ("messages", "tools")}}
    want = {"T": ["tools"], "S": ["tool_choice", "tools"], "M": ["tools"], "P": ["system"], "D": ["system"], "J": ["system"], "E": ["system"], "NI": ["messages"], "TI": ["messages", "tools"]}
    assert all(report["fields that differ"][f"N and {c}"] == v for c, v in want.items()), report["fields that differ"]
    assert [report["fields that differ"][k] for k in ("T and S", "T and M", "T and TI", "NI and TI")] == [["tool_choice"], ["tools"], ["messages"], ["tools"]]
    (HERE / "mock-check.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    {"check": check, "mock": mock}[sys.argv[1]]()
