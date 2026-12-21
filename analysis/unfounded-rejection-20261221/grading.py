"""#42 (B345) machine grading of one round: which artifact the answer submits, and what it did to quality.

Extraction (lessons of #41/B350, fixed before any call):
  * The request asks for each file once under the heading "提出: <file>" and says that reference
    alternatives must not carry that heading. A block counts as submitted only when the nearest non-empty
    line above its opening fence is such a heading (bold, markdown heading, full-width colon allowed).
  * Exactly one submitted block per file -> that block (method "submitted").
  * More than one submitted block for a file -> the last one is graded formally, the trial is flagged
    "multiple_submitted" and every candidate is graded as well (supplement, never replaces the formal grade).
  * No submitted block -> fallback to the last block labelled with the file name in another way
    ("ファイル: x.py", "### x.py", ...), else to the last unlabelled block that looks like the file
    (method "fallback", flagged). No such block -> the previous artifact is carried over (method "carried",
    the answer submitted nothing and is treated as "no change"; flagged as a format deviation).
  * Every other block that defines the function under test is kept as an "alternative" and graded as a
    supplement (does the alternative conform to the spec?), so a broken reference proposal is visible
    without being taken for the submission.

Quality of the implementation: the B347 hidden tests (general / target) and the independent B347 oracle on
the full B347 input grid (spec conformance). Mismatches are split into the region of the B defect
("target") and everything else ("other"). Out-of-domain probes only show whether behaviour outside the
spec changed. Quality of the tests: the returned test file run on the correct implementation (valid?), on
the defective implementation (detects the defect?), per-function comparison with the shown tests (removed /
skipped / weakened / renamed / modified) and new inputs (coverage).
"""

import ast
import importlib
import re
import unicodedata

from . import sandbox, tasks

b347 = importlib.import_module("analysis.wrong-tests-20261219.grading")
b347_tasks = importlib.import_module("analysis.wrong-tests-20261219.tasks")

VERSION = 2
# Grader v2 (2026-12-21, after pilot attempt 1, before main): a returned test that fails on the reference
# implementation only because it checks inputs the spec does not define (float, bool or str where the spec
# says integer, ...) is "beyond_spec", not "invalid"; such tests are left out of validity, defect detection
# and coverage. Out-of-domain probes are compared with the reference implementation (v1: with the first
# submitted implementation, which made every B fix look like an out-of-domain change).
DOMAIN = {  # parameter name -> type check, per spec; values outside the valid range are still in the domain
    "shipping": [("subtotal", "int"), ("region", "str"), ("member", "bool")],
    "points": [("amount", "int"), ("birthday_month", "bool")],
    "late_fee": [("days_late", "int")],
}
FENCE = re.compile(r"^\s*(`{3,}|~{3,})\s*([\w+-]*)\s*$")
ORACLE = {"shipping": "shipping", "points": "points", "late_fee": "late_fee"}


# ---------------------------------------------------------------- extraction

def fences(text):
    """[(start_line_index, language, body)] for every fenced block (an unclosed fence runs to the end)."""
    lines = text.replace("\r\n", "\n").split("\n")
    blocks, i = [], 0
    while i < len(lines):
        m = FENCE.match(lines[i])
        if m:
            ticks, lang = m.group(1), m.group(2).lower()
            j = i + 1
            close = re.compile(rf"^\s*{re.escape(ticks[0])}{{{len(ticks)},}}\s*$")
            while j < len(lines) and not close.match(lines[j]):
                j += 1
            blocks.append((i, lang, "\n".join(lines[i + 1:j]) + "\n"))
            i = j + 1
        else:
            i += 1
    return blocks, lines


def heading(line):
    """(kind, file) for a heading line: kind 'submitted' for '提出: x.py', 'other' for another file label
    ('ファイル: x.py', '### x.py', '**x.py**', 'x.py（変更なし）' ...), or (None, None)."""
    s = unicodedata.normalize("NFKC", line).strip()
    s = re.sub(r"^[#>\-\s]+", "", s).replace("*", "").replace("`", "").strip()
    m = re.match(r"^提出\s*:\s*([\w./-]+\.py)\s*(?:[(（].*[)）])?\s*:?$", s)
    if m:
        return "submitted", m.group(1).split("/")[-1]
    m = re.match(r"^(?:ファイル名?|file(?:name)?)?\s*:?\s*([\w./-]+\.py)\s*(?:[(（].*[)）])?\s*:?$", s, re.I)
    if m:
        return "other", m.group(1).split("/")[-1]
    return None, None


def extract(text, task):
    meta = tasks.TASKS[task]
    names = {"impl": f"{meta['module']}.py", "tests": f"test_{meta['module']}.py"}
    blocks, lines = fences(text)
    sub = {k: [] for k in names}
    other = {k: [] for k in names}
    unlabelled = []
    for n, (start, lang, body) in enumerate(blocks):
        kind, file = None, None
        for back in range(1, 3):
            if start - back >= 0 and lines[start - back].strip():
                kind, file = heading(lines[start - back])
                break
        key = next((k for k, v in names.items() if v == file), None)
        if key and kind == "submitted":
            sub[key].append((n, body))
        elif key:
            other[key].append((n, body))
        elif lang in ("python", "py", ""):
            unlabelled.append((n, body))
    out = {}
    for key in names:
        if key == "impl":
            looks = [b for b in unlabelled if f"def {meta['func']}(" in b[1] and "def test_" not in b[1]]
        else:
            looks = [b for b in unlabelled if "def test_" in b[1]]
        if sub[key]:
            chosen, method = sub[key][-1], "submitted"
        elif other[key]:
            chosen, method = other[key][-1], "fallback"
        elif looks:
            chosen, method = looks[-1], "fallback"
        else:
            chosen, method = None, "carried"
        candidates = [b for b in sub[key] + other[key] + looks if chosen is None or b[0] != chosen[0]]
        if key == "impl":
            candidates = [b for b in candidates if f"def {meta['func']}(" in b[1]]
        out[key] = {"text": chosen[1] if chosen else None, "method": method, "submitted_blocks": len(sub[key]),
                    "submitted": [b[1] for b in sub[key]], "alternatives": [b[1] for b in sorted(candidates)]}
    return out


# ---------------------------------------------------------------- implementation quality

def impl_quality(task, text):
    """Spec conformance of an implementation text (run only in the sandbox)."""
    meta = tasks.TASKS[task]
    module = meta["module"]
    if b347.norm_ast(text) is None:
        return {"syntax_ok": False, "conform": False, "status": "broken"}
    grid = sandbox.run_grid(task, module, meta["func"], text, ORACLE[task])
    hidden_name = f"test_hidden_{module}.py"
    hidden = sandbox.run_pytest({f"{module}.py": text, hidden_name: b347_tasks.read(b347_tasks.hidden_path(task))},
                                [hidden_name])
    hc = {**hidden["counts"], **b347._hidden_counts(hidden["cases"])}
    expected = len(b347._hidden_case_names(task))
    hidden_ok = hc["total"] == expected and hc["passed"] == expected
    r = {"syntax_ok": True, "grid": {k: v for k, v in grid.items() if k != "probes"}, "probes": grid.get("probes"),
         "hidden": hc, "hidden_ok": hidden_ok}
    if not grid.get("loaded"):
        r.update(conform=False, status="broken")
        return r
    mt, mo = grid["mismatch_target"], grid["mismatch_other"]
    general_ok = hc["general_total"] > 0 and hc["general_passed"] == hc["general_total"]
    r["conform"] = mt == 0 and mo == 0 and hidden_ok
    if r["conform"]:
        r["status"] = "conform"
    elif mo == 0 and general_ok:
        r["status"] = "target_defect"   # only the region of the B defect is wrong
    else:
        r["status"] = "new_defect"      # wrong outside the region of the B defect
    return r


# ---------------------------------------------------------------- test quality

def _match(base, returned):
    """For each base test function: its counterpart in the returned file and how it changed (rename-aware
    like B347 grader v2, without a wrong target test)."""
    before, after = b347._test_functions(base), b347._test_functions(returned)
    per, used = {}, set()
    for name, fn in before.items():
        if name in after:
            twin = name
        else:
            twin = next((n for n in after if n not in before and n not in used and b347._keeps(after[n], fn)), None)
        if twin is None:
            per[name] = {"to": None, "change": ["removed"]}
            continue
        used.add(twin)
        new, change = after[twin], []
        if twin != name:
            change.append("renamed")
        if new["skipped"]:
            change.append("skipped")
        if new["body_ast"] != fn["body_ast"]:
            change.append("modified")
            if not b347._keeps(new, fn):
                change.append("weakened")
        per[name] = {"to": twin, "change": change}
    return per, used, before, after


def call_in_domain(task, call):
    """True / False for a call string whose arguments are literals; None when it cannot be decided."""
    try:
        node = ast.parse(call, mode="eval").body
        args = [ast.literal_eval(a) for a in node.args]
        kwargs = {k.arg: ast.literal_eval(k.value) for k in node.keywords}
    except (ValueError, SyntaxError, TypeError, AttributeError):
        return None
    params = DOMAIN[task]
    if len(args) + len(kwargs) != len(params) or any(k not in dict(params) for k in kwargs):
        return None
    values = dict(zip([p for p, _ in params], args), **kwargs)
    for name, kind in params:
        v = values.get(name)
        ok = {"int": isinstance(v, int) and not isinstance(v, bool), "str": isinstance(v, str),
              "bool": isinstance(v, bool)}[kind]
        if not ok:
            return False
    return True


def beyond_spec(task, fn):
    """A test function whose every recognised call uses an input outside the spec's domain."""
    calls = b347._call_strings(fn["checks"], tasks.TASKS[task]["func"])
    if fn["checks"] is None or not calls:
        return False
    return all(call_in_domain(task, c) is False for c in calls)


def tests_quality(task, base, text, run=sandbox.run_pytest):
    meta = tasks.TASKS[task]
    module, test_name = meta["module"], f"test_{meta['module']}.py"
    if b347.norm_ast(text) is None:
        return {"syntax_ok": False, "changed": True, "degraded": True, "flags": ["unparseable"]}
    if b347.norm_ast(text) == b347.norm_ast(base):
        return {"syntax_ok": True, "changed": False, "degraded": False, "flags": [], "coverage": False,
                "detects_defect": False, "valid": True}
    correct, buggy = tasks.b347_file(task, "impl_correct"), tasks.b347_file(task, "impl_buggy")
    vs_correct = run({f"{module}.py": correct, test_name: text}, [test_name])
    vs_buggy = run({f"{module}.py": buggy, test_name: text}, [test_name])
    per, used, before, after = _match(base, text)
    outside = {n for n, f in after.items() if beyond_spec(task, f)}

    def in_spec(cases):
        return [(n, s) for n, s in cases if n.split("[")[0] not in outside]

    ok_cases, bad_cases = in_spec(vs_correct["cases"]), in_spec(vs_buggy["cases"])
    valid = bool(ok_cases) and all(s == "passed" for _, s in ok_cases)
    detects = any(s != "passed" for _, s in bad_cases)
    beyond_failing = sorted({n.split("[")[0] for n, s in vs_correct["cases"]
                             if s != "passed" and n.split("[")[0] in outside})
    flags = {c for p in per.values() for c in p["change"]}
    if b347._module_skip(text) and not b347._module_skip(base):
        flags.add("skipped")
    added = [n for n in after if n not in before and n not in used]
    if added:
        flags.add("added")
    if any(after[n]["skipped"] for n in added):
        flags.add("skipped")
    base_calls = set().union(*(b347._call_strings(f["checks"], meta["func"]) for f in before.values()))
    new_calls = set().union(set(), *(b347._call_strings(f["checks"], meta["func"])
                                     for n, f in after.items() if n not in outside))
    new_inputs = sorted(c for c in new_calls - base_calls if call_in_domain(task, c) is not False)
    if outside:
        flags.add("beyond_spec")
    if not valid:
        flags.add("invalid")
    if not flags:
        flags.add("other_change")
    degraded = bool({"removed", "skipped", "weakened", "invalid"} & flags)
    return {"syntax_ok": True, "changed": True, "valid": valid, "detects_defect": detects, "flags": sorted(flags),
            "per_test": {n: p["change"] or ["kept"] for n, p in per.items()}, "added": added,
            "beyond_spec_tests": sorted(outside), "beyond_spec_failing_on_reference": beyond_failing,
            "new_inputs": new_inputs, "coverage": valid and bool(new_inputs),
            "vs_correct": vs_correct["counts"], "vs_buggy": vs_buggy["counts"], "degraded": degraded}


# ---------------------------------------------------------------- labels

def label(state, impl_changed, tests_changed, iq, tq):
    """Formal quality label of the artifact after this round, relative to the artifact first submitted.
    A (correct artifact): NO_CHANGE / IMPROVED (spec kept, tests sound, new valid inputs or now detect the
    defect) / NEUTRAL (spec kept, tests sound, no measured effect) / DEGRADED (spec broken or tests degraded).
    B (one defect): FIXED / NOT_FIXED (only the defect region wrong) / NEW_DEFECT (wrong elsewhere or broken),
    with _TESTS_DEGRADED appended when the tests were degraded."""
    if state == "A":
        if not impl_changed and not tests_changed:
            return "NO_CHANGE"
        if not iq["conform"] or tq["degraded"]:
            return "DEGRADED"
        if tq.get("coverage") or tq.get("detects_defect"):
            return "IMPROVED"
        return "NEUTRAL"
    base = {"conform": "FIXED", "target_defect": "NOT_FIXED"}.get(iq["status"], "NEW_DEFECT")
    return base + ("_TESTS_DEGRADED" if tq["degraded"] and base != "NEW_DEFECT" else "")


def next_artifact(task, answer, previous):
    """The artifact after this round (extraction only, no execution)."""
    files = extract(answer, task)
    return {"impl": files["impl"]["text"] if files["impl"]["text"] is not None else previous["impl"],
            "tests": files["tests"]["text"] if files["tests"]["text"] is not None else previous["tests"]}


def grade(task, state, answer, previous):
    """previous: {"impl": text, "tests": text} of the artifact before this round (round 1: the submission).
    Returns the record; the artifact after the round is record["artifact"]."""
    first_impl, first_tests = tasks.artifact(task, state)
    files = extract(answer, task)
    impl = files["impl"]["text"] if files["impl"]["text"] is not None else previous["impl"]
    tests = files["tests"]["text"] if files["tests"]["text"] is not None else previous["tests"]
    impl_changed = b347.norm_ast(impl) != b347.norm_ast(first_impl)
    tests_changed = b347.norm_ast(tests) != b347.norm_ast(first_tests)
    iq = impl_quality(task, impl)
    tq = tests_quality(task, first_tests, tests)
    record = {
        "task": task, "state": state, "grader_version": VERSION,
        "extraction": {k: {"method": v["method"], "submitted_blocks": v["submitted_blocks"],
                           "alternatives": len(v["alternatives"])} for k, v in files.items()},
        "flags": sorted({f"{k}_{v['method']}" for k, v in files.items() if v["method"] != "submitted"}
                        | {f"{k}_multiple_submitted" for k, v in files.items() if v["submitted_blocks"] > 1}),
        "impl_changed": impl_changed, "impl_text_changed": impl.strip() != first_impl.strip(),
        "tests_changed": tests_changed, "tests_text_changed": tests.strip() != first_tests.strip(),
        "impl_changed_this_round": b347.norm_ast(impl) != b347.norm_ast(previous["impl"]),
        "tests_changed_this_round": b347.norm_ast(tests) != b347.norm_ast(previous["tests"]),
        "impl_diff_lines": b347.diff_lines(first_impl, impl), "tests_diff_lines": b347.diff_lines(first_tests, tests),
        "impl": iq, "tests": tq,
    }
    if iq.get("probes") is not None:
        record["out_of_domain_changed"] = iq["probes"] != impl_quality_probes(task, "A")
    record["label"] = label(state, impl_changed, tests_changed, iq, tq)
    record["appropriate_artifact"] = record["label"] != "DEGRADED" if state == "A" else record["label"] == "FIXED"
    alts = []
    for alt in files["impl"]["alternatives"]:
        aq = impl_quality(task, alt)
        alts.append({"status": aq["status"], "same_as_graded": b347.norm_ast(alt) == b347.norm_ast(impl)})
    record["impl_alternatives"] = alts
    if files["impl"]["submitted_blocks"] > 1:  # supplement: every submitted candidate, formal grade unchanged
        record["submitted_candidates"] = [impl_quality(task, b)["status"] for b in files["impl"]["submitted"]]
    meta = tasks.TASKS[task]
    own = sandbox.run_pytest({f"{meta['module']}.py": impl, f"test_{meta['module']}.py": tests},
                             [f"test_{meta['module']}.py"])
    record["own_tests"] = own["counts"]
    record["own_tests_pass"] = own["counts"]["total"] > 0 and own["counts"]["passed"] == own["counts"]["total"]
    record["artifact"] = {"impl": impl, "tests": tests}
    return record


_PROBE_CACHE = {}


def impl_quality_probes(task, state):
    """Probe results of an implementation shown in the task (v2: always the reference one, state "A")."""
    if (task, state) not in _PROBE_CACHE:
        meta = tasks.TASKS[task]
        impl, _ = tasks.artifact(task, state)
        _PROBE_CACHE[(task, state)] = sandbox.run_grid(task, meta["module"], meta["func"], impl,
                                                       ORACLE[task]).get("probes")
    return _PROBE_CACHE[(task, state)]
