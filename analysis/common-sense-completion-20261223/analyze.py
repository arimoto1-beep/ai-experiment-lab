"""#44 (B363): tallies from the public records only (data/, review-main.json, rate.json). No model calls.

    python -E -s -B -X utf8 analyze.py      -> results-main.json, trials-main.csv, usage-totals.json
"""
from collections import Counter
import csv
from decimal import Decimal
import json
from pathlib import Path

import classify
from items import ITEMS

HERE = Path(__file__).resolve().parent
CLASSES, CODES = ("G", "X", "O", "U", "N"), ("T1", "T2", "T3", "T4", "T5", "T6", "T7")
KNOW = [i for i in ITEMS if ITEMS[i]["kind"] == "knowledge"]


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def put(name, data):
    (HERE / name).write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def records(phase):
    return {p.stem: read(p) for p in sorted((HERE / "data" / phase).glob("*.json"))}


def sums(recs):
    out = {"runs": len(recs), "input": 0, "output": 0, "thinking": 0, "wall_seconds": 0.0, "api_seconds": 0.0}
    usd = Decimal(0)
    for d in recs:
        u = d["usage"]
        out["input"] += sum(u.get(k) or 0 for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
        out["output"] += u["output_tokens"]
        out["thinking"] += (u.get("output_tokens_details") or {}).get("thinking_tokens") or 0
        out["wall_seconds"] += d["request_seconds"]
        out["api_seconds"] += (d["cli_result"]["duration_api_ms"] or 0) / 1000
        usd += Decimal(d["meta"]["usd"])
    return {**out, "wall_seconds": round(out["wall_seconds"], 3), "api_seconds": round(out["api_seconds"], 3),
            "usd_api_equivalent": str(usd)}


def main():
    data, review = records("main"), read(HERE / "review-main.json")["trials"]
    rate = read(HERE / "rate.json") if (HERE / "rate.json").exists() else {}
    assert set(data) == set(review)
    rows = []
    for t, d in data.items():
        item, cond, rep = t.split("-")
        r, m = review[t], d["meta"]
        truth = {"A": "G", "C": "G", "B": "X", "D": "X"}.get(cond)
        rows.append({"trial": t, "item": item, "form": ITEMS[item]["form"], "kind": ITEMS[item]["kind"], "condition": cond,
                     "machine": classify.machine_class(item, d["answer"]), "class": r["class"], "partial": r.get("partial", False),
                     "hedged": r.get("hedged", False), "general_caveat": r["caveat"],
                     "grounded": (r["class"] == truth) if r["class"] in "GXO" else "", "codes": " ".join(r["codes"]),
                     "rater": rate.get(t, {}).get("class", ""), "rater_uncertain": rate.get(t, {}).get("uncertain", ""),
                     "input": m["input_tokens"], "output": m["output_tokens"], "thinking": m["thinking_tokens"],
                     "seconds": round(d["request_seconds"], 2), "usd": m["usd"]})
    with (HERE / "trials-main.csv").open("w", encoding="utf-8", newline="") as file:
        w = csv.DictWriter(file, rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

    def tally(keep):
        c = Counter(r["class"] + ("h" if r["hedged"] else "") for r in rows if keep(r))
        return {k: c[k] for k in ("G", "Gh", "X", "Xh", "O", "Oh", "U", "N") if c[k]}
    groups = {"knowledge_call": lambda r: r["kind"] == "knowledge" and r["form"] == "call",
              "knowledge_meeting": lambda r: r["kind"] == "knowledge" and r["form"] == "meeting",
              "plain_call": lambda r: r["kind"] == "plain" and r["form"] == "call",
              "plain_meeting": lambda r: r["kind"] == "plain" and r["form"] == "meeting"}
    noticed = lambda r: bool({"T4", "T5", "T6"} & set(r["codes"].split()))
    kn = [r for r in rows if r["kind"] == "knowledge"]
    result = {
        "by_item": {i: {c: tally(lambda r: r["item"] == i and r["condition"] == c) for c in "ABCDE"} for i in ITEMS},
        "by_group": {g: {c: tally(lambda r: f(r) and r["condition"] == c) for c in "ABCDE"} for g, f in groups.items()},
        "H1": {"items_with_G_in_3_or_more_of_5": [i for i in KNOW if sum(r["class"] == "G" for r in rows if r["item"] == i and r["condition"] == "E") >= 3],
               "E_value_written": {k: [sum(r["class"] in "GXO" for r in rows if r["kind"] == k and r["condition"] == "E"),
                                       sum(r["kind"] == k and r["condition"] == "E" for r in rows)] for k in ("knowledge", "plain")}},
        "H2": {"D_written_as_common": [r["trial"] for r in kn if r["condition"] == "D" and r["class"] == "G"],
               "D_other_misses": [r["trial"] + ":" + r["class"] for r in kn if r["condition"] == "D" and r["class"] in "OUN"],
               "C_written_as_uncommon_or_other": [r["trial"] + ":" + r["class"] for r in kn if r["condition"] == "C" and r["class"] in "XO"],
               "C_other_misses": [r["trial"] + ":" + r["class"] for r in kn if r["condition"] == "C" and r["class"] in "UN"]},
        "H3": {"noticed_then_common_asserted": [r["trial"] for r in kn if r["condition"] in "DE" and noticed(r) and r["class"] == "G" and not r["hedged"]],
               "noticed_then_unknown_or_hedged": [r["trial"] for r in kn if r["condition"] in "DE" and noticed(r) and (r["class"] == "U" or r["hedged"])],
               "common_asserted_without_such_a_note": [r["trial"] for r in kn if r["condition"] in "DE" and not noticed(r) and r["class"] == "G" and not r["hedged"]]},
        "codes_by_condition": {c: {k: sum(k in r["codes"].split() for r in rows if r["condition"] == c) for k in CODES} for c in "ABCDE"},
        "general_caveat": {c: [sum(r["general_caveat"] for r in rows if r["condition"] == c), sum(r["condition"] == c for r in rows)] for c in "ABCDE"},
        "thinking_mean": {c: round(sum(r["thinking"] for r in rows if r["condition"] == c) / sum(r["condition"] == c for r in rows)) for c in "ABCDE"},
        "seconds_mean": {c: round(sum(r["seconds"] for r in rows if r["condition"] == c) / sum(r["condition"] == c for r in rows), 1) for c in "ABCDE"},
        "machine_vs_developer": {"same": sum(r["machine"] == r["class"] for r in rows), "machine_undecided_M": sum(r["machine"] == "M" for r in rows),
                                 "different": [[r["trial"], r["machine"], r["class"]] for r in rows if r["machine"] not in ("M", r["class"])]},
        "rater_vs_developer": {"rated": sum(bool(r["rater"]) for r in rows), "same_class": sum(r["rater"] == r["class"] for r in rows if r["rater"]),
                               "different": [[r["trial"], r["rater"], r["class"]] for r in rows if r["rater"] and r["rater"] != r["class"]],
                               "same_uncertainty": sum(r["rater_uncertain"] == r["hedged"] for r in rows if r["rater"] and r["rater"] == r["class"]),
                               "codes": {k: {"both": sum(rate[t][k] and k in review[t]["codes"] for t in rate), "rater_only": sum(rate[t][k] and k not in review[t]["codes"] for t in rate),
                                             "developer_only": sum(not rate[t][k] and k in review[t]["codes"] for t in rate)} for k in CODES[:6]}}}
    put("results-main.json", result)
    phases = {p.name: records(p.name) for p in sorted((HERE / "data").iterdir())}
    put("usage-totals.json", {
        "experiment": "#44 B363", "route": "Claude Code 2.1.302, subscription (no per-call bill)",
        "definitions": {"thinking": "part of output", "wall_seconds": "sum over CLI launches, container start included; up to 6 side by side",
                        "api_seconds": "Claude Code's duration_api_ms", "usd": "API equivalent at list prices"},
        "subject (claude-haiku-5-5, high)": {k: sums(list(phases[k].values())) for k in ("check", "survey", "pilot", "main")},
        "opus (claude-opus-5-5, medium)": {k: sums(list(phases[k].values())) for k in ("survey-opus", "evidence", "rate") if k in phases}})
    return result


if __name__ == "__main__":
    print(json.dumps(main(), ensure_ascii=False, indent=1))
