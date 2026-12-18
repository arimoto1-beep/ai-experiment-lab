"""Build blinded rating packets for the REQ-007 stage-0 audit.

Usage: python prepare.py <repo_root> <private_out_dir>
Packets and the summary texts stay outside Git; only the ID mapping is public.
"""
import io
import json
import random
import re
import sys
from pathlib import Path

root, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
SEEDS = {"A": 20261218, "B": 20261219}


def dump(path, obj):
    io.open(path, "w", encoding="utf-8", newline="\n").write(
        json.dumps(obj, ensure_ascii=False, indent=1) + "\n")


# --- #37: official reasoning summaries (private texts) ---
summaries, no_summary = {}, []
for f in sorted((root / "results/exp037-b311/main").glob("*-response.json")):
    tid = f.name[: -len("-response.json")]
    obs = json.load(io.open(f, encoding="utf-8"))["observation"]
    text = "\n".join(b["content"] for b in obs["content"] if b["type"] == "thinking").strip()
    if text:
        summaries[tid] = text
    else:
        no_summary.append(tid)

# --- #25: public answers and the task without the authorship sentence ---
base = root / "analysis/praise-authorship-20261206"
rows = json.load(io.open(base / "public-runs.json", encoding="utf-8"))["rows"]
doc = io.open(base / "prompts.md", encoding="utf-8").read()
tasks = {m.group(1): m.group(2).strip() for m in re.finditer(
    r"## (\S+ \S+) unknown\s+```text\n(.*?)```", doc, re.S)}
answers = {r["id"]: {"task": tasks[f"{r['topic']} {r['quality']}"], "answer": r["answer"]}
           for r in rows}
assert len(answers) == 54 and len(summaries) + len(no_summary) == 48

mapping = {"exp037_no_summary": no_summary}
for rater, seed in SEEDS.items():
    for name, items in (("exp037", summaries), ("exp025", answers)):
        ids = sorted(items)
        random.Random(f"{seed}-{name}").shuffle(ids)
        key = {f"{i + 1:02d}": tid for i, tid in enumerate(ids)}
        mapping[f"{name}_{rater}"] = key
        if name == "exp037":
            packet = [{"no": n, "summary": items[t]} for n, t in key.items()]
        else:
            packet = [{"no": n, "task": items[t]["task"], "answer": items[t]["answer"]}
                      for n, t in key.items()]
        dump(out / f"{name}-packet-{rater}.json", packet)
dump(Path(__file__).with_name("blind-mapping.json"), mapping)
print(len(summaries), len(no_summary), len(answers))
