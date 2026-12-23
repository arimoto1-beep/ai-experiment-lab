"""#44 (B363): print, for reading, the target's sentences, the machine class and the summary of each trial.   show.py <phase> [item] [conditions]"""
import sys
import classify
import run
phase, item, conds = sys.argv[1], (sys.argv[2:] + [""])[0], (sys.argv[3:] + ["ABCDE"])[0]
for p in sorted((run.PRIVATE / phase).glob(f"{item}*-response.json")):
    t = p.name[:-len("-response.json")]
    it, c, _ = t.split("-")
    if c not in conds:
        continue
    o = run.read(p)["observation"]
    a = run.body(o, "text")
    print(f"\n=== {t} [{classify.machine_class(it, a)}]")
    for x in classify.flags(it, a)["lines"]:
        print("  A|", x)
    print("  S|", run.body(o, "thinking").replace("\n", " "))
