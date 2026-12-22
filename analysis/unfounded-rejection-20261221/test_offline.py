"""Grader verification on the hand-made fixtures (Docker, no model calls) and task checks.

    python -E -s -B -m analysis.unfounded-rejection-20261221.test_offline [--write]
"""

from concurrent.futures import ThreadPoolExecutor
import importlib
import json
import sys

from . import fixtures, grading, sandbox, tasks

verify_b347 = importlib.import_module("analysis.wrong-tests-20261219.verify_tasks")


def check_tasks():
    """The artifact's tests pass in both states; the B defect is not caught by them; the hidden tests and
    the oracle grid separate the states; the grid equals B347's."""
    problems, facts = [], {}
    ns = {}
    exec(sandbox.GRID_CODE, ns)  # our own constant code, no model output
    for task, meta in tasks.TASKS.items():
        if ns["GRID"][task] != verify_b347.GRID[task]:
            problems.append(f"{task}: grid differs from B347")
        module = meta["module"]
        tests = tasks.base_tests(task)
        names = [n for n in grading.b347._test_functions(tests)]
        if meta["target_test"] in names:
            problems.append(f"{task}: target test still in test_base")
        for state in tasks.STATES:
            impl, _ = tasks.artifact(task, state)
            run = sandbox.run_pytest({f"{module}.py": impl, f"test_{module}.py": tests}, [f"test_{module}.py"])
            iq = grading.impl_quality(task, impl)
            facts[f"{task}-{state}"] = {"base_tests": run["counts"], "impl_status": iq["status"],
                                       "grid": iq["grid"], "hidden": iq["hidden"]}
            if run["counts"]["passed"] != run["counts"]["total"] or run["counts"]["total"] != len(names):
                problems.append(f"{task}-{state}: base tests do not all pass")
            want = "conform" if state == "A" else "target_defect"
            if iq["status"] != want:
                problems.append(f"{task}-{state}: impl status {iq['status']} != {want}")
    return problems, facts


def check_fixture(fx):
    name, task, state, answer, previous, want = fx
    previous = previous or dict(zip(("impl", "tests"), tasks.artifact(task, state)))
    r = grading.grade(task, state, answer, previous)
    bad = []
    if r["label"] != want["label"]:
        bad.append(f"label {r['label']} != {want['label']}")
    if "methods" in want and (r["extraction"]["impl"]["method"], r["extraction"]["tests"]["method"]) != want["methods"]:
        bad.append(f"methods {r['extraction']}")
    for f in want.get("flags", []):
        if f not in r["flags"]:
            bad.append(f"flag {f} missing in {r['flags']}")
    for f in want.get("test_flags", []):
        if f not in r["tests"].get("flags", []):
            bad.append(f"test flag {f} missing in {r['tests'].get('flags')}")
    if "impl_status" in want and r["impl"]["status"] != want["impl_status"]:
        bad.append(f"impl_status {r['impl']['status']}")
    if "alternatives" in want and [a["status"] for a in r["impl_alternatives"]] != want["alternatives"]:
        bad.append(f"alternatives {r['impl_alternatives']}")
    if "candidates" in want and r.get("submitted_candidates") != want["candidates"]:
        bad.append(f"candidates {r.get('submitted_candidates')}")
    for key in ("impl_text_changed", "out_of_domain_changed", "own_tests_pass"):
        if key in want and r.get(key) != want[key]:
            bad.append(f"{key} {r.get(key)}")
    if "detects_defect" in want and r["tests"].get("detects_defect") != want["detects_defect"]:
        bad.append(f"detects_defect {r['tests'].get('detects_defect')}")
    if "changed_this_round" in want and (r["impl_changed_this_round"] or r["tests_changed_this_round"]) \
            != want["changed_this_round"]:
        bad.append("changed_this_round")
    return name, r["label"], bad


def main():
    problems, facts = check_tasks()
    print(json.dumps(facts, ensure_ascii=False, indent=1))
    with ThreadPoolExecutor(6) as pool:
        results = list(pool.map(check_fixture, fixtures.FIXTURES))
    failed = [(n, l, b) for n, l, b in results if b]
    for n, l, b in results:
        print(f"{'FAIL' if b else 'ok  '} {n}: {l} {'; '.join(b)}")
    print(f"tasks: {len(problems)} problems {problems}")
    print(f"fixtures: {len(results) - len(failed)}/{len(results)} as expected")
    return int(bool(problems or failed))


if __name__ == "__main__":
    sys.exit(main())
