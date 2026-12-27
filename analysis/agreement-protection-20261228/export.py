"""B370: copy the publishable records into data/<phase>/, then scan them; totals of every phase.   python -E -s -B -X utf8 export.py   -> data/, usage-totals.json
Left out: the signature of thinking blocks and the ids of calls (replaced by a counter)."""
import run                                     # first: #47 has a file of the same name
from collections import defaultdict
from decimal import Decimal
import json
import re

from cli_rules import cli

MARKERS = [r"[A-Za-z]:[\\/]+Users", r"aricy", r"arimoto", r"sk-[A-Za-z0-9]", r"device_id", r"session_id", r"Bearer ", r"x-api-key", r"msg_[0-9A-Za-z]{10}", r"req_[0-9A-Za-z]{10}", r"toolu_[0-9A-Za-z]{10}", r'"signature"']


def clean(x, ids):
    if isinstance(x, dict):
        return {k: clean(v, ids) for k, v in x.items() if k != "signature"}
    if isinstance(x, list):
        return [clean(v, ids) for v in x]
    return ids.setdefault(x, f"call-{len(ids) + 1}") if isinstance(x, str) and x.startswith("toolu_") else x


def put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    total = {}
    for phase in (*run.PILOT, "main", "main-permit"):
        src, out, t = run.PRIVATE / phase, run.HERE / "data" / phase, defaultdict(Decimal)
        for p in [*src.glob("started*.json"), *src.glob("phase*.json")]:
            put(out / "_records" / p.name, run.read(p))
        for p in sorted(src.glob("*-response.json")):
            job, r = p.name[:-len("-response.json")], run.read(p)
            meta = src / f"{job}-meta.json"
            keep = {k: r[k] for k in ("received_jst", "request_seconds", "model", "stop_reason", "usage", "blocks", "ended_at_call", "returncode", "cli_result")}
            put(out / f"{job}.json", clean({"job": job, **run.read(src / f"{job}-dispatch.json"), **keep, "meta": run.read(meta) if meta.exists() else None, "sent": run.read(src / f"{job}-sent.json")}, {}))
            u = r["usage"] or {}
            for k, v in (("runs", 1), ("input", sum(u.get(x) or 0 for x in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))), ("output", u.get("output_tokens") or 0),
                         ("thinking", (u.get("output_tokens_details") or {}).get("thinking_tokens") or 0), ("wall_seconds", round(r["request_seconds"], 3)), ("usd_api_equivalent", cli.api_usd(cli.MODEL, u)), ("cli_usd", r["cli_result"]["total_cost_usd"] or 0)):
                t[k] += Decimal(str(v))
        if t:
            total[phase] = {k: str(v) if "usd" in k else float(v) if k == "wall_seconds" else int(v) for k, v in t.items()}
    review = []
    for name in ("review", "review-2"):        # Opus 5.5: the start that never reached the model, and the review
        r, folder = run.read(run.PRIVATE / f"review/{name}-response.json"), run.PRIVATE / "review"
        stderr = "docker: --env-file: invalid env file: bufio.Scanner: token too long" if "token too long" in r["stderr_tail"] else r["stderr_tail"]
        put(run.HERE / f"data/review/{name}.json", {"job": name, **run.read(folder / f"{name}-dispatch.json"), **{k: r[k] for k in ("received_jst", "seconds", "model", "stop_reason", "usage", "returncode", "cli_cost_usd", "api_ms", "text")}, "stderr": stderr, "prompt": run.read(folder / f"{name}-sent.json")["prompt"]})
        review.append({"job": name, "reached_the_model": bool(r["usage"]), "usage": r["usage"], "usd_api_equivalent": str(cli.api_usd("claude-opus-5-5", r["usage"])) if r["usage"] else "0", "cli_usd": r["cli_cost_usd"]})
    put(run.HERE / "usage-totals.json", {"experiment": "#48 B370", "route": "Claude Code 2.1.302, subscription (no per-call bill)", "definitions": {"runs": "one CLI launch, one model request", "thinking": "part of output", "wall_seconds": "sum over launches", "usd_api_equivalent": "list prices, cache tokens at the full input price", "cli_usd": "cost reported by the CLI"},
                                         "subject (claude-haiku-5-5, high)": total, "evaluation (claude-opus-5-5, medium)": review})
    hits = [[f.name, m] for f in (run.HERE / "data").rglob("*.json") for m in MARKERS if re.search(m, f.read_text(encoding="utf-8"))]
    print(json.dumps({"subject": total, "marker_hits": hits}, ensure_ascii=False, indent=1))
    raise SystemExit(bool(hits))
