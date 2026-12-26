"""B200: one review of the design and the materials by Opus 5.5 (it is never the subject model).   python -E -s -B -X utf8 review.py   -> results/b200/review/ , once"""
from hashlib import sha256
import sys
import run
from cli_tools import cli

MODEL, EFFORT, CAP = "claude-opus-5-5", "medium", 8192
ASK = """あなたは実験計画の査読者です。次の【事前登録案】と【素材】を読み、結論を誤らせる問題を挙げてください。
特に次を見てください。
- 比べる条件の間で、ツールの有無以外のものが動いていないか。無関係なツールが、比べる相手として釣り合っているか。
- 最後の依頼と、ツールの説明が、答えを漏らしたり、どちらかへ誘導したりしていないか。会話に不自然な点や事実の誤りがないか。
- 新しい題材「お知らせ」で、注意深い人なら、約束どおりの物を返すか。
- 採点の区分と、結果の読み方で、観測していないことを言ってしまう所がないか。
重い順に最大8件、1件200字以内で書き、それぞれに直し方を1文で添えてください。予備の前に直すべきものと、本番までに直せばよいものを区別してください。称賛と要約は不要です。

"""

if __name__ == "__main__":
    prompt = ASK + "【事前登録案】\n" + (run.HERE / "preregistration.md").read_text(encoding="utf-8") + "\n\n【素材】\n" + (run.HERE / "materials.md").read_text(encoding="utf-8")
    folder = run.PRIVATE / "review"
    run.write(folder / "review-dispatch.json", {"sent_jst": run.now()})
    run.write(folder / "review-sent.json", {"prompt": prompt, "sha256": sha256(prompt.encode()).hexdigest()})
    r = cli.complete(MODEL, EFFORT, [{"role": "user", "content": prompt}], summarized=False, max_output=CAP)
    p = r["parsed"]
    run.write(folder / "review-response.json", {"received_jst": run.now(), "seconds": r["seconds"], "model": p["model"], "stop_reason": p["stop_reason"], "usage": p["usage"], "text": p["text"],
                                                "returncode": r["returncode"], "stderr_tail": r["stderr"][-500:], "cli_cost_usd": (p["result"] or {}).get("total_cost_usd")})
    print(p["model"], p["stop_reason"], r["returncode"], p["usage"] and (p["usage"]["input_tokens"], p["usage"]["output_tokens"], str(cli.api_usd(MODEL, p["usage"]))), "\n", p["text"])
    sys.exit(p["stop_reason"] != "end_turn")
