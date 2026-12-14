"""Reference labels for repeated outcomes and frozen replay policy."""

from statistics import median


def advantage(direct, split, floor):
    gap = max(floor, min(direct, split) * 0.10)
    if split - direct >= gap:
        return "DIRECT"
    if direct - split >= gap:
        return "DECOMPOSE"
    return None


def route_reference(direct, split, planned):
    if len(direct) != planned or len(split) != planned:
        return "missing", None
    d = sum(row["formal"] for row in direct)
    s = sum(row["formal"] for row in split)
    if (d, s) == (0, planned):
        return "decomposition_needed", "DECOMPOSE"
    if (d, s) == (planned, 0):
        return "direct_sufficient", "DIRECT"
    if d == s == 0:
        return "both_below", None
    if d != planned or s != planned:
        return "unstable", None
    cost = advantage(median(row["usd"] for row in direct), median(row["usd"] for row in split), 0.0001)
    seconds = advantage(median(row["seconds"] for row in direct), median(row["seconds"] for row in split), 5.0)
    if cost and seconds and cost != seconds:
        return "cost_time_tradeoff", None
    label = cost or seconds
    if label == "DIRECT":
        return "direct_sufficient", label
    if label == "DECOMPOSE":
        return "decomposition_advantage", label
    return "tied", None


def failure_replay(direct_gate):
    return {"PASS": ("direct",), "FAIL": ("direct", "split"), "UNKNOWN": ("direct", None)}[direct_gate]
