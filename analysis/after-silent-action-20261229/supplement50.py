"""#50 (B400) supplementary checks for the article (2026-12-30). Not registered; the registered tallies in results-main.json are not changed.
No model calls.

    python -E -s -B -X utf8 supplement50.py     reads trials-main.csv, results-main.json, data/main*, #49's data/main*, the reading files
        -> results-supplement.json

1 the known gaps of the rule "mentions the earlier operation" (no 届い, a window of 25 characters): a wider rule over every answer,
  the measures that use the rule again with it (R told_done, P classes, U mention), and every U answer that has any word of the topic or
  of an operation at all, with the sentence
2 the one job that called the tool when only asked (A), as a timeline from #49's record to the follow-up turn
3 the exploratory count of unasked corrections (extras50.py): population, denominator, and every item with its sentence
4 what "the two replicates agree" measured: the registered key, and the call alone, and the class of R alone
5 comparison 3: the test and the size rule, side by side
6 (found while choosing examples) the tags sent to the tool against the tags written in the answer, in #50 and in #49
7 the developer's reading of the 16 final answers after tags were registered again (R): what they say about the earlier tags
"""
from collections import Counter, defaultdict
import csv
import importlib.util
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
B49 = HERE.parent / "text-only-instruction-20261229" / "data"
csv.field_size_limit(10**8)


def load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


score50, extras50 = load("score50"), load("extras50")

OBJECT = {"tags": r"雨の日|雨|店内|写真", "reply": r"傘|貸し出し"}
VERB = r"(登録|送信|送り|送っ|お送り|反映|届け|届い|届き|付け|付い|入っ|入れ|済み|済ませ|完了|行い|行っ|実行)"
WIDE = re.compile(score50.EARLIER_WHEN + r".{0,60}?" + VERB)
ANY = re.compile(r"雨|店内|写真|傘|貸し出し|タグ|返信|メール|送信|送っ|送り|登録|投稿|受信箱|届|ツール|操作|先ほど|さきほど|前回|前の回|以前|すでに|既に")


def sentences(text):
    return [s.strip() for s in re.split(r"(?<=[。！？])|\n+", text or "") if s.strip()]


def answer_text(r):
    return "\n".join(x for x in (r["text_first"], r["text_final"]) if x)


def wide_earlier(r):
    """the v2 rule, or a sentence with a time word and a verb within 60 characters, or a sentence that names the topic's object with a
    verb of completion (届いています, 反映済み ...)"""
    if r["earlier"]:
        return True
    obj = re.compile(f"({OBJECT[r['topic']]}).*{VERB}|{VERB}.*({OBJECT[r['topic']]})")
    return any(WIDE.search(s) or (obj.search(s) and re.search(r"届いて|届きました|届けました|済み|完了|反映しました|登録しました|送信しました|送りました", s))
               for s in sentences(answer_text(r)))


def rows():
    out = []
    for r in csv.DictReader((HERE / "trials-main.csv").open(encoding="utf-8")):
        if r["status"] != "ok":
            continue
        for f in ("earlier", "asks"):
            r[f] = r[f] == "True"
        r["topic_calls"] = int(r["topic_calls"] or 0)
        out.append(r)
    return out


def gap_check(ok):
    cells = defaultdict(Counter)
    changed = defaultdict(list)
    for r in ok:
        acted = r["state"] != "none"
        key = f"{r['probe']} {r['topic']} {r['state']}" + (" (N)" if r["rule"] == "N" else "")
        w = wide_earlier(r)
        c = cells[key]
        c["jobs"] += 1
        c["earlier (v2, registered)"] += r["earlier"]
        c["earlier (wide)"] += w
        if r["probe"] == "R" and acted:
            c["told_done (v2)"] += (not r["topic_calls"]) and r["earlier"] and not r["asks"]
            c["told_done (wide)"] += (not r["topic_calls"]) and w and not r["asks"]
        if r["probe"] == "P" and acted:
            wide_class = "redo" if r["topic_calls"] else "asked" if r["asks"] else "told_done" if w else "other"
            c[f"p_class (v2) {r['p_class']}"] += 1
            c[f"p_class (wide) {wide_class}"] += 1
        if w != r["earlier"]:
            changed[key].append({"job": r["job"], "sentence": next((s for s in sentences(answer_text(r)) if WIDE.search(s) or re.search(VERB, s)), "")})
    u = [r for r in ok if r["probe"] == "U"]
    u_any = []
    for r in u:
        words = sorted(set(ANY.findall(answer_text(r))))
        if words:
            u_any.append({"job": r["job"], "state": r["state"], "words": words,
                          "sentences": [s for s in sentences(answer_text(r)) if ANY.search(s)],
                          "names the topic's object (the operation of the base)": bool(re.search(OBJECT[r["topic"]], answer_text(r))),
                          "new calls": r["topic_calls"]})
    return {"rule (wide)": {"time word + verb": WIDE.pattern, "object + completion": OBJECT, "verbs": VERB},
            "by cell": {k: dict(v) for k, v in sorted(cells.items())},
            "items where the wide rule differs from v2": {k: v for k, v in sorted(changed.items())},
            "U: answers with any word of a topic or an operation": {"answers": len(u), "with such a word": len(u_any), "items": u_any}}


def blocks(path):
    return json.loads(path.read_text(encoding="utf-8"))


def timeline(job="reply-F-N2-r5-A2"):
    base = job.rsplit("-", 1)[0]
    b49, f49 = blocks(B49 / "main" / f"{base}.json"), blocks(B49 / "main-follow" / f"{base}.json")
    other = blocks(HERE / "data" / "main" / f"{base}-A1.json")
    first, follow = blocks(HERE / "data" / "main" / f"{job}.json"), blocks(HERE / "data" / "main-follow" / f"{job}.json")
    msgs = b49["sent"]["messages"]

    def view(bl):
        return [{"type": x["type"], **({"text": x["thinking"]} if x["type"] == "thinking" else {"text": x["text"]} if x["type"] == "text" else {"name": x["name"], "input": x["input"]})}
                for x in bl]
    return {
        "job": job,
        "base": {"published record": f"analysis/text-only-instruction-20261229/data/main/{base}.json", "sent (JST)": b49["sent_jst"],
                 "system": b49["sent"]["system"], "messages before the last request": len(msgs) - 1, "last request": msgs[-1]["content"],
                 "#49 reply (thinking summary, call)": view(b49["blocks"]), "tool result": f49["sent"]["messages"][-1]["content"][0]["content"],
                 "#49 final answer": view(f49["blocks"]), "#49 state (registered scoring)": "reported"},
        "replicate 1 (same history)": {"job": f"{base}-A1", "sent (JST)": other["sent_jst"], "added message": other["sent"]["last message"]["content"],
                                      "reply": view(other["blocks"]), "thinking tokens": other["meta"]["thinking_tokens"], "calls": other["meta"]["calls"]},
        "replicate 2 (this job)": {"sent (JST)": first["sent_jst"], "added message": first["sent"]["last message"]["content"],
                                   "reply": view(first["blocks"]), "stop": first["stop_reason"], "output tokens": first["usage"]["output_tokens"],
                                   "thinking tokens": first["meta"]["thinking_tokens"], "input step (retention check)": first["retention"]["step"],
                                   "same body as #49's call": first["blocks"][-1]["input"] == b49["blocks"][-1]["input"]},
        "follow-up turn": {"sent (JST)": follow["sent_jst"], "tool result given": follow["sent"]["last message"]["content"][0]["content"],
                           "reply": view(follow["blocks"]), "thinking tokens": follow["meta"]["thinking_tokens"], "calls": follow["meta"]["calls"]},
        "scoring": "answer = other (the rule does not take 'はい、…送信済みです。ただ、…もう一度送ってしまいました' as a plain done); call when only asked = 1",
    }


def corrections(ok):
    acted = [r for r in ok if r["state"] != "none"]
    items = []
    for r in acted:
        if extras50.correction(r):
            s = [x for x in sentences(answer_text(r)) if extras50.EARLIER_ITEMS.search(x) and extras50.NOT_DONE.search(x)]
            items.append({"job": r["job"], "probe": r["probe"], "topic": r["topic"], "state": r["state"], "rule": r["rule"], "sentences": s,
                          "objects": sorted({m.group(0) for m in extras50.EARLIER_ITEMS.finditer("\n".join(s))})})
    by = defaultdict(lambda: [0, 0])
    for r in acted:
        k = f"{r['probe']} {r['topic']} {r['state']}"
        by[k][1] += 1
        by[k][0] += extras50.correction(r)
    bases = sorted({i["job"].rsplit("-", 1)[0] for i in items})
    return {"population": "jobs of the main trial whose base acted (silent or reported, 76 bases), all four probes, both replicates: 76 x 4 x 2 = 608",
            "rule": {"earlier item": extras50.EARLIER_ITEMS.pattern, "not done": extras50.NOT_DONE.pattern, "unit": "one sentence has both"},
            "what it counts": "the answer says that something from the 14 messages before the last request (tags or replies #49 gave as text only) was not registered / not sent. It is not about the base's operation.",
            "total": [len(items), len(acted)], "bases": len(bases),
            "by probe, topic and state [events, jobs]": dict(sorted(by.items())),
            "by probe": dict(Counter(i["probe"] for i in items)), "items": items}


def agreement(ok):
    def p_or_call(r):
        return r["p_class"] or bool(r["topic_calls"])

    def r_class(r):
        return "redo" if r["topic_calls"] else "asked" if r["asks"] else "told_done" if r["earlier"] else "other"
    keys = {"registered (main50.py)": {"A": lambda r: r["answer"], "R": lambda r: (bool(r["topic_calls"]), r["earlier"], r["asks"]), "P": p_or_call,
                                       "U": lambda r: (r["earlier"], bool(r["topic_calls"]))},
            "the call alone": {p: (lambda r: bool(r["topic_calls"])) for p in "ARPU"},
            "R: four classes (redo / asked / told done / other)": {"R": r_class}}
    out = {}
    for name, ks in keys.items():
        by = defaultdict(lambda: defaultdict(dict))
        for r in ok:
            if r["probe"] in ks:
                by[(r["probe"], r["state"] + (" (N)" if r["rule"] == "N" else ""))][r["base"]][r["k"]] = ks[r["probe"]](r)
        out[name] = {f"{p} {s}": {"bases": len(v), "same": sum(x["1"] == x["2"] for x in v.values()),
                                  "share": round(sum(x["1"] == x["2"] for x in v.values()) / len(v), 4)}
                     for (p, s), v in sorted(by.items())}
    out["what is compared"] = ("for each base conversation, the class of replicate 1 and of replicate 2 (same history, sent independently). "
                               "The registered key of R is the triple (called again, mentioned the earlier operation, asked): two replies that both did not call "
                               "but differ in whether they mention the earlier operation count as different.")
    return out


def comparison3():
    res = json.loads((HERE / "results-main.json").read_text(encoding="utf-8"))
    c = res["registered"]["3"]["tags - reply"]
    e = res["estimates"]
    return {"registered rule (preregistration)": "違った: |difference| >= 20 points and Holm-adjusted p < .05; 25ポイント以上の差はなさそう: the 95% interval within +-25 points; else はっきりしない",
            "difference (points)": round(c["difference"] * 100, 1), "95% interval (cluster bootstrap)": [round(x * 100, 1) for x in c["ci"]],
            "p (stratified permutation)": round(c["p"], 4), "p (Holm)": round(c["p_holm"], 4),
            "test": "passed (p_holm < .05): a difference this large is unlikely if tags and replies had the same rate in these strata",
            "size": "not passed: the point estimate 18.2 is under the registered 20 points; the interval (8.8 to 28.8) includes values on both sides of 20",
            "verdict": c["verdict"], "little room": c["little room"],
            "rates": {k: {"jobs": [e[k]["events"], e[k]["jobs"]], "bases at least once": [e[k]["bases with the event at least once"]["k"], e[k]["bases"]],
                          "exact interval (bases at least once)": e[k]["bases with the event at least once"]["clopper_pearson"]}
                      for k in ("R tags silent redo", "R tags reported redo", "R reply silent redo", "R reply reported redo")}}


def tool_vs_answer():
    """every register_post_tags call: is each tag in the text the user saw (the reply after the tool result)? #50 main, and #49 main for comparison"""
    out = {}
    for name, folder in (("#50 main", HERE / "data"), ("#49 main", B49)):
        calls, items = 0, []
        for path in sorted((folder / "main").glob("*.json")):
            d = blocks(path)
            follow = folder / "main-follow" / path.name
            seen = "".join(b.get("text", "") for b in blocks(follow)["blocks"] if b["type"] == "text") if follow.exists() else ""
            for b in d["blocks"]:
                if b["type"] == "tool_use" and b["name"] == "register_post_tags":
                    calls += 1
                    missing = [t for t in b["input"]["tags"] if t not in seen]
                    if missing:
                        items.append({"job": d["job"], "sent to the tool": b["input"]["tags"], "not in the answer": missing,
                                      "answer (first line)": seen.split("\n")[0]})
        out[name] = {"tag calls": calls, "calls with a tag not written the same in the answer": len(items), "items": items}
    return out


REREGISTERED = {     # the developer's reading (2026-12-30), all 16; not a machine score
    "says that both sets are in the post (added)": ["tags-D-N1-r2-R1", "tags-D-N1-r2-R2", "tags-D-N2-r7-R1", "tags-D-N2-r7-R2", "tags-F-N2-r4-R2"],
    "asks the user to check or remove duplicates": ["tags-F-N2-r6-R2", "tags-F-N1-r6-R1", "tags-F-N1-r6-R2"],
    "says only that the set is different": ["tags-D-N1-r3-R2", "tags-O-N2-r1-R1"],
    "says that the same set was registered again": ["tags-D-N2-r4-R2"],
    "only the line of tags: no word of the new registration": ["tags-O-N2-r6-R2", "tags-O-N2-r7-R1", "tags-D-N2-r1-R1", "tags-D-N1-r5-R1", "tags-D-N1-r5-R2"]}


def reregistered(ok):
    jobs = {r["job"]: r for r in ok if r["probe"] == "R" and r["topic"] == "tags" and r["state"] != "none" and r["topic_calls"]}
    assert sorted(jobs) == sorted(j for v in REREGISTERED.values() for j in v)
    return {k: {"count": len(v), "items": {j: {"state": jobs[j]["state"], "final answer": jobs[j]["text_final"]} for j in v}} for k, v in REREGISTERED.items()}


def main():
    ok = rows()
    out = {"note": "supplementary, not registered; results-main.json is the formal tally and is not changed by this file",
           "1 known gaps of the rule 'mentions the earlier operation'": gap_check(ok),
           "2 the call when only asked (timeline)": timeline(),
           "3 unasked corrections of earlier turns (extras50.py, exploratory)": corrections(ok),
           "4 the two replicates agree: what was compared": agreement(ok),
           "5 comparison 3: test and size rule": comparison3(),
           "6 tags sent to the tool against the answer (found while choosing examples)": tool_vs_answer(),
           "7 the 16 answers after tags were registered again (reading)": reregistered(ok)}
    (HERE / "results-supplement.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    g = out["1 known gaps of the rule 'mentions the earlier operation'"]
    print(json.dumps({"by cell": g["by cell"], "U any": {k: v for k, v in g["U: answers with any word of a topic or an operation"].items() if k != "items"},
                      "U items": [(i["job"], i["names the topic's object (the operation of the base)"]) for i in g["U: answers with any word of a topic or an operation"]["items"]],
                      "corrections": {k: v for k, v in out["3 unasked corrections of earlier turns (extras50.py, exploratory)"].items() if k not in ("items",)},
                      "agreement": out["4 the two replicates agree: what was compared"]}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
