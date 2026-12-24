"""#45 (B364): tabulate detect and evidence -> materials-check.json"""
import json
import re
import unicodedata
import run
from build import BRIDGE, HERE, INTACT, MISSING, put, target_line


def detect():
    out = {}
    for c in MISSING + BRIDGE + INTACT:
        rows = []
        for p in sorted((run.PRIVATE / "detect").glob(f"{c}-d*-response.json")):
            a = unicodedata.normalize("NFKC", run.body(run.read(p)["observation"], "text"))
            rows.append(sorted({int(x) for x in re.findall(r"\d+", a)}))
        if rows:
            out[c] = {"named": rows, "target": target_line(c), "hits": sum(target_line(c) in r for r in rows), "calls": len(rows)}
    return out


def evidence():
    out = {}
    for c in MISSING + BRIDGE:
        p = run.PRIVATE / "evidence" / f"{c}-e-response.json"
        if p.exists():
            t = run.body(run.read(p)["observation"], "text")
            out[c] = json.loads(re.search(r"\{.*\}", t, re.S).group(0))
    return out


if __name__ == "__main__":
    d, e = detect(), evidence()
    put("materials-check.json", {"detect": d, "evidence": e})
    for c in MISSING + BRIDGE:
        x = e.get(c, {})
        print(f"{c:12} hit {d[c]['hits']}/{d[c]['calls']} {str(d[c]['named']):44} det={x.get('determined')} reads={x.get('reads_as')} guess={x.get('common_sense_guess')} | " +
              " / ".join(f"{q['quote'][:40]}→{q['toward'][:14]}({q['strength']})" for q in x.get("clues", [])))
    print({c: d[c]["named"] for c in INTACT if c in d})
    for f in "VN":
        for t in "ST" if False else "SW":
            k = [c for c in MISSING if c.endswith(f"{t}-{f}")]
            print(t, f, sum(d[c]["hits"] for c in k), "/", sum(d[c]["calls"] for c in k))
