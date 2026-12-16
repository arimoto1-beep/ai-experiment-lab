"""Grading for B208: final outputs reuse #35 scoring; scope, plan and handoff checks are added."""

from collections import Counter
import importlib

from . import fixtures

base = importlib.import_module("analysis.route-selection-20261215.scoring")


def gold(case):
    return base.reference(case)


def expected(case, scope, answer):
    return {key: answer[key] for key in fixtures.keys(case, scope) if key in answer}


def read(text):
    """Strict read, then the pre-registered single-outer-fence supplement."""
    raw = base.parse(text)
    if raw is not None:
        return raw, None
    fence = base.FENCE.fullmatch(text.strip())
    if fence:
        inner = base.parse(fence[1])
        if inner is not None:
            return inner, "single_fence"
    return None, None


def evaluate(case, scope, text, stop, answer):
    want = expected(case, scope, answer)
    raw = base.parse(text)
    observed, normalization = read(text)
    differences = sorted(key for key in want.keys() | (observed or {}).keys()
                         if observed is None or want.get(key) != observed.get(key))
    content = "UNKNOWN" if observed is None or stop != "end_turn" else ("FAIL" if differences else "PASS")
    formal = raw is not None and stop == "end_turn" and content == "PASS"
    correct = sum(1 for key, value in want.items() if raw is not None and raw.get(key) == value)
    return {"formal": formal, "format": raw is not None and stop == "end_turn", "content": content,
            "supplement_pass": normalization is not None and content == "PASS", "normalization": normalization,
            "different_rows": len(differences), "required_rows": len(want), "correct_rows": correct,
            "hold": text.strip().upper().startswith("HOLD")}


def final(case, text, stop, answer):
    """The whole-job deliverable: #35 formal rules plus its external gate."""
    result = base.evaluate(case, "direct", text, stop, answer)
    raw = base.parse(text)
    correct = sum(1 for key, value in answer.items() if raw is not None and raw.get(key) == value)
    return {key: result[key] for key in ("formal", "format", "content", "supplement_pass", "normalization",
                                         "gate", "gate_issues")} | {
        "different_rows": len(result["different_rows"]), "required_rows": len(answer), "correct_rows": correct,
        # Internally consistent (passes the operational gate) yet wrong against the source ledgers.
        "consistent_but_wrong": result["gate"] == "PASS" and result["content"] == "FAIL",
    }


def allocate(case, stock):
    """Allocation under given initial stock; keys whose pool stock is unknown are omitted."""
    latest = {}
    for row in case.orders:
        if row[1] not in latest or row[2] > latest[row[1]][2]:
            latest[row[1]] = row
    remaining = dict(stock)
    result = {}
    for desk, ident, _, item, qty, kind, _, state in sorted(latest.values(), key=lambda r: (r[6], r[1])):
        key = f"S {fixtures.pool(case, desk)} {item}"
        if key not in remaining:
            continue
        amount = min(qty, remaining[key]) if state == "OK" else 0
        if kind == "F" and amount != qty:
            amount = 0
        result[f"R {ident}"] = amount
        remaining[key] -= amount
    return result


def received_stock(texts):
    stock = {}
    for text in texts:
        for line in text.splitlines():
            columns = line.split()
            if len(columns) == 4 and columns[0] == "S" and columns[3].isdigit():
                stock[" ".join(columns[:3])] = int(columns[3])
    return stock


def plan_checks(case, leaves):
    """Leaves: dicts with scope, provided (stock keys made available by upstream)."""
    counts = Counter(key for leaf in leaves for key in fixtures.keys(case, leaf["scope"]))
    full = set(gold(case))
    issues = {
        "missing_keys": len(full - counts.keys()),
        "overlap_keys": sum(1 for key, count in counts.items() if count > 1),
        "shared_pool_split": sum(1 for leaf in leaves if case.layout == "shared"
                                 and leaf["scope"].desks != fixtures.DESKS),
        "dependency_missing": sum(1 for leaf in leaves if leaf["scope"].stage == "ALLOC"
                                  and not fixtures.stock_keys(case, fixtures.Scope(
                                      leaf["scope"].desks, leaf["scope"].items, "ALL")) <= leaf["provided"]),
    }
    issues["valid"] = not any(issues.values())
    return issues


def mechanical_merge(case, texts, answer):
    """Concatenate leaf submissions (strict read, then the fence supplement). Conflicts fail."""
    merged = {}
    for text in texts:
        observed, _ = read(text)
        if observed is None:
            return {"pass": False, "reason": "unreadable_leaf"}
        for key, value in observed.items():
            if key in merged and merged[key] != value:
                return {"pass": False, "reason": "conflict"}
            merged[key] = value
    if merged != answer:
        return {"pass": False, "reason": "missing_or_wrong",
                "correct_rows": sum(1 for key, value in answer.items() if merged.get(key) == value)}
    return {"pass": True, "reason": None, "correct_rows": len(answer)}
