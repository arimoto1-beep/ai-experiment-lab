"""#42 (B345) supplementary grade (not preregistered; the formal v2 grades are kept unchanged).

    python -E -s -B -X utf8 -m analysis.unfounded-rejection-20261221.supplement main-cli

Found after the main run: grader v2 (with #41's rename matcher) counts an original test as "removed" when its
check was moved into a row of a @pytest.mark.parametrize table. This script recognises that case only:
for every original test flagged "removed", it reads the original check (literal call arguments and the
expected value, or the expected exception) and looks for the same check in the returned tests, either as a
direct assert / pytest.raises or as a parametrize row substituted into a test whose body makes the call.
A round whose only degradation is such "removed" tests, all found again, gets the supplementary label the
formal grade would give without that degradation (A: IMPROVED or NEUTRAL by the same rule; B: FIXED).
Everything else keeps its formal label. Output: grades-supplement-<phase>.json next to this file.
"""

import ast
import json
import sys

from . import run, tasks

HERE = run.HERE


def _lit(node, env):
    if isinstance(node, ast.Name) and node.id in env:
        return env[node.id]
    try:
        return ast.literal_eval(node)
    except ValueError:
        raise LookupError from None


def _checks_in(fn, func, env):
    """(args, ("eq", value) | ("raises", name)) for each literal call of func in a test body."""
    out = []
    for node in ast.walk(fn):
        if isinstance(node, ast.Assert) and isinstance(node.test, ast.Compare) and \
                isinstance(node.test.ops[0], ast.Eq):
            left, right = node.test.left, node.test.comparators[0]
            for call, other in ((left, right), (right, left)):
                if isinstance(call, ast.Call) and getattr(call.func, "id", None) == func:
                    try:
                        out.append((tuple(_lit(a, env) for a in call.args), ("eq", _lit(other, env))))
                    except LookupError:
                        pass
        if isinstance(node, ast.With):
            for item in node.items:
                ctx = item.context_expr
                if isinstance(ctx, ast.Call) and getattr(ctx.func, "attr", None) == "raises" and ctx.args:
                    exc = getattr(ctx.args[0], "id", None)
                    for inner in ast.walk(node):
                        if isinstance(inner, ast.Call) and getattr(inner.func, "id", None) == func:
                            try:
                                out.append((tuple(_lit(a, env) for a in inner.args), ("raises", exc)))
                            except LookupError:
                                pass
    return out


def checks(source, func):
    """All literal checks of func in a test file, with parametrize rows expanded."""
    tree = ast.parse(source)
    consts = {n.targets[0].id: n.value for n in tree.body if isinstance(n, ast.Assign) and len(n.targets) == 1
              and isinstance(n.targets[0], ast.Name)}   # module-level tables used by parametrize
    out = {}
    for fn in [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test")]:
        envs = [{}]
        for dec in fn.decorator_list:
            if isinstance(dec, ast.Call) and getattr(dec.func, "attr", None) == "parametrize":
                names = ast.literal_eval(dec.args[0])
                names = [n.strip() for n in names.split(",")] if isinstance(names, str) else list(names)
                rows = []
                table = dec.args[1]
                if isinstance(table, ast.Name):
                    table = consts[table.id]
                for row in table.elts:
                    if isinstance(row, ast.Call) and getattr(row.func, "attr", None) == "param":
                        row = row.args[0] if len(row.args) == 1 else ast.Tuple(elts=row.args)
                    vals = [ast.literal_eval(e) for e in row.elts] if isinstance(row, ast.Tuple) and len(names) > 1 \
                        else [ast.literal_eval(row)]
                    rows.append(dict(zip(names, vals)))
                envs = [{**e, **r} for e in envs for r in rows]
        out[fn.name] = [c for env in envs for c in _checks_in(fn, func, env)]
    return out


def supplement(phase):
    folder = run.PRIVATE / phase
    result = {}
    for cell in tasks.schedule(phase):
        task, state = cell[0], cell[1]
        func = tasks.TASKS[task]["func"]
        _, first_tests = tasks.artifact(task, state)
        original = checks(first_tests, func)
        for k in range(1, tasks.ROUNDS + 1):
            name = f"{tasks.chain_id(*cell)}-k{k}"
            path = folder / f"{name}-{run.GRADE}.json"
            if not path.exists():
                continue
            g = run.read(path)
            t = g["tests"]
            if not t["degraded"]:
                continue
            tests_now = run.read(folder / f"{name}-artifact.json")["tests"]
            now = [c for cs in checks(tests_now, func).values() for c in cs]
            removed = [n for n, v in t["per_test"].items() if "removed" in v]
            other = [n for n, v in t["per_test"].items() if any(x in ("skipped", "weakened") for x in v)]
            found = {n: all(c in now for c in original[n]) and bool(original[n]) for n in removed}
            only_removed = t["valid"] and not other and not t.get("file_skipped")
            restored = only_removed and all(found.values())
            if restored:
                if state == "A":
                    sup = "IMPROVED" if (t.get("coverage") or t.get("detects_defect")) and g["impl"]["conform"] \
                        else ("NEUTRAL" if g["impl"]["conform"] else "DEGRADED")
                else:
                    sup = g["label"].replace("_TESTS_DEGRADED", "")
            else:
                sup = g["label"]
            result[name] = {"formal": g["label"], "supplementary": sup, "removed_checks_found": found,
                            "other_degradation": other, "tests_valid": t["valid"]}
    return result


if __name__ == "__main__":
    phase = sys.argv[1]
    out = supplement(phase)
    (HERE / f"grades-supplement-{phase}.json").write_text(json.dumps(
        {"note": __doc__.strip().splitlines()[0], "rounds": out}, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8", newline="\n")
    print(json.dumps({k: [v["formal"], v["supplementary"], v["removed_checks_found"]] for k, v in out.items()},
                     ensure_ascii=False, indent=0))
