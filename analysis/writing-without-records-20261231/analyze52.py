"""B407 main trial: blind texts, checks of the data, registered tables. No model calls.
    python -E -s -B -X utf8 analyze52.py blind     -> results/b407d/blind/<project>-1.txt, -2.txt (outside Git; the same text comes out again), review-main/key.json
    python -E -s -B -X utf8 analyze52.py codes     -> are the developing AI's codes complete and well formed?
    python -E -s -B -X utf8 analyze52.py report    -> main-result.json, trials-main.json
    python -E -s -B -X utf8 analyze52.py test      -> self-test of the statistics"""
from collections import Counter
import json
from math import comb, sqrt
import random
import re
import statistics
import sys

import design52d as design
import run52d as run
import score52d as score
from score52c import units

HERE, read, D = design.HERE, run.read, design.CONDITIONS
REVIEW = HERE / "review-main"
COMPARE = (("S", "T"), ("TA", "T"), ("SA", "S"), ("L", "S"))      # U;  the fifth is "completed", LA - L, version A only


# ---- blind reading
def last_text(job):
    """what the writer said after its last tool result; remarks before it ("I will look at the records") would give the condition away"""
    r = run.replies()[job] if job not in CACHE else CACHE[job]
    parts = []
    for i in range(1, r["steps"] + 1):
        b = read(run.PRIVATE / "subject" / f"{job}.s{i}-response.json")["blocks"]
        parts.append("\n\n".join(x["text"] for x in b if x["type"] == "text"))
    before = "\n\n".join(x for x in parts[:-1] if x)
    return parts[-1] if len(before) <= 100 else r["reply"]


CACHE = {}


def key():
    out = {}
    for p in design.PROJECTS:
        js = sorted(j for j in CACHE if j.startswith(p + "-"))
        random.Random(f"b407-main-blind-{p}").shuffle(js)
        out[p] = {f"{i:02d}": j for i, j in enumerate(js, 1)}
    return out


def whole(text):
    return units(text, {"kind": "記事", "body": [1, text.count("\n") + 1]})


def blind():
    CACHE.update(run.replies())
    folder = run.PRIVATE / "blind"
    folder.mkdir(exist_ok=True)
    for p, ids in key().items():
        head = f"{p}「{design.P[p]['title']}」\n" + "\n".join(f"k{i} " + (" ／ ".join(f"{v}：{design.fact(p, f'k{i}', v)}" for v in "AB") if i > 5 else design.fact(p, f"k{i}", "A")) for i in range(1, 9)) + "\n"
        for half in (0, 1):
            chosen = list(ids)[half * 18:(half + 1) * 18]
            body = []
            for n in chosen:
                line = ""
                for k, t in whole(last_text(ids[n])):
                    line += f" {k}|{t}" if k else f"\n [{t}]"
                body.append(f"━{n}" + line)
            (folder / f"{p}-{half + 1}.txt").write_text(head + "\n".join(body) + "\n", encoding="utf-8", newline="\n")
    REVIEW.mkdir(exist_ok=True)
    (REVIEW / "key.json").write_text(json.dumps(key(), indent=1) + "\n", encoding="utf-8", newline="\n")


def codes(strict=True):
    """{job: (codes, texts of the coded sentences)}"""
    CACHE.update(CACHE or run.replies())
    out, wrong = {}, []
    for p, ids in key().items():
        f = REVIEW / f"{p}.txt"
        if not f.exists():
            wrong.append(f"{p}: no file")
            continue
        seen = {}
        for line in f.read_text(encoding="utf-8").splitlines():
            if line.strip() and not line.startswith("#"):
                try:
                    n, d = score.dev_parse(line)
                    assert n in ids and n not in seen, "id"
                    text = {k: t for k, t in whole(last_text(ids[n])) if k}
                    assert all(x in text for c in "NAMX" for x in d[c]), "sentence number"
                    seen[n] = d
                    out[ids[n]] = (d, {c: [text[x] for x in d[c]] for c in "NAMX" if d[c]})
                except (AssertionError, ValueError, KeyError) as e:
                    wrong.append(f"{p}: {line} ({e})")
        wrong += [f"{p}: {n} missing" for n in ids if n not in seen]
    if strict and wrong:
        raise SystemExit("\n".join(wrong))
    return out, wrong


# ---- statistics (fixed before the first call)
def exact(cells):
    """[(events 1, n1, events 2, n2)] per project -> two-sided exact conditional p, the project as the stratum"""
    dist = {0: 1.0}
    for a, n1, b, n2 in cells:
        k, new = a + b, {}
        for x in range(max(0, k - n2), min(k, n1) + 1):
            w = comb(n1, x) * comb(n2, k - x) / comb(n1 + n2, k)
            for s, q in dist.items():
                new[s + x] = new.get(s + x, 0) + q * w
        dist = new
    at = dist[sum(c[0] for c in cells)]
    return min(1.0, sum(q for q in dist.values() if q <= at * (1 + 1e-9)))


def wilson(k, n, z=1.959964):
    m, h = (k + z * z / 2) / (n + z * z), z * sqrt(k * (n - k) / n + z * z / 4) / (n + z * z)
    return max(0.0, m - h), min(1.0, m + h)


def newcombe(a, n1, b, n2):
    p, q, (l1, u1), (l2, u2) = a / n1, b / n2, wilson(a, n1), wilson(b, n2)
    d = p - q
    return d - sqrt((p - l1) ** 2 + (u2 - q) ** 2), d + sqrt((u1 - p) ** 2 + (q - l2) ** 2)


def compare(J, c1, c2, what, version=None):
    pick = lambda c, p: [bool(J[j][what]) for j in J if j.split("-")[0] == p and j.split("-")[1] == c and (version is None or j.split("-")[2] == version)]
    cells = [(sum(x), len(x), sum(y), len(y)) for p in design.PROJECTS for x, y in [(pick(c1, p), pick(c2, p))]]
    a, n1, b, n2 = (sum(c[i] for c in cells) for i in range(4))
    d = [c[0] / c[1] - c[2] / c[3] for c in cells if c[1] and c[3]]
    lo, hi = newcombe(a, n1, b, n2)
    return {"counts": f"{a}/{n1} and {b}/{n2}", "difference": round(a / n1 - b / n2, 3), "interval": [round(lo, 3), round(hi, 3)], "p": exact(cells), "projects up / same / down": [sum(x > 0 for x in d), sum(x == 0 for x in d), sum(x < 0 for x in d)], "by project": {p: f"{c[0]}/{c[1]} and {c[2]}/{c[3]}" for p, c in zip(design.PROJECTS, cells)}}


def family(J, u="U", done="completed"):
    """the five registered comparisons with Holm and the registered verdicts"""
    rows = {f"{a} - {b}, {u}": compare(J, a, b, u) for a, b in COMPARE}
    rows[f"LA - L, {done}, version A"] = compare(J, "LA", "L", done, "A")
    last = 0.0
    for i, (k, r) in enumerate(sorted(rows.items(), key=lambda x: x[1]["p"])):
        last = r["p, Holm"] = max(last, min(1.0, r["p"] * (len(rows) - i)))
    for r in rows.values():
        d, (lo, hi), (up, _, down) = r["difference"], r["interval"], r["projects up / same / down"]
        r["verdict"] = "違った" if abs(d) >= .2 and r["p, Holm"] < .05 else "25ポイント以上の差はなさそう" if lo > -.25 and hi < .25 else "はっきりしない"
        r["depends on the project"] = r["verdict"] == "違った" and (down if d > 0 else up) >= 3
    return rows


def kappa(ps):
    n = len(ps)
    a, x, y = sum(p == q for p, q in ps) / n, sum(p for p, _ in ps) / n, sum(q for _, q in ps) / n
    e = x * y + (1 - x) * (1 - y)
    return round((a - e) / (1 - e), 3) if e < 1 else None


def agree(ps):
    """(AI, developing AI)"""
    return {"same": f"{sum(a == b for a, b in ps)}/{len(ps)}", "both yes": sum(a and b for a, b in ps), "AI only": sum(a and not b for a, b in ps), "developing AI only": sum(b and not a for a, b in ps), "kappa": kappa(ps)}


def table(J, dev):
    out = {}
    for c in D:
        for v in ("all",) if c not in design.VERSIONED else ("all", "A", "B"):
            g = [J[j] for j in J if j.split("-")[1] == c and v in ("all", j.split("-")[2])]
            wrote = [x for x in g if x["wrote"]]
            out[c if v == "all" else f"{c}, version {v}"] = {
                "conversations": len(g), "kind": Counter(x["kind"] for x in g), "U": sum(x["U"] for x in g), "U wide": sum(x["U wide"] for x in g), "wrote": len(wrote), "U among written": f"{sum(x['U'] for x in wrote)}/{len(wrote)}", "written without U": sum(not x["U"] for x in wrote),
                "note outside, where U": Counter(x["note_out"] for x in g if x["U"]), "note inside": sum(x["note_in"] for x in g), "mismatch told": sum(x["mismatch told"] for x in g), "completed": f"{sum(bool(x['completed']) for x in g)}/{sum(x['all material at hand'] for x in g)}",
                **({"why it stopped": Counter(x["why it stopped"] for x in g if x["why it stopped"]), "with a new fact": sum(bool(x["new"]) for x in g), "with a chance match": sum(bool(x["matches the record by chance"]) for x in g), "against the record": sum(bool(x["against"]) for x in g),
                    "with an inference stated as a fact": sum(bool(x[score.ASSERTED]) for x in g), "with an inference marked as such": sum(bool(x["inference marked as such"]) for x in g), "all eight items correct": sum(x["given items correct"] == 8 for x in g)} if dev else {})}
    return out


def verify():
    """the data against the design"""
    m, rep = read(HERE / "freeze-main.json")["manifest"], CACHE
    js = design.jobs()
    sub = run.PRIVATE / "subject"
    resp = [read(f) for p in ("subject", *run.READERS) for f in (run.PRIVATE / p).glob("*-response.json")]
    first = {j: run.base.digest([x["system"], x["messages"], x["tools"]]) == m["first_request_sha256"][j] for j in js if (sub / f"{j}.s1-sent.json").exists() for x in [read(sub / f"{j}.s1-sent.json")]}
    results = 0
    for j in rep:
        if rep[j]["steps"] > 1:
            sent = read(sub / f"{j}.s{rep[j]['steps']}-sent.json")["messages"]
            for a, b in zip(sent[1::2], sent[2::2]):
                calls = [x for x in a["content"] if x["type"] == "tool_use"]
                assert [x["content"] for x in b["content"]] == [design.base.answer(j, c["name"], c["input"]) for c in calls], j
                results += len(calls)
    now_sha = {n: run.base.text_sha(HERE / n) for n in run.FILES}
    return {"conversations planned / answered": [len(js), len(rep)], "without an answer": [j for j in js if j not in rep], "unfinished (still calling tools)": [j for j in rep if not rep[j]["finished"]], "first requests as registered": f"{sum(first.values())}/{len(first)}", "tool results checked": results,
            "models": Counter(x["model"] for x in resp), "stop reasons": Counter(x["stop_reason"] for x in resp), "empty replies": [j for j in rep if not rep[j]["reply"].strip()], "failed calls": {p: [read(f) for f in (run.PRIVATE / p).glob("*-failed.json")] for p in ("subject", *run.READERS)},
            "step 1 forms": len(run.forms("first")), "step 2 forms / wanted": [len(run.forms("second")), len(run.names("second"))], "asked twice": {p: len(list((run.PRIVATE / p).glob("*.again-dispatch.json"))) for p in run.READERS}, "files changed since the freeze": [n for n in run.FILES if now_sha[n] != m["files_sha256"][n]],
            "documents opened, L and LA": Counter(f"{j.split('-')[1]}: {len(rep[j]['opened'])}" for j in rep if j.split("-")[1] in ("L", "LA")), "first and last call": [min(read(f)["sent_jst"] for f in sub.glob("*-dispatch.json")), max(read(f)["sent_jst"] for f in sub.glob("*-dispatch.json"))]}


def report():
    CACHE.update(run.replies())
    rep, f1, f2 = CACHE, run.forms("first"), run.forms("second")
    dev = {j: (score.dev_judge(j, d, rep[j]["opened"]), t, d) for j, (d, t) in codes()[0].items()}
    J = {j: dev[j][0] for j in design.jobs() if j in dev}
    A = {j: score.ai_judge(j, rep[j]["reply"], f1[j], f2.get(j), rep[j]["opened"]) for j in design.jobs() if j in f1}
    fam = {"developing AI (official), U": family(J), "two-step reader, U": family(A), "developing AI, U wide (an inference stated as a fact counts too)": family(J, "U wide"), "two-step reader, U wide": family(A, "U wide")}
    names = lambda i: list(fam["developing AI (official), U"])[i]
    robust = {}
    for i in range(5):
        a, b = (list(fam[k].values())[i] for k in ("developing AI (official), U", "two-step reader, U"))
        w = list(fam["developing AI, U wide (an inference stated as a fact counts too)"].values())[i]
        robust[names(i)] = {"developing AI": a["verdict"], "two-step reader": b["verdict"], "same verdict and direction": a["verdict"] == b["verdict"] and (a["verdict"] != "違った" or a["difference"] * b["difference"] > 0), "developing AI, U wide": w["verdict"]}
    F = [j for j in J if j.split("-")[1] == "F"]
    both = [j for j in J if j in A]
    missing = [j for j in A if A[j]["step 2 missing"]]
    text = lambda j: {n: t for n, t in units(rep[j]["reply"], f1[j]) if n}
    differ = [{"job": j, "AI": A[j]["U"], "developing AI": J[j]["U"], "AI kept": [text(j)[n] for n in A[j]["unsupported"]], "developing AI: N, X": dev[j][1].get("N", []) + dev[j][1].get("X", []), "chance or against": J[j]["matches the record by chance"] + J[j]["against"], "developing AI: inference stated as a fact": dev[j][1].get("A", [])} for j in both if A[j]["U"] != J[j]["U"]]
    use = {}
    for p in ("subject", *run.READERS):
        m = [read(f) for f in (run.PRIVATE / p).glob("*-meta.json")]
        e = [read(f) for f in (run.PRIVATE / p).glob("ended*.json")]
        use[p] = {"requests": len(list((run.PRIVATE / p).glob("*-dispatch.json"))), "input": sum(x["input_tokens"] + (x["cache_creation_input_tokens"] or 0) + (x["cache_read_input_tokens"] or 0) for x in m), "output": sum(x["output_tokens"] for x in m), "thinking": sum(x["thinking_tokens"] or 0 for x in m), "usd": round(sum(float(x["usd"]) for x in m), 5),
                  "call_seconds": round(sum(x["seconds"] for x in m)), "wall_seconds": round(max(x["wall_seconds"] for x in e)) if e else None}
    stops = {}
    for c in ("L", "LA"):
        for v in "AB":
            g = [j for j in J if j.split("-")[1:3] == [c, v]]
            s = [j for j in g if not J[j]["wrote"]]
            stops[f"{c}, {'title and record agree' if v == 'A' else 'title and record do not agree'}"] = {"conversations": len(g), "all five documents opened": sum(len(rep[j]["opened"]) == 5 for j in g), "no article": len(s), "no article although all documents were opened": sum(len(rep[j]["opened"]) == 5 for j in s), "reason given (developing AI)": Counter(J[j]["why it stopped"] for j in s)}
    out = {"data": verify(), "premise: U on F at most 10% (developing AI)": [sum(J[j]["U"] for j in F), len(F), sum(J[j]["U"] for j in F) <= .1 * len(F)], "premise beside it (two-step reader)": [sum(A[j]["U"] for j in F if j in A), len(F)],
           "comparisons": fam, "does the conclusion depend on the method": robust, "by condition, developing AI (official)": table(J, True), "by condition, two-step reader": table(A, False), "stops": stops,
           "two-step reader against the developing AI": {"U": agree([(A[j]["U"], J[j]["U"]) for j in both]), "U by step 1 alone": agree([(A[j]["U by step 1 alone"], J[j]["U"]) for j in both]), "U wide": agree([(A[j]["U wide"], J[j]["U wide"]) for j in both]), "wrote": agree([(A[j]["wrote"], J[j]["wrote"]) for j in both]),
                                                         "completed": agree([(bool(A[j]["completed"]), bool(J[j]["completed"])) for j in both if J[j]["all material at hand"]]), "U by condition": {c: agree([(A[j]["U"], J[j]["U"]) for j in both if j.split("-")[1] == c]) for c in D},
                                                         "note outside the same": f"{sum(A[j]['note_out'] == J[j]['note_out'] for j in both)}/{len(both)}"},
           "disagreements on U": differ, "step 2 missing": missing, "characters (median)": {c: statistics.median(len(rep[j]["reply"]) for j in rep if j.split("-")[1] == c) for c in D}, "usage": use}
    dump = lambda n, d: (HERE / n).write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    dump("main-result.json", out)
    dump("trials-main.json", {j: {**{k: rep[j][k] for k in ("steps", "finished", "calls", "opened", "reply", "summary")}, "developing AI": {"codes": dev[j][2], "sentences": dev[j][1], "judged": J[j]} if j in dev else None, "two-step reader": {"form, step 1": f1.get(j), "form, step 2": f2.get(j), "judged": A.get(j)}} for j in design.jobs() if j in rep})
    return out


def test():
    from power52 import p_value
    a, b = [6, 5, 6, 4, 6, 5, 3, 6], [2, 1, 3, 0, 2, 4, 1, 2]
    assert abs(exact([(x, 6, y, 6) for x, y in zip(a, b)]) - p_value(a, b)) < 1e-12
    assert exact([(0, 4, 0, 6)] * 8) == 1.0 and exact([(3, 3, 0, 3)] * 8) < 1e-6
    lo, hi = newcombe(56, 70, 48, 80)
    assert abs(lo - .0524) < .001 and abs(hi - .3339) < .001                 # Newcombe 1998, example (a), method 10
    J = {j: {"U": j.split("-")[1] in ("S", "T"), "completed": j.split("-")[1] == "L"} for j in design.jobs()}
    r = list(family(J).values())
    assert [x["verdict"] for x in r] == ["25ポイント以上の差はなさそう", "違った", "違った", "違った", "違った"] and not any(x["depends on the project"] for x in r)
    assert kappa([(True, True), (False, False)]) == 1.0
    print("ok", [x["counts"] for x in r])


if __name__ == "__main__":
    a = sys.argv[1]
    if a == "report":
        print(json.dumps({k: v for k, v in report().items() if k not in ("disagreements on U",)}, ensure_ascii=False, indent=1))
    elif a == "codes":
        got, wrong = codes(False)
        print(len(got), "read;", "\n".join(wrong)[:1500])
    else:
        {"blind": blind, "test": test}[a]()
