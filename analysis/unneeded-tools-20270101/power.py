"""B410, B412: what the planned numbers of calls can and cannot show. No model calls.   python -I power.py   -> printed (about 10 s)"""
from math import comb
import random


def sign(a, b):
    n = a + b
    return 1.0 if n == 0 else min(1, 2 * sum(comb(n, k) for k in range(max(a, b), n + 1)) / 2**n)


def fisher(a, n, b, m):
    t, total = a + b, comb(n + m, a + b)
    p = lambda x: comb(n, x) * comb(m, t - x) / total
    return sum(p(x) for x in range(max(0, t - m), min(n, t) + 1) if p(x) <= p(a) * (1 + 1e-9))


def power_sign(drop, per, alpha, uneven, runs=8000, noise=0.01):
    """8 domains x per questions; uneven: the drop of a domain is Beta(2 drop, 2 (1 - drop)), a wide spread as in the paper's domains"""
    hit = 0
    for _ in range(runs):
        a = b = 0
        for _ in range(8):
            p = random.betavariate(drop * 2, (1 - drop) * 2) if uneven else drop
            for _ in range(per):
                x, y = random.random() < noise, random.random() < max(p, noise)
                a, b = a + (y and not x), b + (x and not y)
        hit += sign(a, b) <= alpha and a > b
    return round(hit / runs, 2)


def power_fisher(n, p1, p2):
    return round(sum(comb(n, a) * p1**a * (1 - p1)**(n - a) * comb(n, b) * p2**b * (1 - p2)**(n - b)
                     for a in range(n + 1) for b in range(n + 1) if fisher(a, n, b, n) <= .05), 2)


if __name__ == "__main__":
    random.seed(410)
    print("0 losses in n questions: upper end of the two-sided 95% interval, %", {n: round(100 * (1 - .025**(1 / n)), 1) for n in (16, 24, 80)})
    print("losses, none the other way: p", {k: round(sign(k, 0), 4) for k in range(4, 9)})
    for per in (3, 10):
        for alpha in (.05, .05 / 3):
            print(f"B410, {8 * per} questions, alpha {alpha:.4f}: power by drop (even, uneven)", {d: (power_sign(d, per, alpha, False), power_sign(d, per, alpha, True)) for d in (.1, .2, .3, .35, .4)})
    print("needed-tool questions, 16 of 16 against x of 16: p", {x: round(fisher(16, 16, x, 16), 3) for x in range(8, 14)})
    print("B412 and B231, n a condition, 95% against x: power", {n: {x: power_fisher(n, .95, x) for x in (.8, .6, .5, .4, .3)} for n in (8, 16, 24)})
