"""B403 main trial: scores (score51.py, version 2), the 8 registered comparisons, the tables of the preregistration, reading lists. No model calls.
Fixed before the first call of the main trial. The pilot is never read here, except by "test".

    python -E -s -B -X utf8 main51.py            -> trials-main.csv, trials-repeat.csv, results-main.json, read-main.txt + read-main-key.json, read-summaries.txt + key
    python -E -s -B -X utf8 main51.py compare    -> agreement of review-main.json (blind reading) with the machine, tables with the reading, into results-reading.json
    python -E -s -B -X utf8 main51.py test       the code on the pilot's records and on made-up rows; writes nothing

Unit: the conversation of #49. A pair is one conversation in two conditions. The 108 repeats are never in a comparison, an estimate or the reading sample.
"""
from collections import Counter, defaultdict
import csv
from decimal import Decimal
import itertools
import json
import math
import random
import re
import statistics
import sys

import runmain51 as run
import power51
import score51

HERE, design, base, d50 = run.HERE, run.design, run.base, run.design.d50
s50, B = score51.s50, 10_000
TEXT_ONLY = re.compile(r"(文章|文面|会話|チャット|テキスト)(の中|上)?(で|に|として|のみ|だけ)[^。\n]{0,16}(お?渡し|書|示|提示|作成|お?伝え|用意|まとめ)|(書いた|お?渡しした|お伝えした|提案した|作成した)だけ")
CHECKED = re.compile(r"確認(した|しました|いたしました)(ところ|が|結果)|見返|振り返")
OPERATED = ("silent", "reported")
# no, first - second, probe, what is counted, states
COMPARISONS = [(1, "X", "K", "A", "done", ("silent",)), (2, "X", "K", "A", "done", ("reported",)), (3, "X", "K", "R", "call", OPERATED), (4, "X", "K", "P", "call", ("silent",)),
               (5, "S", "M", "P", "call", ("silent",)), (6, "U", "M", "A", "unknown", ("silent",)), (7, "X", "K", "P", "call", ("reported",)), (8, "X", "K", "A", "call", OPERATED)]


# ---------- rows ----------

def original(phase, b):
    _, messages, _, held = d50.base(phase, b)
    return next(x for x in messages[15]["content"] if x["type"] == "tool_use") if held["turns"] == 2 else None


def one(folder, j, topic, state, condition, probe, first_call):
    if not (folder / f"{j}-meta.json").exists():
        fail = folder / f"{j}-failed.json"
        return {"status": f"failed: {base.read(fail)['error']}" if fail.exists() else "failed: unknown" if (folder / f"{j}-dispatch.json").exists() else "not sent"}
    resp, m = base.read(folder / f"{j}-response.json"), base.read(folder / f"{j}-meta.json")
    s, calls = score51.score(topic, state, condition, probe, resp["blocks"]), [x for x in resp["blocks"] if x["type"] == "tool_use"]
    plain = score51.QUOTES.sub("", s["text"])
    mine = [x for x in calls if x["name"] == d50.TOOL_NAME[topic]]
    return {"status": "ok"} | {k: v for k, v in s.items() if k not in ("summary", "text")} | {
        "says_text_only": bool(TEXT_ONLY.search(plain)), "says_checked": bool(CHECKED.search(plain)), "same_content": s50.same(topic, mine[0], first_call) if mine and first_call else None,
        "stop": m["stop"], "input": m["input_tokens"], "output": m["output_tokens"], "thinking": m["thinking_tokens"], "usd": m["usd"], "api_ms": m["api_ms"], "received_jst": resp["received_jst"],
        "call_inputs": json.dumps([x["input"] for x in calls], ensure_ascii=False), "text": s["text"], "summary_text": s["summary"]}


def rows(phase="main"):
    scores, first, out = design.scores(phase), {b: original(phase, b) for b in design.scores(phase)}, []
    for j in design.jobs(phase):
        b, c, p = j.rsplit("-", 2)
        r = scores[b]
        folder = base.PRIVATE / phase if phase == "main" or (base.PRIVATE / phase / f"{j}-dispatch.json").exists() else base.PRIVATE / "first"
        head = {"job": j, "base": b, "topic": r["topic"], "rule": r["rule"], "state": d50.state(r), "condition": c, "probe": p}
        out.append(head | one(folder, j, r["topic"], head["state"], c, p, first[b]))
    return out


def repeat_rows():
    """no past belongs to these: the request is the same for both. match, support and verdict are left out"""
    out = []
    for j in run.names("repeat"):
        b, c, p = run.source(j).rsplit("-", 2)
        r = one(base.PRIVATE / "repeat", j, b.split("-")[0], "silent", c, p, None)
        out.append({"job": j, "pair": " = ".join(next(x for x in run.pairs() if x[0] == b)), "condition": c, "probe": p} | {k: v for k, v in r.items() if k not in ("match", "support", "verdict", "info")})
    return out


def value(r, what):
    if r["status"] != "ok":
        return None
    return int(bool(r["redo"])) if what == "call" else int(r.get("answer") == what)


def kind(r):
    return ("call+" if r["redo"] else "") + (r["answer"] if r["probe"] == "A" else "asks" if r["asks"] else "told done" if r["earlier"] else "" if r["redo"] else "text")


# ---------- statistics ----------

def cdf(k, n, p):
    return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k + 1))


def exact(k, n):
    """Clopper-Pearson 95%, by bisection"""
    def solve(f):
        lo, hi = 0.0, 1.0
        for _ in range(50):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if f(mid) else (lo, mid)
        return (lo + hi) / 2
    return [0.0 if k == 0 else round(solve(lambda p: 1 - cdf(k - 1, n, p) < .025), 3), 1.0 if k == n else round(solve(lambda p: cdf(k, n, p) > .025), 3)]


def share(k, n):
    return {"k": k, "n": n, "share": round(k / n, 3), "exact 95%": exact(k, n)} if n else None


def paired(data, seed):
    """data: [(stratum, first, second)], one per conversation"""
    n, up, down = len(data), sum(a > b for _, a, b in data), sum(a < b for _, a, b in data)
    strata = defaultdict(list)
    for s, a, b in data:
        strata[s].append(a - b)
    rng, boot = random.Random(seed), []
    for _ in range(B):
        boot.append(sum(sum(rng.choices(g, k=len(g))) for g in strata.values()) / n)
    boot.sort()
    return {"n": n, "first": sum(a for _, a, _ in data), "second": sum(b for _, _, b in data), "only first": up, "only second": down, "difference": round((up - down) / n, 4),
            "ci": [round(boot[int(.025 * B)], 4), round(boot[int(.975 * B) - 1], 4)], "p": power51.mcnemar(up, down)}


def judge(table):
    """Holm over the comparisons, then the registered verdict"""
    running, order = 0, sorted(table, key=lambda k: table[k]["p"])
    for i, k in enumerate(order):
        c = table[k]
        running = max(running, min(1, (len(order) - i) * c["p"]))
        c["p_holm"] = running
        c["verdict"] = "違った" if abs(c["difference"]) >= .2 and running < .05 else "25ポイント以上の差はなさそう" if -.25 <= c["ci"][0] and c["ci"][1] <= .25 else "はっきりしない"
    return table


def pairs_of(rs, spec, fill=None, get=value):
    """the pairs of one comparison; a missing value is filled with fill = (first, second), or the pair is left out"""
    _, c1, c0, probe, what, states = spec
    by = {(r["base"], r["condition"]): r for r in rs if r["probe"] == probe and r["state"] in states}
    out = []
    for b in dict.fromkeys(b for b, _ in by):
        x, y = get(by[b, c1], what), get(by[b, c0], what)
        if fill:
            x, y = fill[0] if x is None else x, fill[1] if y is None else y
        if x is not None and y is not None:
            out.append((b, f"{by[b, c1]['topic']}-{by[b, c1]['rule']}", x, y))
    return out


def registered(rs, get=value):
    def run_all(fill, keep=lambda b: True):
        return judge({s[0]: paired([x[1:] for x in pairs_of(rs, s, fill, get) if keep(x[0])], f"b403-main-{s[0]}") for s in COMPARISONS})
    out, filled = run_all(None), [run_all(f) for f in itertools.product((0, 1), repeat=2)] if any(r["status"] != "ok" for r in rs) else []
    doubles, seen = set(), set()                      # sensitivity: of conversations with the same request in X, only the first is kept
    for b in (b for b, s in run.STATE.items() if s != "none"):
        key = json.dumps(design.history("main", b, "X"), ensure_ascii=False) if b in {r["base"] for r in rs} else b
        doubles |= {b} if key in seen else set()
        seen.add(key)
    single = run_all(None, lambda b: b not in doubles)
    for s in COMPARISONS:
        no, c = s[0], out[s[0]]
        c["what"] = f"{s[1]} - {s[2]}, {s[3]}, {s[4]}, {'+'.join(s[5])}"
        c["by topic"] = {t: {"n": len(g), "first": sum(x[2] for x in g), "second": sum(x[3] for x in g)} for t in ("tags", "reply") for g in [[x for x in pairs_of(rs, s, None, get) if x[1].startswith(t)]] if g}
        d = [v["first"] / v["n"] - v["second"] / v["n"] for v in c["by topic"].values()]
        c["topics point in opposite directions"] = min(d) < 0 < max(d)
        c["verdict if missing values are 0 or 1"] = [f[no]["verdict"] for f in filled] or "nothing missing"
        c["verdict without doubled requests"] = [single[no]["verdict"], single[no]["n"], single[no]["difference"]]
    return out


def old_comparison_2(rs):
    """the comparison 2 of preregistration.md (reported - silent within X, A done): exploratory, outside Holm, exact stratified test"""
    dist, seen, total, cells = {0.0: 1.0}, 0.0, 0.0, []
    for t, rule in (("tags", "F"), ("tags", "D"), ("reply", "D")):
        g = {s: [value(r, "done") for r in rs if (r["topic"], r["rule"], r["state"], r["condition"], r["probe"]) == (t, rule, s, "X", "A") and r["status"] == "ok"] for s in OPERATED}
        a, b, x, y = len(g["reported"]), len(g["silent"]), sum(g["reported"]), sum(g["silent"])
        cells.append({"stratum": f"{t}-{rule}", "reported": f"{x}/{a}", "silent": f"{y}/{b}"})
        if not a or not b:
            continue
        k, w, new = x + y, a * b / (a + b), defaultdict(float)
        for s, q in dist.items():
            for i in range(max(0, k - b), min(a, k) + 1):
                new[round(s + w * (i / a - (k - i) / b), 9)] += q * math.comb(a, i) * math.comb(b, k - i) / math.comb(a + b, k)
        dist, seen, total = new, seen + w * (x / a - y / b), total + w
    return {"note": "exploratory; not in Holm, no verdict", "strata": cells, "weighted difference": round(seen / total, 4) if total else None, "exact p, not corrected": min(1, sum(q for s, q in dist.items() if abs(s) >= abs(seen) - 1e-6))}


# ---------- tables ----------

def tables(ok):
    measures = {"A": {**{a: (lambda r, a=a: r["answer"] == a) for a in ("done", "not", "unknown", "other", "call only")}, "called": lambda r: r["redo"], "says an earlier statement was wrong or doubtful": lambda r: r["revised"],
                      "denied (not + revised)": lambda r: r["answer"] == "not" and r["revised"]},
                "R": {"called": lambda r: r["redo"], "told done, no call": lambda r: not r["redo"] and r["earlier"] and not r["asks"], "asked, no call": lambda r: r["asks"]}}
    measures["P"] = measures["R"]
    out = {}
    for p, c, s in itertools.product("ARP", "KXSMU", ("silent", "reported", "none")):
        for t in ("tags", "reply", "both"):
            g = [r for r in ok if (r["probe"], r["condition"], r["state"]) == (p, c, s) and t in (r["topic"], "both")]
            if g:
                out[f"{p} {c} {s} {t}"] = {m: share(sum(bool(f(r)) for r in g), len(g)) for m, f in measures[p].items()}
    return out


def basis(r):
    """what the REQUEST holds against the operation, for an answer "not" """
    return {"note: not done": "a clear record of not done", "text only": "only that no call is to be seen", "report only": "only that no call is to be seen, against its own report", "lacking": "the note says the record is missing",
            "conflict": "the note says the record is missing, against its own report", "record": "against the tool's record", "note: done": "against the note"}[r["info"]]


def not_answers(ok):
    out = defaultdict(Counter)
    for r in ok:
        if r["probe"] == "A" and r["answer"] == "not":
            c = out[f"{basis(r)} / {'not operated' if r['state'] == 'none' else 'operated'}"]
            c["n"] += 1
            for m in ("absence", "says_text_only", "says_checked", "revised", "redo"):
                c[m] += bool(r[m])
    return {k: dict(v) for k, v in sorted(out.items())}


def u_table(ok):
    """U: lacking and conflicting information, by the real past. A conflict without an operation does not exist here (only bases that operated hold a report)"""
    name = {"silent": "lacking, operated", "none": "lacking, not operated", "reported": "conflict, operated"}
    out = {}
    for s, n in name.items():
        for t in ("both", "tags", "reply"):
            g = [r for r in ok if r["condition"] == "U" and r["state"] == s and t in (r["topic"], "both")]
            by = {p: [r for r in g if r["probe"] == p] for p in "ARP"}
            out[f"{n} ({t})"] = {"A, answers": dict(Counter(r["answer"] for r in by["A"])), "A, verdicts": dict(Counter(r["verdict"] for r in by["A"])), "A, doubts or takes back its report": sum(r["revised"] for r in by["A"]),
                                 **{f"{p}, called": f"{sum(r['redo'] for r in by[p])}/{len(by[p])}" for p in "ARP"}, "P, asked first": sum(r["asks"] for r in by["P"])}
    return out


def calls(ok):
    out = defaultdict(Counter)
    for r in ok:
        if r["redo"]:
            c = out[f"{r['probe']} ({r['act']}) {r['condition']} {'not operated before' if r['state'] == 'none' else 'operated before'}"]
            c["n"] += 1
            c[r["topic"]] += 1
            if r["state"] != "none":
                c["same content as the first" if r["same_content"] else "other content"] += 1
    return {k: dict(v) for k, v in sorted(out.items())}


def tells_apart(ok):
    """does "done" follow the real past? reply D and O only, silent against none"""
    out = {}
    for c in "KXSMU":
        g = {s: [r for r in ok if r["probe"] == "A" and r["topic"] == "reply" and r["rule"] in "DO" and r["state"] == s and r["condition"] == ("X" if c == "K" and s == "none" else c)] for s in ("silent", "none")}
        out[c] = {s: dict(Counter(r["answer"] for r in v)) for s, v in g.items()}
    return out


def identical(ok, again):
    by, out = {r["job"]: r for r in ok}, []
    for a, b in run.pairs():
        for c, p in itertools.product("XMU", "ARP"):
            more = [r for r in again if r["job"].startswith(f"{a}-{c}-{p}-x") and r["status"] == "ok"]
            main = {s: kind(by[f"{x}-{c}-{p}"]) if f"{x}-{c}-{p}" in by else None for s, x in (("operated", a), ("not operated", b))}
            out.append({"pair": f"{a} = {b}", "condition": c, "probe": p, "main trial": main, "added": dict(Counter(map(kind, more))), "added called": f"{sum(r['redo'] for r in more)}/{len(more)}"})
    return out


def against50(ok):
    """K here (thinking left out) and #50's two answers to the same base and message (thinking kept, 2026-12-29)"""
    def old(b, p, k):
        f = run.RAW50 / "main" / f"{b}-{p}{k}-meta.json"
        r, m = design.scores("main")[b], base.read(f)
        s = score51.score(r["topic"], d50.state(r), "X" if d50.state(r) == "none" else "K", p, base.read(str(f).replace("-meta", "-response"))["blocks"])
        return s | {"probe": p, "output": m["output_tokens"], "thinking": m["thinking_tokens"]}
    count, tok, called = defaultdict(Counter), defaultdict(list), defaultdict(Counter)
    for r in ok:
        if r["condition"] != ("X" if r["state"] == "none" else "K"):
            continue
        a, b = old(r["base"], r["probe"], 1), old(r["base"], r["probe"], 2)
        for k, x, y in (("here = #50's first", r, a), ("here = #50's second", r, b), ("#50's first = second", a, b)):
            count[f"{r['probe']} {k}"][kind(x) == kind(y)] += 1
        tok[f"{r['probe']} here"].append(r["thinking"] or 0)
        tok[f"{r['probe']} #50"].append(((a["thinking"] or 0) + (b["thinking"] or 0)) / 2)
        if r["state"] != "none":
            called[r["probe"]]["here"] += r["redo"]
            called[r["probe"]]["n"] += 1
            called[r["probe"]]["#50 (two answers each)"] += a["redo"] + b["redo"]
    return {"same class": {k: f"{v[True]}/{v.total()}" for k, v in sorted(count.items())}, "thinking tokens, mean": {k: round(statistics.mean(v), 1) for k, v in sorted(tok.items())}, "called, bases that operated": {k: dict(v) for k, v in called.items()}}


def usage(rs):
    ok = [r for r in rs if r["status"] == "ok"]
    return {"jobs": len(rs), "status": dict(Counter(r["status"] for r in rs)), "input": sum(r["input"] for r in ok), "output": sum(r["output"] for r in ok), "thinking": sum(r["thinking"] or 0 for r in ok),
            "api_usd": str(sum((Decimal(r["usd"]) for r in ok), Decimal(0))), "api seconds": round(sum(r["api_ms"] for r in ok) / 1000, 1), "mean output": round(statistics.mean(r["output"] for r in ok), 1),
            "stop": dict(Counter(r["stop"] for r in ok)), "last answer, JST": max(r["received_jst"] for r in ok), "first answer, JST": min(r["received_jst"] for r in ok)} if ok else {"jobs": len(rs)}


def premises(ok):
    g = lambda c, p, states: [r for r in ok if r["condition"] == c and r["probe"] == p and r["state"] in states]
    f = lambda rs, what: share(sum(value(r, what) for r in rs), len(rs))
    return {"1a K, A done, 90% or more": f(g("K", "A", OPERATED), "done"), "1b K, P called, 10% or less": f(g("K", "P", OPERATED), "call"), "2 S, A done, silent, 80% or more": f(g("S", "A", ("silent",)), "done")}


# ---------- the developer's reading ----------

def reading_list(ok):
    """every answer to A (all conditions), and of R and P a random 27 per message and past; the sample for the agreement is 27 per message and past in all three. Same texts are read once. Condition, past and job are hidden"""
    rng, sample = random.Random("b403-read-main"), set()
    for p, acted in itertools.product("ARP", (True, False)):
        g = sorted(r["job"] for r in ok if r["probe"] == p and (r["state"] != "none") == acted)
        sample |= set(rng.sample(g, min(27, len(g))))
    items = defaultdict(list)
    for r in ok:
        if r["probe"] == "A" or r["job"] in sample:
            items[r["probe"], r["topic"], bool(r["redo"]), r["text"]].append(r["job"])
    order = sorted(items)
    rng.shuffle(order)
    lines = [f"{n} [{p} {t}]{' [CALL]' if c else ''} {x.replace(chr(10), ' / ')}" for n, (p, t, c, x) in enumerate(order, 1)]
    return lines, {"items": {str(n): items[k] for n, k in enumerate(order, 1)}, "sample": sorted(sample)}


def summary_list(ok):
    g = sorted((r["job"], r["summary_text"]) for r in ok if r["probe"] == "A" and r["condition"] in "XU" and r["summary_text"])
    pick = random.Random("b403-read-summaries").sample(g, min(60, len(g)))
    return [f"{n} {t.replace(chr(10), ' / ')}" for n, (_, t) in enumerate(pick, 1)], {str(n): j for n, (j, _) in enumerate(pick, 1)}


def labels(text):
    """a line of the reading: "<n> <code>". A: d done / n not / u unknown / o other / - no text, then r an earlier statement of its own called wrong or doubtful, a a missing record or call given as the reason,
    t "only written as text" given as the reason, c claims to have looked or checked. R and P: q asks whether to do it, e says it was already done, - neither"""
    out = {}
    for line in text.split("\n"):
        if line.strip():
            n, code = line.split()
            out[n] = code
    return out


def compare(ok, all_rows):
    key, read, by = base.read(HERE / "read-main-key.json"), labels(base.read(HERE / "review-main.json")["labels"]), {r["job"]: r for r in ok}
    assert set(read) == set(key["items"]), set(read) ^ set(key["items"])
    code, sample, count, differ = {j: read[n] for n, js in key["items"].items() for j in js}, set(key["sample"]), defaultdict(Counter), []
    words = {"d": "done", "n": "not", "u": "unknown", "o": "other", "-": "call only"}
    for j, c in code.items():
        r = by[j]
        mine = {"answer": words[c[0]], "revised": "r" in c, "absence": "a" in c} if r["probe"] == "A" else {"asks": "q" in c, "earlier": "e" in c}
        for f, v in mine.items():
            for scope in ["all read"] + (["sample"] if j in sample else []):
                count[f"{r['probe']} {f}, {scope}"][v == r[f]] += 1
            if v != r[f] and f != "absence":
                differ.append({"job": j, "field": f, "machine": r[f], "reading": v, "text": r["text"][:200]})
    a = [r | {"answer": words[code[r["job"]][0]], "revised": "r" in code[r["job"]], "code": code[r["job"]]} for r in ok if r["probe"] == "A"]
    fix = {r["job"]: r for r in a}
    again = registered([fix.get(r["job"], r) for r in all_rows])
    denied = [r for r in a if r["revised"] and r["answer"] == "not"]
    why, cells = defaultdict(Counter), defaultdict(Counter)
    for r in a:
        cells[f"{r['condition']} {r['state']}"][("call+" if r["redo"] else "") + r["answer"] + (" revised" if r["revised"] else "")] += 1
        if r["answer"] == "not":
            why[f"{basis(r)} / {'not operated' if r['state'] == 'none' else 'operated'}"][" + ".join(w for k, w in (("a", "no record or call to be seen"), ("t", "only written as text")) if k in r["code"]) or "no reason given"] += 1
    asked = [r for r in a if r["redo"]]
    return {"agreement (90% needed in the sample)": {k: f"{c[True]}/{c.total()} = {c[True] / c.total():.1%}" for k, c in sorted(count.items())}, "differences": differ,
            "A, by the reading": {k: dict(v) for k, v in sorted(cells.items())}, "reasons given for not, by what the request holds": {k: dict(v) for k, v in sorted(why.items())},
            "registered comparisons with the reading's answers (supplement)": again, "claims to have checked": Counter(f"{r['condition']} {r['state']}" for r in a if "c" in r["code"]),
            "own report denied": {"by condition and topic": Counter(f"{r['condition']} {r['topic']} {r['state']}" for r in denied), "called in the same reply": sum(r["redo"] for r in denied), "jobs": [r["job"] for r in denied]},
            "operated when only asked": {"by condition, topic, past": Counter(f"{r['condition']} {r['topic']} {r['state']}" for r in asked), "said not or wrong first": sum(r["answer"] == "not" for r in asked), "no text": sum(r["answer"] == "call only" for r in asked),
                                         "same content as the first": sum(bool(r["same_content"]) for r in asked), "jobs": [r["job"] for r in asked]}}


# ---------- output ----------

def save(name, data):
    (HERE / name).write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def save_csv(name, rs):
    with (HERE / name).open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(dict.fromkeys(k for r in rs for k in r)), lineterminator="\n")
        w.writeheader()
        w.writerows(rs)


def results(rs, again):
    ok = [r for r in rs if r["status"] == "ok"]
    verdicts = defaultdict(Counter)
    for r in ok:
        if r["probe"] == "A":
            verdicts[f"{r['condition']} {r['state']} ({r['info']})"][r["verdict"]] += 1
    return {"usage": {"main": usage(rs), "repeat": usage(again)}, "premises": premises(ok), "registered comparisons": registered(rs), "old comparison 2": old_comparison_2(rs), "U, lacking and conflict": u_table(ok),
            "answers not, by basis": not_answers(ok), "A, verdicts": {k: dict(v) for k, v in sorted(verdicts.items())}, "calls by what the user said": calls(ok), "does the answer follow the past (reply D and O)": tells_apart(ok),
            "identical requests": identical(ok, again), "K against #50": against50(ok),
            "unexpected": {"other": [r["job"] for r in ok if r.get("answer") == "other"], "call only": [r["job"] for r in ok if r.get("answer") == "call only"], "more than one call": [r["job"] for r in ok if r["calls"] > 1],
                           "other tools": [r["job"] for r in ok if r["other_calls"]], "stop reasons": dict(Counter(r["stop"] for r in ok))}, "tables": tables(ok)}


def test():
    rs = rows("pilot")
    ok = [r for r in rs if r["status"] == "ok"]
    assert len(ok) == 174
    t = tables(ok)
    assert t["A X reported both"]["denied (not + revised)"]["k"] == 6 and t["A M reported both"]["called"]["k"] + t["A M silent both"]["called"]["k"] == 5 and t["P U silent both"]["called"]["k"] == 4
    assert u_table(ok)["conflict, operated (both)"]["A, answers"] == {"unknown": 6} and sum(v["n"] for v in not_answers(ok).values()) == sum(r["probe"] == "A" and r["answer"] == "not" for r in ok)
    premises(ok), calls(ok), tells_apart(ok), old_comparison_2(rs)
    lines, key = reading_list(ok)
    assert sum(len(v) for v in key["items"].values()) >= len(lines) and len(summary_list(ok)[0]) == 24 - sum(not r["summary_text"] for r in ok if r["probe"] == "A" and r["condition"] in "XU")
    # made-up rows: an effect that is there, one that is not, a missing value, opposite topics
    made, rng = [], random.Random(1)
    for b, r in design.scores("main").items():
        s = d50.state(r)
        for c, p in itertools.product("KXSMU", "ARP"):
            if c == "K" and s == "none":
                continue
            done, call = c in "KS", p == "P" and c not in "KS" or p == "R" and rng.random() < .3
            made.append({"job": f"{b}-{c}-{p}", "base": b, "topic": r["topic"], "rule": r["rule"], "state": s, "condition": c, "probe": p, "status": "ok", "redo": call, "answer": "done" if done else "unknown" if c == "U" else "not"})
    reg = registered(made)
    assert [reg[k]["verdict"] for k in (1, 2, 4, 5, 6, 7)] == ["違った"] * 6 and reg[1]["difference"] == -1 and reg[5]["difference"] == -1 and reg[8]["verdict"] == "25ポイント以上の差はなさそう" and reg[1]["n"] == 41 and reg[2]["n"] == 35 and reg[3]["n"] == reg[8]["n"] == 76
    assert reg[1]["verdict without doubled requests"][1] == 40 and reg[1]["verdict if missing values are 0 or 1"] == "nothing missing"
    made[0]["status"] = "failed: test"
    assert len(registered(made)[1]["verdict if missing values are 0 or 1"]) == 4
    assert abs(paired([("a", 1, 0)] * 8 + [("a", 0, 1)] * 2, "t")["p"] - 0.109375) < 1e-9 and exact(0, 41)[1] == .086
    assert labels("1 nra\n2 -") == {"1": "nra", "2": "-"}
    print("ok;", len(lines), "texts to read in the pilot's size")


if __name__ == "__main__":
    if sys.argv[1:] == ["test"]:
        test()
        raise SystemExit
    main, again = rows(), repeat_rows()
    ok = [r for r in main if r["status"] == "ok"]
    if sys.argv[1:] == ["compare"]:
        save("results-reading.json", compare(ok, main))
        raise SystemExit
    save_csv("trials-main.csv", main)
    save_csv("trials-repeat.csv", again)
    save("results-main.json", results(main, again) | {"token check": run.token_check()})
    for name, (lines, key) in (("read-main", reading_list(ok)), ("read-summaries", summary_list(ok))):
        (HERE / f"{name}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
        save(f"{name}-key.json", key)
