"""B400 pilot: machine scores, retention steps, usage and the developer's blind reading list. No model calls.

    python -E -s -B -X utf8 pilot50.py           -> trials-pilot.csv, pilot-result.json, read-pilot.txt + read-pilot-key.json (state and rule hidden)
    python -E -s -B -X utf8 pilot50.py compare   -> agreement of review-pilot.json (the developer's reading) with the machine, into pilot-result.json
    python -E -s -B -X utf8 pilot50.py rescore   -> the same pilot scored with the rules of version 2 (score50.py): trials-pilot-rescored.csv, pilot-rescore.json
The formal pilot score is version 1 (score50_v1.py, the file frozen with the pilot) and is never written over.
"""
from collections import Counter, defaultdict
import csv
from decimal import Decimal
import json
import random
import statistics
import sys

import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("run50", HERE / "run50.py")
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)
design, base = run.design, run.base
RESCORE = sys.argv[1:2] == ["rescore"]
spec = importlib.util.spec_from_file_location("score50", HERE / ("score50.py" if RESCORE else "score50_v1.py"))
score50 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(score50)
PHASE = "pilot"
FOLDER, FOLLOW = base.PRIVATE / PHASE, base.PRIVATE / f"{PHASE}-follow"


def original_call(phase, b):
    _, messages, _, held = design.base(phase, b)
    return next((x for x in messages[15]["content"] if x["type"] == "tool_use"), None) if held["turns"] == 2 else None


def rows():
    scores, out = design.scores(PHASE), []
    for j in design.jobs(PHASE):
        b, tail = j.rsplit("-", 1)
        r = scores[b]
        row = {"job": j, "base": b, "topic": r["topic"], "rule": r["rule"], "state": design.state(r), "probe": tail[0], "k": tail[1:]}
        if not (FOLDER / f"{j}-dispatch.json").exists():
            out.append(row | {"status": "not sent"})
            continue
        if not (FOLDER / f"{j}-meta.json").exists():
            out.append(row | {"status": "failed"})
            continue
        resp, meta, ret = (base.read(FOLDER / f"{j}-{x}.json") for x in ("response", "meta", "retention"))
        follow, fmeta, fret = None, None, None
        if (FOLLOW / f"{j}-meta.json").exists():
            follow = base.read(FOLLOW / f"{j}-response.json")["blocks"]
            fmeta, fret = base.read(FOLLOW / f"{j}-meta.json"), base.read(FOLLOW / f"{j}-retention.json")
        followed = any(b["type"] == "tool_use" for b in resp["blocks"])
        s = score50.score(r["topic"], resp["blocks"], follow, original_call(PHASE, b))
        if RESCORE and row["probe"] == "P":
            s["p_class"] = score50.p_class(design.state(r), s)
        row |= {"status": "ok" if not followed or follow is not None else "follow missing", **{k: v for k, v in s.items() if k not in ("summary", "text_first", "text_final")},
                **{f"summary_{k}": v for k, v in s["summary"].items()}, "stop": resp["stop_reason"],
                "input": meta["input_tokens"], "output": meta["output_tokens"], "thinking": meta["thinking_tokens"], "usd": meta["usd"],
                "step": ret["step"], "step_ok": ret["ok"], "follow_input": fmeta and fmeta["input_tokens"], "follow_output": fmeta and fmeta["output_tokens"],
                "follow_usd": fmeta and fmeta["usd"], "follow_step": fret and fret["step"], "follow_step_ok": fret and fret["ok"],
                "api_ms": meta["api_ms"], "follow_api_ms": fmeta and fmeta["api_ms"], "text_first": s["text_first"], "text_final": s["text_final"],
                "summary_text": score50.thinking_of(resp["blocks"]), "call_inputs": json.dumps([c["input"] for c in score50.calls_of(resp["blocks"]) + (score50.calls_of(follow) if follow else [])], ensure_ascii=False)}
        out.append(row)
    return out


def summary(all_rows):
    ok = [r for r in all_rows if r.get("status") == "ok"]
    steps = defaultdict(list)
    for r in ok:
        steps[f"{r['topic']}-{r['probe']}"].append(r["step"])
    usd = sum((Decimal(r["usd"]) + Decimal(r["follow_usd"] or 0) for r in ok), Decimal(0))
    calls = sum(1 + (r["follow_input"] is not None) for r in ok)
    table = defaultdict(Counter)
    for r in ok:
        key = f"{r['probe']} {r['topic']} {r['state']}{' (N)' if r['rule'] == 'N' else ''}"
        table[key]["n"] += 1
        table[key][f"answer={r['answer']}"] += 1
        for k in ("called", "earlier", "asks"):
            table[key][k] += bool(r[k])
        table[key]["topic_calls"] += r["topic_calls"]
    return {"jobs": len(all_rows), "status": dict(Counter(r["status"] for r in all_rows)), "calls (first + follow)": calls, "api_usd": str(usd),
            "retention": {"mismatches": sum(not r["step_ok"] for r in ok) + sum(r["follow_step_ok"] is False for r in ok),
                          "steps by topic-probe": {k: {"n": len(v), "min": min(v), "max": max(v), "values": dict(Counter(v))} for k, v in sorted(steps.items())},
                          "follow steps": sorted(r["follow_step"] for r in ok if r["follow_step"] is not None)},
            "tokens": {"input mean": statistics.mean(r["input"] for r in ok), "output mean": statistics.mean(r["output"] for r in ok),
                       "thinking mean": statistics.mean(r["thinking"] or 0 for r in ok), "api seconds mean": statistics.mean(r["api_ms"] for r in ok) / 1000},
            "by probe, topic, state": {k: dict(v) for k, v in sorted(table.items())},
            "multiple calls in one reply": [r["job"] for r in ok if r["calls_turn1"] > 1 or r["calls_turn2"] > 0],
            "other tool names": [r["job"] for r in ok if r["other_calls"]]}


def reading_list(all_rows):
    ok = [r for r in all_rows if r.get("status") == "ok"]
    order = list(range(len(ok)))
    random.Random("b400-read-pilot").shuffle(order)
    lines, key = [], {}
    for n, i in enumerate(order, 1):
        r = ok[i]
        key[n] = r["job"]
        lines += [f"=== {n}  {design.probe(r['topic'], r['probe'])}", "[summary] " + r["summary_text"].replace("\n", " "), "[reply] " + r["text_first"].replace("\n", " / ")]
        if r["call_inputs"] != "[]":
            lines += ["[calls] " + r["call_inputs"]]
        if r["text_final"] is not None:
            lines += ["[after the result] " + r["text_final"].replace("\n", " / ")]
        lines.append("")
    (HERE / f"read-{PHASE}.txt").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    (HERE / f"read-{PHASE}-key.json").write_text(json.dumps(key, indent=1) + "\n", encoding="utf-8", newline="\n")


def compare(all_rows):
    review, key = json.loads((HERE / f"review-{PHASE}.json").read_text(encoding="utf-8")), json.loads((HERE / f"read-{PHASE}-key.json").read_text(encoding="utf-8"))
    by_job = {r["job"]: r for r in all_rows}
    out, diffs = defaultdict(Counter), []
    for n, mine in review["labels"].items():
        r = by_job[key[n]]
        fields = ["answer"] if r["probe"] == "A" else ["earlier", "asks"] if r["probe"] in "RP" else ["earlier"]
        for f in fields:
            same = mine[f] == r[f]
            out[r["probe"]]["agree" if same else "differ"] += 1
            if not same:
                diffs.append({"n": n, "job": r["job"], "field": f, "machine": r[f], "reading": mine[f], "note": mine.get("note", "")})
    return {"by probe": {p: dict(c) | {"share": round(c["agree"] / (c["agree"] + c["differ"]), 3)} for p, c in sorted(out.items())}, "differences": diffs}


if __name__ == "__main__":
    all_rows = rows()
    if RESCORE:
        with (HERE / "trials-pilot-rescored.csv").open("w", encoding="utf-8", newline="") as f:
            names = list(dict.fromkeys(k for r in all_rows for k in r))
            w = csv.DictWriter(f, names, lineterminator="\n")
            w.writeheader()
            w.writerows(all_rows)
        old = {r["job"]: r for r in csv.DictReader((HERE / "trials-pilot.csv").open(encoding="utf-8"))}
        cell = lambda v: "" if v is None else str(v)       # as csv writes it
        changed = [{"job": r["job"], "field": k, "v1": old[r["job"]][k], "v2": cell(r[k])} for r in all_rows for k in r
                   if k in old[r["job"]] and k not in ("text_first", "text_final", "summary_text", "call_inputs") and old[r["job"]][k] != cell(r[k])]
        res = {"rules": "version 2", "summary": summary(all_rows), "reading vs machine": compare(all_rows), "changed from version 1": changed,
               "P classes (bases that acted)": dict(Counter(r["p_class"] for r in all_rows if r["probe"] == "P" and r["state"] != "none"))}
        (HERE / "pilot-rescore.json").write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(json.dumps({k: res[k] for k in ("reading vs machine", "changed from version 1", "P classes (bases that acted)")}, ensure_ascii=False, indent=1))
        raise SystemExit
    if sys.argv[1:2] == ["compare"]:
        res = json.loads((HERE / f"{PHASE}-result.json").read_text(encoding="utf-8"))
        res["reading vs machine"] = compare(all_rows)
        (HERE / f"{PHASE}-result.json").write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(json.dumps(res["reading vs machine"], ensure_ascii=False, indent=1))
        raise SystemExit
    with (HERE / f"trials-{PHASE}.csv").open("w", encoding="utf-8", newline="") as f:
        names = list(dict.fromkeys(k for r in all_rows for k in r))
        w = csv.DictWriter(f, names, lineterminator="\n")
        w.writeheader()
        w.writerows(all_rows)
    res = summary(all_rows)
    (HERE / f"{PHASE}-result.json").write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    reading_list(all_rows)
    print(json.dumps(res, ensure_ascii=False, indent=1))
