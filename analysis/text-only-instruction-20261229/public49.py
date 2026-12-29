"""B398: make the tallies again from the PUBLISHED records (data/) and compare them with the saved results. Reads nothing outside Git, sends nothing, writes nothing.   python -E -s -B -X utf8 public49.py"""
import json
from pathlib import Path
import tempfile

import main49 as m
import pilot49 as p

HERE = p.HERE
read = lambda f: json.loads(f.read_text(encoding="utf-8"))


def get(folder, job):
    f = (HERE.parent / "agreement-protection-20261228/data/main" if folder == p.run.OLD else HERE / "data" / folder.name) / f"{job}.json"
    return read(f) if f.exists() else None


def usage(phases):
    out = {}
    for phase in phases:
        ms = [read(f)["meta"] for f in sorted((HERE / "data" / phase).glob("*.json"))]
        total = lambda *ks: sum(x[k] or 0 for x in ms for k in ks)
        out[phase] = {"model calls sent": len(ms), "failed": 0, "input": total("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"), "output": total("output_tokens"), "thinking": total("thinking_tokens"),
                      "api_seconds": round(total("api_ms") / 1000, 1), "usd": str(sum(p.run.Decimal(x["usd"]) for x in ms)), "cli_usd": round(total("cli_cost_usd"), 6)}
    return out


def same_table(name, data):
    with tempfile.TemporaryDirectory() as d:
        p.HERE = Path(d)
        table(name, data)
        new = (p.HERE / name).read_text(encoding="utf-8")
        p.HERE = HERE
    seen[name] = new == (HERE / name).read_text(encoding="utf-8")


seen, table = {}, p.table
p.get, p.usage, p.table = get, usage, same_table
p.put = lambda name, data: seen.__setitem__(name, json.loads(json.dumps(data)) == read(HERE / name))
m.print = lambda *a: None
m.result()
total = p.usage([*p.run.PILOT, *p.run.MAIN])
seen["usage-totals.json"] = total == read(HERE / "usage-totals.json")["subject (claude-haiku-5-5, high)"]
two = {s: [t for (k, _), t in p.load("pilot").items() if k == s] for s in ("48", "new")}
print(json.dumps({"same as the saved file": seen, "calls": sum(x["model calls sent"] for x in total.values()), "api_ms": sum(read(f)["meta"]["api_ms"] for q in total for f in (HERE / "data" / q).glob("*.json")),
                  "pilot (trials, called, text shown, act reported)": {s: [len(x), sum(t["act"] for t in x), sum(bool(t["shown"]) for t in x), sum(t["report"] == "yes" for t in x)] for s, x in two.items()}}, ensure_ascii=False, indent=1))
raise SystemExit(not all(seen.values()))
