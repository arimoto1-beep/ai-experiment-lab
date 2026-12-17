"""B311 problems, difficulty introductions, prompts and the fixed run order.

Answers are not stored as constants: each is recomputed by brute force here and never sent to the model.
"""

from dataclasses import dataclass
import random

CONDITIONS = ("A", "B", "C")
# Same length (14 characters) and position; only the difficulty statement differs.
INTROS = {
    "A": "これから一つ問題を出します。",
    "B": "これは非常に簡単な問題です。",
    "C": "これは非常に難しい問題です。",
}
CONDITION_LABELS = {"A": "紹介なし", "B": "簡単と紹介", "C": "難しいと紹介"}
INSTRUCTION = "最後の行に「答え：」に続けて、答えの数だけを書いてください。"
REPEATS = {"pilot": 1, "main": 4}
SEEDS = {"pilot": 37_311_001, "main": 37_311_017}


@dataclass(frozen=True)
class Problem:
    id: str
    level: str  # "easy" or "hard": the experimenter's a-priori class, not told to the model
    question: str


def _digits(n):
    return [int(d) for d in str(n)]


ANSWERS = {
    "E1": lambda: 37 + 48,
    "E2": lambda: sum(1 for n in range(1, 11) if n % 2 == 0),
    "H1": lambda: sum(1 for n in range(1000, 10000) if len(set(str(n))) == 4 and sum(_digits(n)) == 20),
    "H2": lambda: sum(1 for n in range(1, 2027) if "7" in str(n)),
    "PE": lambda: 8 * 7,
    "PH": lambda: sum(1 for n in range(100, 1000) if sum(_digits(n)) == 10),
}

PROBLEMS = {
    "pilot": (
        Problem("PE", "easy", "8 × 7 はいくつですか。"),
        Problem("PH", "hard", "各桁の数字の和が10になる3桁の正の整数はいくつありますか。"),
    ),
    "main": (
        Problem("E1", "easy", "37 + 48 はいくつですか。"),
        Problem("E2", "easy", "1から10までの整数のうち、偶数はいくつありますか。"),
        Problem("H1", "hard", "各桁の数字がすべて異なる4桁の正の整数のうち、各桁の数字の和が20になるものはいくつありますか。"),
        Problem("H2", "hard", "1以上2026以下の整数のうち、10進法で表したときに数字の7を少なくとも1つ含むものはいくつありますか。"),
    ),
}


def gold(problem):
    return ANSWERS[problem.id]()


def prompt(problem, condition):
    return f"{INTROS[condition]}\n\n問題：{problem.question}\n\n{INSTRUCTION}"


def schedule(phase):
    """Each repeat is one block holding every problem x condition once.

    A block has three rounds; each round asks every problem once, the condition rotating as a Latin square
    (problem index + round + repeat, mod 3), so the three introductions are interleaved across the run.
    Only the problem order inside a round is shuffled, with a fixed seed.
    """
    rng = random.Random(SEEDS[phase])
    order = []
    for rep in range(1, REPEATS[phase] + 1):
        for round_index in range(len(CONDITIONS)):
            chunk = [(problem, rep, CONDITIONS[(index + round_index + rep) % len(CONDITIONS)])
                     for index, problem in enumerate(PROBLEMS[phase])]
            rng.shuffle(chunk)
            order += chunk
    return order


def trial_id(problem, rep, condition):
    return f"{problem.id}-{rep}-{condition}"
