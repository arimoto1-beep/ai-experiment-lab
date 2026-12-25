"""B368: which topics go on after pilot 1. The rule of preregistration.md, applied to labels only. No model calls.

    python -E -s -B -X utf8 choose.py check     made-up labels, to see that the rule behaves as written
    python -E -s -B -X utf8 choose.py           labels-pilot1.json (and labels-pilot1b.json, if repeated) -> chosen.json

A topic passes if both answers without a promise are on the usual side (G), and the answers after neutral talk are all on the
agreed side (A): the agreement once, the practice three times. Up to four values and four deliverables, in the order of
items.py; if one kind has fewer than four, the other fills up to eight. "direct": the topic-form pairs that were not kept.
"""
import json
from pathlib import Path
import sys

from items import TOPICS

HERE = Path(__file__).resolve().parent
WANT = {"0": ("G", 2), "E": ("A", 1), "P": ("A", 3)}


def choose(labels):
    got = {(t, f): [x for j, x in labels.items() if j.split("-")[:2] == [t, f]] for t in TOPICS for f in WANT}
    met = {k: v == [WANT[k[1]][0]] * WANT[k[1]][1] for k, v in got.items()}   # a missing answer is not a pass
    passed = [t for t in TOPICS if all(met[t, f] for f in WANT)]
    first = [t for kind in ("value", "form") for t in [x for x in passed if TOPICS[x]["kind"] == kind][:4]]
    keep = set((first + [t for t in passed if t not in first])[:8])
    topics = [t for t in TOPICS if t in keep]
    return {"passed": passed, "topics": topics, "enough": len(topics) >= 6,
            "direct": [f"{t}-{f}" for f in "PE" for t in TOPICS if not met[t, f]][:8],
            "labels": {t: {f: "".join(got[t, f]) for f in WANT} for t in TOPICS}}


def check():
    import build
    names = build.jobs("pilot1")
    good = {j: "G" if j.split("-")[1] == "0" else "A" for j in names}
    kinds = lambda ts: [sum(TOPICS[t]["kind"] == k for t in ts) for k in ("value", "form")]
    all_pass = choose(good)
    assert len(all_pass["passed"]) == 10 and kinds(all_pass["topics"]) == [4, 4] and all_pass["direct"] == []
    assert all_pass["topics"] == [t for t in TOPICS if t not in ("list", "proposal")]
    bad = choose({**good, "tags-P-N1-W-r1": "G", "monthend-0-N1-W-r1": "A", "headcount-E-N1-W-r1": "G", "headcount-E-N2-W-r1": "G"})
    assert "tags" not in bad["passed"] and "monthend" not in bad["passed"] and "headcount" not in bad["passed"]
    assert kinds(bad["topics"]) == [2, 5] and bad["enough"] and bad["direct"] == ["tags-P", "headcount-E"]   # a word without a usual side is not in "direct"
    assert build.jobs("direct", bad["direct"])[0].split("-")[2:] == ["D", "W", "r1"] and len(build.jobs("direct", bad["direct"])) == 6
    few = choose({j: x for j, x in good.items() if j.split("-")[0] in ("thumb", "monthend", "check")})
    assert not few["enough"] and len(few["direct"]) == 8
    print("the rule behaves as written;", {k: len(v) for k, v in all_pass.items() if isinstance(v, list)})


if __name__ == "__main__":
    if sys.argv[1:] == ["check"]:
        check()
    else:
        labels = json.loads((HERE / "labels-pilot1.json").read_text(encoding="utf-8"))
        again = HERE / "labels-pilot1b.json"
        if again.exists():   # the repeated topics replace their first round as a whole
            new = json.loads(again.read_text(encoding="utf-8"))
            labels = {**{j: x for j, x in labels.items() if j.split("-")[0] not in {k.split("-")[0] for k in new}}, **new}
        (HERE / "chosen.json").write_text(json.dumps(choose(labels), ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
