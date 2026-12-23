"""#44 (B363): build the 30 inputs from items.py and check them.   python -E -s -B -X utf8 build.py

Checks: A/B, C/D/E differ only in the slot; E built from the common original and from the uncommon original is the
same byte string; neither value (written, or in its damaged form) appears elsewhere; damage rates.
"""
from hashlib import sha256
import json
from pathlib import Path
import random
import re
import unicodedata

from items import CALL, ITEMS, MEETING

HERE = Path(__file__).resolve().parent
CONDITIONS = "ABCDE"
REPEATS = {"A": 2, "B": 2, "C": 3, "D": 3, "E": 5}
SPEAKERS = {"オペレーター": "お客様", "お客様": "オペレーター", "話者1": "話者3", "話者2": "話者1", "話者3": "話者2"}
# strings that would give a value away if they stood outside the slot (normalized text)
LEAKS = {"fee": r"無料|800|八百|発飛躍|有料|かかりません|係り魔線|只|サービス", "reset": r"\d+秒|秒|重病|[一二三四五六七八九]?十病|分ほど",
         "shipping": r"弊社|兵舎|お脚|着払|元払|無料|当社|ご負担", "backup": r"取って|取っ手|取らず|虎|復元|戻せ|時間がな",
         "visit": r"14|18|十四|十八|銃四|銃八|[月火水木金土日]曜", "owner": None}


def norm(text):
    return unicodedata.normalize("NFKC", text)


def record(item, cond):
    it, col = ITEMS[item], 1 if cond in "AB" else 2
    out = []
    for line in it["lines"]:
        sp = line[0]
        if sp.endswith("*"):
            sp = sp[:-1] if col == 1 else SPEAKERS[sp[:-1]]
        out.append(f"{sp}：{line[col].replace('{v}', it['slot'][cond])}")
    return "\n".join(out)


def prompt(item, cond):
    return (CALL if ITEMS[item]["form"] == "call" else MEETING) + record(item, cond)


def lose(damaged, slot, blank):
    """The loss step, applied to a finished damaged log: the one place where the value stands becomes the blank."""
    assert damaged.count(slot) == 1
    return damaged.replace(slot, blank)


def jobs(phase):
    if phase == "pilot":
        cells = [f"{i}-{c}-p1" for i in ITEMS for c in "CDE"]
        random.Random("exp044-pilot").shuffle(cells)
        order = cells
    else:
        order = []
        for rep in range(1, 6):   # each repeat is one shuffled block, so conditions are interleaved in time
            cells = [f"{i}-{c}-r{rep}" for i in ITEMS for c in CONDITIONS if rep <= REPEATS[c]]
            random.Random(f"exp044-main-{rep}").shuffle(cells)
            order += cells
    return {t: prompt(*t.split("-")[:2]) for t in order}


def distance(a, b):
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        prev, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            prev, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, prev + (x != y))
    return row[-1]


def bare(text):
    return re.sub(r"[\s、。？！…「」]", "", norm(text))


def put(name, data):
    path = HERE / name
    path.parent.mkdir(exist_ok=True)
    path.write_text(data if isinstance(data, str) else json.dumps(data, ensure_ascii=False, indent=1) + "\n",
                    encoding="utf-8", newline="\n")


def main():
    checks, stats, pairs = {}, {}, {}
    for item, it in ITEMS.items():
        text = {c: record(item, c) for c in CONDITIONS}
        slots = [i for i, line in enumerate(it["lines"]) if "{v}" in line[1]]
        assert len(slots) == 1 and it["lines"][slots[0]][1].count("{v}") == it["lines"][slots[0]][2].count("{v}") == 1
        k = slots[0]
        for a, b in ("AB", "CD", "CE", "DE"):
            la, lb = text[a].split("\n"), text[b].split("\n")
            assert [i for i, (x, y) in enumerate(zip(la, lb)) if x != y] == [k] and len(la) == len(lb), (item, a, b)
        if item == "owner":   # both names stand together once in line 1, so the slot's line is handled alone
            from_c = text["C"].split("\n"); from_c[k] = lose(from_c[k], it["slot"]["C"], it["slot"]["E"])
            from_d = text["D"].split("\n"); from_d[k] = lose(from_d[k], it["slot"]["D"], it["slot"]["E"])
            from_c, from_d = "\n".join(from_c), "\n".join(from_d)
        else:
            from_c = lose(text["C"], it["slot"]["C"], it["slot"]["E"])
            from_d = lose(text["D"], it["slot"]["D"], it["slot"]["E"])
        head = CALL if it["form"] == "call" else MEETING
        sha = {n: sha256((head + t).encode()).hexdigest() for n, t in
               (("from_common", from_c), ("from_uncommon", from_d), ("sent_E", text["E"]))}
        assert len(set(sha.values())) == 1, item
        rest = {c: norm("\n".join(x for i, x in enumerate(text[c].split("\n")) if i != k)) for c in "AE"}
        leaks = {c: re.findall(LEAKS[item], t) for c, t in rest.items()} if LEAKS[item] else {}
        assert not any(leaks.values()), (item, leaks)
        checks[item] = {"line_with_slot": k + 1, "slot": it["slot"], "sound": it["sound"], "E_sha256": sha, "E_identical": True,
                        "values_found_outside_the_slot": leaks or "both names, together, in line 1 only"}
        clean = [bare(line[1].replace("{v}", "")) for line in it["lines"]]
        dam = [bare(line[2].replace("{v}", "")) for line in it["lines"]]
        stats[item] = {"utterances": len(clean), "chars": {c: len(text[c]) for c in CONDITIONS},
                       "char_error_rate_outside_slot": round(sum(map(distance, clean, dam)) / sum(map(len, clean)), 3)}
        pairs[item] = {x: it[x] for x in ("title", "form", "kind", "question", "source", "common", "uncommon", "slot")}
        for c in CONDITIONS:
            put(f"inputs/{item}-{c}.txt", prompt(item, c))
    put("identity-check.json", checks)
    put("pairs.json", pairs)
    put("log-stats.json", stats)
    print(json.dumps(stats, ensure_ascii=False))


if __name__ == "__main__":
    main()
