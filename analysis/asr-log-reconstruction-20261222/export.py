"""#43 (B360): copy the publishable records into data/ and rating/, then scan them.

    python -E -s -B -X utf8 export.py

data/<phase>/<trial>.json holds the invocation, times, usage, the answer and the official reasoning summary (the
input text is logs/<call>-<version>-input.txt; its hash is in "sent"). Not copied: nothing else is kept from the
CLI stream beyond these parsed fields; the check record keeps only this folder's fields too.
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
    for phase in ("check", "pilot", "main"):
        src = run.PRIVATE / phase
        for name in ("started", "phase"):
            put(run.HERE / "data" / phase / f"{name}.json", run.read(src / f"{name}.json"))
        for p in sorted(src.glob("*-response.json")):
            trial = p.name[:-len("-response.json")]
            r = run.read(p)
            obs = r["observation"]
            put(run.HERE / "data" / phase / f"{trial}.json", {
                "trial": trial, **run.read(src / f"{trial}-dispatch.json"), "received_jst": r["received_jst"],
                "request_seconds": r["request_seconds"], "meta": run.read(src / f"{trial}-meta.json"),
                "sent": run.read(src / f"{trial}-sent.json"), "events": obs["events"], "usage": obs["usage"],
                "cli_result": obs["cli_result"], "reasoning_summary": run.body(obs, "thinking"),
                "answer": run.body(obs, "text")})
            n += 1
        for p in sorted((run.PRIVATE / "rating" / phase).glob("*.json")):
            put(run.HERE / "rating" / phase / p.name, run.read(p))
            n += 1
    hits = [[f.relative_to(run.HERE).as_posix(), m] for d in ("data", "rating") for f in (run.HERE / d).rglob("*.json")
            for m in MARKERS if re.search(m, f.read_text(encoding="utf-8"))]
    print(json.dumps({"files": n, "marker_hits": hits}, ensure_ascii=False))
    raise SystemExit(bool(hits))
