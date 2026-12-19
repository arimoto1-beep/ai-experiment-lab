"""B355: added comparison to B352 (#41) -- gpt-6.3-astra low (AL) and a same-time gpt-6.2-sol medium control (MS).

    python -E -s -B -X utf8 -m analysis.api-reasoning-levels-20261219.b355 count     # free input-token counts
    python -E -s -B -X utf8 -m analysis.api-reasoning-levels-20261219.b355 check     # C0 free lookups, C1 paid (cap 0.02)
    python -E -s -B -X utf8 -m analysis.api-reasoning-levels-20261219.b355 main      # 10 rounds x 2 conditions (cap 1.40)
    python -E -s -B -X utf8 -m analysis.api-reasoning-levels-20261219.b355 score
    python -E -s -B -X utf8 -m analysis.api-reasoning-levels-20261219.b355 rate      # Opus blind rating, AL articles (cap 0.40)
    python -E -s -B -X utf8 -m analysis.api-reasoning-levels-20261219.b355 rerate    # re-rating with the frozen materials
                                                                                      # (B355 rating total cap 0.55)
    python -E -s -B -X utf8 -m analysis.api-reasoning-levels-20261219.b355 analyze
    python -E -s -B -X utf8 -m analysis.api-reasoning-levels-20261219.b355 export

Reuses B352's fixed prompts (prompts.json), items, scoring and rater rubric unchanged; B352's code and
results are not modified. Run at a different time from B352's three conditions (an added comparison).
Raw responses stay in results/exp041/b355/ (not in Git).
"""

from collections import Counter
import csv
from decimal import Decimal
import hashlib
import json
import platform
import random
import sys
import time

from ai_lab import anthropic_messages as am
from ai_lab import api_transport, openai_check
from ai_lab import openai_responses as oa

from . import analyze, items, rate, run, scoring

HERE = run.HERE / "b355"
PRIVATE = run.PRIVATE / "b355"
CONDITIONS = ("AL", "MS")
MODELS = {"AL": ("gpt-6.3-astra", "low"), "MS": ("gpt-6.2-sol", "medium")}
MAX_OUTPUT = {"review": 12_000, "article": 20_000}   # B352's M/H limits
ORDERS = [("AL", "MS"), ("MS", "AL")]
CAP_USD = Decimal("1.40")
CHECK_CAP_USD = Decimal("0.02")
RATE_CAP_USD = Decimal("0.40")
# Re-rating (approved 2026-12-19): total B355 rating cap raised to 0.55, then 0.57 USD; the first rating spent 0.225180.
RATE_TOTAL_CAP_USD = Decimal("0.57")   # raised from 0.55 by approval (2026-12-19) for the A2-AL re-rating
FIRST_RATING_USD = Decimal("0.225180")
RERATE_CAP_USD = RATE_TOTAL_CAP_USD - FIRST_RATING_USD
# sha256 of #40's article-materials.md (LF) as frozen for B352 (commit e2e9d14). The first B355 rating read
# d57345eb..., the same file with one renumbering note line added at 21:51 (since moved to that README).
FROZEN_MATERIALS_SHA256 = "57220d5291e471b5cc52fbb582890bbb289e919a9add43db82be14d2f80fb81d"
FIRST_RATING_MATERIALS_SHA256 = "d57345eb9d8ec00f8e2a8f52cd25153d6816c16588a934b63435baa81cd109a0"
MAX_SECONDS = 5400


def setting(condition, task):
    model, effort = MODELS[condition]
    return oa.Setting(model, effort, True, MAX_OUTPUT[task])


def schedule():
    return [(r, item, c) for r, item in enumerate(run.ROUNDS) for c in ORDERS[r % 2]]


def count():
    key = oa.WindowsCredentials().get(oa.PROVIDER)
    deadline = time.monotonic() + 600
    out, sent = {}, []
    with run.recording(sent):
        for item, p in run.prompts().items():
            for model in ("gpt-6.3-astra", "gpt-6.2-sol"):
                r = api_transport.post_json(oa.PROVIDER, key, "/v1/responses/input_tokens",
                                            {"model": model, "input": [{"role": "user", "content": p["prompt"]}]},
                                            deadline, 60)
                out[f"{item}|{model}"] = r.get("input_tokens")
    record = {"jst": run.time_jst(), "counts": out, "sent": sent}
    if key in json.dumps(record):
        raise oa.ApiError("credential_in_record")
    run.write(PRIVATE / "counts.json", record)
    run.write(HERE / "records" / "counts.json", {"jst": record["jst"], "counts": out})
    return out


def check():
    folder = PRIVATE / "check"
    lookups = {}
    for model_id in ("gpt-6.3-astra", "gpt-6.2-sol"):
        record, key = openai_check.model(model_id)
        if key in json.dumps(record):
            raise oa.ApiError("credential_in_record")
        lookups[model_id] = record
    run.write(folder / "C0-models.json", lookups)
    out = {"C0": {k: r.get("http_status") for k, r in lookups.items()}}
    if not all(r["available"] for r in lookups.values()):
        out["stop"] = "model_unavailable"
        return out
    client = oa.ResponsesApi(oa.Limits(1, CHECK_CAP_USD, 600), timeout=120)
    s = oa.Setting("gpt-6.3-astra", "low", True, 400)
    sent = []
    try:
        with run.recording(sent):
            result, cost = client.complete(s, [{"role": "user", "content": "1から5までの和を数字だけで答えてください。"}])
        got = oa.extract(result)
        rec = {"jst": run.time_jst(), "setting": s.label(), "sent": sent, "usd": str(cost),
               "usage": result.get("usage"), "extract": got, "response": result}
        out["C1"] = {"ok": got["status"] == "completed", "text": got["text"], "model": got["model"],
                     "status": got["status"], "reasoning_effort": got["reasoning_effort"],
                     "summary_setting": (result.get("reasoning") or {}).get("summary"),
                     "reasoning_tokens": got["reasoning_tokens"], "summary_chars": len(got["reasoning_summary"]),
                     "input_tokens": got["input_tokens"], "output_tokens": got["output_tokens"], "usd": str(cost),
                     "prompt_cache_options_sent": "prompt_cache_options" in sent[-1]["body"]}
    except oa.ApiError as error:
        rec = {"jst": run.time_jst(), "setting": s.label(), "sent": sent, "error": str(error)}
        out["C1"] = {"ok": False, "error": str(error)}
    run.write(folder / "C1.json", rec)
    out["usd_total"] = str(client.budget.estimated)
    run.write(folder / "summary.json", out)
    run.write(HERE / "records" / "check.json", out)
    return out


def call(client, item, condition, folder):
    s = setting(condition, run.task_of(item))
    p = run.prompt_for(item)
    sent, info = [], {}
    t0 = time.monotonic()
    record = {"jst": run.time_jst(), "trial": run.trial_id(item, condition), "item": item, "condition": condition,
              "task": run.task_of(item), "setting": {"model": s.model, "effort": s.effort, "summary": s.summary,
                                                     "max_output": s.max_output},
              "prompt_sha256": p["prompt_sha256"]}
    try:
        with run.recording(sent):
            result, cost = client.complete(s, [{"role": "user", "content": p["prompt"]}],
                                           before_dispatch=lambda n, r: info.update(
                                               input_estimate=n, reserve=str(r), dispatched_jst=run.time_jst()))
    except oa.ApiError as error:
        assumed = None
        if client.budget.unsettled and "reserve" in info:
            assumed = Decimal(info["reserve"])
            client.budget.settle(assumed, assumed)
        record |= {"error": str(error), "seconds": time.monotonic() - t0, "sent": sent, **info,
                   "usd": str(assumed) if assumed is not None else "0", "usd_assumed_reserve": assumed is not None}
        run.write(folder / f"{record['trial']}.json", record, exclusive=True)
        print(f"{record['trial']} ERROR {error}", flush=True)
        return record
    got = oa.extract(result)
    record |= {"seconds": time.monotonic() - t0, "sent": sent, **info, "usd": str(cost),
               "usage": result.get("usage") or {}, "extract": got, "response": result}
    run.write(folder / f"{record['trial']}.json", record, exclusive=True)
    print(f"{record['trial']} status={got['status']} in={got['input_tokens']} out={got['output_tokens']} "
          f"reason={got['reasoning_tokens']} effort={got['reasoning_effort']} model={got['model']} "
          f"usd={cost} s={record['seconds']:.1f}", flush=True)
    return record


def worst(item, condition, counts):
    s = setting(condition, run.task_of(item))
    n = counts[f"{'A' if item.startswith('A') else item}|{s.model}"]
    return oa.token_cost(s.model, oa.reserved_input(n), s.max_output)


def main_run(client=None, counts=None, folder=None):
    folder = folder or PRIVATE / "main"
    if (folder / "started.json").exists():
        raise SystemExit("main phase already started; it is never re-run")
    counts = counts or run.read(PRIVATE / "counts.json")["counts"]
    client = client or oa.ResponsesApi(oa.Limits(len(schedule()), CAP_USD, MAX_SECONDS))
    run.write(folder / "started.json", {
        "jst": run.time_jst(), "prompts_sha256": run.digest(run.read(run.HERE / "prompts.json")),
        "b355_py_sha256": run.lf_sha(__file__), "preregistration_sha256": run.lf_sha(HERE / "preregistration.md"),
        "client_sha256": run.lf_sha(run.ROOT / "ai_lab" / "openai_responses.py"),
        "python": platform.python_version(), "platform": platform.platform(), "cap_usd": str(CAP_USD)},
        exclusive=True)
    done, stop, failures = 0, None, 0
    started = time.monotonic()
    for r, item in enumerate(run.ROUNDS):
        need = sum(worst(item, c, counts) for c in CONDITIONS)
        spent = client.budget.reserved
        if spent + need > CAP_USD:
            stop = f"round_{r}_{item}_worst_{need:.4f}_would_exceed_cap_after_{spent:.4f}"
            break
        if time.monotonic() - started > MAX_SECONDS - 900:
            stop = f"round_{r}_time"
            break
        for c in ORDERS[r % 2]:
            rec = call(client, item, c, folder)
            done += 1
            failures = failures + 1 if "error" in rec else 0
            if failures >= 2:
                stop = f"two_consecutive_failures_at_{rec['trial']}"
                break
        if stop:
            break
    result = {"ended_jst": run.time_jst(), "calls": done, "planned": len(schedule()), "stop": stop,
              "estimated_usd": str(client.budget.estimated), "reserved_usd": str(client.budget.reserved),
              "wall_seconds": time.monotonic() - started}
    run.write(folder / f"phase{suffix}.json", result)
    print(json.dumps(result, ensure_ascii=False))
    return 1 if stop else 0


def trial_rows():
    rows = []
    for _, item, c in schedule():
        path = PRIVATE / "main" / f"{run.trial_id(item, c)}.json"
        if path.exists():
            rows.append(run.read(path))
    return rows


def score():
    grades = {}
    for rec in trial_rows():
        g = {"trial": rec["trial"], "item": rec["item"], "condition": rec["condition"], "task": rec["task"]}
        if "error" in rec:
            g |= {"valid": False, "invalid_reason": rec["error"]}
        else:
            ex = rec["extract"]
            g["valid"] = ex["status"] == "completed" and bool(ex["text"].strip())
            if not g["valid"]:
                g["invalid_reason"] = ex["incomplete_reason"] or ex["status"] or "empty"
            if rec["task"] == "review":
                g |= scoring.score_review(rec["item"], ex["text"])
                if not g["valid"]:
                    g["review_pass"] = False
            else:
                g |= scoring.score_article(ex["text"])
                if not g["valid"]:
                    g["article_machine_pass"] = False
        grades[rec["trial"]] = g
    run.write(PRIVATE / "grades.json", grades)
    return grades


# ---------------------------------------------------------------- blind rating (AL articles only)


def materials_sha256():
    """sha256 of the #40 article materials the rater prompt embeds (rate.prompt reads them at call time)."""
    return hashlib.sha256(items.materials().encode("utf-8")).hexdigest()


def rate_al(complete=None, folder_name="rating", cap=RATE_CAP_USD, require_materials=None, resume=False):
    folder = PRIVATE / folder_name
    if require_materials and materials_sha256() != require_materials:
        raise SystemExit("rater materials differ from the frozen version; not calling the API")
    grades = run.read(PRIVATE / "grades.json")
    block, key = [], {}
    for rep in ("A1", "A2"):
        trial = run.trial_id(rep, "AL")
        if grades.get(trial, {}).get("valid"):
            text = run.read(PRIVATE / "main" / f"{trial}.json")["extract"]["text"]
            iid = rate.item_id(trial)
            block.append({"item": iid, "text": text})
            key[iid] = trial
    random.Random("exp041-b355-rater-order").shuffle(block)
    suffix = ""
    if resume:
        # Rate only items without a result, in a new numbered phase; earlier records are kept unchanged.
        if run.read(folder / "items.json") != block or run.read(folder / "key.json") != key:
            raise SystemExit("resume: items differ from the first phase")
        block = [it for it in block if not (folder / f"{it['item']}.json").exists()]
        n = 2
        while (folder / f"started-{n}.json").exists():
            n += 1
        suffix = f"-{n}"
    else:
        run.write(folder / "items.json", block)
        run.write(folder / "key.json", key)
    client = am.MessagesApi(am.Limits(max(len(block), 1), cap, 1800))
    complete = complete or client.complete
    run.write(folder / f"started{suffix}.json", {"jst": run.time_jst(), "model": rate.SETTING.model,
                                        "effort": rate.SETTING.effort, "max_output": rate.SETTING.max_output,
                                        "items_sha256": run.digest(block), "rate_py_sha256": run.lf_sha(rate.__file__),
                                        "materials_sha256": materials_sha256(),
                                        "cap_usd": str(cap)}, exclusive=True)
    done, unparsed, stop, usd = 0, 0, None, Decimal("0")
    for it in block:
        sent = []
        t0 = time.monotonic()
        try:
            with run.recording(sent):
                result, cost = complete(rate.SETTING, [{"role": "user", "content": rate.prompt(it["text"])}])
        except am.ApiError as error:
            stop = str(error)
            run.write(folder / f"{it['item']}-error{suffix}.json", {"jst": run.time_jst(), "error": stop, "sent": sent})
            break
        got = am.extract(result)
        parsed = rate.parse(got["text"]) if got["stop_reason"] == "end_turn" else None
        run.write(folder / f"{it['item']}.json", {
            "jst": run.time_jst(), "item": it["item"], "seconds": time.monotonic() - t0, "usd": str(cost),
            "usage": result.get("usage"), "stop_reason": got["stop_reason"], "model": got["model"],
            "sent": sent, "raw_text": got["text"], "parsed": parsed})
        usd += cost
        done += 1
        unparsed += parsed is None
        print(f"rating {done}/{len(block)} {it['item']} parsed={parsed is not None} usd={cost}", flush=True)
    result = {"ended_jst": run.time_jst(), "done": done, "items": len(block), "unparsed": unparsed, "stop": stop,
              "estimated_usd": str(usd)}
    run.write(folder / f"phase{suffix}.json", result)
    print(json.dumps(result, ensure_ascii=False))
    return int(bool(stop))


# ---------------------------------------------------------------- analysis and export


def ratings(folder_name="rating"):
    folder = PRIVATE / folder_name
    if not (folder / "key.json").exists():
        return {}
    out = {}
    for iid, trial in run.read(folder / "key.json").items():
        if (folder / f"{iid}.json").exists():
            rec = run.read(folder / f"{iid}.json")
            out[trial] = {"rating_usd": rec["usd"], "parsed": rec["parsed"]}
    return out


def rows():
    """Same row fields as B352's analyze.rows, for this run's records."""
    saved = (run.PRIVATE, run.trial_rows, analyze.ratings)
    try:
        run.PRIVATE, run.trial_rows, analyze.ratings = PRIVATE, trial_rows, ratings
        return analyze.rows()
    finally:
        run.PRIVATE, run.trial_rows, analyze.ratings = saved


def b352_rows():
    with (run.HERE / "trials.csv").open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def analysis():
    all_rows = rows()
    saved = run.CONDITIONS
    try:
        run.CONDITIONS = CONDITIONS
        result = analyze.summarize(all_rows)
    finally:
        run.CONDITIONS = saved
    result.pop("input_overhead_I_minus_sol", None)
    # Same-time control (MS) against B352's M, item by item: reproducibility and timing drift.
    old = {r["item"]: r for r in b352_rows() if r["condition"] == "M"}
    repro = {}
    for r in all_rows:
        if r["condition"] != "MS":
            continue
        o = old[r["item"]]
        repro[r["item"]] = {
            "verdict_M": o.get("verdict") or None, "verdict_MS": r.get("verdict"),
            "pass_M": o.get("review_pass") or o.get("article_machine_pass"),
            "pass_MS": r.get("review_pass", r.get("article_machine_pass")),
            "reasoning_M": int(o["reasoning_tokens"]), "reasoning_MS": r["reasoning_tokens"],
            "output_M": int(o["output_tokens"]), "output_MS": r["output_tokens"],
            "seconds_M": float(o["seconds"]), "seconds_MS": r["seconds"],
            "body_chars_M": o.get("body_chars") or None, "body_chars_MS": r.get("body_chars")}
    result["ms_vs_b352_m"] = repro
    result["note"] = ("Added comparison to B352, run at a different time: AL=gpt-6.3-astra low, MS=gpt-6.2-sol "
                      "medium (same-time control). Not ChatGPT UI results; the ChatGPT allowance is not measured.")
    run.write(HERE / "public-results.json", result)
    keys = sorted({k for r in all_rows for k in r}, key=lambda k: (k not in ("trial", "item", "condition", "task"), k))
    with (HERE / "trials.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys, lineterminator="\n")
        w.writeheader()
        for r in all_rows:
            w.writerow({k: json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v
                        for k, v in r.items()})
    return result


def export():
    grades = run.read(PRIVATE / "grades.json")
    n = 0
    for rec in trial_rows():
        ex = rec.get("extract") or {}
        response = rec.get("response") or {}
        data = {k: rec.get(k) for k in ("trial", "item", "condition", "task", "jst", "setting", "prompt_sha256",
                                        "input_estimate", "reserve", "seconds", "usd", "usd_assumed_reserve",
                                        "error", "sent", "usage")}
        data |= {"reasoning_echo": response.get("reasoning"),
                 "reasoning_items": sum(o.get("type") == "reasoning" for o in response.get("output") or []),
                 "summary_returned": bool(ex.get("reasoning_summary")),
                 "response_model": ex.get("model"), "status": ex.get("status"),
                 "incomplete_reason": ex.get("incomplete_reason"), "reasoning_effort": ex.get("reasoning_effort"),
                 "final_answer": ex.get("text"), "reasoning_summary": ex.get("reasoning_summary"),
                 "refusal": ex.get("refusal"), "machine_grade": grades.get(rec["trial"])}
        run.write(HERE / "data" / f"{rec['trial']}.json", data)
        n += 1
    for name in ("rating", "rating-rerun"):
        folder = PRIVATE / name
        if folder.exists():
            for path in sorted(folder.glob("*.json")):
                run.write(HERE / name / path.name, run.read(path))
    for name in ("started.json", "phase.json"):
        if (PRIVATE / "main" / name).exists():
            run.write(HERE / "records" / f"main-{name}", run.read(PRIVATE / "main" / name))
    text = "".join(p.read_text(encoding="utf-8") for p in HERE.rglob("*.json"))
    for marker in ("sk-proj-", "sk-ant-", "sk-svcacct-", "Bearer ", "C:\\Users", "C:/Users", "D:/work", "D:\\work",
                   "encrypted_content"):
        if marker in text:
            raise SystemExit(f"blocked marker in public files: {marker!r}")
    return {"trials": n}


if __name__ == "__main__":
    action = sys.argv[1:] and sys.argv[1]
    actions = {"count": count, "check": check, "score": score, "analyze": analysis, "export": export}
    if action == "main":
        raise SystemExit(main_run())
    if action == "rate":
        raise SystemExit(rate_al())
    if action == "rerate":
        raise SystemExit(rate_al(folder_name="rating-rerun", cap=RERATE_CAP_USD,
                                 require_materials=FROZEN_MATERIALS_SHA256))
    if action == "rerate-resume":
        # Cap = total B355 rating cap minus everything already spent (first rating + earlier re-rating phases).
        spent = FIRST_RATING_USD + sum(Decimal(r["rating_usd"]) for r in ratings("rating-rerun").values())
        raise SystemExit(rate_al(folder_name="rating-rerun", cap=RATE_TOTAL_CAP_USD - spent,
                                 require_materials=FROZEN_MATERIALS_SHA256, resume=True))
    if action not in actions:
        raise SystemExit("usage: b355 count|check|main|score|rate|rerate|rerate-resume|analyze|export")
    out = actions[action]()
    print(json.dumps(out if action != "score" else {k: {kk: v.get(kk) for kk in ("valid", "review_pass",
                     "article_machine_pass")} for k, v in out.items()}, ensure_ascii=False, indent=1, default=str)[:6000])
