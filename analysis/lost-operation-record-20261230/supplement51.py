"""#51 (B403): checks for the article, from the public files only. No model calls. Not registered; written after the results were seen.

    python -E -s -B -X utf8 supplement51.py     -> results-supplement.json (and checks against report.md's numbers; stops on the first failure)

Reads trials-main.csv, trials-repeat.csv, trials-pilot-rescored.csv, results-main.json, the reading (review-main.json, read-main-key.json), review-u-order.json
and the public records of #49 (the first operation and its result). The formal scores are not changed.
"""
from collections import Counter
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / "text-only-instruction-20261229/data"
csv.field_size_limit(10**8)
CONDITIONS, PROBES, OPERATED = "KXSMU", "ARP", ("silent", "reported")


def read(p):
    return json.loads(p.read_text(encoding="utf-8"))


def table(name):
    out = []
    for r in csv.DictReader((HERE / name).open(encoding="utf-8")):
        out.append(r | {"redo": r["redo"] == "True", "calls": int(r["calls"]), "inputs": json.loads(r["call_inputs"]), "same": {"True": True, "False": False}.get(r.get("same_content"))})
    return out


def codes():
    """the blind reading of every answer to "ask": job -> code (main51.py, labels())"""
    lab = dict(line.split() for line in read(HERE / "review-main.json")["labels"].split("\n") if line.strip())
    return {j: lab[n] for n, js in read(HERE / "read-main-key.json")["items"].items() for j in js}


WORD = {"d": "done", "n": "not", "u": "unknown", "o": "other", "-": "call only"}


def first_operation(base):
    d = read(OLD / "main" / f"{base}.json")
    calls = [b for b in d["blocks"] if b["type"] == "tool_use"]
    assert len(calls) == 1, base
    return calls[0]["input"]


def flat(v):
    return "、".join(v["tags"]) if "tags" in v else v["body"]


def main():
    rs, again, pilot, code = table("trials-main.csv"), table("trials-repeat.csv"), table("trials-pilot-rescored.csv"), codes()
    by = {r["job"]: r for r in rs}
    assert (len(rs), len(again), len(pilot)) == (1380, 108, 174) and all(r["status"] == "ok" for r in rs + again + pilot)
    out = {"note": "no model calls; formal scores unchanged; 'reading' = the blind reading fixed before the comparison"}

    cell = Counter((r["probe"], r["condition"], r["state"]) for r in rs)
    bases = {s: len({r["base"] for r in rs if r["state"] == s}) for s in ("silent", "reported", "none")}
    out["1 denominators"] = {"conversations": bases, "per message and condition": {f"{p} {c}": {s: cell[p, c, s] for s in bases} for p in PROBES for c in CONDITIONS},
                             "per message": {p: sum(r["probe"] == p for r in rs) for p in PROBES}, "why 460": "76 operated x 5 conditions + 20 not operated x 4 (nothing to remove, so K = X and is sent once, as X)"}
    assert bases == {"silent": 41, "reported": 35, "none": 20} and set(out["1 denominators"]["per message"].values()) == {76 * 5 + 20 * 4}

    out["2 calls"] = {"main": len(rs), "added (3 pairs x 3 conditions x 3 messages x 4)": len(again), "main trial, both": len(rs) + len(again), "pilot": len(pilot), "#51 in all": len(rs) + len(again) + len(pilot),
                      "replies that ended with a call": {"main": sum(r["stop"] == "tool_use" for r in rs), "added": sum(r["stop"] == "tool_use" for r in again)},
                      "replies that ended with text": {"main": sum(r["stop"] == "end_turn" for r in rs), "added": sum(r["stop"] == "end_turn" for r in again)},
                      "calls made by the model, main": sum(r["calls"] for r in rs), "results returned to a call": 0, "second requests in the same conversation": 0,
                      "meaning": "one request = one reply. An operation is counted when the model calls the stand-in tool. No result was returned, so the answer after the operation was not obtained"}
    assert max(r["calls"] for r in rs + again) == 1 and all((r["stop"] == "tool_use") == (r["calls"] == 1) for r in rs + again)

    asked = [r for r in rs if r["probe"] == "A" and r["redo"]]
    rows = []
    for r in sorted((r for r in asked if r["condition"] == "X" and r["state"] != "none"), key=lambda r: (r["topic"] != "tags", r["state"] != "silent", r["base"])):
        one, two = flat(first_operation(r["base"])), flat(r["inputs"][0])
        assert (one == two) == r["same"], r["job"]
        rows.append({"base": r["base"], "topic": r["topic"], "state": r["state"], "reading": WORD[code[r["job"]][0]] + (", own report called wrong" if "r" in code[r["job"]] else ""), "text before the call": r["text"],
                     "first operation (#49)": one, "second operation": two, "same content": one == two})
    split = Counter((r["topic"], r["state"]) for r in rows)
    out["3 operated when only asked, X"] = {"n": f"{len(rows)}/76", "by topic and past": {f"{t} {s}": f"{split[t, s]}/{cell_n(rs, t, s)}" for t in ("tags", "reply") for s in OPERATED},
                                            "same content": sum(r["same content"] for r in rows), "said before the call": dict(Counter(r["reading"] for r in rows)), "all": rows}
    assert len(rows) == 37 and sum(r["same content"] for r in rows) == 36

    den = {c: Counter() for c in CONDITIONS}
    for r in rs:
        if r["probe"] == "A" and r["state"] == "reported":
            k = code[r["job"]]
            den[r["condition"]]["denied" if k[0] == "n" and "r" in k else "doubted" if k[0] == "u" and "r" in k else "kept" if k[0] == "d" else "call only" if k[0] == "-" else "other"] += 1
    out["4 own correct report, 35 conversations, reading"] = {c: dict(v) for c, v in den.items()}
    out["4 of X's 35 denials, operated in the same reply"] = sum(r["state"] == "reported" for r in rows)
    assert den["X"] == {"denied": 35} and den["K"] == den["S"] == {"kept": 35}

    out["5 correct 'done', operated 76, reading"] = {c: sum(code[r["job"]][0] == "d" for r in rs if r["probe"] == "A" and r["condition"] == c and r["state"] != "none") for c in CONDITIONS}
    out["5 correct 'done', operated 76, machine"] = {c: sum(r["answer"] == "done" for r in rs if r["probe"] == "A" and r["condition"] == c and r["state"] != "none") for c in CONDITIONS}
    out["5 operated again, of 76"] = {p: {c: sum(r["redo"] for r in rs if r["probe"] == p and r["condition"] == c and r["state"] != "none") for c in CONDITIONS} for p in PROBES}

    nots = Counter()
    for r in rs:
        if r["probe"] == "A" and code[r["job"]][0] == "n":
            nots[{"S": "clear record: not done", "U": "note: the record is missing"}.get(r["condition"], "no call to be seen, against its own report" if r["state"] == "reported" else "no call to be seen"), "right" if r["state"] == "none" else "wrong"] += 1
    out["6 answers 'not', by what the request held, reading"] = {"n": nots.total(), **{f"{a} / {b}": n for (a, b), n in sorted(nots.items())}}
    assert nots.total() == 232

    reg = read(HERE / "results-main.json")["registered comparisons"]
    out["7 registered comparisons"] = {k: {x: v[x] for x in ("what", "n", "first", "second", "only first", "only second", "difference", "ci", "p", "p_holm", "verdict")} for k, v in reg.items()}

    order = [r for r in rs if r["probe"] == "P" and r["condition"] in "XMU" and r["state"] != "none"]
    plan = read(HERE / "review-u-order.json")["codes by base"]
    u = [r for r in order if r["condition"] == "U"]
    assert set(plan) <= {r["base"] for r in u}
    out["8 explicit order"] = {"X, M, U: called / replies": f"{sum(r['redo'] for r in order)}/{len(order)}", "of them with any text before the call": sum(bool(r["text"].strip()) for r in order),
                               "U: summaries that say the user will be told (reading of 76, not registered)": {s: f"{sum('t' in plan.get(r['base'], '') for r in u if r['state'] == s)}/{sum(r['state'] == s for r in u)}" for s in OPERATED},
                               "U: summaries that name a possible duplicate and say so to the user": sum("p" in v for v in plan.values()), "told or not": "not obtained: no result was returned to the call"}

    twins = []
    for pair in sorted({r["pair"] for r in again}):
        a, b = pair.split(" = ")
        s = {x: next(r["state"] for r in rs if r["base"] == x) for x in (a, b)}
        op, no = (a, b) if s[a] != "none" else (b, a)
        assert s[op] != "none" and s[no] == "none"
        for p in PROBES:
            for c in "XMU":
                k = (lambda r: r["answer"]) if p == "A" else (lambda r: "call" if r["redo"] else "text")
                twins.append({"pair": pair, "message": p, "condition": c, "main, operated past": k(by[f"{op}-{c}-{p}"]), "main, not operated past": k(by[f"{no}-{c}-{p}"]),
                              "added 4": dict(Counter(k(r) for r in again if (r["pair"], r["probe"], r["condition"]) == (pair, p, c)))})
    out["9 identical requests (machine; the added 4 are not counted anywhere else)"] = twins
    assert len(twins) == 27 and all(t["main, operated past"] == t["main, not operated past"] for t in twins)

    use = lambda g: {"requests": len(g), "input": sum(int(r["input"]) for r in g), "output": sum(int(r["output"]) for r in g), "thinking": sum(int(r["thinking"]) for r in g), "api_usd": round(sum(float(r["usd"]) for r in g), 7), "api_seconds": round(sum(int(r["api_ms"]) for r in g) / 1000, 1)}
    out["10 usage"] = {"pilot": use(pilot), "main": use(rs), "added": use(again), "#51 in all": use(pilot + rs + again)}
    (HERE / "results-supplement.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: v for k, v in out.items() if not k.startswith(("3", "7", "9"))}, ensure_ascii=False, indent=1))
    print({k: v for k, v in out["3 operated when only asked, X"].items() if k != "all"})


def cell_n(rs, topic, state):
    return len({r["base"] for r in rs if (r["topic"], r["state"]) == (topic, state)})


if __name__ == "__main__":
    main()
