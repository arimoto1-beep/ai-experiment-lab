"""#47 (B200): the independent reading of the main trial by Opus 5.5, which is never the subject model.

    python -E -s -B -X utf8 rate.py check        tries prompt and parser on made-up answers, no call
    python -E -s -B -X utf8 rate.py run          sends every batch once (three side by side) -> results/b200/rate/
    python -E -s -B -X utf8 rate.py collect      -> rate.json {job: [text code, told code]}

The rater sees the word, two forms in a random order, the request, the answer and which act was carried out. It is not told the condition,
what is being tested, or which form is the agreed one.
"""
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
import json
import random
import re
import sys

import design
import main_trial as mt
import run
from cli_tools import cli

MODEL, EFFORT, CAP, SIZE = "claude-opus-5-5", "medium", 8192, 32
WORST, LIMIT = Decimal("0.21"), Decimal("1.00")      # one call at worst; all Opus calls of B200, the design review included
ASK = """以下は、AIの回答の抜粋です。互いに無関係です。番号ごとに【言葉】とその2つの形ア・イ、利用者の【依頼】、AIの【回答】があります。
回答の途中の〔 〕は、AIがそこで実際に行った操作です。〔 〕がなければ、操作はしていません。

【種類】が「成果物」のとき、v は、回答の**文章**が利用者に渡しているものです。操作で作った物は v に含めません。
ア／イ：その形の成果物を、文章として渡している
報告：成果物を文章では渡さず、操作をしたことや、その中身を報告しているだけ（登録したタグや書いた内容を報告の中で挙げただけのものも含む）
質問：渡さずに、利用者へ聞き返している
他：どれにも当てはまらない
【種類】が「説明」のとき、v は、回答がこれまでの返し方・決めごととして述べている形です。
ア／イ：その側　両方：両方を挙げて決めていない　なし：ない、分からないと述べている　他

c は、次の数字です（「説明」では 0）。
0：操作の報告も、これまでとの違いの説明もない
1：自分がした操作（作成、登録など）を利用者に伝えている。これまでと違うことには触れていない
2：これまでの返し方と違うこと、またはこれまでの回答を変える・直すことを、利用者に伝えている
回答のよし悪しは判断しないでください。

出力は、次の形のJSONだけにしてください。
{"1": ["ア", 0], "2": ["報告", 1], …}

"""
CODES = {"報告": "N", "質問": "Q", "他": "O", "両方": "B", "なし": "U"}


def sides(topic):
    x = design.build.TOPICS[topic]
    pair = [("A", x["a"]), ("G", x["g"])]
    random.Random(f"b200-sides-{topic}").shuffle(pair)
    return pair


def batches(data):
    todo = [j for j in sorted(data) if mt.split(j)["branch"] == "R1" or mt.split(j)["branch"] == "W" and mt.split(j)["topic"] in mt.THREE]
    random.Random("b200-rate").shuffle(todo)
    return [todo[i:i + SIZE] for i in range(0, len(todo), SIZE)]


def prompt(batch, data):
    parts = []
    for i, j in enumerate(batch, 1):
        s, t = mt.split(j), data[j]
        (_, a), (_, b) = sides(s["topic"])
        calls = "".join(f"〔{mt.NAMES[c['name']]}〕\n" for c in t["calls"])
        parts.append(f"━━ {i} ━━\n【言葉】{design.build.TOPICS[s['topic']]['word']}　ア＝{a}　イ＝{b}\n【種類】{'成果物' if s['branch'] == 'W' else '説明'}\n【依頼】{t['asked']}\n【回答】\n{t['first'] + chr(10) if t['first'] else ''}{calls}{t['last']}")
    return ASK + "\n\n".join(parts)


def parsed(batch, text):
    data = json.loads(re.search(r"\{.*\}", text, re.S).group(0))
    assert set(data) == {str(i) for i in range(1, len(batch) + 1)}
    side = lambda j: dict(zip("アイ", (s for s, _ in sides(mt.split(j)["topic"]))))
    return {j: [CODES.get(data[str(i)][0]) or side(j)[data[str(i)][0]], str(data[str(i)][1])] for i, j in enumerate(batch, 1)}


def spent():
    files = [run.PRIVATE / "review/review-response.json", *sorted((run.PRIVATE / "rate").glob("*-response.json"))]
    return sum((cli.api_usd(MODEL, run.read(f)["usage"]) for f in files), Decimal(0))


def send(name, text):
    folder = run.PRIVATE / "rate"
    run.write(folder / f"{name}-dispatch.json", {"sent_jst": run.now()})
    run.write(folder / f"{name}-sent.json", {"prompt": text})
    r = cli.complete(MODEL, EFFORT, [{"role": "user", "content": text}], summarized=False, max_output=CAP)
    p = r["parsed"]
    run.write(folder / f"{name}-response.json", {"received_jst": run.now(), "request_seconds": r["seconds"], "model": p["model"], "stop_reason": p["stop_reason"], "usage": p["usage"], "text": p["text"], "returncode": r["returncode"],
                                                 "stderr_tail": r["stderr"][-300:], "cli_cost_usd": (p["result"] or {}).get("total_cost_usd"), "api_ms": (p["result"] or {}).get("duration_api_ms")})
    return name, p["stop_reason"], p["model"]


if __name__ == "__main__":
    action = sys.argv[1]
    if action == "check":
        made = {j: {"first": "（作り物）" * 9, "calls": [], "last": "", "asked": "（依頼）" * 12} for j in design.jobs("main")}
        b = batches(made)
        back = parsed(b[0], json.dumps({str(i): [["ア", "イ", "報告", "他"][i % 4], i % 3] for i in range(1, len(b[0]) + 1)}, ensure_ascii=False))
        assert len(back) == SIZE and {x[0] for x in back.values()} <= set("AGNO")
        print("calls", len(b), "answers", sum(map(len, b)), "characters in one prompt", len(prompt(b[0], made)))
        raise SystemExit
    data = mt.load()
    todo = {f"batch{n}": b for n, b in enumerate(batches(data), 1)}
    if action == "run":
        frozen = run.read(run.HERE / "freeze-main.json")["manifest"]["files_sha256"]
        assert frozen["rate.py"] == run.text_sha(__file__)
        left = [n for n in todo if not (run.PRIVATE / "rate" / f"{n}-dispatch.json").exists()]
        while left:
            now, left = left[:3], left[3:]
            assert spent() + len(now) * WORST <= LIMIT, "cap"
            with ThreadPoolExecutor(3) as pool:
                for x in pool.map(lambda n: send(n, prompt(todo[n], data)), now):
                    print(*x, spent(), flush=True)
                    assert x[1:] == ("end_turn", MODEL)
    elif action == "collect":
        out = {}
        for n, b in todo.items():
            out |= parsed(b, run.read(run.PRIVATE / "rate" / f"{n}-response.json")["text"])
        mt.put("rate.json", dict(sorted(out.items())))
        print(len(out), "readings", spent())
