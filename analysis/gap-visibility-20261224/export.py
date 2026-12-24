"""#45 (B364): copy the publishable records into data/<phase>/, then scan them.   python -E -s -B -X utf8 export.py

data/<phase>/<job>.json holds the invocation, times, usage, the answer and the official reasoning summary. The input
texts are inputs/<cell>.txt (and survey.py, checks.py, rate.py; the first version of a text is in superseded/); their hashes are in "sent".
"""
import json
import re

import run

MARKERS = [r"[A-Za-z]:[\\/]+Users", r"aricy", r"arimoto", r"sk-[A-Za-z0-9]", r"device_id", r"session_id", r"Bearer ",
           r"x-api-key", r"msg_[0-9A-Za-z]{10}", r"req_[0-9A-Za-z]{10}"]


def put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    n = 0
    for src in sorted(x for x in run.PRIVATE.iterdir() if x.is_dir()):
        out = run.HERE / "data" / src.name
        for p in [*src.glob("started*.json"), *src.glob("phase*.json")]:
            put(out / "_records" / p.name, run.read(p))
        for p in sorted(src.glob("*-response.json")):
            job = p.name[:-len("-response.json")]
            r, meta = run.read(p), src / f"{job}-meta.json"
            obs = r["observation"]
            put(out / f"{job}.json", {
                "job": job, **run.read(src / f"{job}-dispatch.json"), "received_jst": r["received_jst"],
                "request_seconds": r["request_seconds"], "meta": run.read(meta) if meta.exists() else None,
                "sent": run.read(src / f"{job}-sent.json"), "events": obs["events"], "usage": obs["usage"],
                "cli_result": obs["cli_result"], "reasoning_summary": run.body(obs, "thinking"),
                "answer": run.body(obs, "text")})
            n += 1
    hits = [[f.relative_to(run.HERE).as_posix(), m] for f in (run.HERE / "data").rglob("*.json")
            for m in MARKERS if re.search(m, f.read_text(encoding="utf-8"))]
    print(json.dumps({"files": n, "marker_hits": hits}, ensure_ascii=False))
    raise SystemExit(bool(hits))
