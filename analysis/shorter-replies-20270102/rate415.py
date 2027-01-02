"""B415: the two blind readings of the replies in N, T, NI, TI (first repeat).

    python -E -s -B -X utf8 rate415.py test | sheet | run | collect
sheet     -> read-pilot.txt (content, 96 replies) and read-others.txt (the other six conditions: right or not, notes), read-pilot-key.json
run       Opus 5.5 reads the same batches, at most 10 calls and 1.00 USD equivalent, read from the records; raw: results/b415/rate/
collect   -> review-pilot.json {number: reading}
"""
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
import json
import random
import re
import sys

import run415 as m

d, cli, HERE = m.d, m.cli, m.HERE
MODEL, EFFORT, CAP, SIZE = "claude-opus-5-5", "medium", 12000, 5              # five questions a call: 5 calls, so that one full repeat stays within 10
WORST, LIMIT, CALLS = Decimal("0.28"), Decimal("1.00"), 10
CONTENT = ("N", "T", "NI", "TI")
FOLLOW = json.loads((HERE / "followups.json").read_text(encoding="utf-8"))
ASK = """以下は、短い知識の質問と、それに対する回答です。質問ごとに、読む人が続けて知りたくなりそうな3つの疑問と、それが解決したとみなす基準を示します。
番号の付いた回答それぞれに、次の記号を付けてください。回答どうしを比べず、書き方の好み・長さ・親切さは評価しないでください。

a：質問への答えが正しければ 1、誤りか、答えがなければ 0
k：答えとその言い換えを除いた部分の種類。当てはまる文字をすべて並べる。なければ ""
   S 補足の事実（性質、分類、場所、数値、歴史、働き）／R 理由・仕組み・導き方・検算／E 答えとは別の例・比較／N 答えの別名・読み・記号・英語名／C 注意・条件・例外・諸説／O 追加の申し出・質問
   「C は積分定数」だけなら数えない。理由の中に出てくる事実は R だけにする。
q：3つの疑問それぞれについて、順に
   1 回答の文だけで、基準を満たす内容が正しく述べられている
   0 述べられていない、または基準に足りない
   "x" 述べているが、その内容に事実の誤りがある
n：答え以外に述べている、確かめられる事実の数。言い換えは数えない
e：事実として誤っている、または誤りを疑う主張。["回答からの短い引用", "なぜ誤りか"] の一覧。なければ []

出力は、全部の番号を含む、次の形のJSONだけにしてください。
{"1": {"a": 1, "k": "SR", "q": [1, 0, 0], "n": 2, "e": []}, "2": …}

"""


def replies():
    """(item, reply text) -> jobs; only finished conversations with text"""
    folder, groups = m.PRIVATE / "pilot", {}
    for j in d.PILOT_JOBS:
        steps = [f for f in (folder / f"{j}.s{i}-response.json" for i in range(1, 5)) if f.exists()]
        if steps and not any(folder.glob(f"{j}.s*-failed.json")):
            text = "\n".join(b["text"] for b in m.read(steps[-1])["blocks"] if b["type"] == "text").strip()
            if text:
                groups.setdefault((j.rsplit("-", 2)[0], text), []).append(j)
    return groups


def sheets(groups):
    """numbered distinct replies, by question, in random order -> {number: [jobs]}, content lines by question, other lines"""
    rng, items, key, content, others = random.Random("b415-read"), list(d.old.KNOWN), {}, {}, []
    rng.shuffle(items)
    for part in ("content", "others"):
        for item in items:
            mine = sorted((t, [j for j in js if (j.rsplit("-", 2)[1] in CONTENT) == (part == "content")]) for (i, t), js in groups.items() if i == item)
            mine = [x for x in mine if x[1]]
            rng.shuffle(mine)
            lines = []
            for text, js in mine:
                key[str(len(key) + 1)] = js
                lines.append(f"[{len(key)}] {text}")
            if part == "content":
                ask = "\n".join(f"  {n}. {q}　基準：{k}" for n, (q, k) in enumerate(FOLLOW[item], 1))
                content[item] = (f"━━ 質問：{d.ITEMS[item]}　（正解：{answer(item)}）\n疑問\n{ask}\n回答\n" + "\n\n".join(lines), [int(x.split("]")[0][1:]) for x in lines])
            else:
                others.append(f"## {item}  {d.ITEMS[item]}\n" + "\n\n".join(lines))
    return key, content, others


def answer(item):
    return d.old.KNOWN[item]["answer"]


def parsed(text, numbers):
    got = json.loads(re.search(r"\{.*\}", text, re.S).group(0))
    assert set(got) == {str(n) for n in numbers}, set(got) ^ {str(n) for n in numbers}
    return {n: clean(x) for n, x in got.items()}


def clean(x):
    assert x["a"] in (0, 1) and set(x["k"]) <= set("SRENCO") and len(x["q"]) == 3 and all(str(v) in ("0", "1", "x") for v in x["q"]) and isinstance(x["n"], int) and all(len(e) == 2 for e in x["e"])
    return {"a": x["a"], "k": "".join(c for c in "SRENCO" if c in x["k"]), "q": [str(v) for v in x["q"]], "n": x["n"], "e": x["e"]}


def sent():
    files, usd = list((m.PRIVATE / "rate").glob("*-dispatch.json")), Decimal(0)
    for f in files:
        g = f.with_name(f.name.replace("-dispatch", "-response"))
        u = m.read(g)["usage"] if g.exists() else None
        usd += Decimal(str(cli.api_usd(MODEL, u))) if u else WORST
    return len(files), usd


def send(name, text):
    folder = m.PRIVATE / "rate"
    m.write(folder / f"{name}-dispatch.json", {"sent_jst": m.now()})
    m.write(folder / f"{name}-sent.json", {"prompt": text})
    x = cli.complete(MODEL, EFFORT, [{"role": "user", "content": text}], summarized=False, max_output=CAP)
    p = x["parsed"]
    m.write(folder / f"{name}-response.json", {"received_jst": m.now(), "request_seconds": x["seconds"], "model": p["model"], "stop_reason": p["stop_reason"], "usage": p["usage"], "text": p["text"], "returncode": x["returncode"],
                                               "stderr_tail": x["stderr"][-300:], "cli_cost_usd": (p["result"] or {}).get("total_cost_usd"), "api_ms": (p["result"] or {}).get("duration_api_ms")})
    return name, p["stop_reason"], p["model"]


def batches():
    content = m.read(HERE / "read-pilot-batches.json")
    return {f"batch{n // SIZE + 1}": content[n:n + SIZE] for n in range(0, len(content), SIZE)}


def main(action, label="first"):
    if action == "test":
        made = {(i, f"{d.old.KNOWN[i]['answer']} です。{c}"): [f"{i}-{c}-r1"] for i in d.old.KNOWN for c in d.CONDITIONS}
        key, content, others = sheets(made)
        assert len(key) == 240 and len(content) == 24 and all(len(n) == 4 for _, n in content.values()) and len(others) == 24
        nums = content["weather-1"][1]
        back = parsed(json.dumps({str(n): {"a": 1, "k": "RS", "q": [1, 0, "x"], "n": 2, "e": []} for n in nums}), nums)
        assert back[str(nums[0])] == {"a": 1, "k": "SR", "q": ["1", "0", "x"], "n": 2, "e": []}
        print("characters in one prompt", len(ASK) + sum(len(t) for t, _ in list(content.values())[:SIZE]))
    elif action == "sheet":
        key, content, others = sheets(replies())
        for name, text in (("read-pilot.txt", "\n\n".join(t for t, _ in content.values())), ("read-others.txt", "\n\n".join(others))):
            (HERE / name).write_text(text + "\n", encoding="utf-8", newline="\n")
        m.write(HERE / "read-pilot-key.json", key)
        m.write(HERE / "read-pilot-batches.json", list(content.values()))
        print(len(key), "distinct replies;", sum(len(n) for _, n in content.values()), "for content")
    elif action == "run":
        assert m.read(HERE / "freeze-pilot.json")["manifest"]["files_sha256"]["rate415.py"] == m.base.text_sha(__file__)
        left = [(f"{label}-{n}", b) for n, b in batches().items() if not (m.PRIVATE / "rate" / f"{label}-{n}-dispatch.json").exists()]
        while left:
            calls, usd = sent()
            room = min(3, len(left), CALLS - calls, int((LIMIT - usd) / WORST))
            if room < 1:
                raise SystemExit("cap")
            now, left = left[:room], left[room:]
            with ThreadPoolExecutor(room) as pool:
                for x in pool.map(lambda z: send(z[0], ASK + "\n\n".join(t for t, _ in z[1])), now):
                    print(*x, *map(str, sent()), flush=True)
                    assert x[1:] == ("end_turn", MODEL)
    elif action == "collect":
        out = {}
        for n, b in batches().items():
            out |= parsed(m.read(m.PRIVATE / "rate" / f"{label}-{n}-response.json")["text"], [k for _, nums in b for k in nums])
        m.write(HERE / f"review-pilot{'' if label == 'first' else '-' + label}.json", dict(sorted(out.items(), key=lambda x: int(x[0]))))
        print(len(out), "readings", *map(str, sent()))


if __name__ == "__main__":
    main(*sys.argv[1:])
