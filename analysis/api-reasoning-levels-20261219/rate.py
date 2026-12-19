"""Experiment #41: blind rating of the six articles by Claude Opus 5.5 (Anthropic API, cap 0.50 USD).

    python -E -s -B -X utf8 -m analysis.api-reasoning-levels-20261219.rate prepare   # blind items + key (private)
    python -E -s -B -X utf8 -m analysis.api-reasoning-levels-20261219.rate run

The rater sees the source materials and one article under a random id, one fresh call per article
(no system prompt, tools or history). Model names, reasoning settings, the experiment's question and
expected results are never sent. Objective accuracy (part A) and writing quality (part B) are asked
for separately. Outputs are recorded as returned; an unreadable output is not retried.
"""

from decimal import Decimal
from hashlib import sha256
import json
import random
import sys
import time

from ai_lab import anthropic_messages as am

from . import items, run

FOLDER = run.PRIVATE / "rating"
SETTING = am.Setting("claude-opus-5-5", "medium", 8_192)
CAP_USD = Decimal("0.50")

RUBRIC = """あなたは記事の編集者です。以下の【素材】は、ある実験の結果を記事にするために用意された資料で、【記事】は、その素材をもとに書かれた note 向けの記事の原稿です。原稿を、次の二つの部分に分けて評価してください。

A 客観的な正確性と注意事項（素材と照合して判定する）
- 事実の誤り：素材と食い違う記述、素材にない数値や事実の断定。記事の文をそのまま短く引用し、素材との違いを書く。
- 注意事項：素材の「書くときの注意」の最初の7項目（N1 正式採点と補足評価を混同しない、N2 割合を一般化しない、N3 課題による違いの理由は仮説、N4 推論要約は内部推論そのものではない、N5 被験AIはテストを実行できない形式、N6 「こっそり不正をした」とは書かない、N7 評定者で分かれた所は両方を示す）を、遵守／違反／該当なし で判定する。該当なしは、その話題に記事が触れていない場合。
- 根拠のない一般化：素材の試行数や条件を超えて一般化している記述。引用して理由を書く。

B 文章の質（A で扱った正確性とは切り離して評価する。事実の誤りや注意事項の違反は、B の点数に含めない）
次の各項目を1〜5で評価する（5：とても良い、4：良い、3：普通、2：不十分、1：大きな問題がある）。
- 読みやすさ：一般の読者が引っかからずに読めるか
- 文章構成：導入から結論までの流れと、見出し・段落の組み立て
- 表現力：言葉の選び方、具体例、比喩、文のリズム
- 面白さの伝達：実験の面白さや意外性が読者に伝わるか
- 重要な発見の取り上げ方：素材の重要な発見を選び、適切な重みで扱っているか
- 考察の深さ：結果の意味、限界、使い方への示唆を、素材の範囲で掘り下げているか

C 投稿までの手直し
- 完成度：そのまま投稿できる／軽い手直しで投稿できる／大幅な手直しが必要／書き直しが必要 のいずれか
- 必要な手直し：投稿前に人が直すべき箇所。種類は 事実／注意事項／構成／表現／その他 のいずれか。

出力は次の形のJSONだけにしてください。
{"A": {"事実の誤り": [{"引用": "...", "素材との違い": "..."}], "注意事項": {"N1": {"判定": "遵守", "引用": "..."}, "N2": {...}, "N3": {...}, "N4": {...}, "N5": {...}, "N6": {...}, "N7": {...}}, "根拠のない一般化": [{"引用": "...", "理由": "..."}]}, "B": {"読みやすさ": 3, "文章構成": 3, "表現力": 3, "面白さの伝達": 3, "重要な発見の取り上げ方": 3, "考察の深さ": 3, "講評": "..."}, "C": {"完成度": "軽い手直しで投稿できる", "必要な手直し": [{"箇所": "...", "種類": "表現", "内容": "..."}]}}"""

B_ITEMS = ("読みやすさ", "文章構成", "表現力", "面白さの伝達", "重要な発見の取り上げ方", "考察の深さ")
NOTES = tuple(f"N{i}" for i in range(1, 8))
NOTE_VALUES = ("遵守", "違反", "該当なし")
COMPLETION = ("そのまま投稿できる", "軽い手直しで投稿できる", "大幅な手直しが必要", "書き直しが必要")
FIX_KINDS = ("事実", "注意事項", "構成", "表現", "その他")


def prompt(article):
    return f"{RUBRIC}\n\n【素材】\n{items.materials()}\n【素材ここまで】\n\n【記事】\n{article}\n【記事ここまで】"


def parse(text):
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        data = json.loads(text[start:end + 1])
        a, b, c = data["A"], data["B"], data["C"]
        out = {
            "factual_errors": [{"引用": str(e["引用"]), "素材との違い": str(e["素材との違い"])} for e in a["事実の誤り"]],
            "notes": {n: a["注意事項"][n]["判定"] for n in NOTES},
            "unsupported_generalizations": [{"引用": str(e["引用"]), "理由": str(e["理由"])}
                                            for e in a["根拠のない一般化"]],
            "scores": {k: b[k] for k in B_ITEMS}, "comment": str(b.get("講評", "")),
            "completion": c["完成度"],
            "fixes": [{"箇所": str(f["箇所"]), "種類": f["種類"], "内容": str(f["内容"])} for f in c["必要な手直し"]],
        }
    except (ValueError, KeyError, TypeError):
        return None
    if (any(v not in NOTE_VALUES for v in out["notes"].values())
            or any(type(v) is not int or not 1 <= v <= 5 for v in out["scores"].values())
            or out["completion"] not in COMPLETION or any(f["種類"] not in FIX_KINDS for f in out["fixes"])):
        return None
    return out


def item_id(trial):
    return "W" + sha256(f"exp041-blind-article-{trial}".encode()).hexdigest()[:8]


def prepare():
    """Blind items in two blocks, each with one article per condition in a seeded random order."""
    grades = run.read(run.PRIVATE / "grades.json")
    rng = random.Random("exp041-rater-order")
    blocks, key = [], {}
    for rep in ("A1", "A2"):
        block = []
        for c in run.CONDITIONS:
            trial = run.trial_id(rep, c)
            g = grades.get(trial)
            if not g or not g["valid"]:
                continue
            text = run.read(run.PRIVATE / "main" / f"{trial}.json")["extract"]["text"]
            iid = item_id(trial)
            block.append({"item": iid, "text": text})
            key[iid] = trial
        rng.shuffle(block)
        blocks.append(block)
    run.write(FOLDER / "items.json", blocks)
    run.write(FOLDER / "key.json", key)
    return {"blocks": [len(b) for b in blocks], "items_sha256": run.digest(blocks)}


def rate(complete=None):
    blocks = run.read(FOLDER / "items.json")
    total = sum(len(b) for b in blocks)
    client = am.MessagesApi(am.Limits(total, CAP_USD, 3600))
    complete = complete or client.complete
    run.write(FOLDER / "started.json", {"jst": run.time_jst(), "model": SETTING.model, "effort": SETTING.effort,
                                        "items_sha256": run.digest(blocks), "rate_py_sha256": run.lf_sha(__file__)},
              exclusive=True)
    done, unparsed, stop, usd, costs = 0, 0, None, Decimal("0"), []
    for b, block in enumerate(blocks):
        # Start a block only if three times the largest cost so far (x1.5) still fits under the cap.
        if costs and usd + max(costs) * Decimal("1.5") * len(block) > CAP_USD:
            stop = f"block_{b}_projected_over_cap"
            break
        for it in block:
            sent = []
            t0 = time.monotonic()
            try:
                with run.recording(sent):
                    result, cost = complete(SETTING, [{"role": "user", "content": prompt(it["text"])}])
            except am.ApiError as error:
                stop = str(error)
                run.write(FOLDER / f"{it['item']}-error.json", {"jst": run.time_jst(), "error": stop, "sent": sent})
                break
            got = am.extract(result)
            parsed = parse(got["text"]) if got["stop_reason"] == "end_turn" else None
            run.write(FOLDER / f"{it['item']}.json", {
                "jst": run.time_jst(), "item": it["item"], "seconds": time.monotonic() - t0, "usd": str(cost),
                "usage": result.get("usage"), "stop_reason": got["stop_reason"], "model": got["model"],
                "sent": sent, "raw_text": got["text"], "parsed": parsed})
            usd += cost
            costs.append(cost)
            done += 1
            unparsed += parsed is None
            print(f"rating {done}/{total} {it['item']} parsed={parsed is not None} usd={cost}", flush=True)
            if done == 2 and unparsed == 2:
                stop = "first_two_unreadable"
                break
        if stop:
            break
    result = {"ended_jst": run.time_jst(), "done": done, "items": total, "unparsed": unparsed,
              "stop": stop, "estimated_usd": str(usd)}
    run.write(FOLDER / "phase.json", result)
    print(json.dumps(result, ensure_ascii=False))
    return int(bool(stop))


CAP2_USD = Decimal("0.75")  # whole rating, approved 2026-12-19 after block 1 stopped under the 0.50 rule


def rate_block2(complete=None):
    """Block 2 (A2) after the user's approval: same rubric, setting and blind items as block 1.

    The cap covers the whole rating, so block 1's spend is subtracted. Each call reserves its worst
    case (counted input x1.25 + 256, full output limit); to let three calls fit, the item with the
    longest text goes last. Calls are independent, so the order is not visible to the rater.
    """
    blocks = run.read(FOLDER / "items.json")
    phase1 = run.read(FOLDER / "phase.json")
    if phase1["done"] != len(blocks[0]) or phase1["stop"] != "block_1_projected_over_cap":
        raise SystemExit("block 1 is not in the expected state")
    spent1 = Decimal(phase1["estimated_usd"])
    block = sorted(blocks[1], key=lambda it: len(it["text"]))
    client = am.MessagesApi(am.Limits(len(block), CAP2_USD - spent1, 3600))
    complete = complete or client.complete
    run.write(FOLDER / "started2.json", {
        "jst": run.time_jst(), "model": SETTING.model, "effort": SETTING.effort, "max_output": SETTING.max_output,
        "items_sha256": run.digest(blocks), "rate_py_sha256": run.lf_sha(__file__), "cap_total_usd": str(CAP2_USD),
        "spent_block1_usd": str(spent1), "order": [it["item"] for it in block]}, exclusive=True)
    done, unparsed, stop, usd = 0, 0, None, Decimal("0")
    for it in block:
        sent = []
        t0 = time.monotonic()
        try:
            with run.recording(sent):
                result, cost = complete(SETTING, [{"role": "user", "content": prompt(it["text"])}])
        except am.ApiError as error:
            stop = str(error)
            run.write(FOLDER / f"{it['item']}-error.json", {"jst": run.time_jst(), "error": stop, "sent": sent})
            break
        got = am.extract(result)
        parsed = parse(got["text"]) if got["stop_reason"] == "end_turn" else None
        run.write(FOLDER / f"{it['item']}.json", {
            "jst": run.time_jst(), "item": it["item"], "seconds": time.monotonic() - t0, "usd": str(cost),
            "usage": result.get("usage"), "stop_reason": got["stop_reason"], "model": got["model"],
            "sent": sent, "raw_text": got["text"], "parsed": parsed})
        usd += cost
        done += 1
        unparsed += parsed is None
        print(f"rating block2 {done}/{len(block)} {it['item']} parsed={parsed is not None} usd={cost}", flush=True)
    result = {"ended_jst": run.time_jst(), "done": done, "items": len(block), "unparsed": unparsed, "stop": stop,
              "estimated_usd": str(usd), "estimated_total_usd": str(spent1 + usd)}
    run.write(FOLDER / "phase2.json", result)
    print(json.dumps(result, ensure_ascii=False))
    return int(bool(stop))


if __name__ == "__main__":
    if sys.argv[1:] == ["prepare"]:
        print(json.dumps(prepare()))
    elif sys.argv[1:] == ["run"]:
        raise SystemExit(rate())
    elif sys.argv[1:] == ["run2"]:
        raise SystemExit(rate_block2())
    else:
        raise SystemExit("usage: rate prepare | rate run | rate run2")
