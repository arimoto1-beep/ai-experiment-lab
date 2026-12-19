"""Experiment #41: export public per-trial data and rating records from the private results.

    python -E -s -B -X utf8 -m analysis.api-reasoning-levels-20261219.export

Published: setting, request record (message text replaced by its hash), usage, status, final answer,
official reasoning summary, timing, API-cost estimate, machine grade; rater outputs with the blind key
(after all rating). Not published: raw HTTP responses as returned (kept in results/exp041/).
"""

import json

from . import rate, run


def main():
    grades = run.read(run.PRIVATE / "grades.json")
    out_dir = run.HERE / "data"
    n = 0
    for rec in run.trial_rows():
        ex = rec.get("extract") or {}
        data = {k: rec.get(k) for k in ("trial", "item", "condition", "task", "jst", "setting", "prompt_sha256",
                                        "input_estimate", "reserve", "seconds", "usd", "usd_assumed_reserve",
                                        "error", "sent", "usage")}
        response = rec.get("response") or {}
        data |= {"reasoning_echo": response.get("reasoning"),
                 "reasoning_items": sum(o.get("type") == "reasoning" for o in response.get("output") or []),
                 "summary_returned": bool(ex.get("reasoning_summary"))}
        data |= {"response_model": ex.get("model"), "status": ex.get("status"),
                 "incomplete_reason": ex.get("incomplete_reason"), "reasoning_effort": ex.get("reasoning_effort"),
                 "final_answer": ex.get("text"), "reasoning_summary": ex.get("reasoning_summary"),
                 "refusal": ex.get("refusal"), "machine_grade": grades.get(rec["trial"])}
        run.write(out_dir / f"{rec['trial']}.json", data)
        n += 1
    rating_dir = run.HERE / "rating"
    if (rate.FOLDER / "phase.json").exists():
        for name in ("items.json", "key.json", "started.json", "phase.json", "started2.json", "phase2.json"):
            if (rate.FOLDER / name).exists():
                run.write(rating_dir / name, run.read(rate.FOLDER / name))
        for iid in run.read(rate.FOLDER / "key.json"):
            path = rate.FOLDER / f"{iid}.json"
            if path.exists():
                run.write(rating_dir / f"{iid}.json", run.read(path))
    for name in ("started.json", "phase.json"):
        path = run.PRIVATE / "main" / name
        if path.exists():
            run.write(run.HERE / "records" / f"main-{name}", run.read(path))
    text = "".join(p.read_text(encoding="utf-8") for p in run.HERE.rglob("*.json"))
    for marker in ("sk-proj-", "sk-ant-", "sk-svcacct-", "Bearer ", "C:\\Users", "C:/Users", "D:/work", "D:\\work"):
        if marker in text:
            raise SystemExit(f"blocked marker in public files: {marker!r}")
    return {"trials": n}


if __name__ == "__main__":
    print(json.dumps(main()))
