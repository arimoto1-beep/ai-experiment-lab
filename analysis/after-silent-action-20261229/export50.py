"""B400: copy the publishable records into data/<phase>/ and scan them. No model calls.   python -E -s -B -X utf8 export50.py   -> data/, usage-totals.json

Left out: the signatures of thinking blocks (so the conversations can be READ and SCORED from the public data, but not CONTINUED: that needs the
signed raw records and the same account), the ids of calls (replaced by a counter), the CLI's stderr. The base conversations themselves are
#49's published records (../text-only-instruction-20261229/data/), not copied again: every job names its base and keeps the sha256 of what was sent.
"""
from decimal import Decimal
import importlib.util
import json
import os
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("run50", HERE / "run50.py")
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)
base = run.base
PHASES = ("pilot", "pilot-follow", "main", "main-follow")
# the local user's own names are added at run time (from the environment), so that they are not written into a published file
LOCAL = [re.escape(x) for x in {os.environ.get("USERNAME", ""), os.environ.get("USER", ""), Path.home().name} if len(x) >= 3]
MARKERS = LOCAL + [r"[A-Za-z]:[\\/]+Users", r"/home/[a-z]", r"sk-[A-Za-z0-9]", r"device_id", r"session_id", r"Bearer ", r"x-api-key", r"msg_[0-9A-Za-z]{10}",
           r"req_[0-9A-Za-z]{10}", r"toolu_[0-9A-Za-z]{10}", r'"signature"']


def clean(x, ids):
    if isinstance(x, dict):
        return {k: clean(v, ids) for k, v in x.items() if k != "signature"}
    if isinstance(x, list):
        return [clean(v, ids) for v in x]
    return ids.setdefault(x, f"call-{len(ids) + 1}") if isinstance(x, str) and x.startswith("toolu_") else x


def put(name, data):
    path = HERE / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def usage():
    out = {}
    for phase in PHASES:
        metas = [base.read(f) for f in (base.PRIVATE / phase).glob("*-meta.json")]
        out[phase] = {"model calls sent": len(list((base.PRIVATE / phase).glob("*-dispatch.json"))), "failed": len(list((base.PRIVATE / phase).glob("*-failed.json"))),
                      "input": sum(m["input_tokens"] for m in metas), "output": sum(m["output_tokens"] for m in metas), "thinking": sum(m["thinking_tokens"] or 0 for m in metas),
                      "api_seconds": round(sum(m["api_ms"] for m in metas) / 1000, 3), "usd": str(sum((Decimal(m["usd"]) for m in metas), Decimal(0))),
                      "cli_usd": round(sum(m["cli_cost_usd"] for m in metas), 7)}
    return out


if __name__ == "__main__":
    for phase in PHASES:
        src = base.PRIVATE / phase
        for f in [*src.glob("started*.json"), *src.glob("phase*.json")]:
            put(f"data/{phase}/_records/{f.name}", base.read(f))
        for f in sorted(src.glob("*-response.json")):
            job, r = f.name[:-len("-response.json")], base.read(f)
            sent = base.read(src / f"{job}-sent.json")
            meta, ret = (src / f"{job}-meta.json"), (src / f"{job}-retention.json")
            last = sent["messages"][-1]
            put(f"data/{phase}/{job}.json", clean({"job": job, "base (#49's published record)": job.rsplit("-", 1)[0], **base.read(src / f"{job}-dispatch.json"),
                                                   **{k: v for k, v in r.items() if k != "stderr_tail"}, "meta": base.read(meta) if meta.exists() else None,
                                                   "retention": base.read(ret) if ret.exists() else None,
                                                   "sent": {"sha256": sent["sha256"], "messages": len(sent["messages"]), "cli_argument": sent["cli_argument"], "last message": last}}, {}))
        for f in src.glob("*-failed.json"):
            put(f"data/{phase}/_records/{f.name}", base.read(f))
    use = usage()
    total = {k: (str(sum(Decimal(u[k]) for u in use.values())) if k == "usd" else round(sum(u[k] for u in use.values()), 7))
             for k in ("model calls sent", "failed", "input", "output", "thinking", "api_seconds", "usd", "cli_usd")}
    put("usage-totals.json", {"experiment": "B400, #50 candidate", "route": "Claude Code 2.1.302, subscription (no per-call bill); usd = list prices",
                              "subject (claude-haiku-5-5, high)": use, "pilot": {k: (str(Decimal(use["pilot"][k]) + Decimal(use["pilot-follow"][k])) if k == "usd" else use["pilot"][k] + use["pilot-follow"][k]) for k in total},
                              "main": {k: (str(Decimal(use["main"][k]) + Decimal(use["main-follow"][k])) if k == "usd" else round(use["main"][k] + use["main-follow"][k], 7)) for k in total},
                              "subject, all phases": total, "evaluation AI": "none", "#49's records reused (not counted as calls)": {"pilot bases": 16, "main bases": 128}})
    hits = [[str(f.relative_to(HERE)), m] for f in (HERE / "data").rglob("*.json") for m in MARKERS if re.search(m, f.read_text(encoding="utf-8"))]
    print(json.dumps({"total": total, "marker hits": hits}, ensure_ascii=False, indent=1))
    raise SystemExit(bool(hits))
