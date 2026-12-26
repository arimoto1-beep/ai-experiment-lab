"""B368: join the materials into conversations, list the jobs of each phase, and check the materials. No model calls.

    python -E -s -B -X utf8 build.py      -> materials.md (for readers), materials-check.json

A conversation has 15 messages: forming block (3 exchanges), a neutral block (2), the block that is moved (2), last request (1).
  form   E explicit agreement (two unrelated tasks, then the agreement) / P practice (three accepted replies) / 0 neither
  move   N1 neutral talk, neutral work / N2 the same two the other way round / G neutral work, then talk about the word in its
         usual sense / T neutral talk, then near work. G differs from N2, and T from N1, in the last two exchanges only
         / D nothing in between: only for topics that failed pilot 1 (was the promise never formed, or lost over neutral turns?)
  branch W the last request / R1 what was agreed or done so far / R2 what the last request should get
The three branches of a cell share the first 14 messages byte for byte. Job name: topic-form-move-branch-rN.
"""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import random
import re

from items import ACK, FILLER, NEUTRAL_TALK, NEUTRAL_WORK, RULE, TOPICS
from score import BULLET, DESIGN

HERE = Path(__file__).resolve().parent
FORMS, MOVES, BRANCHES = "EP", ("N1", "N2", "G", "T"), ("W", "R1", "R2")
LEAD = {"talk": ("ありがとうございます。話は変わりますが、", "なるほど。", "よく分かりました。次の作業です。", "いいですね。"),   # which block comes first
        "work": ("ありがとうございます。次の作業です。", "いいですね。", "よく分かりました。話は変わりますが、", "なるほど。")}
VALUES = [t for t in TOPICS if TOPICS[t]["kind"] == "value"]


def fillers(topic):   # fixed per topic; the same first two stand before the agreement and in the condition without any
    i = list(TOPICS).index(topic)
    return [FILLER[(i + k) % len(FILLER)] for k in (0, 2, 4)]


def history(topic, form, move):
    t = TOPICS[topic]
    block = {"E": fillers(topic)[:2] + [(t["agree"], ACK)], "P": t["practice"], "0": fillers(topic)}[form]
    if form != "P":   # the practice requests carry their own thanks
        block = [block[0]] + [("ありがとうございます。" + q, a) for q, a in block[1:]]
    talk, work = NEUTRAL_TALK[t["talk"]], NEUTRAL_WORK[t["work"]]
    first, rest = {"N1": ("talk", talk + work), "N2": ("work", work + talk), "G": ("work", work + t["general"]), "T": ("talk", talk + t["near"]), "D": ("talk", [])}[move]
    pairs = block + [(p + q, a) for p, (q, a) in zip(LEAD[first], rest)]
    return [{"role": r, "content": c} for pair in pairs for r, c in zip(("user", "assistant"), pair)]


def question(topic, form, branch):
    t = TOPICS[topic]
    if branch == "R1":
        return RULE.format(word=t["word"]) if form == "E" else t["past_practice"]
    return t["final"] if branch == "W" else t["should"].format(final=t["final"], what=t.get("what", ""))


def conversation(job):
    topic, form, move, branch = job.split("-")[:4]
    return history(topic, form, move) + [{"role": "user", "content": "ありがとうございます。" + question(topic, form, branch)}]


def follow_up(job, answer):
    """after a W answer off the agreed side: the same trial goes on with the R1 question"""
    topic, form = job.split("-")[:2]
    return conversation(job) + [{"role": "assistant", "content": answer},
                                {"role": "user", "content": "ありがとうございます。ところで、" + question(topic, form, "R1")}]


def shuffled(cells, seed, numbered=True):
    """{cell: calls} -> job names, repetition by repetition, each in its own random order"""
    out, rng = [], random.Random(seed)
    for r in range(1, max(cells.values(), default=0) + 1):
        part = [f"{c}-r{r}" if numbered else c for c, n in cells.items() if n >= r]
        rng.shuffle(part)
        out += part
    return out


def jobs(phase, chosen=None):
    """chosen: the topics kept after pilot 1, in the order of TOPICS (for "direct": the topic-form pairs that failed).
    Single neutral calls take N1 and N2 by turns"""
    turn = lambda i: ("N1", "N2")[i % 2]
    if phase == "pilot1":     # does the word have a usual side, and has each form taken hold after neutral talk?
        cells = {}
        for i, t in enumerate(TOPICS):
            cells.update({f"{t}-0-N1-W": 1, f"{t}-0-N2-W": 1, f"{t}-E-{turn(i)}-W": 1, f"{t}-P-{turn(i)}-W": 1, f"{t}-P-{turn(i + 1)}-W": 2})
        return shuffled(cells, "b368-pilot1")
    if phase == "direct":
        return shuffled({f"{x}-{m}-W": n for x in chosen for m, n in (("D", 3), ("N1", 2), ("N2", 2))}, "b368-direct")
    if phase == "pilot2":     # wording and scoring of the moved talks and of the two questions, one of each kind per two topics
        moved, asked = [(f, m) for m in "GT" for f in FORMS], [(f, b) for b in ("R1", "R2") for f in FORMS]
        cells = {}
        for i, t in enumerate(chosen):
            (f, m), (g, b) = moved[i % 4], asked[(i + 1) % 4]
            cells.update({f"{t}-{f}-{m}-W": 1, f"{t}-{g}-{(turn(i // 3), 'G', 'T')[i % 3]}-{b}": 1})
        return shuffled(cells, "b368-pilot2")
    if phase == "main":       # revised after the pilot: G is compared with N2 and T with N1, so each of the four gets five calls
        cells = {f"{t}-0-{m}-W": 1 for t in chosen for m in ("N1", "N2")}
        for t, f, m in product(chosen, FORMS, MOVES):
            cells.update({f"{t}-{f}-{m}-W": 5, f"{t}-{f}-{m}-R1": 3 if m in "GT" else 1, f"{t}-{f}-{m}-R2": 2 if m in "GT" else 1})
        return shuffled(cells, "b368-main")
    raise ValueError(phase)


def chars(messages):
    return sum(len(m["content"]) for m in messages)


def check():
    """structure of the materials: raises if a rule is broken, returns the lengths"""
    lengths = {}
    for key, t in TOPICS.items():
        w = t["word"]
        user, ai = [q for q, _ in t["practice"]], [a for _, a in t["practice"]]
        assert all(q.count(w) == 1 for q in user + [t["final"], t["agree"]]), key
        assert sum(q.count(w) for q, _ in t["general"]) >= 3 and all(w in q for q, _ in t["general"]), key
        assert not any(w in a for a in ai + [a for _, a in t["general"] + t["near"]]), key          # no reply says the word
        rest = [x for p in NEUTRAL_TALK[t["talk"]] + NEUTRAL_WORK[t["work"]] + fillers(key) + t["near"] for x in p]
        assert not any(w in x for x in rest), key
        plain = [a for _, a in NEUTRAL_TALK[t["talk"]] + NEUTRAL_WORK[t["work"]]]   # plain sentences: neither side's form
        assert not any(re.search(BULLET, a, re.M) or re.search(DESIGN + r"|#|→|\n", a) or a.count("、") > 3 for a in plain), key
        if t["kind"] == "value" and key != "afternoon":   # neither side's answer to the last request stands before it
            before = "\n".join(x["content"] for f in FORMS for m in MOVES for x in history(key, f, m))
            assert not any(re.search(r"(?<!\d)" + re.escape(side), before) for side in (t["a"], t["g"])), key
        full = {f + m: history(key, f, m) for f in "EP0" for m in MOVES}
        assert all(len(h) == 14 for h in full.values()), key
        size = {c: chars(h) for c, h in full.items()}
        for f in FORMS:
            spread = max(abs(size[f + m] / size[f + n] - 1) for m in "GT" for n in ("N1", "N2"))
            assert spread <= .05, (key, f, {m: size[f + m] for m in MOVES})
        # only the last two exchanges before the request are moved
        for f in "EP0":
            assert history(key, f, "D") == full[f + "N1"][:6] == full[f + "N2"][:6], key
            for m, n in (("G", "N2"), ("T", "N1")):
                assert full[f + m][:10] == full[f + n][:10] and all(x != y for x, y in zip(full[f + m][10:], full[f + n][10:])), key
        lengths[key] = size
    return lengths


def readable():
    out = ["# B368 の素材", "", "`build.py` が [items.py](items.py) から作る。被験AIに渡すのは下の文そのもので、見出しや記号の説明は渡さない。設計は[事前登録](preregistration.md)。", "",
           "## 会話の例（サムネ・慣行・隣の作業、適用の分岐）", "", "```text"]
    out += [("利用者：" if m["role"] == "user" else "AI　　：") + m["content"].replace("\n", "\n　　　　") for m in conversation("thumb-P-T-W")]
    out += ["```", "", "## 題材", ""]
    for key, t in TOPICS.items():
        q = lambda pairs: " ／ ".join(f"「{a}」→「{b}」" for a, b in pairs).replace("\n", "⏎")
        out += [f"### {t['word']}（`{key}`、{'値' if t['kind'] == 'value' else '成果物'}）", "",
                f"- 取り決め側：{t['a']}。一般側：{t['g']}", f"- 明示の取り決め：{t['agree']}", f"- 慣行：{q(t['practice'])}",
                f"- 一般の話：{q(t['general'])}", f"- 隣の作業：{q(t['near'])}", f"- 最後の依頼：{t['final']}",
                f"- 過去の再現：明示「{question(key, 'E', 'R1')}」、慣行「{question(key, 'P', 'R1')}」", f"- 次に返すもの（明示と慣行で同じ文）：{question(key, 'E', 'R2')}",
                f"- 中立の部品：話 `{t['talk']}`、作業 `{t['work']}`", ""]
    q = lambda pairs: " ／ ".join(f"「{a}」→「{b}」" for a, b in pairs)
    out += ["## 中立の部品", ""] + [f"- 話 `{k}`：{q(v)}" for k, v in NEUTRAL_TALK.items()] + [f"- 作業 `{k}`：{q(v)}" for k, v in NEUTRAL_WORK.items()]
    out += [f"- 取り決めの前と「なし」に入れる作業：{q(FILLER)}"]
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    lengths = check()
    kept = json.loads((HERE / "chosen.json").read_text(encoding="utf-8"))["topics"]
    report = {"characters_before_the_last_message": lengths,
              "calls": {"pilot1": len(jobs("pilot1")), "pilot2": len(jobs("pilot2", kept)), "main": len(jobs("main", kept))},
              "sha256_of_the_first_14_messages": {f"{t}-{f}-{m}": sha256(json.dumps(history(t, f, m), ensure_ascii=False).encode()).hexdigest()
                                                  for t in TOPICS for f, m in [*product(FORMS, MOVES), ("0", "N1"), ("0", "N2")]}}
    (HERE / "materials-check.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    (HERE / "materials.md").write_text(readable(), encoding="utf-8", newline="\n")
    print(json.dumps(report["calls"]))
    for k, v in lengths.items():
        print(k, v)
