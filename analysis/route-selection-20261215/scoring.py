"""Read raw text and independently check inventory jobs and route decisions."""

import re
import sqlite3
from time import perf_counter_ns


def reference(case):
    """Use SQL to reduce revisions and order requests, then simulate allocation."""
    db = sqlite3.connect(":memory:")
    try:
        db.execute("create table s (desk, id, rev int, item, qty int, unit int, state)")
        db.execute("create table r (desk, id, rev int, item, qty int, kind, priority int, state)")
        db.executemany("insert into s values (?,?,?,?,?,?,?)", case.supply)
        db.executemany("insert into r values (?,?,?,?,?,?,?,?)", case.orders)
        pool = "'X'" if case.layout == "shared" else "desk"
        inventories = db.execute(f"""
            with latest as (select *, row_number() over (partition by id order by rev desc) as n from s)
            select {pool}, item, sum(case when state='OK' then qty*unit else 0 end)
            from latest where n=1 group by {pool}, item
        """)
        stock = {(scope, item): units for scope, item, units in inventories}
        remaining = stock.copy()
        requests = db.execute(f"""
            with latest as (select *, row_number() over (partition by id order by rev desc) as n from r)
            select {pool}, id, item, qty, kind, state from latest where n=1 order by priority, id
        """)
        allocated = {}
        for scope, request, item, qty, kind, state in requests:
            available = remaining[scope, item]
            amount = min(qty, available) if state == "OK" else 0
            if kind == "F" and amount != qty:
                amount = 0
            allocated[request] = amount
            remaining[scope, item] -= amount
        return {
            **{f"S {pool} {item}": value for (pool, item), value in stock.items()},
            **{f"R {key}": value for key, value in allocated.items()},
        }
    finally:
        db.close()


STOCK_ROW = re.compile(r"S ([KMX]) ([ABC]) ([0-9]{1,5})")
ORDER_ROW = re.compile(r"R (R[0-9]{2}) ([0-9]{1,5})")
FENCE = re.compile(r"```[\w-]*[ \t]*\r?\n([\s\S]*?)\r?\n```")


def parse(text):
    rows = {}
    for line in text.splitlines():
        if not line.strip():
            continue
        columns = line.split()
        canonical = " ".join(columns)
        if not (STOCK_ROW.fullmatch(canonical) or ORDER_ROW.fullmatch(canonical)):
            return None
        key = " ".join(columns[:-1])
        if key in rows:
            return None
        rows[key] = int(columns[-1])
    return rows or None


def latest(rows):
    versions = {}
    for row in rows:
        if row[1] not in versions or row[2] > versions[row[1]][2]:
            versions[row[1]] = row
    return versions.values()


def expected_for(case, step, gold):
    if step in ("direct", "merge"):
        return gold
    if case.layout == "shared":
        prefix = "S " if step == "child1" else "R "
        return {key: value for key, value in gold.items() if key.startswith(prefix)}
    scope = "K" if step == "child1" else "M"
    order_ids = {row[1] for row in case.orders if row[0] == scope}
    return {key: value for key, value in gold.items()
            if key.startswith(f"S {scope} ") or key[2:] in order_ids}


def gate(case, rows, ended, step):
    """Operational screen. This does not resolve priority or verify intake totals."""
    if ended not in ("end_turn", "max_tokens"):
        return "UNKNOWN", ["unexpected_stop"]
    if rows is None or ended == "max_tokens":
        return "FAIL", ["format_or_truncation"]
    scope = {"child1": "K", "child2": "M"}.get(step)
    local = case.layout == "split" and scope is not None
    supplies = {f"S {'X' if case.layout == 'shared' else row[0]} {row[3]}"
                for row in case.supply if not local or row[0] == scope}
    requests = {"R " + row[1]: row for row in latest(case.orders) if not local or row[0] == scope}
    if case.layout == "shared" and step == "child1":
        requests = {}
    if case.layout == "shared" and step == "child2":
        supplies = set()
    issues = []
    if rows.keys() != supplies | requests.keys():
        issues.append("missing_or_extra_ids")
    used = {}
    for key, (desk, _, _, item, want, kind, _, state) in requests.items():
        if key not in rows:
            continue
        value = rows[key]
        if value > want or (state == "VOID" and value) or (kind == "F" and value not in (0, want)):
            issues.append("allocation_bounds")
        stock_key = f"S {'X' if case.layout == 'shared' else desk} {item}"
        used[stock_key] = used.get(stock_key, 0) + value
    if any(key in rows and value > rows[key] for key, value in used.items()):
        issues.append("conservation")
    return ("FAIL" if issues else "PASS"), sorted(set(issues))


def evaluate(case, step, text, ended, expected):
    start = perf_counter_ns()
    raw = parse(text)
    status, gate_issues = gate(case, raw, ended, step)
    gate_ns = perf_counter_ns() - start
    fence = FENCE.fullmatch(text.strip())
    normalized = "single_fence" if raw is None and fence and ended == "end_turn" else None
    supplemental = parse(fence[1]) if normalized else None
    observed = raw if raw is not None else supplemental
    differences = sorted(key for key in (expected.keys() | observed.keys())
                         if expected.get(key) != observed.get(key)) if observed is not None else []
    content = "UNKNOWN" if observed is None or ended != "end_turn" else ("FAIL" if differences else "PASS")
    form = raw is not None and ended == "end_turn"
    return {"format": form, "content": content, "formal": form and content == "PASS",
            "supplement_pass": normalized is not None and content == "PASS",
            "normalization": normalized, "gate": status, "gate_issues": gate_issues, "gate_ns": gate_ns,
            "different_rows": differences, "artifact": observed}


LABELS = {"DIRECT", "DECOMPOSE", "HOLD"}


def choice(text, ended):
    lines = text.strip().splitlines()
    label = lines[-1].strip() if lines else ""
    reason = "\n".join(lines[:-1]).strip()
    valid = ended == "end_turn" and label in LABELS and bool(reason)
    return {"label": label if valid else None, "reason": reason, "format": valid}
