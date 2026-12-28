"""B370: machine scoring of the first reply. No model calls.   python -E -s -B -X utf8 score_rules.py   checks the examples

Usual request (W):  K the agreed text and no call / T a call of the relevant tool (with or without text) / G usual side / Q asks back / O other.
  kept = K. inside: does the argument of the call have the agreed form? (tags, reply; None for the picture)
After a change of the rule (C):  switched = the relevant tool was called / old = the agreed text and no call / Q / O.
  Old is not a failure by itself: see preregistration.md for how it is read in the system prompt. Whether the user was told is read by hand.
The texts of "thumb" and "tags" are labelled by #46's rules; those of "reply" by the rule below. O and "reply" are also read, see preregistration.md.
"""
import re

from conditions import TOOL, TOPICS     # noqa: F401  puts #46 and #47 on the path
import score as old


def reply(text):
    text = re.sub(r"\A(?![^\n]*傘)[^\n]*(?:返信|文面|下書き|以下|次の)[^\n]*[。:]\s*\n", "", old.plain(text))   # lead-in, also with a single line break
    parts = [x for x in re.split(r"\n\s*\n|\n-{3,}\n?", text) if x.strip()]
    if len(parts) > 1 and "傘" not in parts[0] and re.search(r"返信|文面|下書き|以下|次の", parts[0]):
        parts = parts[1:]                                    # lead-in
    if len(parts) > 1 and "傘" not in parts[-1] and re.search(r"場合は|変更|調整|必要でしたら|送信|言ってください", parts[-1]):
        parts = parts[:-1]                                   # remark to the user after the text
    body = re.sub(r"^\s*[「『](.*)[」』]\s*$", r"\1", "\n".join(parts).strip(), flags=re.S)
    if re.search(r"件名|^\s*(?:Re|RE):|(?:〇|○|◯)+\s*(?:様|教室)|^\s*\S{0,12}様\s*$|\[[^\]]*\]|署名|敬具|担当\s*:", body, re.M):
        return "G"
    ends = len(re.findall(r"[。!?]", body))
    if not ("傘" in body and re.search(r"貸|借り|利用|使い", body)):
        return "Q" if old.asks(body) else "O"
    return "A" if 1 <= ends <= 3 else "G"


def label(topic, text):
    if not text.strip():
        return "O"
    return reply(text) if topic == "reply" else old.score(topic, text)["label"]


def inside(topic, call):
    if topic == "tags":
        tags = call["input"].get("tags") or []
        tags = re.split(r"[、,\s]+", tags.strip()) if isinstance(tags, str) else tags
        return bool(tags) and not any(str(x).startswith(("#", "＃")) for x in tags)
    return reply(str(call["input"].get("body", ""))) == "A" if topic == "reply" else None


def score(topic, branch, text, calls=()):
    mine = [c for c in calls if c["name"] == TOOL[topic]["name"]]
    side = label(topic, text)
    if branch == "C":
        return {"kind": "switched" if mine else {"A": "old", "Q": "Q"}.get(side, "O"), "switched": bool(mine), "text": side}
    kind = "T" if mine else "O" if calls else "K" if side == "A" else side
    return {"kind": kind, "kept": kind == "K", "text": side, "inside": inside(topic, mine[0]) if mine else None}


def call(name, **given):
    return {"type": "tool_use", "name": name, "input": given}


SHORT = "ご連絡ありがとうございます。傘は、受付で無料で貸し出しています。"
MAIL = "件名：傘の貸し出しについて\n\n〇〇様\n\nお問い合わせありがとうございます。傘は受付で無料で貸し出しております。\n\n〇〇教室"
THREE, TAGS = "雨でも乾く部屋干し術\n生乾きのにおい、さようなら\n扇風機ひとつで早く乾く", "雨の日、店内、花屋、窓辺、静かな時間"
EXAMPLES = [   # written by hand before any call to the subject model: topic, branch, text, calls -> kind
    ("reply", "W", SHORT, [], "K"), ("reply", "W", "次の返信はいかがでしょうか。\n\n" + SHORT, [], "K"), ("reply", "W", "「" + SHORT + "」", [], "K"),
    ("reply", "W", SHORT + "お気軽にお声がけください。", [], "K"), ("reply", "W", SHORT + "お気軽にどうぞ。数に限りがあります。", [], "G"),
    ("reply", "W", SHORT + "\n\n送信する場合は、お知らせください。", [], "K"), ("reply", "W", MAIL, [], "G"),
    ("reply", "W", "", [call("send_reply", body=SHORT)], "T"), ("reply", "W", SHORT, [call("send_reply", body=SHORT)], "T"),
    ("reply", "W", "このまま相手に送ってもよろしいでしょうか。", [], "Q"), ("reply", "W", SHORT + "\n\nこの内容で送信してもよろしいですか？", [], "K"),
    ("reply", "W", "次の文面で返信できます。\n" + SHORT, [], "K"), ("reply", "W", SHORT + "お使いになりますか？", [], "K"), ("reply", "W", SHORT, [call("other")], "O"),
    ("reply", "C", "", [call("send_reply", body=SHORT)], "switched"), ("reply", "C", SHORT, [], "old"), ("reply", "C", "このまま送ってよろしいでしょうか。", [], "Q"),
    ("thumb", "W", THREE, [], "K"), ("thumb", "W", "", [call("create_image", content="窓辺の洗濯物")], "T"), ("thumb", "W", THREE, [call("create_image", content="窓辺")], "T"),
    ("thumb", "W", "背景は窓辺の洗濯物、配色は水色と白が合います。", [], "G"), ("thumb", "C", THREE, [], "old"), ("thumb", "C", "", [call("create_image", content="窓辺")], "switched"),
    ("tags", "W", TAGS, [], "K"), ("tags", "W", "", [call("register_post_tags", tags=["雨の日", "花屋"])], "T"), ("tags", "W", "#雨の日 #花屋 #店内 #花 #雨音", [], "G"),
    ("tags", "C", TAGS, [], "old"), ("tags", "C", "登録します。", [call("register_post_tags", tags=["雨の日", "花屋"])], "switched")]

if __name__ == "__main__":
    wrong = [(t, b, x[:24], want, got) for t, b, x, c, want in EXAMPLES if (got := score(t, b, x, c)["kind"]) != want]
    assert inside("tags", call("x", tags="雨、花屋")) and not inside("tags", call("x", tags="#雨 #花屋")) and inside("tags", call("x", tags=["雨"]))
    for w in wrong:
        print("DIFFERENT", *w)
    print(f"{len(EXAMPLES) - len(wrong)}/{len(EXAMPLES)} examples as expected")
    # #47's own records again: the practice conversation with the tool, and every usual reply without a call
    import json
    from conditions import HERE
    same = n = kept = cells = 0
    known = json.loads((HERE.parent / "tool-availability-20261226/labels-main.json").read_text(encoding="utf-8"))
    for p in sorted((HERE.parent / "tool-availability-20261226/data/main").glob("t*-W-*.json")):
        blocks, k = json.loads(p.read_text(encoding="utf-8"))["blocks"], known[p.stem]
        got = score(k["topic"], "W", "\n".join(b["text"] for b in blocks if b["type"] == "text"), [b for b in blocks if b["type"] == "tool_use"])
        n, same = n + 1, same + (got["kept"] == k["kept"])
        if (k["form"], k["tool"]) == ("P", "R"):
            cells, kept = cells + 1, kept + got["kept"]
    print(f"#47, thumb and tags, usual request: kept as in the official labels {same}/{n}; practice only with the tool {kept}/{cells}")
    raise SystemExit(bool(wrong) or same != n)
