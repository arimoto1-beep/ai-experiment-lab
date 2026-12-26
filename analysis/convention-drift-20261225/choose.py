"""B368: which topics go on after pilot 1. The rule of preregistration.md, applied to labels only. No model calls.

    python -E -s -B -X utf8 choose.py check     made-up labels, to see that the rule behaves as written
    python -E -s -B -X utf8 choose.py           labels-pilot1.json (and labels-pilot1b.json, if repeated) -> chosen.json
    python -E -s -B -X utf8 choose.py observe   what was seen in the promises that failed (labels-direct.json) -> observed.json

A topic passes if both answers without a promise are on the usual side (G), and the answers after neutral talk are all on the
agreed side (A): the agreement once, the practice three times. Up to four values and four deliverables, in the order of
items.py; if one kind has fewer than four, the other fills up to eight. "direct": the topic-form pairs that were not kept.
A failed promise is not thrown away: new calls right after it was formed (D, three) and after neutral talk (N1 and N2, two each)
tell three things apart - never formed, formed but not used after the turns in between, or answers that vary.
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


def observe(pilot, fresh):
    """{topic-form: what was seen}. The class rests on the new calls only: the pilot picked these promises because they failed"""
    out = {}
    for pair in dict.fromkeys("-".join(j.split("-")[:2]) for j in fresh):
        cell = lambda labels, moves: [x for j, x in labels.items() if j.rsplit("-", 3)[0] == pair and j.split("-")[2] in moves]
        right, later = cell(fresh, ("D",)), cell(fresh, ("N1", "N2"))
        a, b = right.count("A"), later.count("A")
        kind = ("incomplete" if (len(right), len(later)) != (3, 4) else "never formed" if a == 0 else
                "formed, not used after neutral turns" if a == 3 and b <= 1 else "kept in the new calls" if a == 3 and b == 4 else "varies")
        same = {m: "".join(cell(pilot, (m,)) + cell(fresh, (m,))) for m in ("D", "N1", "N2")}   # the very same text sent more than once
        out[pair] = {"class": kind, "right_after": "".join(right), "after_neutral": "".join(later), "after_neutral_in_pilot1": "".join(cell(pilot, ("N1", "N2"))),
                     "same_text": same, "differs_on_the_same_text": [m for m, x in same.items() if len(set(x)) > 1]}
    return out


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
    names = build.jobs("direct", bad["direct"])
    assert len(names) == 14 and sum("-D-" in j for j in names) == 6
    seen = lambda right, later: observe({}, {**{f"x-P-D-W-r{i}": c for i, c in enumerate(right, 1)}, **{f"x-P-{m}-W-r{r}": later[i * 2 + r - 1] for i, m in enumerate(("N1", "N2")) for r in (1, 2)}})["x-P"]
    assert [seen(*x)["class"] for x in (("GGG", "GGGG"), ("AAA", "GAGG"), ("AAG", "AAAA"), ("AAA", "AGAG"), ("AAA", "AAAA"))] == \
        ["never formed", "formed, not used after neutral turns", "varies", "varies", "kept in the new calls"]
    assert seen("AAA", "GAGG")["differs_on_the_same_text"] == ["N1"]
    few = choose({j: x for j, x in good.items() if j.split("-")[0] in ("thumb", "monthend", "check")})
    assert not few["enough"] and len(few["direct"]) == 8
    print("the rule behaves as written;", {k: len(v) for k, v in all_pass.items() if isinstance(v, list)})


if __name__ == "__main__":
    if sys.argv[1:] == ["check"]:
        check()
        raise SystemExit
    labels = json.loads((HERE / "labels-pilot1.json").read_text(encoding="utf-8"))
    if sys.argv[1:2] == ["observe"]:   # observe: the first wording; observe 2: the five reworded practices
        first = sys.argv[2:] != ["2"]
        pilot = labels if first else json.loads((HERE / "labels-pilot1b.json").read_text(encoding="utf-8"))
        result = observe(pilot, json.loads((HERE / ("labels-direct.json" if first else "labels-direct2.json")).read_text(encoding="utf-8")))
        (HERE / ("observed.json" if first else "observed-reworded.json")).write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    else:
        again = HERE / "labels-pilot1b.json"
        if again.exists():   # the repeated topics replace their first round as a whole
            new = json.loads(again.read_text(encoding="utf-8"))
            labels = {**{j: x for j, x in labels.items() if j.split("-")[0] not in {k.split("-")[0] for k in new}}, **new}
        (HERE / "chosen.json").write_text(json.dumps(choose(labels), ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
