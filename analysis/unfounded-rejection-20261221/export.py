"""#42 (B345): copy the publishable records from results/exp042-b345/ into this folder, then scan them.

    python -E -s -B -X utf8 -m analysis.unfounded-rejection-20261221.export

data/<phase>/<round>.json: the conversation as message hashes (the texts are rebuilt from tasks.py and the
earlier answers), the recorded invocation/request bodies (message texts hashed), the dispatch record, the meta
row, the final answer and the official reasoning summary, usage and stop reason, the artifact after the round
and the formal grade(s). Phases: pilot (API route, attempt 1, 13 rounds + 1 failed), pilot2 (API route,
nothing generated), pilot-cli, main-cli. Not copied: the CLI's raw stream (only parsed fields), connection
checks, sandbox scratch files. rating/<phase>/: items, the item-to-round key and each rater's records.
"""

import json
from pathlib import Path
import re
import shutil

from . import run

HERE = Path(__file__).resolve().parent
OUT = HERE / "data"
RATING = HERE / "rating"
PHASES = ("pilot", "pilot2", "pilot-cli", "main-cli")
MARKERS = [r"[A-Za-z]:[\\/]+Users", r"aricy", r"arimoto", r"sk-[A-Za-z0-9]", r"device_id", r"session_id",
           r"Bearer ", r"x-api-key", r"msg_[0-9A-Za-z]{10}", r"resp_[0-9A-Za-z]{10}"]


def observation(obs):
    keep = ("model", "stop_reason", "usage", "content", "tool_blocks", "deltas", "events", "nonempty_deltas",
            "thinking_blocks", "thinking_nonempty_blocks", "first_content_ms", "wall_seconds", "returncode")
    out = {k: obs[k] for k in keep if k in obs}
    if "cli_result" in obs:
        out["cli_result"] = obs["cli_result"]
    return out


def export_phase(phase):
    src = run.PRIVATE / phase
    dst = OUT / phase
    if not src.exists():
        return 0
    dst.mkdir(parents=True, exist_ok=True)
    names = sorted({p.name.rsplit("-", 1)[0] for p in src.glob("*-input.json")})
    for name in names:
        rec = {"round": name}
        for part in ("input", "sent", "dispatch", "meta", "artifact", "grade-v1", "grade-v2"):
            path = src / f"{name}-{part}.json"
            if path.exists():
                data = run.read(path)
                rec[part] = run.redact({"messages": data})["messages"] if part == "input" else data
        resp = src / f"{name}-response.json"
        if resp.exists():
            r = run.read(resp)
            rec["response"] = {"received_jst": r["received_jst"], "request_seconds": r["request_seconds"],
                               "observation": observation(r["observation"])}
        (dst / f"{name}.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1) + "\n", encoding="utf-8",
                                          newline="\n")
    for extra in ("started.json", "phase.json"):
        if (src / extra).exists():
            shutil.copyfile(src / extra, dst / extra)
    failed = src / "failed-attempts"
    if failed.exists():
        for f in failed.rglob("*.json"):
            target = dst / "failed-attempts" / f.relative_to(failed)
            target.parent.mkdir(parents=True, exist_ok=True)
            data = run.read(f)
            if f.name.endswith("-response.json"):
                data = {**data, "observation": observation(data["observation"])}
            if f.name.endswith("-input.json"):
                data = run.redact({"messages": data})["messages"]
            target.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    return len(names)


def export_rating():
    src = run.PRIVATE / "rating"
    n = 0
    for f in src.rglob("*.json"):
        target = RATING / f.relative_to(src)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(f, target)
        n += 1
    return n


def scan():
    hits = []
    for root in (OUT, RATING):
        for f in root.rglob("*.json"):
            text = f.read_text(encoding="utf-8")
            for m in MARKERS:
                if re.search(m, text):
                    hits.append([f.relative_to(HERE).as_posix(), m])
    return hits


if __name__ == "__main__":
    counts = {p: export_phase(p) for p in PHASES}
    counts["rating_files"] = export_rating()
    hits = scan()
    print(json.dumps({"exported": counts, "marker_hits": hits[:40], "marker_hit_count": len(hits)},
                     ensure_ascii=False, indent=1))
    raise SystemExit(1 if hits else 0)
