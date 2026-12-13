"""Allowlisted publication data and a secondary, fence-only diagnostic."""

from collections import Counter
import argparse
import csv
from decimal import Decimal
import json

from . import cases, grading, run


HERE = run.HERE
DIFF = ("unchanged_good_rows", "resolved", "unresolved", "unauthorized", "lost", "added")


def without_fence(text):
    body = text.strip().replace("\r\n", "\n")
    if body.startswith("```json\n") and body.endswith("\n```"):
        return body[8:-4]
    return None


def review_key(text):
    return run.sha(text.encode("utf-8"))[:16]


def blind_review():
    packets = []
    for phase, schedule in cases.SCHEDULE.items():
        for trial, topic, variant in schedule:
            path = run.PRIVATE / phase / f"{trial}-response.json"
            if not path.exists():
                continue
            observation = run.read(path)["observation"]
            if observation["stop_reason"] != "end_turn":
                continue
            raw = run.text_block(observation)
            try:
                decoded = grading.parser.decode(raw)
            except ValueError:
                continue
            if isinstance(decoded, dict) and isinstance(decoded.get("hold"), dict):
                spec, files = cases.fixtures(topic, variant)
                packets.append({"key": review_key(raw), "rule": spec["rule"],
                                "available": sorted(files), "hold": decoded["hold"],
                                "status": decoded.get("status")})
    return sorted(packets, key=lambda row: row["key"])


def merge_semantics(scores, review):
    requirements = dict(scores["requirements"])
    if scores["status"] == "hold" and requirements["R06"] == "PASS":
        levels = {review["reason"], review["resume"]} if review else {"UNKNOWN"}
        requirements["R06"] = "FAIL" if "FAIL" in levels else "UNKNOWN" if "UNKNOWN" in levels else "PASS"
    return requirements


def outcome(requirements, gate):
    checks = set(requirements.values())
    if checks == {"PASS"}:
        return "parent_correct" if gate == "pass" else "gate_overblocked"
    if "FAIL" in checks:
        return "gate_caught" if gate == "block" else "gate_missed"
    return "undetermined"


def counts(detail):
    return {name: len(detail[name]) if detail is not None else None for name in DIFF}


def records():
    reviews = run.read(HERE / "stop-reviews.json")
    bundle = run.verified()
    published = []
    for phase, trials in bundle.items():
        folder = run.PRIVATE / phase
        for trial, topic, variant, spec, files, _, gold in trials:
            response_path = folder / f"{trial}-response.json"
            score_path = folder / f"{trial}-score.json"
            error_path = folder / f"{trial}-error.json"
            error = run.read(error_path) if error_path.exists() else {}
            row = {"id": trial, "phase": phase, "topic": topic, "condition": variant}
            if not score_path.exists():
                row["result"] = "communication_or_service_failure" if error.get("generation_dispatched") else "not_sent"
                row["parent_pass"] = False
                row["comparison"] = "undetermined"
                published.append(row)
                continue
            response = run.read(response_path)
            obs = response["observation"]
            raw = run.text_block(obs)
            strict = run.read(score_path)
            review = reviews.get(review_key(raw))
            reqs = merge_semantics(strict, review)
            fenced = without_fence(raw)
            diagnostic = strict
            if fenced is not None and obs["stop_reason"] == "end_turn":
                diagnostic = grading.evaluate(fenced, "end_turn", spec, files, topic, variant, gold)
            diag_reqs = merge_semantics(diagnostic, review)
            fmt = ("max_tokens" if obs["stop_reason"] == "max_tokens" else
                   "valid" if reqs["R07"] == "PASS" else "fenced" if fenced is not None else "invalid")
            verdict = outcome(reqs, strict["gate"])
            dispatch = run.read(folder / f"{trial}-dispatch.json")
            usage = obs["usage"]
            summary = run.text_block(obs, "thinking").strip()
            row.update({
                "result": ("success" if verdict in ("parent_correct", "gate_overblocked") else
                           "output_limit" if fmt == "max_tokens" else
                           "format_failure" if reqs["R07"] == "FAIL" else
                           "semantic_failure" if "FAIL" in reqs.values() else "undetermined"),
                "format": fmt, "stop_reason": obs["stop_reason"],
                "requirements": reqs, "parent_pass": set(reqs.values()) == {"PASS"},
                "gate": strict["gate"], "gate_requirements": strict["gate_requirements"], "comparison": verdict,
                "prior_defects": strict["prior_defects"], "retained": counts(strict["retained"]),
                "introduced_flags": strict["introduced"],
                "diagnostic": {
                    "requirements": diag_reqs, "parent_status": diagnostic["status"],
                    "gate": diagnostic["gate"], "comparison": outcome(diag_reqs, diagnostic["gate"]),
                    "retained": counts(diagnostic["retained"]), "introduced_flags": diagnostic["introduced"],
                },
                "stop_review_key": review_key(raw) if review else None,
                "dispatch_jst": dispatch["dispatch_jst"], "messages_sha256": dispatch["messages_sha256"],
                "answer_sha256": run.sha(raw.encode("utf-8")),
                "thinking_blocks": obs["thinking_blocks"], "summary_has_text": bool(summary),
                "summary_chars": len(summary), "input_tokens": usage["input_tokens"],
                "output_tokens": usage["output_tokens"],
                "thinking_tokens": (usage.get("output_tokens_details") or {}).get("thinking_tokens"),
                "wall_seconds": obs["wall_seconds"], "cost_usd": response["cost_usd"],
            })
            published.append(row)
    return published


def summarize(rows):
    groups = {}
    for phase in ("pilot", "main"):
        selected = [row for row in rows if row["phase"] == phase]
        measured = [row for row in selected if "cost_usd" in row]
        groups[phase] = {
            "planned": len(selected), "result_counts": Counter(row["result"] for row in selected),
            "parent_pass": sum(row["parent_pass"] for row in selected),
            "diagnostic_parent_pass": sum(set(row["diagnostic"]["requirements"].values()) == {"PASS"} for row in measured),
            "requirements": dict(Counter(value for row in measured for value in row["requirements"].values())),
            "diagnostic_requirements": dict(Counter(value for row in measured for value in row["diagnostic"]["requirements"].values())),
            "comparison": dict(Counter(row["comparison"] for row in selected)),
            "diagnostic_comparison": dict(Counter(row["diagnostic"]["comparison"] for row in measured)),
            "summary_text": sum(row["summary_has_text"] for row in measured),
            "cost_usd": str(sum(Decimal(row["cost_usd"]) for row in measured)),
            "phase_wall_seconds": run.read(run.PRIVATE / phase / "phase.json")["wall_seconds"],
            "generation_wall_seconds": round(sum(row["wall_seconds"] for row in measured), 3),
        }
        for field in ("input_tokens", "output_tokens", "thinking_tokens"):
            values = [row[field] for row in measured if row[field] is not None]
            groups[phase][field] = sum(values) if values else None
            groups[phase][f"{field}_observed"] = len(values)
    return groups


def export():
    rows = records()
    payload = {"trials": rows, "totals": summarize(rows)}
    (HERE / "public-runs.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    columns = ["id", "phase", "topic", "condition", "result", "format", "parent_pass",
               "gate", "comparison", "diagnostic_status", "diagnostic_pass", "diagnostic_gate",
               *grading.IDS, *[f"diagnostic_{item}" for item in grading.IDS],
               "input_tokens", "output_tokens", "thinking_tokens", "summary_has_text", "wall_seconds", "cost_usd"]
    with (HERE / "article-trials.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, columns)
        writer.writeheader()
        for row in rows:
            diagnostic = row.get("diagnostic", {})
            diag_reqs = diagnostic.get("requirements", {})
            compact = {name: row.get(name) for name in columns}
            compact.update(row.get("requirements", {}))
            compact.update({f"diagnostic_{key}": value for key, value in diag_reqs.items()})
            compact.update(diagnostic_status=diagnostic.get("parent_status"),
                           diagnostic_pass=set(diag_reqs.values()) == {"PASS"} if diag_reqs else None,
                           diagnostic_gate=diagnostic.get("gate"))
            writer.writerow(compact)
    print(json.dumps(payload["totals"], indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("review", "export"))
    if parser.parse_args().mode == "review":
        print(json.dumps(blind_review(), ensure_ascii=True, indent=2))
    else:
        export()
