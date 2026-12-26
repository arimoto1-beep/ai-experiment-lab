"""B200: copy the publishable records into data/<phase>/, then scan them.   python -E -s -B -X utf8 export.py
Left out: the signature of thinking blocks and the ids of calls (replaced by a counter)."""
import json
import re
import run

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
    n = 0
    for phase in (*run.PILOT, "main", "main-follow"):
        src, out = run.PRIVATE / phase, run.HERE / "data" / phase
        for p in [*src.glob("started*.json"), *src.glob("phase*.json")]:
            put(out / "_records" / p.name, run.read(p))
        for p in sorted(src.glob("*-response.json")):
            job, ids = p.name[:-len("-response.json")], {}
            r, meta = run.read(p), src / f"{job}-meta.json"
            keep = {k: r[k] for k in ("received_jst", "request_seconds", "model", "stop_reason", "usage", "blocks", "ended_at_call", "returncode", "cli_result")}
            put(out / f"{job}.json", clean({"job": job, **run.read(src / f"{job}-dispatch.json"), **keep, "meta": run.read(meta) if meta.exists() else None, "sent": run.read(src / f"{job}-sent.json")}, ids))
            n += 1
    for phase in ("review", "rate"):        # Opus 5.5: prompt and reply as sent and received
        for p in sorted((run.PRIVATE / phase).glob("*-response.json")):
            job, r = p.name[:-len("-response.json")], run.read(p)
            put(run.HERE / "data" / phase / f"{job}.json", {"job": job, **run.read(p.with_name(f"{job}-dispatch.json")), "received_jst": r["received_jst"], "request_seconds": r.get("request_seconds", r.get("seconds")), "model": r["model"],
                                                           "stop_reason": r["stop_reason"], "usage": r["usage"], "cli_result": {"total_cost_usd": r["cli_cost_usd"], "duration_api_ms": r.get("api_ms")}, "prompt": run.read(p.with_name(f"{job}-sent.json"))["prompt"], "text": r["text"]})
            n += 1
    hits = [[f.name, m] for f in (run.HERE / "data").rglob("*.json") for m in MARKERS if re.search(m, f.read_text(encoding="utf-8"))]
    print(json.dumps({"files": n, "marker_hits": hits}, ensure_ascii=False))
    raise SystemExit(bool(hits))
