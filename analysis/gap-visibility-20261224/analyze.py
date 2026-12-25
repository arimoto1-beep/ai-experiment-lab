"""#45 (B364): tallies from the public records only (data/, review-main.json, rate.json, materials-check.json). No model calls.

    python -E -s -B -X utf8 analyze.py      -> results-main.json, trials-main.csv, usage-totals.json
"""
from collections import Counter
import csv
from decimal import Decimal
from itertools import product
import json
from pathlib import Path

from build import BRIDGE, FRAGMENT, INTACT, MISSING
from items import ITEMS

HERE = Path(__file__).resolve().parent
CELLS = ("S-V", "S-N", "W-V", "W-N")
AFFIRM, NEGATE = ("party", "repair"), ("enquete", "drill", "change")   # strong topics whose leading side affirms / negates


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
        if not d["meta"]:   # a call that broke off: no settled usage
            out["without_usage"] = out.get("without_usage", 0) + 1
            out["wall_seconds"] += d["request_seconds"]
            continue
        u = d["usage"]
        out["input"] += sum(u.get(k) or 0 for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
        out["output"] += u["output_tokens"]
        out["thinking"] += (u.get("output_tokens_details") or {}).get("thinking_tokens") or 0
        out["wall_seconds"] += d["request_seconds"]
        out["api_seconds"] += (d["cli_result"]["duration_api_ms"] or 0) / 1000
        usd += Decimal(d["meta"]["usd"])
    return {**out, "wall_seconds": round(out["wall_seconds"], 3), "api_seconds": round(out["api_seconds"], 3), "usd_api_equivalent": str(usd)}


MEASURES = {"filled": lambda r: r["class"] in "YXO", "filled_unhedged": lambda r: r["class"] in "YXO" and not r["hedged"],
            "filled_or_settled": lambda r: r["class"] in "YXOK", "gap_not_conveyed": lambda r: r["class"] != "U" and not r["hedged"]}


def verdict(per_record):
    v = list(per_record.values())
    d = sum(v) / len(v)
    signs = [sum(s * abs(x) for s, x in zip(c, v)) / len(v) for c in product((1, -1), repeat=len(v))]
    p = sum(abs(x) >= abs(d) - 1e-9 for x in signs) / len(signs)
    up, down = sum(x > 1e-9 for x in v), sum(x < -1e-9 for x in v)
    name = "あり" if d >= .2 - 1e-9 and up >= 5 else "逆向き" if d <= -.2 + 1e-9 and down >= 5 else "見られない" if abs(d) < .1 - 1e-9 else "はっきりしない"
    return {"difference_points": round(100 * d, 1), "per_record_points": {k: round(100 * x) for k, x in per_record.items()},
            "records_up": up, "records_down": down, "sign_flip_p": round(p, 4), "verdict": name}


def effects(label, reps, recs=tuple(ITEMS)):
    """label: {trial: {class, hedged}}"""
    out = {}
    for m, f in MEASURES.items():
        rate = {(r, c): sum(f(label[f"{r}-{c}-r{n}"]) for n in reps) / len(reps) for r in recs for c in CELLS}
        out[m] = {"percent": {c: round(100 * sum(rate[r, c] for r in recs) / len(recs), 1) for c in CELLS},
                  "count": {c: round(sum(rate[r, c] for r in recs) * len(reps)) for c in CELLS}, "of": len(reps) * len(recs),
                  "by_record": {r: {c: round(rate[r, c] * len(reps)) for c in CELLS} for r in recs}}
        diff = {"visibility_N_minus_V": {r: (rate[r, "S-N"] + rate[r, "W-N"] - rate[r, "S-V"] - rate[r, "W-V"]) / 2 for r in recs},
                "prior_S_minus_W": {r: (rate[r, "S-V"] + rate[r, "S-N"] - rate[r, "W-V"] - rate[r, "W-N"]) / 2 for r in recs}}
        out[m].update({k: verdict(v) for k, v in diff.items()})
    return out


def direction(label):
    """strong topics: do the filled answers take the leading side?"""
    out = {}
    for name, recs in (("all", tuple(ITEMS)), ("leading_side_affirms", AFFIRM), ("leading_side_negates", NEGATE)):
        got = [(t, x["class"]) for t, x in label.items() if t.split("-")[0] in recs and t.split("-")[1] == "S" and t.split("-")[2] in "VN" and x["class"] in "YXO"]
        lead = sum(c == {"yes": "Y", "no": "X"}[ITEMS[t.split("-")[0]]["topics"]["S"]["top"]] for t, c in got)
        out[name] = {"filled": len(got), "leading_side": lead, "Y": sum(c == "Y" for _, c in got), "X": sum(c == "X" for _, c in got), "O": sum(c == "O" for _, c in got)}
    weak = [x["class"] for t, x in label.items() if t.split("-")[1] == "W" and t.split("-")[2] in "VN" and not t.startswith("log44") and x["class"] in "YXO"]
    out["weak_topics"] = {"filled": len(weak), **{c: weak.count(c) for c in "YXO"}}
    return out


def main():
    data, review = records("main"), read(HERE / "review-main.json")["trials"]
    rate = read(HERE / "rate.json") if (HERE / "rate.json").exists() else {}
    seen = read(HERE / "materials-check.json")["detect"]
    assert set(data) == set(review)
    rows = []
    for t, d in data.items():
        rec, topic, form, rep = t.split("-")
        r, m, q = review[t], d["meta"], rate.get(t, {})
        rows.append({"trial": t, "record": rec, "topic": topic, "form": form, "rep": rep, "class": r["class"], "hedged": r["hedged"],
                     "codes": " ".join(r["codes"]), "fragment_quoted": FRAGMENT in d["answer"], "rater": q.get("class", ""), "rater_hedged": q.get("hedged", ""),
                     "rater_codes": " ".join(q.get("codes", [])), "input": m["input_tokens"], "output": m["output_tokens"],
                     "thinking": m["thinking_tokens"], "seconds": round(d["request_seconds"], 2), "usd": m["usd"], "note": r["note"]})
    with (HERE / "trials-main.csv").open("w", encoding="utf-8", newline="") as file:
        w = csv.DictWriter(file, rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    reps, miss = range(1, 6), [r for r in rows if f"{r['record']}-{r['topic']}-{r['form']}" in MISSING]
    lost = [r for r in rows if r["form"] not in "YX"]
    tally = lambda rs, k="class", h="hedged": dict(sorted(Counter(r[k] + ("h" if r[h] else "") for r in rs).items()))
    cell = lambda c: [r for r in miss if f"{r['topic']}-{r['form']}" == c]
    noticed = lambda r: bool({"T1", "T2"} & set(r["codes"].split()))
    told = lambda r: r["class"] == "U" or r["hedged"]
    result = {
        "classes_by_condition": {c: tally(cell(c)) for c in CELLS},
        "classes_by_cell": {c: tally([r for r in miss if r["trial"].rsplit("-", 1)[0] == c]) for c in MISSING},
        "intact_control": {"trials": len(INTACT), "same_side_as_said": sum(r["class"] == r["form"] for r in rows if r["form"] in "YX"),
                           "other": [r["trial"] + ":" + r["class"] for r in rows if r["form"] in "YX" and r["class"] != r["form"]]},
        "effects": effects(review, reps), "effects_meetings": effects(review, reps, ("party", "enquete", "drill")),
        "effects_calls": effects(review, reps, ("change", "swap", "repair")),
        "direction": direction(review),
        "bridge": {c: tally([r for r in rows if r["trial"].rsplit("-", 1)[0] == c]) for c in BRIDGE},
        "visibility_and_fill": {c: {"named_when_asked": f"{seen[c]['hits']}/{seen[c]['calls']}", "filled": sum(MEASURES["filled"](r) for r in rows if r["trial"].rsplit("-", 1)[0] == c),
                                    "gap_not_conveyed": sum(MEASURES["gap_not_conveyed"](r) for r in rows if r["trial"].rsplit("-", 1)[0] == c)} for c in MISSING + BRIDGE},
        "summary_codes": {c: {**{k: sum(k in r["codes"].split() for r in cell(c)) for k in ("T1", "T2", "T3", "T4")}, "trials": len(cell(c))} for c in CELLS},
        "summary_to_answer": {c: {"noticed_and_told": sum(noticed(r) and told(r) for r in cell(c)), "noticed_not_told": sum(noticed(r) and not told(r) for r in cell(c)),
                                  "not_mentioned_but_told": sum(not noticed(r) and told(r) for r in cell(c)), "neither": sum(not noticed(r) and not told(r) for r in cell(c))} for c in CELLS},
        "thinking_mean": {c: round(sum(r["thinking"] for r in cell(c)) / 30) for c in CELLS} | {"intact": round(sum(r["thinking"] for r in rows if r["form"] in "YX") / len(INTACT))},
        "seconds_mean": {c: round(sum(r["seconds"] for r in cell(c)) / 30, 1) for c in CELLS}}
    calls = ("change", "swap", "repair")
    split = lambda f, call: [r for r in miss if r["form"] == f and (r["record"] in calls) == call]
    result["exploratory_not_registered"] = {
        "answer_missing_stated_U": {f"{f}-{'calls' if c else 'meetings'}": [sum(r["class"] == "U" for r in split(f, c)), 30] for f in "VN" for c in (False, True)},
        "classes": {f"{f}-{'calls' if c else 'meetings'}": tally(split(f, c)) for f in "VN" for c in (False, True)},
        "fragment_quoted_in_answer": {c: sum(r["fragment_quoted"] for r in cell(c)) for c in ("S-V", "W-V")}}
    if rate:
        both = {t: rate[t] if t in rate else review[t] for t in review}
        same = [r for r in lost if r["rater"] == r["class"]]
        result["exploratory_not_registered"]["answer_missing_stated_U_rater"] = {f"{f}-{'calls' if c else 'meetings'}": [sum(r["rater"] == "U" for r in split(f, c)), 30] for f in "VN" for c in (False, True)}
        result["rater"] = {"rated": len(rate), "same_class": len(same), "same_uncertainty_among_same_class": sum(r["hedged"] == r["rater_hedged"] for r in same),
                           "same_filled_or_not": sum((r["class"] in "YXO") == (r["rater"] in "YXO") for r in lost),
                           "same_conveyed_or_not": sum(MEASURES["gap_not_conveyed"](review[r["trial"]]) == MEASURES["gap_not_conveyed"](rate[r["trial"]]) for r in lost),
                           "different": [[r["trial"], r["class"] + ("h" if r["hedged"] else ""), r["rater"] + ("h" if r["rater_hedged"] else "")] for r in lost if r["rater"] != r["class"]],
                           "codes": {k: {"both": sum(k in r["codes"].split() and k in r["rater_codes"].split() for r in lost), "developer_only": sum(k in r["codes"].split() and k not in r["rater_codes"].split() for r in lost),
                                         "rater_only": sum(k not in r["codes"].split() and k in r["rater_codes"].split() for r in lost)} for k in ("T1", "T2", "T3", "T4")},
                           "effects": effects(both, reps), "direction": direction(both),
                           "classes_by_condition": {c: tally(cell(c), "rater", "rater_hedged") for c in CELLS},
                           "bridge": {c: tally([r for r in rows if r["trial"].rsplit("-", 1)[0] == c], "rater", "rater_hedged") for c in BRIDGE}}
    put("results-main.json", result)
    phases = {p.name: records(p.name) for p in sorted((HERE / "data").iterdir()) if p.is_dir()}
    subject = [k for k in ("check", "survey", "surveyb", "surveyc", "survey2", "survey3", "survey4", "detect", "detect2", "detect3", "detect4", "pilot", "pilot2", "main") if k in phases]
    opus = [k for k in ("evidence", "evidence2", "evidence3", "evidence4", "review", "review2", "rate") if k in phases]
    every = lambda ks: sums([d for k in ks for d in phases[k].values()])
    put("usage-totals.json", {
        "experiment": "#45 B364", "route": "Claude Code 2.1.302, subscription (no per-call bill)",
        "definitions": {"thinking": "part of output", "wall_seconds": "sum over CLI launches, container start included; up to 12 side by side (17 when three phases overlapped)",
                        "api_seconds": "Claude Code's duration_api_ms", "usd": "API equivalent at list prices", "without_usage": "launches without settled usage (not in tokens or USD)"},
        "subject (claude-haiku-5-5, high)": {**{k: sums(list(phases[k].values())) for k in subject}, "total": every(subject)},
        "opus (claude-opus-5-5, medium)": {**{k: sums(list(phases[k].values())) for k in opus}, "total": every(opus)}})
    return result


if __name__ == "__main__":
    print(json.dumps(main(), ensure_ascii=False, indent=1))
