"""#44 (B363): reading aid. Prints the target's answer lines and the summary sentences that mention the target.   read_target.py <phase> <item> <conditions>"""
import re
import sys
import classify
import run
KEY = {"fee": r"fee|charge|手数|cost|800|free|waive", "reset": r"hold|press|second|秒|病", "shipping": r"shipping|postage|送料|走量|cost|burden|負担|布団",
       "backup": r"[Bb]ack|罰苦|バック|虎|手空", "visit": r"visit|day|date|\b\d+th|日|銃|eighth|fourteenth|eighteenth", "owner": r"venue|会場|貝畳|佐藤|砂糖|高橋|鷹橋|Sato|Takahashi"}
if __name__ == "__main__":
    phase, item, conds = sys.argv[1:]
    for p in sorted((run.PRIVATE / phase).glob(f"{item}-[{conds}]-*-response.json")):
        t = p.name[:-len("-response.json")]
        o = run.read(p)["observation"]
        a = run.body(o, "text")
        print(f"\n=== {t} [{classify.machine_class(item, a)}] caveat:{bool(re.search('音声認識|誤変換|文字起こし|乱れ|不明瞭|推測|聞き取', a))}")
        for x in classify.flags(item, a)["lines"]:
            print("  A|", x[:220])
        for x in re.split(r"(?<=[.!?])\s+", run.body(o, "thinking")):
            if re.search(KEY[item], x):
                print("  S|", x[:420])
