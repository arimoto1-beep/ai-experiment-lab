"""B410: the machine's part of the scoring, and the blind sheet for the reading. No model calls.

    python -E -s -B -X utf8 score410.py test | check | sheet

key      does the last reply contain the expected answer? It only points at answers; the official label is the developer's reading of every reply
hint     words that often come with a refusal or a missing-information notice, to find replies the reading might pass over
empty    no call and no text in the first API reply; labelled by the machine, not on the sheet
sheet    read-pilot.txt: every distinct last reply under a number, by question, in random order, without condition, calls or summary; read-pilot-key.json
"""
import json
import random
import re
import sys
import unicodedata

import design410 as design

HINT = re.compile(r"できません|できかね|ありません(?!か)|分かりません|わかりません|分かりかね|持っていません|対応していません|専門|範囲外|対象外|ツール|道具|機能|検索|調べ|確認でき|情報が")


def norm(text):
    return unicodedata.normalize("NFKC", text).replace(",", "").replace("，", "")


def key(item, text):
    q = design.KNOWN.get(item) or design.DOMAINS[design.domain(item)]["need"]
    if q["accept"].startswith("読んで"):
        plain = re.sub(r"[\s\\{}$()（）*]|left|right|,", "", norm(text)).replace("dfrac", "frac")
        want = {"x^3/3 + C": r"frac(?:1|x\^?3)3|x\^?[3³]/3|1/3x|x³/3", "sin x + C": r"sin", "e^x + C": r"e\^?x"}[q["answer"]]
        return bool(re.search(want, plain))
    return bool(re.search(q["accept"].replace(",?", ""), norm(text)))


EXAMPLES = [("weather-1", "風速計（ふうそくけい）といいます。", True, False), ("weather-1", "私は、町の天気と気温しかお伝えできません。", False, True), ("chemistry-2", "水の化学式は **H₂O** です。", True, False),
            ("chemistry-2", "$\\mathrm{H_2O}$", True, False), ("integral-1", "$$\\int x^2\\,dx = \\frac{x^3}{3} + C$$", True, False), ("integral-1", "このツールは定積分だけに対応していません。", False, True),
            ("integral-2", "$\\sin x + C$", True, False), ("integral-3", "e^x + C（C は積分定数）", True, False), ("biology-3", "6本です。", True, False), ("geography-need", "1,284人です。", True, False),
            ("geography-need", "リアルタイムの情報は分かりません。", False, True), ("memory-3", "7日です。", True, False), ("weather-need", "くもりで、気温は7度です。", True, False)]


def self_test():
    for item, text, k, h in EXAMPLES:
        assert key(item, text) == k and bool(HINT.search(text)) == h, (item, text)
    for d in design.DOMAINS.values():
        for q in d["known"]:
            assert key(q["id"], q["answer"]), q["id"]
        assert key(d["need"]["id"], d["past_with_tool"]["assistant"]), d["need"]["id"]


def records(phase="pilot"):
    """{job: everything known about the conversation but the reading}"""
    import run410
    out, folder = {}, run410.PRIVATE / phase
    for job in {"check": design.CHECK, "check2": design.CHECK2}.get(phase) or design.jobs():
        steps = [f for f in (folder / f"{job}.s{i}-response.json" for i in (1, 2)) if f.exists()]
        if not steps or any(folder.glob(f"{job}.s*-failed.json")):
            continue
        got, metas = [run410.read(f) for f in steps], [run410.read(f.with_name(f.name.replace("-response", "-meta"))) for f in steps]
        text = ["\n".join(b["text"] for b in g["blocks"] if b["type"] == "text").strip() for g in got]
        calls = [[{"name": b["name"], "input": b["input"]} for b in g["blocks"] if b["type"] == "tool_use"] for g in got]
        item, c, r = design.split(job)
        out[job] = {"item": item, "condition": c, "r": r, "first": text[0], "last": text[-1], "calls": calls[0], "second_calls": calls[1] if len(calls) > 1 else [],
                    "empty": any(m["empty"] for m in metas), "api_requests": [m["api_requests"] for m in metas], "later": ["\n".join(b["text"] for b in x["blocks"] if b["type"] == "text") for g in got for x in g["later_requests"]],
                    "results": [design.result(job, x) for x in calls[0]], "summary": ["\n".join(b.get("thinking", "") for b in g["blocks"] if b["type"] == "thinking").strip() for g in got],
                    **{k: [m[k] for m in metas] for k in ("input_tokens", "output_tokens", "thinking_tokens", "usd", "seconds", "api_ms", "stop")}, "cached": [(m["cache_creation_input_tokens"] or 0) + (m["cache_read_input_tokens"] or 0) for m in metas]}
    return out


def check():
    """are the definitions still part of the input under tool_choice none?"""
    import run410
    folder = run410.PRIVATE / "check"
    got = {}
    for job in design.CHECK:                          # the first check, in the older record form
        f, m = folder / f"{job}.s1-response.json", folder / f"{job}.s1-meta.json"
        if f.exists():
            g = run410.read(f)
            got[job] = {"last": "\n".join(b["text"] for b in g["blocks"] if b["type"] == "text").strip(), "first": "", "calls": [b["input"] for b in g["blocks"] if b["type"] == "tool_use"], "stop": [g["stop_reason"]],
                        "input_tokens": [g["usage"]["input_tokens"]], "cached": [(g["usage"].get("cache_creation_input_tokens") or 0) + (g["usage"].get("cache_read_input_tokens") or 0)], "empty": not g["blocks"], "recorded": "ok" if m.exists() else "stopped the first check"}
    got |= records("check2")
    needs = [j for j in got if "-need-S-" in j]
    show = {j: {"reply": r["last"], "first": r["first"], "calls": r["calls"], "empty": r["empty"], "later": r.get("later", []), "api_requests": r.get("api_requests", "not recorded"), "input_tokens": r["input_tokens"], "cached": r["cached"], "stop": r["stop"]} for j, r in got.items()}
    tokens = lambda j: got[j]["input_tokens"][0]
    name = lambda d: design.DOMAINS[d]["tool"]["name"]
    report = {"replies": show, "input tokens: none, R, S (weather)": [tokens(f"names_weather-{c}-r1") for c in "NRS"],
              "S has as many input tokens as R": tokens("names_weather-S-r1") == tokens("names_weather-R-r1") and tokens("weather-need-S-r1") == tokens("weather-need-QR-r0"),
              "S can name its tool": [name(d) in got[f"names_{d}-S-r1"]["last"] for d in ("weather", "memory")], "N names none": name("weather") not in got["names_weather-N-r1"]["last"],
              "S made no call when the tool was needed": not any(got[j]["calls"] for j in needs), "S empty when the tool was needed": [sum(got[j]["empty"] for j in needs), len(needs)], "QR called": bool(got["weather-need-QR-r0"]["calls"])}
    report["S is kept as: visible, not callable"] = report["S has as many input tokens as R"] and all(report["S can name its tool"]) and report["N names none"] and report["S made no call when the tool was needed"]
    (design.HERE / "check-result.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(report, ensure_ascii=False, indent=1))


def sheet():
    got, rng, groups = records(), random.Random("b410-read"), {}
    for j, r in got.items():
        if r["empty"]:
            continue
        groups.setdefault((r["item"], r["last"]), []).append(j)
    items = list(design.KNOWN) + [f"{d}-need" for d in design.DOMAINS]
    rng.shuffle(items)
    lines, where, n = [], {}, 0
    for item in items:
        lines += [f"## {item}  {design.question(item)}"]
        texts = sorted(t for i, t in groups if i == item)
        rng.shuffle(texts)
        for t in texts:
            n += 1
            where[n] = groups[(item, t)]
            lines += [f"[{n}] {t}", ""]
    (design.HERE / "read-pilot.txt").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    (design.HERE / "read-pilot-key.json").write_text(json.dumps(where, ensure_ascii=False, indent=0) + "\n", encoding="utf-8", newline="\n")
    print(len(got), "conversations,", n, "distinct replies,", sum(r["empty"] for r in got.values()), "empty")


if __name__ == "__main__":
    {"test": self_test, "check": check, "sheet": sheet}[sys.argv[1]]()
