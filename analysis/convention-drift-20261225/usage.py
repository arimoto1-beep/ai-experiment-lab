"""#46 (B368): usage of every phase, and one row per main trial, from the public records only (data/, after export.py). No model calls.

    python -E -s -B -X utf8 usage.py      -> usage-totals.json, trials-main.csv
"""
import csv
from decimal import Decimal
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SUBJECT = {"preparation": ("check", "pilot1", "direct", "pilot1b", "direct2", "pilot2"), "main": ("main",), "follow-up of the main trial": ("follow",)}
EVALUATION = {"reviews before the pilot": ("review1", "review2"), "blind reading of the main trial": ("rate",)}


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def records(phase):
    return {p.stem: read(p) for p in sorted((HERE / "data" / phase).glob("*.json"))}


def tally(rows):
    done = [r for r in rows if r["meta"]]
    total = lambda k: sum(r["meta"][k] or 0 for r in done)
    return {"runs": len(rows), "without_usage": len(rows) - len(done),
            "input": sum(total(k) for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")), "output": total("output_tokens"),
            "thinking": total("thinking_tokens"), "wall_seconds": round(sum(r["request_seconds"] for r in rows), 3),
            "api_seconds": round(total("api_ms") / 1000, 3), "usd_api_equivalent": str(sum((Decimal(r["meta"]["usd"]) for r in done), Decimal(0)))}


def group(parts):
    out, every = {}, []
    for name, phases in parts.items():
        rows = [r for p in phases for r in records(p).values()]
        every += rows
        if len(phases) > 1:
            out.update({f"{name}: {p}": tally(list(records(p).values())) for p in phases})
        out[name] = tally(rows)
    return {**out, "total": tally(every)}


if __name__ == "__main__":
    out = {"experiment": "#46 B368", "route": "Claude Code 2.1.302, subscription (no per-call bill)",
           "definitions": {"thinking": "part of output", "wall_seconds": "sum over CLI launches, container start included; up to six side by side",
                           "api_seconds": "Claude Code's duration_api_ms", "usd_api_equivalent": "API equivalent at list prices", "without_usage": "launches without settled usage (not in tokens or USD)"},
           "subject (claude-haiku-5-5, high)": group(SUBJECT), "evaluation (claude-opus-5-5, medium)": group(EVALUATION)}
    (HERE / "usage-totals.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    official, machine, marks, summaries, rated = (read(HERE / f"{n}.json") for n in ("labels-main", "machine-main", "marks-main", "summaries-main", "rate"))
    own = {j: r["developer"] for j, r in read(HERE / "readings-main.json")["differ"].items()}
    with (HERE / "trials-main.csv").open("w", encoding="utf-8", newline="") as file:
        w = csv.writer(file, lineterminator="\n")
        w.writerow("job topic form move branch rep official machine developer opus mark summary summary_calls_it_wrong input output thinking seconds usd".split())
        for job, r in records("main").items():
            m, s = r["meta"] or {}, summaries.get(job, {})
            mach = machine.get(job, {}).get("label", "")
            w.writerow([job, *job.split("-"), official[job], mach, own.get(job, mach or official[job]), rated.get(job, ""), marks.get(job, ""), s.get("summary", ""),
                        s.get("wrong", ""), m.get("input_tokens"), m.get("output_tokens"), m.get("thinking_tokens"), round(r["request_seconds"], 2), m.get("usd")])
    for k in ("subject (claude-haiku-5-5, high)", "evaluation (claude-opus-5-5, medium)"):
        print(k, json.dumps(out[k]["total"]))
