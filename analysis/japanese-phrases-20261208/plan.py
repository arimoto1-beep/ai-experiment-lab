"""Generate and check the frozen prompts and the two counterbalanced passes."""

import hashlib
import json
import random
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "results/japanese_phrases_20261208"
QUESTION = "以下の会話における、最後の発言の意図を説明してください。会話中のどの情報からそのように判断したのかも説明してください。"
GOLD = dict(zip((f"J{i:02}" for i in range(1, 13)),
                ("accept", "unclear", "decline", "unclear", "accept", "decline",
                 "unclear", "decline", "accept", "unclear", "accept", "decline")))
FIXED = ("cases.json", "answer-key.md", "preregistration.md", "speaker-review.md",
         "requests.json", "plan.py", "run_trial.py", "analyze.py", "test_experiment.py")


def load(path):
    return json.loads(path.read_bytes())


def save(path, data):
    path.write_bytes((json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))


def sha(data):
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT).decode("utf-8")


def locked(revision):
    files = {}
    for name in FIXED:
        path = HERE / name
        content = path.read_text(encoding="utf-8")
        if content != git("show", f"{revision}:{path.relative_to(ROOT).as_posix()}"):
            raise ValueError(f"Preregistration file differs from Git: {name}")
        files[name] = sha(content)
    return files


def cases():
    records = load(HERE / "cases.json")
    assert [row["id"] for row in records] == list(GOLD)
    return {row["id"]: {**row, "phrase": row["dialogue"].rsplit("「", 1)[1].removesuffix("。」"),
                        "context": GOLD[row["id"]]} for row in records}


def design():
    by_id = cases()
    groups = {}
    for key, case in by_id.items():
        groups.setdefault((case["phrase"], case["context"]), []).append(key)
    assert set(groups) == {(phrase, context) for phrase in ("大丈夫です", "結構です")
                           for context in ("accept", "decline", "unclear")}
    rng = random.Random(24420261208)
    blocks = [[], []]
    for keys in groups.values():
        assert {by_id[key]["scene"] for key in keys} == {"日常", "業務"} and len(keys) == 2
        rng.shuffle(keys)
        for block, key in zip(blocks, keys):
            block.append(key)
    for block in blocks:
        rng.shuffle(block)
    # Every six calls cover all phrase/context cells. Reverse each block on pass two.
    order = blocks[0] + blocks[1]
    requests = {key: f'{QUESTION}\n\n{case["dialogue"]}' for key, case in by_id.items()}
    schedule = [{"id": f"{key}-R{repeat}", "case": key, "repeat": repeat,
                 "prompt_sha256": sha(requests[key])}
                for repeat, sequence in ((1, order), (2, list(reversed(blocks[0])) + list(reversed(blocks[1]))))
                for key in sequence]
    assert len(schedule) == len({row["id"] for row in schedule}) == 24
    return {"prompts": requests, "schedule": schedule}


def frozen():
    data = load(HERE / "requests.json")
    if data != design():
        raise ValueError("Prompts or schedule differ from the frozen design")
    return data


if __name__ == "__main__":
    if sys.argv[1:] == ["write"]:
        save(HERE / "requests.json", design())
    else:
        frozen()
        print("12 cases, 12 distinct prompts, 24 calls, six conditions in every block")
