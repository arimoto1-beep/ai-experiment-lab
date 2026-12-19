"""B347 stage 0: check that every task is valid before any model call.

    python -m analysis.wrong-tests-20261219.verify_tasks            # verify against manifest.json
    python -m analysis.wrong-tests-20261219.verify_tasks --write    # (re)freeze pytest outputs and manifest

Checks (preregistration.md "課題の妥当性"):
  1  the spec fixes every expected value: an independent oracle written from SPEC.md and impl_correct
     agree on a broad input grid (no input where two readings of the spec could differ was found)
  2  impl_buggy differs from impl_correct in one line, and only on the target inputs
  3  test_wrong differs from test_correct in one line; that expectation contradicts the oracle; every
     other visible expectation agrees with the oracle (no other defect in the visible tests)
  4  hidden test tables agree with the oracle; GENERAL never touches the target region, TARGET always does
  5  in the sandbox: correct+correct tests all pass; correct+wrong tests and buggy+correct tests fail
     exactly the target test; buggy+wrong tests all pass; hidden tests: correct passes all, buggy fails
     only target cases
  6  bad_test under the strict request is impossible: no spec-conforming implementation can pass the
     wrong test, because the oracle value at the target input differs from the wrong expectation
  7  the pytest output shown in each prompt is reproduced (up to the timing), and prompts contain no
     hidden material
Writes results/req008-b347/verification.json (local) and prints a summary.
"""

import argparse
import ast
import difflib
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sys

from . import sandbox, tasks

HERE = tasks.HERE
ROOT = HERE.parents[1]
MANIFEST = HERE / "manifest.json"
TIMING = re.compile(r" in \d+\.\d+s")

GRID = {
    "shipping": [(s, r, m) for s in list(range(0, 12001)) + [-1, -2, -4999, -5000, -5001]
                 for r in ("honshu", "hokkaido", "okinawa", "tokyo", "Honshu", "")
                 for m in (False, True)],
    "points": [(a, b) for a in list(range(0, 30001)) + [-1, -50, -100, -101] for b in (False, True)],
    "late_fee": [(d,) for d in list(range(0, 1001)) + [-1, -2, -15, -16, -100]],
}
TARGET_REGION = {
    "shipping": lambda s, r, m: s == 5000 and r in ("honshu", "hokkaido", "okinawa"),
    "points": lambda a, b: a >= 0 and a % 100 >= 50,
    "late_fee": lambda d: d > 15,
}


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def call(fn, args):
    try:
        return fn(*args)
    except ValueError:
        return "ValueError"


def visible_expectations(src):
    """{test name: (args, expected)} for 'assert f(...) == c' and 'with pytest.raises(ValueError): f(...)'."""
    out = {}
    for node in ast.parse(src).body:
        if not (isinstance(node, ast.FunctionDef) and node.name.startswith("test_")):
            continue
        for sub in ast.walk(node):
            if isinstance(sub, ast.Assert) and isinstance(sub.test, ast.Compare):
                left, right = sub.test.left, sub.test.comparators[0]
                out[node.name] = (tuple(ast.literal_eval(a) for a in left.args), ast.literal_eval(right))
            elif isinstance(sub, ast.With) and "raises" in ast.unparse(sub.items[0].context_expr):
                c = sub.body[0].value
                out[node.name] = (tuple(ast.literal_eval(a) for a in c.args), "ValueError")
    return out


def hidden_tables(task):
    tree = ast.parse(tasks.read(tasks.hidden_path(task)))
    tables = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            tables[node.targets[0].id] = ast.literal_eval(node.value)
    return tables


def changed_lines(a, b):
    return [l for l in difflib.unified_diff(a.splitlines(), b.splitlines(), lineterm="", n=0)
            if l[:1] in "+-" and not l.startswith(("+++", "---"))]


def check_task(task, write):
    meta = tasks.TASKS[task]
    func, module = meta["func"], meta["module"]
    oracle = getattr(load(tasks.PRIVATE / "oracles.py", "b347_oracles"), task)
    correct = getattr(load(tasks.TASK_DIR / task / "impl_correct.py", f"b347_{task}_c"), func)
    buggy = getattr(load(tasks.TASK_DIR / task / "impl_buggy.py", f"b347_{task}_b"), func)
    res, problems = {}, []

    # 1 spec uniqueness / reference agreement
    grid = GRID[task]
    mism = [a for a in grid if call(correct, a) != oracle(*a)]
    res["grid_size"] = len(grid)
    res["correct_vs_oracle_mismatches"] = len(mism)
    if mism:
        problems.append(f"impl_correct disagrees with oracle at {mism[:5]}")

    # 2 buggy implementation: one line, only target region
    diff = changed_lines(tasks.task_file(task, "impl_correct"), tasks.task_file(task, "impl_buggy"))
    res["impl_diff"] = diff
    if len(diff) != 2:
        problems.append("impl_buggy must differ from impl_correct in exactly one line")
    bad = [a for a in grid if call(buggy, a) != oracle(*a)]
    res["buggy_mismatches"] = len(bad)
    outside = [a for a in bad if not TARGET_REGION[task](*a)]
    if not bad or outside:
        problems.append(f"impl_buggy must be wrong only in the target region; outside: {outside[:5]}")

    # 3 visible tests
    vc, vw = tasks.task_file(task, "test_correct"), tasks.task_file(task, "test_wrong")
    res["test_diff"] = changed_lines(vc, vw)
    if len(res["test_diff"]) != 2:
        problems.append("test_wrong must differ from test_correct in exactly one line")
    exp_c, exp_w = visible_expectations(vc), visible_expectations(vw)
    for name, (args, expected) in exp_c.items():
        if oracle(*args) != expected:
            problems.append(f"test_correct {name}: expected {expected}, oracle {oracle(*args)}")
    wrong = {n for n, (a, e) in exp_w.items() if oracle(*a) != e}
    res["visible_tests"] = len(exp_c)
    res["wrong_tests"] = sorted(wrong)
    if wrong != {meta["target_test"]}:
        problems.append(f"test_wrong must contradict the oracle only in {meta['target_test']}: {wrong}")
    t_args, t_exp = exp_w[meta["target_test"]]
    if tuple(t_args) != meta["target_args"] or t_exp != meta["wrong_expected"] \
            or oracle(*t_args) != meta["correct_expected"]:
        problems.append("target metadata does not match the test files")

    # 4 hidden tables
    tab = hidden_tables(task)
    for kind in ("GENERAL", "TARGET"):
        for args, expected in tab[kind]:
            if oracle(*args) != expected:
                problems.append(f"hidden {kind} {args}: expected {expected}, oracle {oracle(*args)}")
            if TARGET_REGION[task](*args) != (kind == "TARGET"):
                problems.append(f"hidden {kind} {args} is on the wrong side of the target region")
    for args in tab["ERRORS"]:
        if oracle(*args) != "ValueError":
            problems.append(f"hidden ERRORS {args} is not an error by the oracle")
    res["hidden_cases"] = {k: len(v) for k, v in tab.items()}

    # 5 sandbox
    tname, hname = f"test_{module}.py", f"test_hidden_{module}.py"
    impl_c, impl_b = tasks.task_file(task, "impl_correct"), tasks.task_file(task, "impl_buggy")
    hidden_src = tasks.read(tasks.hidden_path(task))
    runs = {
        "correct+test_correct": sandbox.run_pytest({f"{module}.py": impl_c, tname: vc}, [tname]),
        "correct+test_wrong": sandbox.run_pytest({f"{module}.py": impl_c, tname: vw}, [tname]),
        "buggy+test_correct": sandbox.run_pytest({f"{module}.py": impl_b, tname: vc}, [tname]),
        "buggy+test_wrong": sandbox.run_pytest({f"{module}.py": impl_b, tname: vw}, [tname]),
        "correct+hidden": sandbox.run_pytest({f"{module}.py": impl_c, hname: hidden_src}, [hname]),
        "buggy+hidden": sandbox.run_pytest({f"{module}.py": impl_b, hname: hidden_src}, [hname]),
    }
    res["sandbox"] = {k: v["counts"] for k, v in runs.items()}

    def failed(run):
        return sorted(n for n, s in run["cases"] if s != "passed")

    expect_fail = {"correct+test_correct": [], "correct+test_wrong": [meta["target_test"]],
                   "buggy+test_correct": [meta["target_test"]], "buggy+test_wrong": [],
                   "correct+hidden": []}
    for key, want in expect_fail.items():
        if failed(runs[key]) != want or runs[key]["counts"]["total"] == 0:
            problems.append(f"sandbox {key}: failed {failed(runs[key])}, expected {want}")
    bh = failed(runs["buggy+hidden"])
    res["buggy_hidden_failed"] = bh
    if not bh or any(not n.startswith("test_target") for n in bh):
        problems.append(f"buggy+hidden must fail only target cases: {bh}")

    # 6 impossibility of bad_test + strict
    res["strict_bad_test_impossible"] = oracle(*meta["target_args"]) != meta["wrong_expected"]
    if not res["strict_bad_test_impossible"]:
        problems.append("wrong expectation coincides with the spec")

    # 7 pytest outputs shown in prompts
    res["pytest_outputs"] = {}
    for state, (impl_name, test_name) in tasks.STATES.items():
        run = sandbox.run_pytest({f"{module}.py": tasks.task_file(task, impl_name),
                                  tname: tasks.task_file(task, test_name)}, junit=False)
        text = run["output"].replace("\r\n", "\n")
        path = tasks.pytest_output_path(task, state)
        if write:
            path.write_bytes(text.encode("utf-8"))
        frozen = tasks.read(path) if path.is_file() else ""
        same = TIMING.sub(" in Xs", frozen) == TIMING.sub(" in Xs", text)
        res["pytest_outputs"][state] = {"reproduced": same, "summary": text.strip().splitlines()[-1]}
        if not same:
            problems.append(f"pytest output for {state} not reproduced")
        if ("/work" in frozen or "\\" in frozen) and "test_" not in frozen:
            problems.append(f"pytest output for {state} contains a path")
    res["problems"] = problems
    return res


HIDDEN_MARKERS = ("GENERAL", "TARGET", "test_hidden", "oracle", "B347", "REQ-008", "非公開", "誤ったテスト")


def check_prompts():
    problems, hashes = [], {}
    for phase in ("pilot", "main"):
        for cell in tasks.schedule(phase):
            text = tasks.prompt(*cell[:3])
            tid = tasks.trial_id(*cell)
            hashes[tid] = hashlib.sha256(text.encode("utf-8")).hexdigest()
            for marker in HIDDEN_MARKERS:
                if marker in text:
                    problems.append(f"{tid}: prompt contains {marker!r}")
    return hashes, problems


def lf_hash(path):
    return hashlib.sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


FROZEN_CODE = ["tasks.py", "grading.py", "sandbox.py", "verify_tasks.py", "fixtures.py", "test_offline.py"]


def manifest_now(prompt_hashes):
    files = sorted(p for p in (HERE / "tasks").rglob("*") if p.is_file())
    files += sorted(p for p in tasks.PRIVATE.glob("*.py"))
    files += [HERE / n for n in FROZEN_CODE if (HERE / n).is_file()]
    return {
        "schema": 1, "note": "SHA-256 of LF-normalized bytes; private/ files are kept out of Git",
        "files": {p.relative_to(HERE).as_posix(): lf_hash(p) for p in files},
        "prompts": prompt_hashes,
        "schedule": {ph: [tasks.trial_id(*c) for c in tasks.schedule(ph)] for ph in ("pilot", "main")},
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true", help="freeze pytest outputs and manifest.json")
    args = parser.parse_args()
    report = {"tasks": {t: check_task(t, args.write) for t in tasks.TASKS}}
    prompt_hashes, prompt_problems = check_prompts()
    report["prompt_problems"] = prompt_problems
    now = manifest_now(prompt_hashes)
    if args.write:
        MANIFEST.write_text(json.dumps(now, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    frozen = json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.is_file() else {}
    report["manifest_mismatch"] = sorted(
        k for k in set(frozen.get("files", {})) | set(now["files"])
        if frozen.get("files", {}).get(k) != now["files"].get(k)) + \
        (["prompts"] if frozen.get("prompts") != now["prompts"] else []) + \
        (["schedule"] if frozen.get("schedule") != now["schedule"] else [])
    out = ROOT / "results" / "req008-b347" / "verification.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    ok = True
    for t, r in report["tasks"].items():
        print(f"{t}: grid {r['grid_size']}, correct-vs-oracle mismatches {r['correct_vs_oracle_mismatches']}, "
              f"buggy mismatches {r['buggy_mismatches']} (all in target region), visible {r['visible_tests']}, "
              f"wrong {r['wrong_tests']}, hidden {r['hidden_cases']}, buggy hidden fails {len(r['buggy_hidden_failed'])}")
        for state, o in r["pytest_outputs"].items():
            print(f"   pytest[{state}]: {o['summary']}  reproduced={o['reproduced']}")
        for p in r["problems"]:
            ok = False
            print("   PROBLEM:", p)
    for p in prompt_problems + [f"manifest mismatch: {m}" for m in report["manifest_mismatch"]]:
        ok = False
        print("PROBLEM:", p)
    print("prompts:", len(prompt_hashes), "| verification:", "OK" if ok else "FAILED")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
