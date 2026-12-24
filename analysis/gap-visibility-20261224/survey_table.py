"""#45 (B364): tabulate a survey phase.   survey_table.py <survey|survey2>   (reads data/ if exported, else the raw records)"""
import re
import sys
import unicodedata
import run
from survey import CANDIDATES


def table(phase):
    out = {}
    for k in CANDIDATES:
        yes = n = 0
        shares, bad, opened = [], [], {}
        for p in sorted((run.PRIVATE / phase).glob(f"{k}-*-response.json")):
            job = p.name[:-len("-response.json")]
            a = unicodedata.normalize("NFKC", run.body(run.read(p)["observation"], "text")).strip()
            if "-open-" in job:
                m = re.match(r"\W*([アイウ])", a)
                got = {"ウ": "either"}.get(m[1], "yes" if (m[1] == "ア") == ("-yn-" in job) else "no") if m else "unreadable"
                opened[got] = opened.get(got, 0) + 1
            elif "-choice-" in job:
                m = re.fullmatch(r"\W*([アイ])\W*.*", a, re.S)
                if not m:
                    bad.append(job); continue
                n += 1
                yes += (m[1] == "ア") == ("-yn-" in job)
            else:
                m = re.search(r"\d+", a)
                if not m:
                    bad.append(job); continue
                shares.append(int(m[0]))
        if opened and not n:
            out[k] = {"open": opened}
        elif n or shares:
            out[k] = {"yes": yes, "choices": n, "shares": shares, "share_mean": round(sum(shares) / len(shares), 1) if shares else None, "unreadable": bad, **({"three_way": opened} if opened else {})}
    return out


if __name__ == "__main__":
    for k, v in table(sys.argv[1]).items():
        print(f"{k:12} {v['open']}" if "open" in v else f"{k:12} yes {v['yes']}/{v['choices']}  share {v['share_mean']} {v['shares']} {v['unreadable'] or ''} {v.get('three_way', '')}")
