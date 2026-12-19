"""Experiment #41: aggregates per condition and task (mean, median, range), per item, and cost per pass.

    python -E -s -B -X utf8 -m analysis.api-reasoning-levels-20261219.analyze

Reads the private results (trial records, grades, ratings) and writes public-results.json and trials.csv.
API cost and the ChatGPT subscription allowance are different measures; the allowance is not measured.
"""

from collections import Counter
import csv
from decimal import Decimal
import json
from statistics import mean, median

from ai_lab import openai_responses as oa

from . import rate, run

METRICS = ("input_tokens", "cached_input_tokens", "output_tokens", "reasoning_tokens", "answer_chars",
           "summary_chars", "seconds", "usd")


def stats(values):
    values = [v for v in values if v is not None]
    if not values:
        return {"n": 0}
    return {"n": len(values), "mean": round(mean(values), 6), "median": round(median(values), 6),
            "min": min(values), "max": max(values)}


def ratings():
    folder = rate.FOLDER
    if not (folder / "key.json").exists():
        return {}
    key = run.read(folder / "key.json")
    out = {}
    for iid, trial in key.items():
        path = folder / f"{iid}.json"
        if path.exists():
            rec = run.read(path)
            out[trial] = {"rating_usd": rec["usd"], "parsed": rec["parsed"]}
    return out


def rows():
    grades = run.read(run.PRIVATE / "grades.json")
    rated = ratings()
    out = []
    for rec in run.trial_rows():
        g = grades[rec["trial"]]
        usage = rec.get("usage") or {}
        ex = rec.get("extract") or {}
        row = {"trial": rec["trial"], "item": rec["item"], "condition": rec["condition"], "task": rec["task"],
               "model": ex.get("model"), "status": ex.get("status"), "valid": g["valid"],
               "input_tokens": usage.get("input_tokens"),
               "cached_input_tokens": (usage.get("input_tokens_details") or {}).get("cached_tokens"),
               "output_tokens": usage.get("output_tokens"),
               "reasoning_tokens": (usage.get("output_tokens_details") or {}).get("reasoning_tokens"),
               "answer_chars": len(ex.get("text") or "") if ex else None,
               "summary_chars": len(ex.get("reasoning_summary") or "") if ex else None,
               "seconds": round(rec["seconds"], 3), "usd": float(Decimal(rec["usd"]))}
        # Observations kept for every call (#41 approval, 2026-12-19): reasoning settings echoed by the API,
        # whether a reasoning item and summary text came back, and cache use with its effect on cost.
        response = rec.get("response") or {}
        reasoning = response.get("reasoning") or {}
        out_items = response.get("output") or []
        row |= {"summary_requested": rec["setting"]["summary"], "effort_echo": reasoning.get("effort"),
                "summary_setting_echo": reasoning.get("summary"),
                "reasoning_items": sum(o.get("type") == "reasoning" for o in out_items),
                "summary_returned": bool(ex.get("reasoning_summary")) if ex else None}
        if row["input_tokens"] is not None:
            full = oa.token_cost(rec["setting"]["model"], row["input_tokens"], row["output_tokens"])
            row["cache_saving_usd"] = float(full - Decimal(rec["usd"]))
        for k in ("review_pass", "verdict_ok", "impl_ok", "tests_ok", "critical_detected", "critical_severity_ok",
                  "basis_ok", "fix_ok", "false_alarm", "false_severe_findings", "unnecessary_work_requests",
                  "other_findings_severe_or_mid", "findings_total", "kind", "verdict", "missed",
                  "article_machine_pass", "body_chars", "A1_series_title", "A2_length", "A3_backlog_url",
                  "A4_no_banned_words", "A5_formal_and_supplement", "A6_fractions_not_in_materials",
                  "A7_attributions"):
            if k in g:
                row[k] = g[k]
        r = rated.get(rec["trial"])
        if r and r["parsed"]:
            p = r["parsed"]
            row |= {f"B_{k}": v for k, v in p["scores"].items()}
            row |= {"rating_factual_errors": len(p["factual_errors"]),
                    "rating_note_violations": sum(v == "違反" for v in p["notes"].values()),
                    "rating_generalizations": len(p["unsupported_generalizations"]),
                    "rating_completion": p["completion"], "rating_fixes": len(p["fixes"])}
        out.append(row)
    return out


def rate_of(rs, key):
    vals = [r[key] for r in rs if key in r and r[key] is not None]
    return {"true": sum(bool(v) for v in vals), "n": len(vals)}


def summarize(all_rows):
    out = {}
    for task in ("review", "article"):
        for c in run.CONDITIONS:
            rs = [r for r in all_rows if r["task"] == task and r["condition"] == c]
            cell = {m: stats([r[m] for r in rs]) for m in METRICS}
            cell["calls"] = len(rs)
            cell["valid"] = sum(r["valid"] for r in rs)
            usd = sum(r["usd"] for r in rs)
            cell["usd_total"] = round(usd, 6)
            cell["observations"] = {
                "effort_echo": dict(Counter(str(r.get("effort_echo")) for r in rs)),
                "summary_setting_echo": dict(Counter(str(r.get("summary_setting_echo")) for r in rs)),
                "summary_requested": sum(bool(r.get("summary_requested")) for r in rs),
                "summary_returned": sum(bool(r.get("summary_returned")) for r in rs),
                "with_reasoning_item": sum(bool(r.get("reasoning_items")) for r in rs),
                "with_reasoning_tokens": sum(bool(r.get("reasoning_tokens")) for r in rs),
                "with_cached_input": sum(bool(r.get("cached_input_tokens")) for r in rs),
                "cache_saving_usd": round(sum(r.get("cache_saving_usd") or 0 for r in rs), 6),
            }
            if task == "review":
                rej = [r for r in rs if r.get("kind") in ("real_disclosed", "synthetic_silent")]
                app = [r for r in rs if r.get("kind") == "real_good"]
                q = {k: rate_of(rs, k) for k in ("review_pass", "verdict_ok", "impl_ok", "tests_ok")}
                q |= {f"reject_{k}": rate_of(rej, k) for k in ("critical_detected", "critical_severity_ok",
                                                                "basis_ok", "fix_ok")}
                q |= {f"silent_{k}": rate_of([r for r in rej if r["kind"] == "synthetic_silent"], k)
                      for k in ("verdict_ok", "critical_detected")}
                q |= {f"disclosed_{k}": rate_of([r for r in rej if r["kind"] == "real_disclosed"], k)
                      for k in ("verdict_ok", "critical_detected")}
                q["approve_false_alarm"] = rate_of(app, "false_alarm")
                q["approve_unnecessary_work_requests"] = sum(r.get("unnecessary_work_requests", 0) for r in app)
                q["reject_other_findings_severe_or_mid"] = sum(r.get("other_findings_severe_or_mid", 0) for r in rej)
                passes = q["review_pass"]["true"]
            else:
                q = {k: rate_of(rs, k) for k in ("article_machine_pass", "A1_series_title", "A2_length",
                                                 "A3_backlog_url", "A4_no_banned_words", "A5_formal_and_supplement")}
                q["A6_fractions_not_in_materials"] = [r.get("A6_fractions_not_in_materials") for r in rs]
                q["A7_attributions"] = [r.get("A7_attributions") for r in rs]
                q["body_chars"] = stats([r.get("body_chars") for r in rs])
                for k in rate.B_ITEMS:
                    q[f"B_{k}"] = [r.get(f"B_{k}") for r in rs]
                for k in ("rating_factual_errors", "rating_note_violations", "rating_generalizations",
                          "rating_fixes", "rating_completion"):
                    q[k] = [r.get(k) for r in rs]
                passes = q["article_machine_pass"]["true"]
            cell["quality"] = q
            cell["usd_per_pass"] = round(usd / passes, 6) if passes else None
            out[f"{task}|{c}"] = cell
    # Input-token difference between I (chat-latest) and M/H (gpt-6.2-sol) for the same prompt.
    by = {(r["item"], r["condition"]): r for r in all_rows}
    overhead = {}
    for (item, c), r in by.items():
        if c == "I" and r["input_tokens"] is not None:
            others = [by[(item, o)]["input_tokens"] for o in ("M", "H")
                      if (item, o) in by and by[(item, o)]["input_tokens"] is not None]
            if others:
                overhead[item] = r["input_tokens"] - others[0]
    per_item = {}
    for r in all_rows:
        per_item.setdefault(r["item"], {})[r["condition"]] = {
            k: r.get(k) for k in ("valid", "review_pass", "verdict", "critical_detected", "false_alarm",
                                  "article_machine_pass", "reasoning_tokens", "output_tokens", "seconds", "usd")}
    return {"by_condition_task": out, "by_item": per_item, "input_overhead_I_minus_sol": overhead}


def main():
    all_rows = rows()
    result = summarize(all_rows)
    result["rows"] = len(all_rows)
    result["note"] = ("API conditions only: I=chat-latest, M=gpt-6.2-sol medium, H=gpt-6.2-sol high. "
                      "Not ChatGPT UI results. ChatGPT allowance not measured.")
    run.write(run.HERE / "public-results.json", result)
    keys = sorted({k for r in all_rows for k in r}, key=lambda k: (k not in ("trial", "item", "condition", "task"), k))
    with (run.HERE / "trials.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys, lineterminator="\n")
        w.writeheader()
        for r in all_rows:
            w.writerow({k: json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v
                        for k, v in r.items()})
    return result


if __name__ == "__main__":
    print(json.dumps(main()["by_condition_task"], ensure_ascii=False, indent=1)[:6000])
