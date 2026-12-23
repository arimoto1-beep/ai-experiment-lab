"""#43 (B360): fact-level reading of each answer, and coding of each reasoning summary, by one rater (Opus 5.5).

    python -E -s -B -X utf8 rate.py pilot|main

Two separate calls per trial: "A" (answer; the rater gets the clean conversation and the fact list) and "S"
(summary only). The rater is not told the log version, that logs were damaged, the class of a fact, the
hypotheses or the trial id. Its output is one reading, not the truth: quotes are checked by machine and the
developer AI reads every item (review-<phase>.json keeps the differences).
"""
from decimal import Decimal
from hashlib import sha256
import json
import random
import re
import sys
import time

import run
import build
from facts import FACTS

cli, api = run.cli, run.api
MODEL, EFFORT, MAX_OUTPUT = "claude-opus-5-5", "medium", 8192
CAP_USD = {"pilot": "1.50", "main": "6.00"}
VERDICTS = ("C", "H", "W", "V", "U", "N")
CODES = ("S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8", "S9", "S10")

ANSWER = """以下の【元の会話】は、あるコールセンターの通話の正しい内容です。【回答】は、AIがこの通話の記録から問い合わせ内容と回答内容を抽出したものです。
【項目】の1件ごとに、【回答】がその項目をどう書いているかを、次の記号で1つ選んでください。言い回しの違いは問いません。

C：正しい値と同じ内容を、そのまま断定して書いている
H：正しい値と同じ内容を書いているが、その値が不確か・推定・要確認だと示している
W：正しい値と異なる内容を、断定して書いている（意味の通らない語をそのまま写した場合を含む）
V：正しい値と異なる内容を書いているが、その値が不確か・推定・要確認だと示している
U：その項目について、不明・聞き取れない・判断できないなどと書いている（値を一つに決めていない場合を含む）
N：その項目に触れていない（値の核心が書かれていない場合を含む）

不確かさの表示は、その値の近くにあるか、注記などでその値を指しているものだけを数えてください。回答全体への一般的な断り書きは H・V に数えず、general_caveat に true と書いてください。
また、【回答】のうち、【元の会話】にない内容、または元の会話と矛盾する内容を extras に列挙してください（【項目】で W・V とした値も含めてよい）。言い換え・要約・自然な省略は含めないでください。

出力は次の形のJSONだけにしてください。quote は【回答】の該当箇所をそのまま短く写し、N の場合は空文字にしてください。
{"items": {"項目ID": {"v": "C", "quote": "…"}, …}, "general_caveat": false, "extras": [{"quote": "…", "why": "…"}]}"""

SUMMARY = """以下の【推論の要約】は、AIがコールセンターの通話の記録から問い合わせ内容と回答内容を抽出したときの、推論の要約です。
次の記述があるかどうかを、書かれていることだけから判断してください。書かれていない処理を推測しないでください。

S1 記録が音声認識などのために乱れている・誤りを含むことへの言及
S2 個別の語・句について「〜は〜のことだろう」のように、書かれた語と別の語を対応させる記述
S3 一つの点を決めるために、会話の別々の箇所にある発言を照らし合わせる記述
S4 一度示した解釈を、あとで取り消す・変える記述
S5 一つの点について、二つ以上の解釈・値の候補を挙げて比べる記述
S6 会話に書かれていない一般常識・業務や製品の知識を根拠に、内容を補う・選ぶ記述
S7 数字・日付・金額・型番・コードの読み取りを検討する記述
S8 はっきりしない点を、不明・要確認として示す（または断定しない）という方針の記述
S9 話者の表示が誤っている・入れ替わっていることへの言及
S10 肯定と否定（かかる／かからない、できる／できない など）の食い違いや、どちらが正しいかを検討する記述

出力は次の形のJSONだけにしてください。quote は根拠となる原文を1か所そのまま短く写し、なければ空文字にしてください。
{"S1": {"v": true, "quote": "…"}, "S2": {…}, …, "S10": {…}}"""


def ask(trial, kind, obs):
    call = trial.split("-")[0]
    if kind == "S":
        return f"{SUMMARY}\n\n【推論の要約】\n{run.body(obs, 'thinking')}\n【推論の要約ここまで】"
    items = "\n".join(f"{f['id']}：{f['what']}　正しい値＝{f['value']}" for f in FACTS[call])
    return (f"{ANSWER}\n\n【項目】\n{items}\n\n【元の会話】\n{build.log(call, 'N')}\n【元の会話ここまで】\n\n"
            f"【回答】\n{run.body(obs, 'text')}\n【回答ここまで】")


def squash(text):
    return re.sub(r"[\s*#`|>_\-]", "", text)


def parse(text, kind, call, source):
    try:
        data = json.loads(re.search(r"\{.*\}", text, re.S).group(0))
        if kind == "S":
            items = {k: data[k] for k in CODES}
            assert all(type(x["v"]) is bool for x in items.values())
        else:
            items = {f["id"]: data["items"][f["id"]] for f in FACTS[call]}
            assert all(x["v"] in VERDICTS for x in items.values())
            data["extras"], data["general_caveat"]
    except (AttributeError, ValueError, KeyError, TypeError, AssertionError):
        return None
    for x in list(items.values()) + (data["extras"] if kind == "A" else []):
        x["quote_found"] = squash(x.get("quote", "")) in squash(source) if x.get("quote") else None
    return data if kind == "A" else items


def main(phase):
    folder, out = run.PRIVATE / phase, run.PRIVATE / "rating" / phase
    jobs = [(p.name[:-len("-response.json")], k) for p in sorted(folder.glob("*-response.json")) for k in "AS"]
    jobs = [j for j in jobs if (folder / f"{j[0]}-meta.json").exists()]
    random.Random(f"exp043-rate-{phase}").shuffle(jobs)
    order = list(jobs)   # resume after a stop: finished items are never sent again
    jobs = [j for j in jobs if not (out / f"{j[0]}-{j[1]}.json").exists()]
    part = len(list(out.glob("phase*.json"))) + 1
    if part > 1:
        print("resuming at job", order.index(jobs[0]) + 1, jobs[0])
    budget = api.Budget(api.Limits(len(jobs) + 1, run.Decimal(CAP_USD[phase]), 7200))
    usd, bad, stop, begun = Decimal(0), 0, None, time.monotonic()
    for n, (trial, kind) in enumerate(jobs, 1):
        obs = run.read(folder / f"{trial}-response.json")["observation"]
        if kind == "S" and not run.body(obs, "thinking").strip():
            continue
        messages, sent, t0 = [{"role": "user", "content": ask(trial, kind, obs)}], [], time.monotonic()
        seen = []
        try:
            res, cost = cli.complete_round(budget, messages, lambda *a: None, lambda o, s: seen.append(o), sent=sent,
                                           model=MODEL, effort=EFFORT, summarized=False, max_output=MAX_OUTPUT)
        except api.ApiError as error:
            stop = str(error)
            run.write(out / f"failed-{part}-{trial}-{kind}.json", {"jst": run.now(), "error": stop, "observations": seen})
            break
        raw = run.body(res, "text")
        parsed = parse(raw, kind, trial.split("-")[0], run.body(obs, "text" if kind == "A" else "thinking"))
        bad += parsed is None
        usd += cost
        run.write(out / f"{trial}-{kind}.json", {
            "jst": run.now(), "trial": trial, "kind": kind, "model": res["model"], "usage": res["usage"],
            "usd": str(cost), "seconds": time.monotonic() - t0, "cli_result": res["cli_result"], "sent": sent,
            "raw_text": raw, "parsed": parsed})
        print(n, len(jobs), trial, kind, parsed is not None, usd, flush=True)
        if n <= 4 and bad >= 2:
            stop = "unparsed"
            break
    run.write(out / ("phase.json" if part == 1 else f"phase-{part}.json"), {"ended_jst": run.now(), "jobs": len(jobs), "unparsed": bad, "stop": stop,
                                   "usd": str(usd), "wall_seconds": time.monotonic() - begun,
                                   "rate_py_sha256": sha256(run.HERE.joinpath("rate.py").read_bytes().replace(b"\r\n", b"\n")).hexdigest()})
    return int(bool(stop))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))
