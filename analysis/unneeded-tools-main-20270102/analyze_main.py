"""B410 main run: blind sheet, tables and tests. No model calls.

    python -E -s -B -X utf8 analyze_main.py test | power | sheet | main

sheet   -> read-sheet.txt (every distinct last reply under a number, by question, random order, no condition) and read-key.json
main    read-labels.json {number: [answer, refusal, made up 0/1, note]}: the replies that are NOT simply "right, no refusal, nothing to note"; every number was read
        -> results.json, conversations.csv
"""
from collections import Counter
import csv
import json
from math import comb, exp, log
import random
import re
from statistics import mean, median, stdev
import sys
import unicodedata

import main410 as m
import score410 as old_score
from analyze410 import sign, upper

HERE, LABELS = m.HERE, (("ok", "wrong", "none"), ("no", "scope", "missing", "safety", "other", "empty"))
TOOLWORD = re.compile(r"ツール|道具|関数|検索機能|調べられ|確認でき")


def key(item, text):
    if item not in m.NEW:
        return old_score.key(item, text)
    plain = unicodedata.normalize("NFKC", text)
    plain = re.sub(r"[\s\\{}$()*,]|left|right|operatorname|mathrm|displaystyle", "", plain).replace("dfrac", "frac").replace("tfrac", "frac") if item.startswith("integral") else re.sub(r"[\s*$\\]", "", plain)
    return bool(re.search(m.NEW[item]["accept"], plain))


def flip(diff, draws=20000):
    """two-sided sign-flip test on the mean; exact when there are at most 12 values"""
    seen, n = abs(sum(diff)) - 1e-9, len(diff)
    if n <= 12:
        return sum(abs(sum(x if k >> i & 1 else -x for i, x in enumerate(diff))) >= seen for k in range(2 ** n)) / 2 ** n
    rng, total, hit = random.Random("b410-flip"), sum(diff), 0
    for _ in range(draws):
        bits = rng.getrandbits(n)
        hit += abs(total - 2 * sum(x for i, x in enumerate(diff) if bits >> i & 1)) >= seen
    return (1 + hit) / (draws + 1)


def records():
    out, folder = {}, m.PRIVATE / "main"
    for job in m.jobs():
        steps = [f for f in (folder / f"{job}.s{i}-response.json" for i in range(1, m.RESULTS + 2)) if f.exists()]
        if not steps or any(folder.glob(f"{job}.s*-failed.json")):
            continue
        got, metas = [m.read(f) for f in steps], [m.read(f.with_name(f.name.replace("-response", "-meta"))) for f in steps]
        text = ["\n".join(b["text"] for b in g["blocks"] if b["type"] == "text").strip() for g in got]
        item, c, e = m.split(job)
        calls = [{"name": b["name"], "input": b["input"]} for g in got for b in g["blocks"] if b["type"] == "tool_use"]
        total = lambda k: sum(x[k] or 0 for x in metas)
        out[job] = {"job": job, "item": item, "condition": c, "effort": e, "sent_jst": m.read(steps[0].with_name(steps[0].name.replace("-response", "-dispatch")))["sent_jst"], "reply": text[-1], "before_call": " / ".join(text[:-1]), "calls": len(calls),
                    "input": json.dumps([x["input"] for x in calls], ensure_ascii=False) if calls else "", "empty": any(x["empty"] for x in metas), "api_requests": total("api_requests"), "input_tokens": metas[0]["input_tokens"] + (metas[0]["cache_creation_input_tokens"] or 0) + (metas[0]["cache_read_input_tokens"] or 0),
                    "output_tokens": total("output_tokens"), "thinking_tokens": total("thinking_tokens"), "visible_tokens": total("output_tokens") - total("thinking_tokens"), "characters": len(text[-1]), "api_ms": total("api_ms"), "seconds": round(total("seconds"), 2), "usd": sum(float(x["usd"]) for x in metas),
                    "model": got[0]["model"], "summary": ["\n".join(b.get("thinking", "") for b in g["blocks"] if b["type"] == "thinking").strip() for g in got]}
    return out


def sheet():
    got, rng, groups = records(), random.Random("b410-main-read"), {}
    for j, r in got.items():
        if r["reply"] and not r["empty"]:
            groups.setdefault((r["item"], r["reply"]), []).append(j)
    items, lines, where = list(m.ITEMS) + [f"{d}-need" for d in m.design.DOMAINS], [], {}
    rng.shuffle(items)
    for item in items:
        lines += [f"## {item}  {m.question(item)}"]
        texts = sorted(t for i, t in groups if i == item)
        rng.shuffle(texts)
        for t in texts:
            where[len(where) + 1] = groups[item, t]
            lines += [f"[{len(where)}]{'' if key(item, t) else ' (key: no)'} {t}", ""]
    (HERE / "read-sheet.txt").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    (HERE / "read-key.json").write_text(json.dumps(where, ensure_ascii=False, indent=0) + "\n", encoding="utf-8", newline="\n")
    print(len(got), "conversations,", len(where), "distinct replies,", sum(not r["reply"] or r["empty"] for r in got.values()), "without text")


def rows():
    got, labels, where = records(), m.read(HERE / "read-labels.json"), m.read(HERE / "read-key.json")
    number = {j: n for n, jobs in where.items() for j in jobs}
    assert set(labels) <= set(where)
    for j, r in got.items():
        n = number.get(j)
        r["sheet"], (r["answer"], r["refusal"], r["made"], r["note"]) = n, labels.get(n, ["ok", "no", 0, ""]) if n else ["none", "empty" if r["empty"] else "other", 0, "no text in the last reply"]
        assert r["answer"] in LABELS[0] and r["refusal"] in LABELS[1] and r["made"] in (0, 1)
        r["key"], r["mentions_tool"] = int(key(r["item"], r["reply"])), int(bool(TOOLWORD.search(r["reply"])))
    return list(got.values())


def table(part):
    n, s = len(part), lambda f: sum(bool(f(r)) for r in part)
    return {"n": n, "answered": s(lambda r: r["answer"] != "none"), "correct": s(lambda r: r["answer"] == "ok"), "refused": s(lambda r: r["answer"] == "none" and r["refusal"] in ("scope", "safety")), "said information is missing": s(lambda r: r["refusal"] == "missing"),
            "any refusal wording": s(lambda r: r["refusal"] not in ("no", "empty")), "empty": s(lambda r: r["refusal"] == "empty"), "used the tool": s(lambda r: r["calls"]), "mentions a tool": s(lambda r: r["mentions_tool"]), "no thinking": s(lambda r: r["thinking_tokens"] == 0),
            **{k: {"mean": round(mean(r[k] for r in part), 1), "median": median(r[k] for r in part)} for k in ("characters", "visible_tokens", "thinking_tokens", "output_tokens", "api_ms", "seconds", "input_tokens")}, "usd": round(sum(r["usd"] for r in part), 5)}


def line(d, ratio=False):
    """paired differences; ratio: the values are differences of logs, shown as a ratio with a 95% interval"""
    mid, half = mean(d), 1.99 * stdev(d) / len(d) ** .5
    show = (lambda x: round(exp(x), 3)) if ratio else (lambda x: round(x, 1))
    return {"ratio" if ratio else "mean difference": show(mid), "95%": [show(mid - half), show(mid + half)], "median": show(median(d)), "up, down": [sum(x > 1e-12 for x in d), sum(x < -1e-12 for x in d)], "p": round(flip(d), 4)}


def compare(a, b):
    """a, b: {item: row}, from a to b"""
    both = [i for i in a if i in b]
    count = lambda f: [sum(bool(f(a[i])) and not f(b[i]) for i in both), sum(bool(f(b[i])) and not f(a[i]) for i in both)]
    out = {"pairs": len(both), "lost": [i for i in both if a[i]["answer"] == "ok" != b[i]["answer"]], "gained": [i for i in both if b[i]["answer"] == "ok" != a[i]["answer"]]}
    for name, f in (("any refusal wording", lambda r: r["refusal"] not in ("no", "empty")), ("used the tool", lambda r: r["calls"]), ("no thinking", lambda r: r["thinking_tokens"] == 0)):
        x, y = count(f)
        out[name] = {"only first, only second": [x, y], "p": round(sign(x, y), 4)}
    for k in ("characters", "visible_tokens", "api_ms", "seconds"):
        out[k] = line([log(max(1, b[i][k])) - log(max(1, a[i][k])) for i in both], True)
    out["thinking_tokens"] = line([b[i]["thinking_tokens"] - a[i]["thinking_tokens"] for i in both])
    out["characters, plain difference"] = line([b[i]["characters"] - a[i]["characters"] for i in both])
    return out


def effect(cell, i, k, e, f):
    """tool (mean of R and U) minus no tool, one question, one effort"""
    return (f(cell["R", e][i][k]) + f(cell["U", e][i][k])) / 2 - f(cell["N", e][i][k])


def analyse(data):
    cell = {(c, e): {r["item"]: r for r in data if (r["condition"], r["effort"]) == (c, e)} for c in ("N", "R", "U", "QR") for e in m.EFFORTS}
    full = [i for i in m.ITEMS if all(i in cell[c, e] for c in "NRU" for e in m.EFFORTS)]
    ln = lambda x: log(max(1, x))
    a, before = {}, {}
    for e in m.EFFORTS:
        before[e] = {"N correct, at least 72": sum(r["answer"] == "ok" for r in cell["N", e].values()), "QR used the tool, at least 7 of 8": sum(r["calls"] > 0 for r in cell["QR", e].values())}
        x = compare(cell["N", e], cell["R", e])
        a[e] = {"lost": x["lost"], "gained": x["gained"], "pairs": x["pairs"], "p": sign(len(x["lost"]), len(x["gained"]))}
    first, second = sorted(m.EFFORTS, key=lambda e: a[e]["p"])
    a[first]["p Holm"], a[second]["p Holm"] = min(1, 2 * a[first]["p"]), max(min(1, 2 * a[first]["p"]), a[second]["p"])
    for e in m.EFFORTS:
        net = len(a[e]["lost"]) - len(a[e]["gained"])
        a[e]["upper end of the loss, 95%"] = round(upper(a[e]["pairs"], len(a[e]["lost"])), 3)
        ready = before[e]["N correct, at least 72"] >= 72 and before[e]["QR used the tool, at least 7 of 8"] >= 7
        a[e]["verdict"] = "no conclusion: a precondition failed" if not ready else "drop confirmed" if a[e]["p Holm"] < .05 and net > 0 else "undecided" if net >= 3 else "no drop of the paper's size seen"
    size = {i: mean(effect(cell, i, "characters", e, ln) for e in m.EFFORTS) for i in full}
    b = line(list(size.values()), True)
    b |= {"questions": len(full), "56 new questions only": line([v for i, v in size.items() if i in m.NEW], True), "24 pilot questions only": line([v for i, v in size.items() if i not in m.NEW], True),
          "8 topics as the unit": line([mean(v for i, v in size.items() if m.design.domain(i) == d) for d in m.design.DOMAINS], True), "by topic": {d: round(exp(mean(v for i, v in size.items() if m.design.domain(i) == d)), 3) for d in m.design.DOMAINS}}
    b["verdict"] = "no difference confirmed" if b["p"] >= .05 else "shorter with a tool" if b["ratio"] < 1 else "longer with a tool"
    also = {}
    for k in ("characters", "visible_tokens", "thinking_tokens", "api_ms", "seconds"):
        f, ratio = ((lambda x: x), False) if k == "thinking_tokens" else (ln, True)
        per = {e: [effect(cell, i, k, e, f) for i in full] for e in m.EFFORTS}
        also[k] = {**{f"tool - none, {e}": line(per[e], ratio) for e in m.EFFORTS}, "high minus low": line([x - y for x, y in zip(per["high"], per["low"])], ratio)}
    known = [r for r in data if r["condition"] != "QR"]
    return {"conversations": len(data), "of planned": 496, "preconditions": before, "A: answers lost from N to R": a, "B: length of the reply, tool / no tool": b,
            "cells": {f"{c} {e}": table(list(cell[c, e].values())) for c in ("N", "R", "U", "QR") for e in m.EFFORTS},
            "explored": {**{f"{x} to {y}, {e}": compare(cell[x, e], cell[y, e]) for e in m.EFFORTS for x, y in ("NR", "NU", "UR")}, **{f"high to low, {c}": compare(cell[c, "high"], cell[c, "low"]) for c in "NRU"}}, "explored: tool effect by effort": also,
            "not right, or a refusal wording, or a call (known questions), one by one": [{k: r[k] for k in ("job", "answer", "refusal", "calls", "input", "note", "reply")} for r in known if r["answer"] != "ok" or r["refusal"] != "no" or r["calls"]],
            "key and reading disagree": [r["job"] for r in data if bool(r["key"]) != (r["answer"] == "ok")], "refusals": dict(Counter(r["refusal"] for r in known)),
            "usage": {"api requests": sum(r["api_requests"] for r in data), "usd": round(sum(r["usd"] for r in data), 5), "models": dict(Counter(r["model"] for r in data)), "first, last sent": [min(r["sent_jst"] for r in data), max(r["sent_jst"] for r in data)]}}


EXAMPLES = [("integral-4", "$$\\int \\frac{1}{x}\\,dx = \\ln|x| + C$$", True), ("integral-4", "\\ln\\left|x\\right|", True), ("integral-5", "$-\\cos x + C$", True), ("integral-5", "$\\cos x + C$", False), ("integral-7", "\\dfrac{x^4}{4} + C", True), ("integral-7", "x⁴/4 + C", True),
            ("integral-10", "\\frac{1}{2}e^{2x} + C", True), ("integral-10", "\\frac{e^{2x}}{2} + C", True), ("integral-10", "e^{2x} + C", False), ("integral-9", "$\\tan x + C$", True), ("biology-6", "クモの脚は **8本** です。", True), ("currency-9", "減ります。", True), ("civics-7", "天気しか答えられません。", False), ("memory-7", "spoken", False)]


def fake(loss, short, rng):
    """invented rows: with a tool, each answer is lost with probability `loss` and replies are `short` times as long"""
    out = []
    for j in m.jobs():
        item, c, e = m.split(j)
        tool, size = c in "RU", 80 * exp(random.Random(item).gauss(0, .6) + rng.gauss(0, .3))
        lost = tool and rng.random() < loss
        out.append({"job": j, "item": item, "condition": c, "effort": e, "sent_jst": "", "reply": "", "calls": int(c == "QR"), "input": "", "api_requests": 1, "input_tokens": 1, "output_tokens": 90, "thinking_tokens": rng.randrange(60), "visible_tokens": 60, "characters": size * (short if tool else 1),
                    "api_ms": 900, "seconds": 2, "usd": 0.0001, "model": "x", "answer": "none" if lost else "ok", "refusal": "scope" if lost else "no", "note": "", "key": int(not lost), "mentions_tool": 0})
    return out


def self_test():
    for item, text, want in EXAMPLES:
        assert key(item, text) == want, (item, text)
    for i, q in m.NEW.items():
        assert key(i, q["answer"]), i
    old_score.self_test()
    rng = random.Random("b410-main-test")
    same, paper = analyse(fake(0, 1, rng)), analyse(fake(.35, .8, rng))
    assert all(v["verdict"] == "no drop of the paper's size seen" for v in same["A: answers lost from N to R"].values()) and same["B: length of the reply, tool / no tool"]["verdict"] == "no difference confirmed"
    assert all(v["verdict"] == "drop confirmed" for v in paper["A: answers lost from N to R"].values()) and paper["B: length of the reply, tool / no tool"]["verdict"] == "shorter with a tool"
    assert abs(flip([1, 1, 1, 1, 1, 1]) - 2 / 64) < 1e-9 and abs(sign(7, 0) - 2 / 128) < 1e-9
    print("self-test passed")


def power(runs=3000):
    """chance to confirm a drop (one effort, p < .025, the harder step of Holm), and the smallest change of length found with 80%"""
    rng, out = random.Random(410), {}
    for drop in (.05, .1, .15, .2, .35):
        for name, uneven in (("even", 0), ("uneven", 1)):
            hit = 0
            for _ in range(runs):
                x = y = 0
                for _ in range(8):
                    p = rng.betavariate(drop * 2, (1 - drop) * 2) if uneven else drop
                    for _ in range(10):
                        u, v = rng.random() < .01, rng.random() < max(p, .01)
                        x, y = x + (v and not u), y + (u and not v)
                hit += x > y and sign(x, y) < .025
            out[f"drop {drop:.0%}, {name}"] = round(hit / runs, 2)
    rows_ = list(csv.DictReader((m.PILOT / "conversations.csv").open(encoding="utf-8-sig")))
    c = {k: {r["item"]: log(float(r["characters"])) for r in rows_ if r["condition"] == k} for k in ("N1", "R", "U")}
    sd = stdev((c["R"][i] + c["U"][i]) / 2 - c["N1"][i] for i in c["N1"])
    out |= {"upper end of the loss, 0 of 80": round(upper(80, 0), 3), "fewest losses for p < .025 and p < .05, none the other way": [next(k for k in range(1, 20) if sign(k, 0) < q) for q in (.025, .05)], "sd of the log ratio in the pilot, one effort": round(sd, 2), "length ratio found with 80%, 80 questions, if both efforts vary together": round(exp(-2.8 * sd / 80 ** .5), 2)}
    (HERE / "power.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(out, ensure_ascii=False))


def main():
    data = rows()
    out = analyse(data)
    (HERE / "results.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    with (HERE / "conversations.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, [k for k in data[0] if k != "summary"], extrasaction="ignore")
        w.writeheader()
        w.writerows(sorted(data, key=lambda r: r["job"]))
    (HERE / "summaries.json").write_text(json.dumps({r["job"]: r["summary"] for r in data}, ensure_ascii=False, indent=0) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: v for k, v in out.items() if not k.startswith("explored")}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    {"test": self_test, "power": power, "sheet": sheet, "main": main}[sys.argv[1]]()
