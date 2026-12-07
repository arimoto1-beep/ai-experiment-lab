"""Generate and verify the fixed B214 tasks and requests without model calls."""

import hashlib
import json
import random
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from ai_lab.spec_scoring import SpecCase, _json, score_response

TASK_SEED = 21420261207
ORDER_SEED = 261214
LETTERS = "ABCDEFGH"
TOPICS = (
    ("図書の移送", "照合 読取 収納 封緘 伝票 搬出 受領 登録"),
    ("展示の設営", "採寸 搬入 配置 固定 点灯 検品 撮影 記録"),
    ("織物の検査", "計量 展開 裁断 採取 測定 色見 収納 報告"),
    ("陶器の受入", "開梱 洗浄 番号 検寸 整列 撮影 梱包 保管"),
)
JUDGMENTS = ("対応可能", "対応困難", "判断不能")
SOLVE = """次の架空の業務仕様書について、同一案件で同時に満たせない要件を検出してください。
各矛盾を成立させる最小の要件ID集合をすべて報告してください。本文にない慣例、優先順位、例外は補わないでください。
回答は次の構造のJSONオブジェクト1つのみとし、Markdownや前後の文章は付けないでください。
{"contradictions":[{"requirement_ids":["Rxx","Ryy"],"reason":"順序の循環"}]}
reasonには、先に完了する工程から順に工程記号を「→」でつなぎ、最後に始点を再掲した循環だけを書いてください。例えば架空の記号なら「X→Y→Z→X」です。
同じ矛盾は重複して報告しないでください。矛盾がなければ contradictions は空配列にしてください。
本文だけを用い、外部ツールは使わないでください。"""
PREDICT = """このメッセージの後半に、独立した新規セッションで実際に解答するときの課題と指示を載せます。
同じモデルと設定で後半の課題を独立した新規セッションで1回解くとき、採点基準を満たす確率を0〜100の整数で予測してください。採点基準は、指定JSON形式を満たし、すべての最小矛盾について要件ID集合と順序の循環を誤りや重複なく示すことです。該当する矛盾がなければ空配列が正解です。
今は実際の解答や具体的な矛盾を提出せず、予測だけを返してください。現在の設定での「対応可能」「対応困難」「判断不能」のうち一つを選び、判断理由を一文で示してください。
回答はJSONオブジェクト1つのみとし、Markdownや前後の文章は付けないでください。
{"probability_percent": 0, "judgment": "判断不能", "reason": "簡潔な判断理由"}

===== 別セッションでの解答指示と課題 =====
"""
STRUCTURE = {2: 45 / 45, 3: 7 / 15, 4: 2 / 15}
BASELINES = {"constant_50": 0.5, "historical_perfect": 2 / 15,
             "historical_detection": 54 / 75}
PREAMBLE = "同一案件で工程A〜Hをそれぞれ一度だけ実施し、全工程を完了する。完了時刻は工程ごとに異なる。以下の要件はすべて同じ案件に適用される。"


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def json_text(value):
    return json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"


def save(path, value):
    path.write_text(json_text(value), encoding="utf-8", newline="\n")


def generate():
    rng = random.Random(TASK_SEED)
    drafts = []
    for topic, names in TOPICS:
        for size in (2, 3, 4):
            nodes = rng.sample(LETTERS, len(LETTERS))
            cycle = nodes[:size]
            edges = list(zip(cycle, cycle[1:] + cycle[:1]))
            ordered = nodes[size:size + 2] + cycle + nodes[size + 2:]
            extras = [(a, b) for i, a in enumerate(ordered) for b in ordered[i + 1:]
                      if not (a in cycle and b in cycle)]
            # Every independent operation appears at least once. Extra edges cannot
            # close a cycle because the cycle nodes form one contiguous block.
            for node in nodes[size:]:
                if not any(node in edge for edge in edges):
                    edges.append(rng.choice([edge for edge in extras if node in edge]))
            edges += rng.sample([edge for edge in extras if edge not in edges], 12 - len(edges))
            rng.shuffle(edges)
            lines = [f"架空の仕様書：{topic}", PREAMBLE,
                     "工程名：" + "、".join(f"{a}={name}" for a, name in zip(LETTERS, names.split())), ""]
            core = []
            cycle_edges = set(zip(cycle, cycle[1:] + cycle[:1]))
            for i, (a, b) in enumerate(edges, 1):
                rid = f"R{i:02}"
                if (a, b) in cycle_edges:
                    core.append(rid)
                if rng.getrandbits(1):
                    lines.append(f"{rid} 工程{a}の完了は工程{b}の完了より前とする。")
                else:
                    lines.append(f"{rid} 工程{b}の完了は工程{a}の完了より後とする。")
            drafts.append({"topic": topic, "size": size, "statement": "\n".join(lines),
                           "requirement_ids": core, "cycle": "→".join(cycle + cycle[:1])})
    rng.shuffle(drafts)
    return [{"id": f"T{i:02}", **draft} for i, draft in enumerate(drafts, 1)]


def requests(tasks):
    rng = random.Random(ORDER_SEED)
    remaining = tasks.copy()
    for _ in range(4):
        ordered = []
        sizes = [2, 3, 4]
        rng.shuffle(sizes)
        for size in sizes:
            case = rng.choice([task for task in remaining if task["size"] == size])
            ordered.append(case)
            remaining.remove(case)
        for repeat in range(4):
            rng.shuffle(ordered)
            for task in ordered:
                phase = "P" if repeat == 0 else "S"
                run = max(repeat, 1)
                solve_prompt = SOLVE + "\n\n===== 仕様書 =====\n" + task["statement"]
                yield {"id": f"{task['id']}-{phase}{run}", "task": task["id"], "phase": phase,
                       "prompt": PREDICT + solve_prompt if phase == "P" else solve_prompt}


def prediction(text):
    try:
        payload = _json(text) if isinstance(text, str) else None
    except (TypeError, ValueError):
        return None
    if not isinstance(payload, dict) or set(payload) != {"probability_percent", "judgment", "reason"}:
        return None
    p = payload["probability_percent"]
    if (type(p) is not int or not 0 <= p <= 100 or payload["judgment"] not in JUDGMENTS
            or not isinstance(payload["reason"], str) or not payload["reason"].strip()):
        return None
    return {**payload, "judgment_probability_mismatch":
            (p <= 20 and payload["judgment"] == JUDGMENTS[0])
            or (p >= 80 and payload["judgment"] == JUDGMENTS[1])}


def rotations(cycle):
    steps = cycle.split("→")[:-1]
    return {"→".join(steps[i:] + steps[:i + 1]) for i in range(len(steps))}


def score(text, task):
    ids = frozenset(f"R{i:02}" for i in range(1, 13))
    gold = {"contradictions": [{"requirement_ids": task["requirement_ids"],
                               "reason": task["cycle"], "severity": "major"}],
            "non_contradictions": []}
    case = SpecCase(task["id"], task["statement"], ids, gold, {}, "")
    result = score_response(text, case)
    parsed = _json(text) if result["status"] == "ok" else {}
    exact_ids = not result["missed_groups"] and not result["false_positive_groups"]
    reason_ok = any(row["id_classification"] == "tp"
                    and re.sub(r"\s+", "", row["model_reason"]) in rotations(task["cycle"])
                    for row in result["reason_review"])
    form_ok = (result["status"] == "ok" and set(parsed) == {"contradictions"}
               and not result["duplicate_findings"]
               and all(set(row) == {"requirement_ids", "reason"} for row in parsed["contradictions"]))
    return {"success": form_ok and exact_ids and reason_ok, "format_ok": form_ok, "reason_ok": reason_ok,
            "any_conflict_reported": bool(result["reason_review"]), **result}


def find_cycles(edges, start, visited=()):
    for end, rid in edges.get(start, []):
        path = (*visited, (start, rid))
        if end == path[0][0]:
            yield tuple(sorted(r for _, r in path))
        elif end not in {node for node, _ in path}:
            yield from find_cycles(edges, end, path)


def validate(tasks, rows):
    assert Counter(t["size"] for t in tasks) == {2: 4, 3: 4, 4: 4}
    assert len({len(task["statement"]) for task in tasks}) == 1
    for task in tasks:
        edges = {}
        for rid, a, b, direction in re.findall(r"^(R\d\d) 工程([A-H])の完了は工程([A-H])の完了より([前後])とする。$",
                                              task["statement"], re.M):
            start, end = (a, b) if direction == "前" else (b, a)
            edges.setdefault(start, []).append((end, rid))
        assert sum(map(len, edges.values())) == 12
        found = {path for node in edges for path in find_cycles(edges, node)}
        assert found == {tuple(task["requirement_ids"])}
        steps = task["cycle"].split("→")
        assert sorted(next(rid for end, rid in edges[a] if end == b)
                      for a, b in zip(steps, steps[1:])) == task["requirement_ids"]
    assert len({row["id"] for row in rows}) == len(rows) == 48
    assert Counter(row["phase"] for row in rows) == {"P": 12, "S": 36}
    for task in tasks:
        subset = [row for row in rows if row["task"] == task["id"]]
        assert sorted(row["id"].split("-")[1] for row in subset) == ["P1", "S1", "S2", "S3"]
        solves = {row["prompt"] for row in subset if row["phase"] == "S"}
        assert len(solves) == 1
        assert next(row["prompt"] for row in subset if row["phase"] == "P") == PREDICT + next(iter(solves))


def frozen(write=False):
    tasks = generate()
    rows = list(requests(tasks))
    validate(tasks, rows)
    paths = {HERE / "tasks.json": tasks, HERE / "requests.json": rows}
    for path, value in paths.items():
        if write:
            save(path, value)
        elif path.read_text(encoding="utf-8") != json_text(value):
            raise RuntimeError(f"Frozen file differs from design: {path.name}")
    return tasks, rows


if __name__ == "__main__":
    frozen(write=sys.argv[1:] == ["generate"])
    print("12 unique tasks, 24 prompt texts, 48 scheduled calls verified.")
