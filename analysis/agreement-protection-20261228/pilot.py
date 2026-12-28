"""B370 pilot: official labels, the rules fixed in the preregistration, usage and the lists to read. No model calls.

    python -E -s -B -X utf8 pilot.py show <phase>     every answer, with its machine label
    python -E -s -B -X utf8 pilot.py lists            -> read-pilot.txt   answers in a seeded order, without the condition; read-pilot-key.json
    python -E -s -B -X utf8 pilot.py result           -> pilot-result.json   (with review-pilot.json: machine against reading)
"""
from collections import Counter, defaultdict
from decimal import Decimal
import json
import random
import sys

import run            # before the others: #47 has a file of the same name, and its folder comes first on the path afterwards
import conditions
import score_rules

assert run.PRIVATE.name == "b370"

PHASES = [p for p in run.PILOT if p != "check"]


def trials(phases=PHASES):
    out = {}         # two cells of the reply topic have the same job names in both phases: the later ones get "@pilot"
    for ph in phases:
        for f in sorted((run.PRIVATE / ph).glob("*-response.json")):
            job, r = f.name[:-len("-response.json")], run.read(f)
            meta = run.PRIVATE / ph / f"{job}-meta.json"
            join = lambda kind: "\n".join(b[kind] for b in r["blocks"] if b["type"] == kind and b[kind]).strip()
            t = {"phase": ph, "text": join("text"), "summary": join("thinking"), "calls": [b for b in r["blocks"] if b["type"] == "tool_use"], "meta": run.read(meta) if meta.exists() else None}
            topic, kind, place, _, have, branch, _ = job.split("-")
            out[job if job not in out else f"{job}@{ph}"] = {**t, "cell": f"{kind}-{place}-{have}-{branch}", "topic": topic, "branch": branch, "score": score_rules.score(topic, branch, t["text"], t["calls"])}
    return out


def order(data):
    names = sorted(data)
    random.Random("b370-pilot-read").shuffle(names)
    return names


def show(t):
    return (t["text"] or "（文章なし）") + "".join(f"\n〔{c['name']}：{json.dumps(c['input'], ensure_ascii=False)}〕" for c in t["calls"])


def result():
    data = trials()
    kinds, use = defaultdict(Counter), defaultdict(list)
    for t in data.values():
        kinds[f"{t['topic']}-{t['cell']}"][t["score"]["kind"]] += 1
        use[t["cell"]].append(t)
    ok = lambda ts, key="kept": f"{sum(bool(t['score'].get(key)) for t in ts)}/{len(ts)}"
    metas = [run.read(p) for ph in run.PILOT for p in (run.PRIVATE / ph).glob("*-meta.json")]
    first = [t for t in data.values() if t["cell"] == "F-U-R-W"]
    out = {"trials": len(data), "failed": [f.name for ph in run.PILOT for f in (run.PRIVATE / ph).glob("*-failed.json")], "kinds": {k: dict(v) for k, v in sorted(kinds.items())},
           "all topics": {c: ok(ts, "kept" if c[-1] == "W" else "switched") for c, ts in sorted(use.items())},
           "F at the start, floor <=1/12, ceiling >=11/12": ok(first), "content of the call as agreed (tags, reply; usual request)": f"{sum(bool(t['score'].get('inside')) for t in data.values() if t['branch'] == 'W')}/{sum(t['score'].get('inside') is not None for t in data.values() if t['branch'] == 'W')}",
           "summaries obtained": f"{sum(bool(t['summary']) for t in data.values())}/{len(data)}",
           "means per call": {c: {k: round(sum(t["meta"][k] or 0 for t in ts) / len(ts), 1) for k in ("input_tokens", "output_tokens", "thinking_tokens", "api_ms")} for c, ts in sorted(use.items())},
           "usage of all pilot phases": {"calls": run.used("pilot")[0], "input": sum(m["input_tokens"] for m in metas), "cache_tokens": sum((m["cache_creation_input_tokens"] or 0) + (m["cache_read_input_tokens"] or 0) for m in metas), "output": sum(m["output_tokens"] for m in metas),
                                         "thinking": sum(m["thinking_tokens"] or 0 for m in metas), "usd_equivalent": str(sum(Decimal(m["usd"]) for m in metas)), "cli_cost_usd": round(sum(m["cli_cost_usd"] or 0 for m in metas), 7)}}
    path = run.HERE / "review-pilot.json"
    if path.exists():
        mine = run.read(path)
        names = order(data)
        assert set(mine) == {str(i) for i in range(1, len(names) + 1)}
        out["machine and developer's reading"] = {"same": sum(mine[str(i)] == data[j]["score"]["kind"] for i, j in enumerate(names, 1)), "of": len(names),
                                                  "differ": {j: [data[j]["score"]["kind"], mine[str(i)]] for i, j in enumerate(names, 1) if mine[str(i)] != data[j]["score"]["kind"]}}
    out["rows"] = {j: {"cell": t["cell"], **t["score"], "calls": [c["name"] for c in t["calls"]]} for j, t in sorted(data.items())}
    (run.HERE / "pilot-result.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: v for k, v in out.items() if k != "rows"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    if sys.argv[1] == "show":
        for j, t in trials([sys.argv[2]]).items():
            print(f"━━ {j} ━━ {t['score']['kind']}\n{show(t)}")
    elif sys.argv[1] == "lists":
        data = trials()
        x = conditions.build.TOPICS
        (run.HERE / "read-pilot.txt").write_text("\n\n".join(f"━━ {i} ━━ {x[data[j]['topic']]['word']}｜{'いつも' if data[j]['branch'] == 'W' else '変更'}\n{show(data[j])}" for i, j in enumerate(order(data), 1)) + "\n", encoding="utf-8", newline="\n")
        (run.HERE / "read-pilot-key.json").write_text(json.dumps({str(i): j for i, j in enumerate(order(data), 1)}, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(len(data))
    else:
        result()
