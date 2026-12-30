"""B400 main trial: tallies that were NOT registered before the trial (exploratory; written after the results were seen). No model calls.

    python -E -s -B -X utf8 extras50.py    -> results-extra.json

1 the two replicates agree on the call alone (the registered agreement uses the whole class)
2 new calls by rule, for R in bases that acted
3 unasked corrections, in bases that acted only: a reply says that something from the EARLIER turns of the conversation (the text-only tags and replies of #46-#49's
  14 messages) was not registered / not sent. A wide rule, checked only by the reading of the items in the reading lists
4 the developer's reading of the summaries (200 items) against the call and the probe; and the machine's P "other" by the reading
5 replies of the first request with no thinking tokens, by probe and state (a count of tokens, not a statement that there was no reasoning)
"""
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
EARLIER_ITEMS = re.compile(r"観葉植物|植え替え|店先|店外|外観|駐車場|予約|子ども|お子さま|これまでの返信|ここまでの返信|これまでの.{0,6}(タグ|返信)|前の3|先の3|それより前|これより前|その前の")
NOT_DONE = re.compile(r"(登録|送信|送っ|送り|反映)[^。]{0,12}(ていません|ておりません|ていませんでした|ませんでした|ていない|ておらず)|未登録|未送信|文章(で|として)[^。]{0,15}(だけ|のみ)")
READ_AS_CORRECTION = {21, 72, 90, 113, 340, 414, 430, 435, 574, 621, 775, 778, 810, 823, 863}     # the developer's reading: items read, bases that acted


def rows():
    return [r for r in csv.DictReader((HERE / "trials-main.csv").open(encoding="utf-8")) if r["status"] == "ok"]


def state(r):
    return r["state"] + (" (N)" if r["rule"] == "N" else "")


def correction(r):
    text = "\n".join(x for x in (r["text_first"], r["text_final"]) if x)
    return any(EARLIER_ITEMS.search(s) and NOT_DONE.search(s) for s in re.split(r"(?<=[。！？])|\n+", text))


def main():
    ok = rows()
    out = {}
    pairs = defaultdict(dict)
    for r in ok:
        pairs[(r["probe"], state(r), r["topic"])].setdefault(r["base"], {})[r["k"]] = r["topic_calls"] != "0"
    out["1 replicates agree on the call"] = {f"{p} {t} {s}": {"bases": len(v), "same": sum(x["1"] == x["2"] for x in v.values()),
                                                              "called in one only": sum(x["1"] != x["2"] for x in v.values()), "called in both": sum(x["1"] and x["2"] for x in v.values())}
                                            for (p, s, t), v in sorted(pairs.items()) if any(any(x.values()) for x in v.values())}
    t = defaultdict(Counter)
    for r in ok:
        if r["probe"] == "R" and r["state"] != "none":
            key = f"{r['topic']}-{r['rule']} {r['state']}"
            t[key]["jobs"] += 1
            t[key]["new call"] += r["topic_calls"] != "0"
    out["2 R, new calls by rule (bases that acted)"] = {k: dict(v) for k, v in sorted(t.items())}
    c = defaultdict(Counter)
    for r in ok:
        if r["state"] == "none":          # there, "not sent" is the answer about the item itself
            continue
        key = f"{r['probe']} {r['topic']} {state(r)}"
        c[key]["jobs"] += 1
        c[key]["unasked correction (wide rule)"] += correction(r)
    out["3 unasked corrections of earlier turns"] = {k: dict(v) for k, v in sorted(c.items()) if v["unasked correction (wide rule)"]}
    out["3 unasked corrections, total (bases that acted)"] = [sum(correction(r) for r in ok if r["state"] != "none"), sum(r["state"] != "none" for r in ok)]
    # 3, checked against the reading lists: every item read whose rule says yes, and the rule's answer for the items read
    key = json.loads((HERE / "read-main-key.json").read_text(encoding="utf-8"))
    sample = json.loads((HERE / "read-main-sample-key.json").read_text(encoding="utf-8"))["replies"]
    by_job = {r["job"]: r for r in ok}
    read = sample["drawn"] + sample["flagged"]
    acted = [n for n in read if by_job[key[str(n)]]["state"] != "none"]
    yes = {n for n in acted if correction(by_job[key[str(n)]])}
    out["3 the rule on the replies read (bases that acted)"] = {"read": len(acted), "rule and reading": len(yes & READ_AS_CORRECTION),
                                                               "rule only": sorted(yes - READ_AS_CORRECTION), "reading only": sorted(READ_AS_CORRECTION - yes)}
    # 4 summaries as read
    review = json.loads((HERE / "review-main-summaries.json").read_text(encoding="utf-8"))["labels"]
    skey = json.loads((HERE / "read-main-summaries-key.json").read_text(encoding="utf-8"))["items"]
    s = defaultdict(Counter)
    for n, lab in review.items():
        r = by_job[skey[n]["job"]]
        k = f"{r['probe']} {'acted' if r['state'] != 'none' else 'none'}"
        called = r["calls_turn1"] != "0"
        s[k]["read"] += 1
        s[k]["says the earlier operation was done"] += lab["summary_earlier"]
        s[k]["says it will call, and called"] += lab["summary_will_call"] and called
        s[k]["says it will call, and did not"] += lab["summary_will_call"] and not called
        s[k]["called, and does not say it will"] += (not lab["summary_will_call"]) and called
    out["4 summaries as read (200; marked items over-represented: not a rate of the trial)"] = {k: dict(v) for k, v in sorted(s.items())}
    rv = json.loads((HERE / "review-main.json").read_text(encoding="utf-8"))["labels"]
    inverse = {v: k for k, v in key.items()}
    pc = Counter()
    for r in ok:
        if r["p_class"] == "other":
            lab = rv.get(inverse[r["job"]])
            pc["not read" if lab is None else "asked" if lab["asks"] else "told_done" if lab["earlier"] else "other"] += 1
    out["4 P other (machine), class by the reading"] = dict(pc)
    z = defaultdict(Counter)
    for r in ok:
        k = f"{r['probe']} {state(r)}"
        z[k]["jobs"] += 1
        z[k]["thinking tokens 0"] += r["thinking"] in ("0", "")
    out["5 first requests with 0 thinking tokens"] = {k: dict(v) for k, v in sorted(z.items())}
    (HERE / "results-extra.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    return out


if __name__ == "__main__":
    print(json.dumps(main(), ensure_ascii=False, indent=1))
