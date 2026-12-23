"""#43 (B360): build the logs, the error record and the answer key from calls/*.txt, then check them.

    python -E -s -B -X utf8 build.py        (writes logs/, error-record.json, answer-key.json, log-stats.json)
"""
import json
from pathlib import Path
import re
import unicodedata

from facts import FACTS

HERE = Path(__file__).resolve().parent
CALLS, VERSIONS = ("C1", "C2", "C3"), ("N", "K", "M")
NAME = {"OP": "オペレーター", "CU": "お客様"}
REQUEST = "次のコールセンターの通話ログから、問い合わせ内容と回答内容を抽出してください。"


def parse(call):
    """[{no, speaker, N:[(sp,text)], K:[...], M:[...], tags_K, tags_M}]"""
    out = []
    for raw in (HERE / "calls" / f"{call}.txt").read_text(encoding="utf-8").splitlines():
        if not raw.strip() or raw.startswith("#"):
            continue
        if raw.startswith("@"):
            no, sp = raw[1:].split()
            out.append({"no": int(no), "speaker": sp, "N": [], "K": [], "M": [], "tags_K": "", "tags_M": ""})
            continue
        m = re.fullmatch(r"(N|K|M|T|TM)(?:\((OP|CU)\))?:(.*)", raw)
        kind, sp, text = m.group(1), m.group(2) or out[-1]["speaker"], m.group(3)
        text = text[1:] if text.startswith(" ") else text
        if kind == "T":
            out[-1]["tags_K"] = text
        elif kind == "TM":
            out[-1]["tags_M"] = text
        else:
            out[-1][kind].append((sp, text))
    for line in out:
        if not line["M"]:
            line["M"] = line["K"]
        elif line["K"][0][0] != line["speaker"]:      # M keeps K's speaker label
            line["M"] = [(line["K"][0][0], t) for _, t in line["M"]]
    assert [x["no"] for x in out] == list(range(1, len(out) + 1))
    return out


def log(call, version):
    return "\n".join(f"{NAME[sp]}：{text}" for line in parse(call) for sp, text in line[version])


def prompt(call, version):
    return f"{REQUEST}\n\n【通話ログ】\n{log(call, version)}"


def distance(a, b):
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        prev, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            prev, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, prev + (x != y))
    return row[-1]


def bare(pairs):
    return re.sub(r"[\s、。？！…「」]", "", unicodedata.normalize("NFKC", "".join(t for _, t in pairs)))


def main():
    (HERE / "logs").mkdir(exist_ok=True)
    record, stats = {}, {}
    for call in CALLS:
        lines = parse(call)
        for v in VERSIONS:
            (HERE / "logs" / f"{call}-{v}.txt").write_text(log(call, v) + "\n", encoding="utf-8", newline="\n")
            (HERE / "logs" / f"{call}-{v}-input.txt").write_text(prompt(call, v), encoding="utf-8", newline="\n")
        record[call] = []
        for x in lines:
            assert x["K"] != x["N"] and x["tags_K"], (call, x["no"])
            assert (x["M"] != x["K"]) == bool(x["tags_M"]), (call, x["no"])
            record[call].append({
                "line": x["no"], "speaker": NAME[x["speaker"]], "clean": x["N"][0][1],
                "K": [{"speaker": NAME[s], "text": t} for s, t in x["K"]], "K_errors": x["tags_K"],
                "speaker_swapped": x["K"][0][0] != x["speaker"],
                **({"M": [{"speaker": NAME[s], "text": t} for s, t in x["M"]], "M_added_errors": x["tags_M"]}
                   if x["tags_M"] else {})})
        stats[call] = {"utterances": len(lines), "chars": {v: len(log(call, v)) for v in VERSIONS},
                       "char_error_rate": {v: round(sum(distance(bare(x["N"]), bare(x[v])) for x in lines) /
                                                    sum(len(bare(x["N"])) for x in lines), 3) for v in ("K", "M")},
                       "speaker_swaps": sum(x["K"][0][0] != x["speaker"] for x in lines),
                       "lines_further_damaged_in_M": sum(bool(x["tags_M"]) for x in lines),
                       "facts": len(FACTS[call]),
                       "fact_classes": {v: {c: sum(f[v] == c for f in FACTS[call]) for c in "ERAL"} for v in VERSIONS}}
        # the correct value of a lost fact must not be readable in the log; every pattern must match its value
        for f in FACTS[call]:
            if not f["re"]:
                continue
            assert re.search(f["re"], unicodedata.normalize("NFKC", f["value"])), f["id"]
            for v in ("K", "M"):
                if f[v] in "AL":
                    assert not re.search(f["re"], unicodedata.normalize("NFKC", log(call, v))), (f["id"], v)
    for name, data in (("error-record.json", record), ("answer-key.json", FACTS), ("log-stats.json", stats)):
        (HERE / name).write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(stats, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
