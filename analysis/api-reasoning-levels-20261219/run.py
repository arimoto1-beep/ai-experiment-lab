"""Experiment #41 (B352): API conditions I / M / H on review and article tasks.

    python -E -s -B -X utf8 -m analysis.api-reasoning-levels-20261219.run prepare   # prompts.json, manifest.json
    python -E -s -B -X utf8 -m analysis.api-reasoning-levels-20261219.run count     # free input-token counts
    python -E -s -B -X utf8 -m analysis.api-reasoning-levels-20261219.run check     # C0 free lookups, C1-C3 paid
    python -E -s -B -X utf8 -m analysis.api-reasoning-levels-20261219.run main      # 10 rounds x 3 conditions
    python -E -s -B -X utf8 -m analysis.api-reasoning-levels-20261219.run score     # machine scoring

Every call is one fresh Responses API request (no system prompt, tools, history or stored state) through
ai_lab.openai_responses. Raw responses stay in results/exp041/ (not in Git); export.py publishes texts,
reasoning summaries, usage and scores.
"""

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from hashlib import sha256
import copy
import json
from pathlib import Path
import platform
import sys
import time

from ai_lab import api_transport, openai_check
from ai_lab import openai_responses as oa

from . import items, scoring

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PRIVATE = ROOT / "results" / "exp041"
JST = timezone(timedelta(hours=9))

CONDITIONS = ("I", "M", "H")
MAX_OUTPUT = {"review": {"I": 3_000, "M": 12_000, "H": 12_000},
              "article": {"I": 8_000, "M": 20_000, "H": 20_000}}
ROUNDS = ["A1", "R1", "R7", "R4", "R2", "A2", "R8", "R5", "R3", "R6"]
ORDERS = [("I", "M", "H"), ("M", "H", "I"), ("H", "I", "M")]
CAP_USD = Decimal("1.60")
CHECK_CAP_USD = Decimal("0.03")
MAX_SECONDS = 5400
CODE = ("items.py", "scoring.py", "run.py", "rate.py", "analyze.py", "export.py")
CLIENT = ("openai_responses.py", "anthropic_messages.py", "api_transport.py", "personal_api.py",
          "windows_credentials.py", "openai_check.py")


def setting(condition, task):
    cap = MAX_OUTPUT[task][condition]
    if condition == "I":
        return oa.Setting("chat-latest", None, False, cap)
    return oa.Setting("gpt-6.2-sol", {"M": "medium", "H": "high"}[condition], True, cap)


def time_jst():
    return datetime.now(JST).isoformat(timespec="milliseconds")


def lf_sha(path):
    return sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def digest(obj):
    return sha256(json.dumps(obj, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write(path, obj, exclusive=False):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x" if exclusive else "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(obj, ensure_ascii=False, indent=2) + "\n")


def redact(body):
    body = copy.deepcopy(body)
    for field in ("input", "messages"):
        for m in body.get(field) or []:
            text = m.pop("content")
            m["content_sha256"] = sha256(text.encode("utf-8")).hexdigest()
            m["content_chars"] = len(text)
    return body


@contextmanager
def recording(sent):
    """Record every request body (message text replaced by its hash) passed to api_transport.post_json."""
    original = api_transport.post_json

    def wrapped(provider, key, path, payload, deadline, timeout=api_transport.DEFAULT_TIMEOUT):
        sent.append({"jst": time_jst(), "provider": provider, "path": path, "timeout": timeout,
                     "body": redact(payload)})
        return original(provider, key, path, payload, deadline, timeout)

    api_transport.post_json = wrapped
    try:
        yield
    finally:
        api_transport.post_json = original


def prompts():
    return {p["item"]: p for p in read(HERE / "prompts.json")}


def prompt_for(item):
    return prompts()["A" if item.startswith("A") else item]


def task_of(item):
    return "article" if item.startswith("A") else "review"


def schedule():
    return [(r, item, c) for r, item in enumerate(ROUNDS) for c in ORDERS[r % 3]]


def trial_id(item, condition):
    return f"{item}-{condition}"


# ---------------------------------------------------------------- prepare / count


def prepare():
    built = items.build()  # raises if a rebuilt #40 request differs from the hash #40 recorded
    write(HERE / "prompts.json", built)
    manifest = {
        "prompts_sha256": digest(built),
        "prompt_sha256": {p["item"]: p["prompt_sha256"] for p in built},
        "code_sha256": {n: lf_sha(HERE / n) for n in CODE if (HERE / n).exists()},
        "preregistration_sha256": lf_sha(HERE / "preregistration.md"),
        "test_offline_sha256": lf_sha(HERE / "test_offline.py"),
        "client_sha256": {n: lf_sha(ROOT / "ai_lab" / n) for n in CLIENT},
        "exp40_sources_sha256": {
            "article-materials.md": lf_sha(items.EXP40 / "article-materials.md"),
            "tasks.py": lf_sha(items.EXP40 / "tasks.py"), "fixtures.py": lf_sha(items.EXP40 / "fixtures.py")},
        "schedule": schedule(),
        "max_output": MAX_OUTPUT, "cap_usd": str(CAP_USD), "check_cap_usd": str(CHECK_CAP_USD),
    }
    write(HERE / "manifest.json", manifest)
    return {"items": len(built), "prompts_sha256": manifest["prompts_sha256"]}


def count():
    """Free input-token counts for every prompt and model (no generation)."""
    key = oa.WindowsCredentials().get(oa.PROVIDER)
    deadline = time.monotonic() + 600
    out, sent = {}, []
    with recording(sent):
        for item, p in prompts().items():
            for model in ("chat-latest", "gpt-6.2-sol"):
                msgs = [{"role": "user", "content": p["prompt"]}]
                r = api_transport.post_json(oa.PROVIDER, key, "/v1/responses/input_tokens",
                                            {"model": model, "input": msgs}, deadline, 60)
                out[f"{item}|{model}"] = r.get("input_tokens")
    record = {"jst": time_jst(), "counts": out, "sent": sent}
    if key in json.dumps(record):
        raise oa.ApiError("credential_in_record")
    write(PRIVATE / "counts.json", record)
    write(HERE / "records" / "counts.json", {"jst": record["jst"], "counts": out})
    return out


def worst_cost(item, condition, counts):
    s = setting(condition, task_of(item))
    n = counts[f"{'A' if item.startswith('A') else item}|{s.model}"]
    return oa.token_cost(s.model, oa.reserved_input(n), s.max_output)


def projection(counts):
    """Worst case (reservation) per round, used by the stop rule."""
    return [(r, item, sum(worst_cost(item, c, counts) for c in CONDITIONS)) for r, item in enumerate(ROUNDS)]


# ---------------------------------------------------------------- calls


def call(client, item, condition, folder, log=print):
    s = setting(condition, task_of(item))
    p = prompt_for(item)
    messages = [{"role": "user", "content": p["prompt"]}]
    sent, info = [], {}
    t0 = time.monotonic()
    record = {"jst": time_jst(), "trial": trial_id(item, condition), "item": item, "condition": condition,
              "task": task_of(item), "setting": {"model": s.model, "effort": s.effort, "summary": s.summary,
                                                 "max_output": s.max_output},
              "prompt_sha256": p["prompt_sha256"]}
    try:
        with recording(sent):
            result, cost = client.complete(s, messages, before_dispatch=lambda n, r: info.update(
                input_estimate=n, reserve=str(r), dispatched_jst=time_jst()))
    except oa.ApiError as error:
        assumed = None
        if client.budget.unsettled and "reserve" in info:
            # Usage unknown after dispatch: count the whole reservation as spent and continue.
            assumed = Decimal(info["reserve"])
            client.budget.settle(assumed, assumed)
        record |= {"error": str(error), "seconds": time.monotonic() - t0, "sent": sent, **info,
                   "usd": str(assumed) if assumed is not None else "0", "usd_assumed_reserve": assumed is not None}
        write(folder / f"{record['trial']}.json", record, exclusive=True)
        log(f"{record['trial']} ERROR {error}")
        return record
    got = oa.extract(result)
    usage = result.get("usage") or {}
    record |= {"seconds": time.monotonic() - t0, "sent": sent, **info, "usd": str(cost),
               "usage": usage, "extract": got, "response": result}
    write(folder / f"{record['trial']}.json", record, exclusive=True)
    log(f"{record['trial']} status={got['status']} in={got['input_tokens']} out={got['output_tokens']} "
        f"reason={got['reasoning_tokens']} effort={got['reasoning_effort']} model={got['model']} "
        f"summary_chars={len(got['reasoning_summary'])} usd={cost} s={record['seconds']:.1f}")
    return record


def check():
    """C0: free model lookups. C1-C3: one minimal paid call per condition (cap 0.03 USD)."""
    folder = PRIVATE / "check"
    folder.mkdir(parents=True, exist_ok=True)
    lookups = {}
    for model_id in ("chat-latest", "gpt-6.2-sol"):
        record, key = openai_check.model(model_id)
        lookups[model_id] = record
        if key in json.dumps(record):
            raise oa.ApiError("credential_in_record")
    write(folder / "C0-models.json", lookups)
    if not all(r["available"] for r in lookups.values()):
        return {"C0": {k: r.get("http_status") for k, r in lookups.items()}, "stop": "model_unavailable"}
    # The cap covers every connection-check call, including earlier attempts and the C1 diagnosis.
    prior = sum((Decimal(read(f).get("usd", "0")) for f in folder.glob("*-diagnosis.json")), Decimal("0"))
    client = oa.ResponsesApi(oa.Limits(3, CHECK_CAP_USD - prior, 600), timeout=120)
    messages = [{"role": "user", "content": "1から5までの和を数字だけで答えてください。"}]
    out = {"C0": {k: r.get("http_status") for k, r in lookups.items()}}
    for name, s in (("C1", oa.Setting("chat-latest", None, False, 64)),
                    ("C2", oa.Setting("gpt-6.2-sol", "medium", True, 1024)),
                    ("C3", oa.Setting("gpt-6.2-sol", "high", True, 1024))):
        sent = []
        try:
            with recording(sent):
                result, cost = client.complete(s, messages)
            got = oa.extract(result)
            rec = {"jst": time_jst(), "setting": s.label(), "sent": sent, "usd": str(cost), "usage": result.get("usage"),
                   "extract": got, "response": result}
            out[name] = {"ok": got["status"] == "completed", "text": got["text"], "model": got["model"],
                         "status": got["status"], "reasoning_effort": got["reasoning_effort"],
                         "reasoning_tokens": got["reasoning_tokens"], "summary_chars": len(got["reasoning_summary"]),
                         "input_tokens": got["input_tokens"], "output_tokens": got["output_tokens"], "usd": str(cost)}
        except oa.ApiError as error:
            rec = {"jst": time_jst(), "setting": s.label(), "sent": sent, "error": str(error)}
            out[name] = {"ok": False, "error": str(error)}
        write(folder / f"{name}.json", rec)
    out["usd_total"] = str(client.budget.estimated)
    out["usd_including_prior_attempts"] = str(client.budget.estimated + prior)
    write(folder / "summary.json", out)
    write(HERE / "records" / "check.json", out)
    return out


def main_run(client=None, counts=None, folder=None):
    folder = folder or PRIVATE / "main"
    if (folder / "started.json").exists():
        raise SystemExit("main phase already started; it is never re-run")
    counts = counts or read(PRIVATE / "counts.json")["counts"]
    client = client or oa.ResponsesApi(oa.Limits(len(schedule()), CAP_USD, MAX_SECONDS))
    write(folder / "started.json", {"jst": time_jst(), "manifest_sha256": lf_sha(HERE / "manifest.json"),
                                    "prompts_sha256": digest(read(HERE / "prompts.json")),
                                    "python": platform.python_version(), "platform": platform.platform(),
                                    "cap_usd": str(CAP_USD)}, exclusive=True)
    rounds = projection(counts)
    done, stop, failures = 0, None, 0
    started = time.monotonic()
    for r, item, worst in rounds:
        spent = client.budget.reserved
        if spent + worst > CAP_USD:
            stop = f"round_{r}_{item}_worst_{worst:.4f}_would_exceed_cap_after_{spent:.4f}"
            break
        if time.monotonic() - started > MAX_SECONDS - 900:
            stop = f"round_{r}_time"
            break
        for c in ORDERS[r % 3]:
            rec = call(client, item, c, folder)
            done += 1
            failures = failures + 1 if "error" in rec else 0
            if failures >= 2:
                stop = f"two_consecutive_failures_at_{rec['trial']}"
                break
        if stop:
            break
    result = {"ended_jst": time_jst(), "calls": done, "planned": len(schedule()), "stop": stop,
              "estimated_usd": str(client.budget.estimated), "reserved_usd": str(client.budget.reserved),
              "wall_seconds": time.monotonic() - started}
    write(folder / "phase.json", result)
    print(json.dumps(result, ensure_ascii=False))
    return 1 if stop else 0


# ---------------------------------------------------------------- scoring


def trial_rows():
    rows = []
    for _, item, c in schedule():
        path = PRIVATE / "main" / f"{trial_id(item, c)}.json"
        if path.exists():
            rows.append(read(path))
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
    write(PRIVATE / "grades.json", grades)
    return grades


if __name__ == "__main__":
    action = sys.argv[1:] and sys.argv[1]
    if action == "prepare":
        print(json.dumps(prepare()))
    elif action == "count":
        print(json.dumps(count(), indent=1))
    elif action == "check":
        print(json.dumps(check(), ensure_ascii=False, indent=1))
    elif action == "main":
        raise SystemExit(main_run())
    elif action == "score":
        g = score()
        print(json.dumps({k: {kk: v.get(kk) for kk in ("valid", "review_pass", "article_machine_pass")}
                          for k, v in g.items()}, ensure_ascii=False, indent=1))
    else:
        raise SystemExit("usage: run prepare|count|check|main|score")
