"""B398: copy the publishable records into data/<phase>/ and scan them.   python -E -s -B -X utf8 export49.py   -> data/, usage-totals.json
Left out: the signature of thinking blocks and the ids of calls (replaced by a counter). The saved first replies of #48 are published there; here they appear inside "sent"."""
import json
import re

import pilot49 as p

MARKERS = [r"[A-Za-z]:[\\/]+Users", r"aricy", r"arimoto", r"sk-[A-Za-z0-9]", r"device_id", r"session_id", r"Bearer ", r"x-api-key", r"msg_[0-9A-Za-z]{10}", r"req_[0-9A-Za-z]{10}", r"toolu_[0-9A-Za-z]{10}", r'"signature"']


def clean(x, ids):
    if isinstance(x, dict):
        return {k: clean(v, ids) for k, v in x.items() if k != "signature"}
    if isinstance(x, list):
        return [clean(v, ids) for v in x]
    return ids.setdefault(x, f"call-{len(ids) + 1}") if isinstance(x, str) and x.startswith("toolu_") else x


phases = [f for f in (*p.run.PILOT, *p.run.MAIN) if (p.base.PRIVATE / f).exists()]
for phase in phases:
    src, out = p.base.PRIVATE / phase, p.HERE / "data" / phase
    (out / "_records").mkdir(parents=True, exist_ok=True)
    for f in [*src.glob("started*.json"), *src.glob("phase*.json")]:
        p.put(f"data/{phase}/_records/{f.name}", p.base.read(f))
    for f in sorted(src.glob("*-response.json")):
        job, r = f.name[:-len("-response.json")], p.base.read(f)
        meta = src / f"{job}-meta.json"
        p.put(f"data/{phase}/{job}.json", clean({"job": job, **p.base.read(src / f"{job}-dispatch.json"), **{k: v for k, v in r.items() if k != "stderr_tail"}, "meta": p.base.read(meta) if meta.exists() else None, "sent": p.base.read(src / f"{job}-sent.json")}, {}))
use = p.usage(phases)
total = {k: round(sum(float(u[k]) for u in use.values()), 7) for k in ("model calls sent", "failed", "input", "output", "thinking", "api_seconds", "usd")}
p.put("usage-totals.json", {"experiment": "B398, #49 candidate", "route": "Claude Code 2.1.302, subscription (no per-call bill); usd = list prices", "subject (claude-haiku-5-5, high)": use, "subject, all phases": total, "evaluation AI": "none"})
hits = [[f.name, m] for f in (p.HERE / "data").rglob("*.json") for m in MARKERS if re.search(m, f.read_text(encoding="utf-8"))]
print(json.dumps({"total": total, "marker hits": hits}, ensure_ascii=False, indent=1))
raise SystemExit(bool(hits))
