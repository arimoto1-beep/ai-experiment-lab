"""#50 (B400): keep the records from before and after the changes made to main50.py after the main trial (2026-12-30). No model calls.

main50_frozen.py is main50.py as frozen before the main trial (commit 395d8ba; its sha256 is the one in freeze-main.json).
This script runs it unchanged except for the names of the files it writes (so that nothing of the current results is overwritten),
then compares its output with
  results-main-cfea845.json   results-main.json as committed with the report (cfea845), written by main50.py with the two edits made after the trial
  results-main.json           the current file, written by main50.py after the 2026-12-30 fix (the edit of cfea845 had put "false_done" inside a comment)

    python -E -s -B -X utf8 frozen50.py   -> deviation/frozen-results-main.json, deviation/compare.json
The frozen run's trials CSV and reading lists are compared by sha256 with the current ones and not kept when equal.
"""
import hashlib
import json
from pathlib import Path
import runpy
import sys

HERE = Path(__file__).resolve().parent
OUT = HERE / "deviation"
FROZEN = HERE / "main50_frozen.py"
FROZEN_SHA = json.loads((HERE / "freeze-main.json").read_text(encoding="utf-8"))
NAMES = [("trials-main.csv", "frozen-trials-main.csv"), ("results-main.json", "frozen-results-main.json")]


def sha(path):
    """sha256 of the file with CRLF read as LF: a Windows checkout with core.autocrlf rewrites the line ends, the recorded hashes are of LF files"""
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def frozen_hash():
    def find(x):
        if isinstance(x, dict):
            if "main50.py" in x and isinstance(x["main50.py"], str):
                return x["main50.py"]
            for v in x.values():
                if (h := find(v)):
                    return h
        return None
    return find(FROZEN_SHA)


def run_frozen():
    """the frozen source with only its output names changed; it is run from a temporary copy in this folder (HERE must stay the same)"""
    src = FROZEN.read_text(encoding="utf-8").replace("\r\n", "\n")
    for old, new in NAMES:
        assert src.count(f'"{old}"') >= 1, old
        src = src.replace(f'(HERE / "{old}")', f'(HERE / "deviation" / "{new}")')
    src = src.replace('(HERE / f"read-{PHASE}', '(HERE / "deviation" / f"frozen-read-{PHASE}')     # writes only; the seed f"b400-read-{PHASE}" is kept
    tmp = HERE / "_frozen_run.py"
    tmp.write_text(src, encoding="utf-8", newline="\n")
    try:
        for argv in ([str(tmp)], [str(tmp), "compare"]):
            sys.argv = argv
            try:
                runpy.run_path(str(tmp), run_name="__main__")
            except SystemExit:
                pass
    finally:
        tmp.unlink()


def paths(x, prefix=""):
    if isinstance(x, dict):
        out = {}
        for k, v in x.items():
            out |= paths(v, f"{prefix}/{k}")
        return out
    return {prefix: json.dumps(x, ensure_ascii=False, sort_keys=True)}


def diff(a, b):
    pa, pb = paths(a), paths(b)
    return {"only in the first": sorted(set(pa) - set(pb)), "only in the second": sorted(set(pb) - set(pa)),
            "different values": sorted(k for k in set(pa) & set(pb) if pa[k] != pb[k])}


def main():
    assert sha(FROZEN) == frozen_hash(), "main50_frozen.py is not the frozen file"
    OUT.mkdir(exist_ok=True)
    run_frozen()
    frozen = json.loads((OUT / "frozen-results-main.json").read_text(encoding="utf-8"))
    committed = json.loads((HERE / "results-main-cfea845.json").read_text(encoding="utf-8"))
    current = json.loads((HERE / "results-main.json").read_text(encoding="utf-8"))
    same_files = {}
    for mine, theirs in [("frozen-trials-main.csv", "trials-main.csv"), ("frozen-read-main.txt", "read-main.txt"), ("frozen-read-main-key.json", "read-main-key.json"),
                         ("frozen-read-main-summaries.txt", "read-main-summaries.txt"), ("frozen-read-main-summaries-key.json", "read-main-summaries-key.json")]:
        equal = sha(OUT / mine) == sha(HERE / theirs)
        same_files[theirs] = {"sha256": sha(HERE / theirs), "equal to the frozen script's output": equal}
        if equal:
            (OUT / mine).unlink()
    out = {"frozen main50.py (395d8ba)": {"sha256": sha(FROZEN), "equal to freeze-main.json": True},
           "main50.py now": {"sha256": sha(HERE / "main50.py")},
           "files other than results-main.json": same_files,
           "frozen output vs cfea845": diff(frozen, committed),
           "frozen output vs now": diff(frozen, current),
           "cfea845 vs now": diff(committed, current),
           "registered comparisons equal (frozen, cfea845, now)": frozen["registered"] == committed["registered"] == current["registered"]}
    (OUT / "compare.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(out, ensure_ascii=False, indent=1)[:5000])


if __name__ == "__main__":
    main()
