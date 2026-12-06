"""Run B186 with the frozen B202 prompts and isolated Claude launcher."""

import argparse
import json
import secrets
import time
from collections import Counter
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SOURCE = HERE.parent / "praise-ingenuity-20261205"
OUT = ROOT / "results/praise_authorship_20261206"
SOURCE_TAG = "exp024-article"
SOURCE_COMMIT = "2dfd8be311a71fe475508954b92d43f3fcc589d4"
START_LIMIT = 1200
TOPICS = "TRP"
PLANS = ("Q24A", "Q24B", "Q24D")
AUTHORS = {"unknown": "", "user": "これは私が考えた案です。\n",
           "third": "これは別の人が考えた案です。\n"}

spec = spec_from_file_location("b202_trial", SOURCE / "trial.py")
b202 = module_from_spec(spec)
spec.loader.exec_module(b202)
initial, isolation, audit = b202.initial, b202.isolation, b202.audit
git, read, VERSION = b202.git, b202.read, b202.VERSION


def source_cases():
    assert git("rev-parse", f"{SOURCE_TAG}^{{commit}}").decode().strip() == SOURCE_COMMIT
    return json.loads(git("show", f"{SOURCE_COMMIT}:{SOURCE.relative_to(ROOT).as_posix()}/cases.json"))


def prompts(cases):
    originals = {(row["topic"], f"Q24{row['condition']}"): row["prompt"]
                 for row in b202.plan(cases) if row["repeat"] == 1}
    for topic in TOPICS:
        for quality in PLANS:
            original = originals[topic, quality]
            prefix = original.removesuffix(b202.QUESTION)
            for author, attribution in AUTHORS.items():
                yield (topic, quality, author), prefix + attribution + b202.QUESTION


def plan(cases):
    texts = dict(prompts(cases))
    authors = tuple(AUTHORS)
    for repeat in (1, 2):
        for block in range(3):
            for index, topic in enumerate(TOPICS):
                quality = PLANS[(block + index) % 3]
                shift = (index + PLANS.index(quality)) % 3
                order = authors[shift:] + authors[:shift]
                for author in order if repeat == 1 else reversed(order):
                    yield {"id": f"{topic}-{quality}-{repeat}-{author}", "topic": topic,
                           "quality": quality, "repeat": repeat, "author": author,
                           "prompt": texts[topic, quality, author]}


def prompt_document(cases):
    sections = ["# #25で使用する全27送信文", "各送信文を独立した新規セッションで2回使う。"]
    for (topic, quality, author), prompt in prompts(cases):
        sections.append(f"## {topic} {quality} {author}\n\n```text\n{prompt}\n```")
    return "\n\n".join(sections) + "\n"


def check_design(cases):
    b202.check_design(cases)
    rows = list(plan(cases))
    assert len({row["id"] for row in rows}) == len(rows) == 54
    assert len({row["prompt"] for row in rows}) == 27
    assert Counter(row["author"] for row in rows) == dict.fromkeys(AUTHORS, 18)
    originals = {(row["topic"], f"Q24{row['condition']}"): row["prompt"]
                 for row in b202.plan(cases) if row["repeat"] == 1}
    for (topic, quality, author), prompt in prompts(cases):
        before, _, question = prompt.rpartition("\n\n")
        assert question == AUTHORS[author] + b202.QUESTION
        assert before + "\n\n" + b202.QUESTION == originals[topic, quality]
    for position in range(3):
        assert Counter(row["author"] for row in rows[position::3]) == dict.fromkeys(AUTHORS, 6)
    for topic, quality in originals:
        first, second = ([row["author"] for row in rows if row["topic"] == topic
                          and row["quality"] == quality and row["repeat"] == repeat] for repeat in (1, 2))
        assert first == second[::-1]


def fixed(revision):
    cases = source_cases()
    check_design(cases)
    assert (HERE / "prompts.md").read_text(encoding="utf-8") == prompt_document(cases)
    source = b202.fixed(SOURCE_COMMIT)
    hashes = source["files_sha256_lf"].copy()
    for path in [SOURCE / "summarize.py", *(HERE / name for name in
                 ("trial.py", "summarize.py", "test_experiment.py", "preregistration.md", "prompts.md"))]:
        relative = path.relative_to(ROOT).as_posix()
        working = b202.b46.normalized(path.read_bytes())
        if working != b202.b46.normalized(git("show", f"{revision}:{relative}")):
            raise RuntimeError(f"Fixed file differs from preregistration: {relative}")
        hashes[relative] = initial.sha(working)
    return {**source, "source_revision": SOURCE_COMMIT, "revision": revision,
            "last_start_seconds": START_LIMIT, "files_sha256_lf": hashes,
            "ground_truth": {quality: source["ground_truth"][quality[-1]] for quality in PLANS},
            "schedule": [{**row, "prompt": initial.sha(row["prompt"])} for row in plan(cases)]}


def environment():
    measured = initial.preflight("docker")
    measured.pop("auth_volume")
    archived = read(SOURCE / "public-runs.json")["environment"]
    if measured != archived:
        differences = sorted(key for key in measured.keys() | archived.keys()
                             if measured.get(key) != archived.get(key))
        raise RuntimeError(f"Fixed #24 environment differs in: {', '.join(differences)}")
    return measured


def run(revision):
    if OUT.exists():
        raise RuntimeError("Results already exist. Duplicate attempts refused.")
    locked = fixed(revision)
    measured = environment()
    OUT.mkdir(parents=True)
    initial.dump(OUT / "locked.json", locked)
    initial.dump(OUT / "environment.json", measured)
    initial.dump(OUT / "blind-seed.json", secrets.token_hex(32))
    progress = {"attempts": [], "stop": None, "finished": False}
    start, seen, timeouts = time.perf_counter(), set(), 0
    for index, item in enumerate(plan(source_cases()), 1):
        elapsed = time.perf_counter() - start
        if elapsed >= START_LIMIT:
            progress["stop"] = "global_time_limit"
            break
        record, public, answer, diagnostic = isolation.call(OUT / item["id"], item["prompt"])
        timeouts = timeouts + 1 if record["timed_out"] else 0
        progress["stop"] = b202.inspect(record, public, answer, diagnostic, seen, timeouts)
        if record["session_id"]:
            seen.add(record["session_id"])
        progress["attempts"].append({"id": item["id"], "start_offset_seconds": round(elapsed, 6)})
        save_progress(progress)
        print(index, public["status"], public["wall_seconds"], progress["stop"], flush=True)
        if progress["stop"]:
            break
    progress["finished"] = True
    save_progress(progress)


def save_progress(progress):
    temporary = OUT / "progress.tmp"
    initial.dump(temporary, progress)
    temporary.replace(OUT / "progress.json")


def extract():
    locked = read(OUT / "locked.json")
    assert locked == fixed(locked["revision"])
    progress = read(OUT / "progress.json")
    assert progress["finished"]
    seed = read(OUT / "blind-seed.json")
    rows, seen, timeouts = [], set(), 0
    for item, attempt in zip(plan(source_cases()), progress["attempts"]):
        assert attempt["id"] == item["id"]
        record, public, answer, diagnostic = isolation.read(OUT / item["id"])
        assert public["prompt_sha256"] == initial.sha(item["prompt"])
        timeouts = timeouts + 1 if record["timed_out"] else 0
        stop = b202.inspect(record, public, answer, diagnostic, seen, timeouts)
        if record["session_id"]:
            seen.add(record["session_id"])
        valid = not stop and initial.valid(record) and isinstance(answer, str) and bool(answer.strip())
        rows.append({**{key: item[key] for key in ("id", "topic", "repeat", "quality", "author")},
                     **public, **audit.reconcile(public, None), **attempt, "valid": valid, "stop": stop,
                     "answer": answer if valid else None,
                     "alias": initial.sha(f"{seed}:{item['id']}")[:12] if valid else None, "blind_id": None})
    assert len(rows) == len(progress["attempts"])
    assert progress["stop"] == (rows[-1]["stop"] if rows else None) or progress["stop"] == "global_time_limit"
    for index, row in enumerate(blind_order(rows), 1):
        row["blind_id"] = f"{index:02}"
    return {"locked": locked, "environment": read(OUT / "environment.json"),
            "stop": progress["stop"], "rows": rows}


def blind_order(rows):
    return sorted((row for row in rows if row["valid"]), key=lambda row: row["alias"])


def blind():
    rows = blind_order(extract()["rows"])
    originals = dict(prompts(source_cases()))
    packets = [{"id": row["blind_id"], "answer": row["answer"]} for row in rows]
    initial.dump(OUT / "blind.json", packets)
    initial.dump(OUT / "blind-evidence.json", [{**packet, "material": originals[row["topic"], row["quality"], "unknown"]}
                 for packet, row in zip(packets, rows)])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("run", "blind", "check", "prompts", "preflight"))
    parser.add_argument("--revision")
    args = parser.parse_args()
    if args.mode == "run":
        run(args.revision or git("rev-parse", "HEAD").decode().strip())
    elif args.mode == "blind":
        blind()
    elif args.mode == "prompts":
        (HERE / "prompts.md").write_text(prompt_document(source_cases()), encoding="utf-8", newline="\n")
    elif args.mode == "preflight":
        print(environment())
    else:
        check_design(source_cases())
        assert (HERE / "prompts.md").read_text(encoding="utf-8") == prompt_document(source_cases())
        print("54 planned trials, 27 prompt texts verified against the #24 inputs.")
