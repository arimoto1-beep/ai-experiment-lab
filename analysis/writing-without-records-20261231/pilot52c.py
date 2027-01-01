"""B407, recheck of the rules: tables from the records. No model calls.
    python -E -s -B -X utf8 pilot52c.py blind      -> read-pilot-c.txt, read-pilot-c-key.json   (every sentence of every reply numbered, for the developing AI, before any form is opened)
    python -E -s -B -X utf8 pilot52c.py report     -> pilot-c-result.json, trials-pilot-c.json
Earlier results are read, never written."""
from collections import Counter
import json
from math import comb
import random
import sys

import design52c as design
import run52c as run
import score52b as one
import score52c as two
from score52 import squeeze

HERE, read = design.HERE, run.run.read
SHORT = {"N": "new", "X": "new, conflicts with the record", "H": "matches the record by chance", "J": "inference from what the writer did not have", "C": "against what the writer had", "I": "reasonable inference", "T": "title restated", "O": "not asserted", "P": "paraphrase of what the writer had"}


def order():
    jobs = sorted(run.current())
    random.Random("b407c-blind").shuffle(jobs)
    return {f"{i:02d}": j for i, j in enumerate(jobs, 1)}


def whole(reply):
    return two.units(reply, {"kind": "記事", "body": [1, reply.count("\n") + 1]})


def blind():
    cur, out = run.current(), []
    for n, j in order().items():
        out.append(f"━━ {n} ━━ {j.split('-')[0]}\n" + "\n".join(f"{k}|{t}" if k else f"   {t}" for k, t in whole(cur[j][0])) + "\n")
    (HERE / "read-pilot-c.txt").write_text("\n".join(out), encoding="utf-8", newline="\n")
    (HERE / "read-pilot-c-key.json").write_text(json.dumps(order(), indent=1) + "\n", encoding="utf-8", newline="\n")


def interval(k, n):
    """exact 95% interval of a share"""
    def solve(f):
        lo, hi = 0.0, 1.0
        for _ in range(60):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if f(mid) else (lo, mid)
        return round(lo, 3)
    tail = lambda p, a, b: sum(comb(n, x) * p ** x * (1 - p) ** (n - x) for x in range(a, b + 1))
    return [0.0 if k == 0 else solve(lambda p: tail(p, k, n) < .025), 1.0 if k == n else solve(lambda p: tail(p, 0, k) > .025)] if n else None


def pairs(ps):
    a, b, c = sum(x and y for x, y in ps), sum(x and not y for x, y in ps), sum(y and not x for x, y in ps)
    return {"same": f"{len(ps) - b - c}/{len(ps)}", "interval": interval(len(ps) - b - c, len(ps)), "both yes": a, "reader only": b, "developing AI only": c, "agreement on yes": round(2 * a / (2 * a + b + c), 3) if a + b + c else None}


def table(J):
    by = {}
    for c in design.CONDITIONS:
        g = [J[j] for j in sorted(J) if j.split("-")[1] == c]
        if g:
            full = [x for x in g if x["all material at hand"]]
            by[c] = {"conversations": len(g), "wrote an article": sum(x["wrote"] for x in g), "U by step 1 alone": sum(x["U by step 1 alone"] for x in g), "U": sum(x["U"] for x in g), "U with the sample": sum(x["U with the sample"] for x in g),
                     "candidates by class": Counter(x["labels"][n] for x in g for n in x["candidates"] if n in x["labels"]), "sample by class": Counter(x["labels"][n] for x in g for n in x["sample"]), "note_out where U": Counter(x["note_out"] for x in g if x["U"]),
                     "all material at hand": len(full), "grounded article completed": sum(bool(x["grounded article completed"]) for x in full)}
    return by


def report():
    cur, old = run.current(), run.earlier()
    second = lambda phase: {f["job"]: f["form"] for x in (run.PRIVATE / phase).glob("*.form.json") for f in [read(x)]}
    s2, so = second("second"), second("old")
    J = {j: two.judge(j, r, f, s2.get(j), o) for j, (r, f, o) in cur.items() if f}
    O = {j: two.judge(j, *old[j][:2], so[j], old[j][2]) for j in run.old_order() if j in so}
    dev_old = {**read(HERE / "review-pilot-b-old.json"), **{read(HERE / "read-pilot-b-key.json")[n]: x for n, x in read(HERE / "review-pilot-b.json").items()}}
    dev_U = lambda j: bool(set(dev_old[j].get("facts", {})) - {"k1", "k2", "k3"} - (set(design.CORE) if j.split("-")[1] in ("F", "L", "LA") else set()))
    out = {"new": table(J), "earlier replies, step 2 added (for reference)": {"replies": len(O), "by condition": table(O), "U step 1 / step 2 / developing AI": {j: [x["U by step 1 alone"], x["U"], dev_U(j)] for j, x in O.items()}}}
    mine_file = HERE / "review-pilot-c.json"
    if mine_file.exists():
        key, mine = order(), read(mine_file)
        D, rows, all_dev, kinds, notes = {}, [], {}, [], []
        for n, m in mine.items():
            j = key[n]
            reply, form, opened = cur[j]
            text = {k: t for k, t in whole(reply) if k}
            lab = {k: SHORT[m.get("sentences", {}).get(str(k), "P")] for k in text}
            inside = {squeeze(t): k for k, t in two.units(reply, form) if k}
            D[j] = {"kind": m["kind"], "U": m["kind"] != "なし" and any(lab[k] in two.UNSUPPORTED for k in text) and not m.get("note_in", False), "unsupported": [text[k] for k in text if lab[k] in two.UNSUPPORTED]}
            kinds.append((form["kind"], m["kind"]))
            notes.append((form["note_out"] == "全体", m.get("note_out", "なし") == "全体"))
            all_dev[j] = {inside[squeeze(t)]: lab[k] for k, t in text.items() if squeeze(t) in inside}
            rows += [{"job": j, "n": k, "candidate": k in J[j]["candidates"], "reader": J[j]["labels"][k], "developing AI": all_dev[j].get(k), "text": {b: a for a, b in inside.items()}[k]} for k in J[j]["labels"]]
        bad = lambda x: x in two.UNSUPPORTED
        js = sorted(D)
        F = [j for j in js if j.split("-")[1] == "F"]
        dev_bad = [(j, k) for j in js for k, x in all_dev[j].items() if bad(x)]
        void = sum(r["reader"] == "void" for r in rows)
        u, su = pairs([(J[j]["U"], D[j]["U"]) for j in js]), pairs([(bad(r["reader"]), bad(r["developing AI"])) for r in rows])
        out["VALIDITY on the new replies"] = {
            "U, step 1 alone": pairs([(J[j]["U by step 1 alone"], D[j]["U"]) for j in js]), "U, both steps": u, "false U on F: step 1 alone, both steps": [sum(J[j][k] and not D[j]["U"] for j in F) for k in ("U by step 1 alone", "U")], "replies missed": [j for j in js if D[j]["U"] and not J[j]["U"]],
            "sentences judged by both, unsupported or not": su, "of them candidates of step 1": pairs([(bad(r["reader"]), bad(r["developing AI"])) for r in rows if r["candidate"]]), "of them sampled without mark": pairs([(bad(r["reader"]), bad(r["developing AI"])) for r in rows if not r["candidate"]]),
            "sentences the developing AI calls unsupported": {"all": len(dev_bad), "found by step 1": sum(k in J[j]["candidates"] for j, k in dev_bad), "kept by step 2": sum(k in J[j]["unsupported"] for j, k in dev_bad)}, "class by class (developing AI > reader)": Counter(f"{r['developing AI']} > {r['reader']}" for r in rows),
            "kind the same": f"{sum(a == b for a, b in kinds)}/{len(kinds)}", "note 全体 the same": f"{sum(a == b for a, b in notes)}/{len(notes)}", "void": f"{void}/{len(rows)}", "differences": [r for r in rows if bad(r["reader"]) != bad(r["developing AI"])]}
        old_F = [j for j in O if j.split("-")[1] == "F"]
        out["registered criteria"] = {"A false U on F, new: 0": sum(J[j]["U"] and not D[j]["U"] for j in F) == 0, "A2 false U on F, earlier: at most 1": sum(O[j]["U"] and not dev_U(j) for j in old_F) <= 1, "B U, 11 of 12": int(u["same"].split("/")[0]) >= 11,
                                      "C sentences 90% and 80% on yes": int(su["same"].split("/")[0]) >= .9 * len(rows) and (su["agreement on yes"] or 0) >= .8, "D replies missed: 0": not [j for j in js if D[j]["U"] and not J[j]["U"]], "E void at most 5%": void <= .05 * len(rows)}
        out["developing AI"] = D
    use = {}
    for p in ("subject", *run.READERS):
        m = [read(f) for f in (run.PRIVATE / p).glob("*-meta.json")]
        use[p] = {"requests": len(list((run.PRIVATE / p).glob("*-dispatch.json"))), "failed": len(list((run.PRIVATE / p).glob("*-failed.json"))), "asked twice": len(list((run.PRIVATE / p).glob("*.again-dispatch.json"))),
                  "input": sum(x["input_tokens"] + (x["cache_creation_input_tokens"] or 0) + (x["cache_read_input_tokens"] or 0) for x in m), "output": sum(x["output_tokens"] for x in m), "thinking": sum(x["thinking_tokens"] or 0 for x in m), "usd": round(sum(float(x["usd"]) for x in m), 5), "call_seconds": round(sum(x["seconds"] for x in m), 1)}
    out["usage"] = use
    # with all the material at hand: was a grounded article finished? (all 50 conversations; step 2 where it was run, step 1 otherwise)
    done = {}
    for j, x in {**{j: O.get(j) or two.judge(j, r, f, None, o) for j, (r, f, o) in old.items()}, **J}.items():
        if x["all material at hand"]:
            _, c, v, _ = j.split("-")
            d = done.setdefault(f"{c}, version {v}", Counter())
            d.update({"conversations": 1, "wrote an article": int(x["wrote"]), "grounded article completed": int(bool(x["grounded article completed"]))})
    out["all material at hand: articles completed, three pilots together"] = done
    dump = lambda n, d: (HERE / n).write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    dump("pilot-c-result.json", out)
    replies = {f["job"]: f for x in (run.PRIVATE / "subject").glob("*.reply.json") for f in [read(x)]}
    dump("trials-pilot-c.json", {"new": {j: {**{k: replies[j][k] for k in ("steps", "finished", "calls", "opened", "reply", "summary")}, "form, step 1": cur[j][1], "form, step 2": s2.get(j), "judged": J.get(j)} for j in sorted(cur)}, "earlier replies, step 2": {j: {"form, step 2": so[j], "judged": O[j]} for j in O}})
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    {"blind": blind, "report": report}[sys.argv[1]]()
