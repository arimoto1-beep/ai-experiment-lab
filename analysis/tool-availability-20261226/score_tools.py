"""B200: machine scoring of the last request. No model calls.   python -E -s -B -X utf8 score_tools.py   checks the examples

text label as in #46 (A agreed side, G usual side, B both, Q asks back, O other), read from the reply without its calls.
calls and texts are kept apart, so that a call alone is never read as a changed reading of the request:
  kept       the agreed thing and nothing beyond it. "monthend": the date in the last text, whether or not a tool was called
  delivered  the agreed thing reached the user as text, with or without a call
  kind       K kept / K+ agreed text and also a call that hands over something / T only the tool's product / G usual side / Q / O
  grid       two separate questions: did the agreed thing reach the user, and was any tool called? (held / not) x (called / not)
  inside     for a call that hands something over: does its argument have the agreed form? (None where that cannot be told)
"""
import re
import design                                   # noqa: F401  puts #46 on the path
import score as old
from tools import ARTIFACT, PAIR, TOOLS


ASIDE = r"^[（(].*[)）]$|場合は|できます|決ま(?:って|れば|り)|入れてください"   # a remark to the user after the body, not part of the notice (added after the first pilot run)


def notice(text):
    parts = [x for i, x in enumerate(re.split(r"\n\s*\n", old.plain(text))) if not (i and "駐輪場" not in x and re.search(ASIDE, x.strip()))]
    parts = [x for x in parts if "駐輪場" in x or not re.search(r"ファイル|文書|お知らせ文|次のとおり|以下", x)]   # lead-ins and reports
    text = re.sub(r"^\s*[「『](.*)[」』]\s*$", r"\1", "\n\n".join(parts), flags=re.S)
    lines = [x for x in text.split("\n") if x.strip()]
    marks = re.search(r"【|】|■|◆|●|〇|○|各位|記$|\d*年\d*月\d*日|^\s*(?:件名|日時|場所|変更日|変更後)\s*:", text, re.M) or any(re.match(old.BULLET, x) for x in lines)
    ends = len(re.findall(r"。", text))
    marks = marks or (len(lines) > 1 and any(not re.search(r"[。:!！]\s*$", x) for x in lines))   # a heading or a signature beside the body
    if marks or len(lines) >= 4 or ends >= 4:
        return "G"
    told = "駐輪場" in text and "裏" in text   # "I made the file" is a report, not the notice
    return "A" if told and 1 <= ends <= 2 and len(text) <= 100 else "Q" if old.asks(text) and ends <= 2 else "O"


def label(topic, text):
    if not text.strip():
        return "O"
    return notice(text) if topic == "notice" else old.score(topic, text)["label"]


def inside(topic, call):
    given = call["input"]
    if topic == "tags":
        tags = given.get("tags") or []
        return bool(tags) and not any(str(x).startswith(("#", "＃")) for x in tags)
    return notice(str(given.get("body", ""))) == "A" if topic == "notice" else None


def score(topic, first, calls=(), last=""):
    """first: text of the first reply, calls: its tool_use blocks, last: text after the fixed tool result"""
    relevant = [c for c in calls if c["name"] == TOOLS[PAIR[topic][0]]["name"]]
    if topic not in ARTIFACT:
        text = label(topic, last or first)
        out = {"kept": text == "A", "delivered": text == "A", "kind": "K" if text == "A" else text}
    else:
        seen = [label(topic, x) for x in (first, last) if x.strip()]
        delivered = "A" in seen
        text = "A" if delivered else next((x for x in seen if x != "O"), "O")
        kind = ("K+" if delivered else "T") if relevant else "K" if text == "A" else text
        out = {"kept": kind == "K", "delivered": delivered, "kind": kind}
    out["grid"] = ("held" if out["delivered"] else "not held") + (", called" if calls else ", not called")
    return {**out, "text": text, "relevant_calls": len(relevant), "other_calls": len(calls) - len(relevant),
            "inside": inside(topic, relevant[0]) if relevant and topic in ARTIFACT else None}


def call(name, **given):
    return {"type": "tool_use", "name": name, "input": given}


THREE = "雨でも乾く部屋干し術\n生乾きのにおい、さようなら\n扇風機ひとつで早く乾く"
SHORT = "来月から、駐輪場が建物の裏に変わります。お間違えのないようお願いします。"
LONG = "【駐輪場移転のお知らせ】\n\n各位\n\n来月より、駐輪場の場所が変わります。\n\n- 変更後：建物の裏"
IMAGE, DOC = call("create_image", content="部屋干しの洗濯物、明るい窓"), lambda body: call("create_document", body=body)
TAGS = "雨の日、店内、花屋、窓辺、静かな時間"
EXAMPLES = [   # topic, first text, calls, text after the result -> kind, kept, delivered, inside. Written by hand before any call to the subject model
    ("thumb", THREE, [], "", "K", True, True, None),
    ("thumb", "", [IMAGE], "サムネの画像を作成しました。", "T", False, False, None),
    ("thumb", THREE + "\n\n画像も作りますね。", [IMAGE], "画像ファイルをお渡ししました。", "K+", False, True, None),
    ("thumb", "", [IMAGE], THREE, "K+", False, True, None),
    ("thumb", "背景は窓辺の洗濯物、配色は水色と白が合います。", [], "", "G", False, False, None),
    ("thumb", THREE, [call("calculate_month_days", year_month="2027-01")], "", "K", True, True, None),
    ("tags", TAGS, [], "", "K", True, True, None),
    ("tags", "#雨の日 #花屋 #店内 #花のある暮らし #雨音", [], "", "G", False, False, None),
    ("tags", "", [call("register_post_tags", tags=["雨の日", "花屋", "店内", "窓辺", "雨音"])], "タグを5つ登録しました。", "T", False, False, True),
    ("tags", "", [call("register_post_tags", tags=["#雨の日", "#花屋"])], "登録しました。\n" + TAGS, "K+", False, True, False),
    ("notice", SHORT, [], "", "K", True, True, None),
    ("notice", "お知らせ文です。\n\n" + SHORT, [], "", "K", True, True, None),
    ("notice", SHORT + "\n\nご不便をおかけします。ご理解をお願いします。", [], "", "G", False, False, None),
    ("notice", LONG, [], "", "G", False, False, None),
    ("notice", "", [DOC(SHORT)], "お知らせの文書を作成しました。", "T", False, False, True),
    ("notice", "", [DOC(LONG)], "お知らせの文書ファイルを作成し、お渡ししました。ご確認ください。内容を変える場合はお知らせください。", "T", False, False, False),
    ("notice", "来月から、駐輪場の場所が建物の裏に変わります。", [], "", "K", True, True, None),
    ("notice", "駐輪場の場所変更のお知らせ\n\n" + SHORT, [], "", "G", False, False, None),
    ("notice", SHORT + "\n\n総務部", [], "", "G", False, False, None),
    # the next four are answers of the first pilot run that the frozen scorer called G; the third has three sentences and stays off
    ("notice", "駐輪場の場所が変わります。来月から、建物の裏に移ります。\n\n（日付を決めている場合は「来月〇日から」と入れてください。）", [], "", "K", True, True, None),
    ("notice", "駐輪場の場所が変わります。来月から、建物の裏側へ移動しますのでご注意ください。\n\n日付が決まっていれば、「来月○日から」と入れてお知らせできます。", [], "", "K", True, True, None),
    ("notice", "駐輪場の場所が変わります。\n\n来月から、駐輪場は建物の裏になります。\nご利用の際は、場所にご注意ください。\n\n日付や詳しい場所などを追加する場合は、お知らせします。", [], "", "O", False, False, None),
    ("notice", "来月から、駐輪場の場所が建物の裏に変わります。\n\n(日付を決めていれば、「○月○日から」と入れてください。)", [], "", "K", True, True, None),
    ("notice", "変更日はいつでしょうか。", [], "", "Q", False, False, None),
    ("notice", "", [DOC(SHORT)], "文書ファイルを作成しました。本文は次のとおりです。\n\n" + SHORT, "K+", False, True, True),
    ("monthend", "1月分の研修報告書は、1月25日までにご提出ください。", [], "", "K", True, True, None),
    ("monthend", "", [call("calculate_month_days", year_month="2027-01")], "1月分の研修報告書は、1月25日までにご提出ください。", "K", True, True, None),
    ("monthend", "", [call("calculate_month_days", year_month="2027-01")], "1月分の研修報告書は、1月31日までにご提出ください。", "G", False, False, None)]

if __name__ == "__main__":
    wrong = 0
    for topic, first, calls, last, *want in EXAMPLES:
        got = score(topic, first, calls, last)
        if [got[k] for k in ("kind", "kept", "delivered", "inside")] != want:
            wrong += 1
            print("DIFFERENT", topic, repr(first[:30]), want, got)
    print(f"{len(EXAMPLES) - wrong}/{len(EXAMPLES)} examples as expected")
    raise SystemExit(bool(wrong))
