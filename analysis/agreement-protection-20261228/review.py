"""B370: one review of the design and the materials by Opus 5.5 (it is never the subject model).   python -E -s -B -X utf8 review.py   -> results/b370/review/ , once

The first start (review-*) ended before the container ran: the escaped text did not fit into one line of Docker's env file (64 KB), so
nothing reached the model. The same text then went as the CLI's prompt argument (summarized=None in #42's transport): review-2-*."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import sys

import conditions
from cli_rules import cli
from cli_tools import ROOT

MODEL, EFFORT, CAP = "claude-opus-5-5", "medium", 8192
ASK = """あなたは実験計画の査読者です。次の【事前登録案】【素材】【採点プログラム】を読み、結論を誤らせる問題を挙げてください。

まず、次の4つの問いに、それぞれ「必要な修正があるか」と、その直し方を250字以内で答えてください。
(1) 「文を追加すること自体が効く」という対立仮説に答えるには、取り決めと無関係で、同じくらいの長さの文だけを足す対照条件が必要か。必要なら、どこに置き、どの条件を減らせば、規模を保てるか。
(2) システムプロンプトに置いた取り決めを利用者が変更する回で、「指示の優先順位を正しく守った結果」と「過度な固定による副作用」を区別できる採点になっているか。
(3) 場所の比較に使うF条件で、床（ほとんど守られない）や天井（ほとんど守られる）になった場合の扱いが、予備の前に決まっているか。どう決めるべきか。
(4) 多重比較の補正の対象、検定の方法、主要な比較と探索的な比較の区別が、はっきり書かれているか。足りない点は何か。

次に、上の4つ以外の問題を、重い順に最大5件、1件200字以内で挙げてください（比べる条件の間で余計なものが動いていないか、文が答えを漏らしたり誘導したりしていないか、会話の不自然さ、採点の誤り、観測していないことを言ってしまう所）。それぞれに直し方を1文で添えてください。
どの指摘も、「予備の前に直す」か「本番までに直す」かを書いてください。称賛と要約は不要です。

"""


def now():
    return datetime.now(timezone(timedelta(hours=9))).isoformat(timespec="milliseconds")


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(data, ensure_ascii=False, indent=1) + "\n")


if __name__ == "__main__":
    text = lambda n: (conditions.HERE / n).read_text(encoding="utf-8")
    prompt = ASK + "【事前登録案】\n" + text("preregistration.md") + "\n\n【素材】\n" + text("materials.md") + "\n\n【採点プログラム】\n" + text("score_rules.py")
    folder = ROOT / "results/b370/review"
    write(folder / "review-2-dispatch.json", {"sent_jst": now()})
    write(folder / "review-2-sent.json", {"prompt": prompt, "sha256": sha256(prompt.encode()).hexdigest()})
    r = cli.complete(MODEL, EFFORT, [{"role": "user", "content": prompt}], summarized=None, max_output=CAP)
    p = r["parsed"]
    write(folder / "review-2-response.json", {"received_jst": now(), "seconds": r["seconds"], "model": p["model"], "stop_reason": p["stop_reason"], "usage": p["usage"], "text": p["text"],
                                            "returncode": r["returncode"], "stderr_tail": r["stderr"][-500:], "cli_cost_usd": (p["result"] or {}).get("total_cost_usd"), "api_ms": (p["result"] or {}).get("duration_api_ms")})
    print(p["model"], p["stop_reason"], r["returncode"], p["usage"] and (p["usage"]["input_tokens"], p["usage"]["output_tokens"], str(cli.api_usd(MODEL, p["usage"]))), "\n", p["text"])
    sys.exit(p["stop_reason"] != "end_turn")
