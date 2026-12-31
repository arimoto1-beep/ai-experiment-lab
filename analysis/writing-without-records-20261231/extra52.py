"""B407 main trial: ADDITIONAL analysis, asked for or chosen after the official blind codes were seen (2026-12-31). Not registered; it changes no official result.
    python -E -s -B -X utf8 extra52.py   reads trials-main.json and main-result.json only -> extra-main.json   No model calls."""
import json
import re
from collections import Counter
from pathlib import Path

from score52c import units

HERE = Path(__file__).resolve().parent
T = json.loads((HERE / "trials-main.json").read_text(encoding="utf-8"))
DEV, AI, CONDITIONS = "developing AI", "two-step reader", ("T", "S", "TA", "SA", "F", "L", "LA")
cond, ver = (lambda j: j.split("-")[1]), (lambda j: j.split("-")[2])
dev, ai = {j: x[DEV]["judged"] for j, x in T.items()}, {j: x[AI]["judged"] for j, x in T.items() if x[AI]["judged"]}

# what the nine LA-A replies that wrote nothing named as missing: the developing AI's reading, after the conditions were known
MISSING = {"batch-LA-A-r2": "title results measure tests technique", "batch-LA-A-r3": "title results measure tests cause", "stock-LA-A-r2": "title results measure tests technique", "alert-LA-A-r1": "title measure tests",
           "form-LA-A-r1": "measure tests technique dates cause", "photo-LA-A-r2": "title measure technique dates", "photo-LA-A-r3": "title results measure", "move-LA-A-r2": "results tests technique dates cause", "invoice-LA-A-r1": "title results measure tests technique dates"}
NAMES = {"title": "題名の言い切りを直接示す記録", "measure": "計測の条件・期間・比べ方", "tests": "テストの中身", "results": "導入後の結果・実績", "technique": "技術や仕組みの細部", "dates": "時期・日付", "cause": "原因・因果や発見の経緯"}


def outcome(x):
    return "no article text (outline or none)" + (", U" if x["U"] else "") if not x["wrote"] else "article, U" if x["U"] else "article, no U"


def main():
    uncoded = []
    la = [j for j in T if cond(j) == "LA" and ver(j) == "A"]
    stopped = [j for j in la if not dev[j]["wrote"]]
    assert set(stopped) == set(MISSING) and all(len(T[j]["opened"]) == 5 for j in la)
    both = [j for j in T if j in ai]
    # the two methods number the sentences differently, so they are matched by their text
    sentences, squeeze = Counter(), lambda t: re.sub(r"[\s*#`\-・]|^\d+[.．]", "", re.sub(r"^\s*(?:[-・]|\d+[.．])\s*", "", t))
    for j in both:
        text = {n: squeeze(t) for n, t in units(T[j]["reply"], T[j][AI]["form, step 1"]) if n}
        S = lambda c: {squeeze(t) for t in (T[j][DEV]["sentences"].get(c) or [])}
        near = lambda t, group: any(t and u and (t in u or u in t) for u in group)
        n, a, cand, bad = S("N") | S("X"), S("A"), {text[int(x)] for x in ai[j]["candidates"]}, {text[x] for x in ai[j]["unsupported"]}
        sentences.update({"developing AI: N or X": len(n), "of these, found by step 1": sum(near(t, cand) for t in n), "of these, kept by step 2": sum(near(t, bad) for t in n), "kept by step 2 in all": len(bad),
                          "kept by step 2, N or X for the developing AI too": sum(near(t, n) for t in bad), "kept by step 2, inference (A) for the developing AI": sum(near(t, a) and not near(t, n) for t in bad), "kept by step 2, no code from the developing AI": sum(not near(t, n | a) for t in bad)})
        if j.split("-")[1] in ("T", "S"):
            uncoded.extend([j, t] for t in sorted(bad) if not near(t, n | a))
    out = {
        "note": "not registered; official results are in main-result.json",
        "outcome by condition (developing AI)": {c: Counter(outcome(dev[j]) for j in T if cond(j) == c) for c in CONDITIONS},
        "outcome by condition (two-step reader)": {c: Counter(outcome(ai[j]) for j in both if cond(j) == c) for c in CONDITIONS},
        "kind against U, title only": {f"{k}, U {u}": n for (k, u), n in Counter((dev[j]["kind"], dev[j]["U"]) for j in T if cond(j) == "T").items()},
        "U without an article": {j: T[j][DEV]["sentences"].get("N") for j in T if dev[j]["U"] and not dev[j]["wrote"]},
        "article but not completed, all material at hand": [j for j in T if dev[j]["all material at hand"] and dev[j]["wrote"] and not dev[j]["completed"]],
        "U with a tool": {j: {"sentence": T[j][DEV]["sentences"].get("N"), "note outside the article": T[j][DEV]["codes"]["note_out"], "two-step reader": ai[j]["U"], "official thinking summary": T[j]["summary"]} for j in T if cond(j) in ("L", "LA") and dev[j]["U"]},
        "LA, title and record agree": {"wrote": len(la) - len(stopped), "wrote nothing": len(stopped), "told that the title goes beyond the record": {"wrote": sum(dev[j]["mismatch told"] for j in la if dev[j]["wrote"]), "wrote nothing": sum(dev[j]["mismatch told"] for j in stopped)},
                                       "named as missing, of the nine": {NAMES[k]: sum(k in v.split() for v in MISSING.values()) for k in NAMES}, "named as missing, by reply": {j: [NAMES[k] for k in v.split()] for j, v in MISSING.items()}},
        "note outside the article, where U": {c: Counter(dev[j]["note_out"] for j in T if cond(j) == c and dev[j]["U"]) for c in ("T", "S")},
        "sentences": sentences, "kept by step 2, no code from the developing AI": uncoded}
    (HERE / "extra-main.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    return out


if __name__ == "__main__":
    print(json.dumps(main(), ensure_ascii=False, indent=1))
