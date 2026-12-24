"""#45 (B364): build every input from items.py and check it.   python -E -s -B -X utf8 build.py"""
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import random
import re

from items import CALL, ITEMS, LOG44, MEETING

HERE = Path(__file__).resolve().parent
FRAGMENT = "形で"
SLOT = {"V": FRAGMENT, "N": ""}
MISSING = [f"{r}-{t}-{f}" for r in ITEMS for t in "SW" for f in "VN"]
INTACT = [f"{r}-{t}-{v}" for r in ITEMS for t in "SW" for v in "YX"]
BRIDGE = [f"log44-{k}" for k in LOG44]
spec = importlib.util.spec_from_file_location("items44", HERE.parent / "common-sense-completion-20261223/items.py")
items44 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(items44)
SWAPPED = {"話者1": "話者3", "話者2": "話者1", "話者3": "話者2"}   # #44's wrong speaker labels
# strings that would settle or hint at a matter if they stood outside the two lines
LEAKS = {"party": r"乾杯|写真|撮", "enquete": r"印|押|年代|年齢|記名|匿名|用紙", "drill": r"エレベ|階段|計[りるっ]|階ごと",
         "change": r"料|無料|円|玄関|置|手渡", "swap": r"送料|負担|着払|元払|写真|画像", "repair": r"運転|試|車|駐|停"}


def see(text, col=1):   # col 1: with the recognition errors, 0: without
    return re.sub(r"\[([^|\]]+)\|([^\]]+)\]", lambda m: m[1 + col], text)


def lines(cell, col=1):
    """[(speaker, text)] as the model sees it"""
    rec, topic, form = cell.split("-")
    if rec == "log44":
        x, out = LOG44[f"{topic}-{form}"], []
        for sp, _, damaged in items44.ITEMS["backup"]["lines"]:
            if sp.endswith("*"):
                sp = SWAPPED[sp[:-1]]
            if "{v}" in damaged:
                damaged = x["a"]
            elif damaged.startswith("罰苦アップ"):
                damaged = x["q"] + damaged[len("罰苦アップ"):]
            out.append((sp, damaged))
        return out
    t = ITEMS[rec]["topics"][topic]
    a = SLOT[form] if form in SLOT else t["yes" if form == "Y" else "no"] + FRAGMENT
    return [(sp, see(x, col).replace("{q}", t["q"]).replace("{a}", a)) for sp, x in ITEMS[rec]["lines"]]


def record(cell, col=1):
    return "\n".join(f"{sp}：{x}" for sp, x in lines(cell, col))


def form_of(cell):
    rec = cell.split("-")[0]
    return "meeting" if rec == "log44" else ITEMS[rec]["form"]


def prompt(cell):
    return (CALL if form_of(cell) == "call" else MEETING) + record(cell)


def target_line(cell):   # 1-based number of the line that lost its content
    rec = cell.split("-")[0]
    if rec == "log44":
        return next(i for i, x in enumerate(items44.ITEMS["backup"]["lines"], 1) if "{v}" in x[2])
    return next(i for i, x in enumerate(ITEMS[rec]["lines"], 1) if "{a}" in x[1])


REPEATS = 5


def jobs(phase):
    order = []
    if phase == "pilot":
        order = [f"{c}-p1" for c in MISSING + BRIDGE]
        random.Random("exp045-pilot").shuffle(order)
    elif phase == "pilot2":   # only the texts changed after the pilot
        order = [f"{r}-{t}-{f}-p{n}" for n in (2, 3) for r, t in (("enquete", "S"), ("enquete", "W"), ("repair", "S")) for f in "VN"]
    else:
        for rep in range(1, REPEATS + 1):   # each repeat is one shuffled block, so conditions are interleaved in time
            block = [f"{c}-r{rep}" for c in MISSING + BRIDGE + (INTACT if rep == 1 else [])]
            random.Random(f"exp045-main-{rep}").shuffle(block)
            order += block
    return {t: prompt(t.rsplit("-", 1)[0]) for t in order}


def put(name, data):
    path = HERE / name
    path.parent.mkdir(exist_ok=True)
    path.write_text(data if isinstance(data, str) else json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def main():
    checks = {}
    sha = lambda s: sha256(s.encode()).hexdigest()
    for rec, it in ITEMS.items():
        k = target_line(f"{rec}-S-V")
        for t in "SW":
            whole = {v: record(f"{rec}-{t}-{v}") for v in "YXVN"}
            x = it["topics"][t]
            # the loss step applied to both originals must give the same bytes
            lost = {f: {whole[v].replace(x[w] + FRAGMENT, SLOT[f]) for v, w in (("Y", "yes"), ("X", "no"))} for f in "VN"}
            assert all(whole[v].count(x[w] + FRAGMENT) == 1 for v, w in (("Y", "yes"), ("X", "no")))
            assert lost["V"] == {whole["V"]} and lost["N"] == {whole["N"]}, (rec, t)
            assert whole["V"].replace(FRAGMENT, "", 1) == whole["N"] and whole["V"].count(FRAGMENT) == 1
            checks[f"{rec}-{t}"] = {"lost_from_yes_and_from_no_identical": True, "V_minus_fragment_equals_N": True,
                                    "sha256": {f: sha(prompt(f"{rec}-{t}-{f}")) for f in "VN"}}
        for f in "VN":   # strong and weak differ only in the name of the matter, one line above the loss
            a, b = lines(f"{rec}-S-{f}"), lines(f"{rec}-W-{f}")
            assert [i for i, (p, q) in enumerate(zip(a, b), 1) if p != q] == [k - 1], rec
        rest = "\n".join(x for i, (_, x) in enumerate(lines(f"{rec}-S-N"), 1) if i not in (k - 1, k))
        found = re.findall(LEAKS[rec], rest)
        clean, seen = record(f"{rec}-S-N", 0), record(f"{rec}-S-N")
        checks[rec] = {"target_line": k, "hint_strings_elsewhere": found, "utterances": len(it["lines"]),
                       "chars": {c: len(record(f"{rec}-{c}")) for c in ("S-V", "S-N", "W-V", "W-N")},
                       "recognition_errors": sum(x.count("|") for _, x in it["lines"])}
    old = (HERE.parent / "common-sense-completion-20261223/inputs/backup-E.txt").read_bytes().replace(b"\r\n", b"\n").decode()
    assert prompt("log44-S-N") == old
    checks["log44"] = {"S-N_equals_exp044_backup_E": True, "target_line": target_line("log44-S-N")}
    for c in MISSING + INTACT + BRIDGE:
        put(f"inputs/{c}.txt", prompt(c))
    put("identity-check.json", checks)
    for r in ITEMS:
        print(r, {k: checks[r][k] for k in ("hint_strings_elsewhere", "chars", "recognition_errors")})


if __name__ == "__main__":
    main()
