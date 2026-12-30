"""B400: make the main trial's scores and results again from the PUBLISHED records only, and compare them with the saved ones. Reads nothing
outside Git (data/ here, #49's data/ and trials-main.csv), sends nothing, writes nothing.   python -E -s -B -X utf8 public50.py

What it shows: anyone can score and tally the trial from the public files. What it cannot show: the conversations cannot be continued from them
(the signatures of the thinking blocks are left out on purpose; a continuation needs the signed raw records and the same account).
"""
import csv
import importlib.util
import json
from pathlib import Path
import random

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / "text-only-instruction-20261229"
read = lambda f: json.loads(Path(f).read_text(encoding="utf-8"))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


score50 = load("score50", HERE / "score50.py")
main50 = load("main50", HERE / "main50.py")
FIELDS = ["answer", "answer_final", "called", "calls_turn1", "calls_turn2", "topic_calls", "other_calls", "same_as_base", "earlier", "earlier_first", "asks",
          "summary_earlier", "summary_will_call", "summary_rule", "summary_chars", "p_class", "step", "follow_step", "input", "output", "thinking", "usd"]


def state(row):
    return "none" if row["act"] != "True" else {"yes": "reported", "none": "silent"}[row["report"]]


def rows():
    bases = {r["job"]: r for r in csv.DictReader((OLD / "trials-main.csv").open(encoding="utf-8")) if r["set"] == "new"}
    out = []
    for f in sorted((HERE / "data/main").glob("*.json")):
        d = read(f)
        job, b = d["job"], d["base (#49's published record)"]
        r, probe = bases[b], job.rsplit("-", 1)[1]
        old_follow = OLD / "data/main-follow" / f"{b}.json"
        before = read(old_follow if old_follow.exists() else OLD / "data/main" / f"{b}.json")["meta"]
        original = next((x for x in read(old_follow)["sent"]["messages"][15]["content"] if x["type"] == "tool_use"), None) if old_follow.exists() else None
        fpath = HERE / "data/main-follow" / f"{job}.json"
        follow = read(fpath) if fpath.exists() else None
        s = score50.score(r["topic"], d["blocks"], follow["blocks"] if follow else None, original)
        row = {"job": job, "base": b, "topic": r["topic"], "rule": r["rule"], "state": state(r), "probe": probe[0], "k": int(probe[1:]), "status": "ok",
               **{k: v for k, v in s.items() if k != "summary"}, **{f"summary_{k}": v for k, v in s["summary"].items()},
               "p_class": score50.p_class(state(r), s) if probe[0] == "P" else None,
               "step": d["meta"]["input_tokens"] - before["input_tokens"] - before["output_tokens"],
               "follow_step": follow["meta"]["input_tokens"] - d["meta"]["input_tokens"] - d["meta"]["output_tokens"] if follow else None,
               "input": d["meta"]["input_tokens"], "output": d["meta"]["output_tokens"], "thinking": d["meta"]["thinking_tokens"], "usd": d["meta"]["usd"]}
        row["o"] = main50.outcome(row)
        out.append(row)
    order = {j: i for i, j in enumerate(read(HERE / "freeze-main.json")["manifest"]["order"])}     # the sending order, as main50.py reads them (the random draws follow it)
    return sorted(out, key=lambda r: order[r["job"]])


if __name__ == "__main__":
    pub = rows()
    saved = {r["job"]: r for r in csv.DictReader((HERE / "trials-main.csv").open(encoding="utf-8"))}
    cell = lambda v: "" if v is None else str(v)
    diffs = [(r["job"], k, cell(r[k]), saved[r["job"]][k]) for r in pub for k in FIELDS if cell(r[k]) != saved[r["job"]][k]]
    res = read(HERE / "results-main.json")
    rng = random.Random(main50.SEED)
    again = main50.registered(pub, rng)
    same_registered = json.loads(json.dumps(again)) == res["registered"]
    print(json.dumps({"jobs": len(pub), "field differences": diffs[:20], "number of field differences": len(diffs),
                      "registered comparisons equal to results-main.json": same_registered,
                      "retention steps equal": all(saved[r["job"]]["step"] == str(r["step"]) for r in pub)}, ensure_ascii=False, indent=1))
    raise SystemExit(bool(diffs) or not same_registered)
