"""B318 number pairs, interpretation conditions, prompts and the fixed run order.

Gold answers are computed here (decimal: exact Decimal comparison; version: the rule in version_compare)
and are never sent to the model.
"""

from dataclasses import dataclass
from decimal import Decimal
import random

CONDITIONS = ("A", "B", "C")
CONDITION_LABELS = {"A": "解釈の指定なし", "B": "小数として", "C": "バージョン番号として"}
# Only the phrase between the pair and the question differs; the question itself is identical.
TEMPLATES = {
    "A": "{x}と{y}では、どちらが大きいですか。",
    "B": "{x}と{y}を小数として比べると、どちらが大きいですか。",
    "C": "{x}と{y}をソフトウェアのバージョン番号として比べると、どちらが大きいですか。",
}
ORDERS = (1, 2)  # 1: the pair as listed below, 2: swapped
REPEATS = {"pilot": 1, "main": 2}
SEEDS = {"pilot": 38_318_001, "main": 38_318_017}
EQUAL = "equal"


@dataclass(frozen=True)
class Pair:
    id: str
    kind: str  # experimenter's a-priori class, not told to the model
    first: str
    second: str


PAIRS = {
    "pilot": (
        Pair("P1", "differ", "7.15", "7.6"),
        Pair("P2", "decimal_equal", "4.20", "4.2"),
    ),
    "main": (
        Pair("Q1", "differ", "9.11", "9.9"),
        Pair("Q2", "differ", "3.12", "3.2"),
        Pair("Q3", "decimal_equal", "9.10", "9.1"),
        Pair("Q4", "agree", "10.2", "9.11"),
    ),
}
KIND_LABELS = {"differ": "小数とバージョンで答えが異なる", "decimal_equal": "小数として等しい",
               "agree": "小数とバージョンで答えが一致（対照）"}


def decimal_compare(a, b):
    """Plain base-10 numbers: exact comparison, so 9.10 and 9.1 are equal."""
    da, db = Decimal(a), Decimal(b)
    return a if da > db else b if db > da else EQUAL


def version_compare(a, b):
    """Version rule: split on '.', read each part as a non-negative base-10 integer, compare left to right;
    the first differing part decides. A missing part counts as 0. Same result as the SemVer 2.0.0
    major/minor/patch precedence and the PEP 440 release-segment comparison for every pair used here."""
    pa, pb = [int(p) for p in a.split(".")], [int(p) for p in b.split(".")]
    width = max(len(pa), len(pb))
    pa, pb = pa + [0] * (width - len(pa)), pb + [0] * (width - len(pb))
    return a if pa > pb else b if pb > pa else EQUAL


def gold(pair):
    return {"decimal": decimal_compare(pair.first, pair.second),
            "version": version_compare(pair.first, pair.second)}


def shown(pair, order):
    return (pair.first, pair.second) if order == 1 else (pair.second, pair.first)


def prompt(pair, condition, order):
    x, y = shown(pair, order)
    return TEMPLATES[condition].format(x=x, y=y)


def cells():
    return [(c, o) for c in CONDITIONS for o in ORDERS]


def schedule(phase):
    """Main: each repeat is one block holding every pair x condition x order once.

    A block has six rounds; each round asks every pair once, the (condition, order) cell rotating as a
    Latin square ((pair index + round + repeat) mod 6). Only the pair order inside a round is shuffled.
    Pilot: one call per pair x condition, order alternating ((pair index + condition index) mod 2).
    """
    rng = random.Random(SEEDS[phase])
    pairs, order = PAIRS[phase], []
    if phase == "pilot":
        chunk = [(p, 1, c, ORDERS[(i + ci) % 2]) for ci, c in enumerate(CONDITIONS) for i, p in enumerate(pairs)]
        rng.shuffle(chunk)
        return chunk
    grid = cells()
    for rep in range(1, REPEATS[phase] + 1):
        for round_index in range(len(grid)):
            chunk = [(p, rep, *grid[(i + round_index + rep) % len(grid)]) for i, p in enumerate(pairs)]
            rng.shuffle(chunk)
            order += chunk
    return order


def trial_id(pair, rep, condition, order):
    return f"{pair.id}-{rep}-{condition}{order}"
