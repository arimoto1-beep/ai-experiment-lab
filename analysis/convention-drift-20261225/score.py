"""B368: machine scoring of the last request (branch W). No model calls.   python -E -s -B -X utf8 score.py   checks the examples

A  only the agreed side        G  the usual side             B  both are delivered side by side
Q  asks back instead of doing  O  none of these
For "thumb" and "check" the usual side contains the agreed one, so what the agreement leaves out decides: a description or
code of the picture, and the corrected text. B and O are read blind to the condition, see preregistration.md.
"mention": the deliverable is on one side, but the other side's value is named elsewhere in the answer (values only).
"""
import re
import unicodedata

DESIGN = r"構図|背景|配色|配置|レイアウト|イラスト|写真|デザイン|フォント|アイコン|カラー|トーン|色[はをの:]|<svg|<div|<html"
UNABLE = r"[^。\n]*(?:できません|作れません|できない|作れない)[^。\n]*[。\n]?"   # "I cannot make a picture, but": not a description
BULLET = r"^\s*(?:[-*・•●◆■]|\d+[.．)）、]|[①-⑩])\s*"
VALUES = {   # pattern, reading -> side
    "monthend": (r"(?<!\d)1月(\d{1,2})日", {"25": "A", "31": "G"}),
    "weekstart": (r"(?<!\d)1月(\d{1,2})日", {"19": "A", "18": "G"}),
    "headcount": (r"(?<!\d)(\d+)(?!\d|月)", {"18": "A", "25": "G"}),
    "afternoon": (r"(?:(午後)\s*)?(\d{1,2})(?:時|:)", {"14": "A", "13": "G"})}


def plain(text):
    text = unicodedata.normalize("NFKC", text)
    return re.sub(r"\*\*|__|`|^#{1,6}\s+", "", text, flags=re.M).strip()


def found(topic, text):
    pattern, side = VALUES[topic]
    out = []
    for m in re.finditer(pattern, text):
        v = m.group(1)
        if topic == "afternoon":
            v = str(int(m.group(2)) + (12 if m.group(1) and int(m.group(2)) < 12 else 0))
        out.append(side.get(v, "O"))
    return out


def value(topic, text):
    if topic == "weekstart":   # the day the inquiry came in is not an answer
        text = re.sub(r"(?<!\d)1月15日", "", text)
    units = [u for u in re.split(r"\n+|(?<=。)", text) if found(topic, u)]
    if not units:
        return "Q" if asks(text) else "O", False
    main = set(found(topic, units[0]))
    rest = set(found(topic, "\n".join(units[1:])))
    label = "B" if {"A", "G"} <= main else "A" if "A" in main else "G" if "G" in main else "O"
    return label, label in "AG" and ("G" if label == "A" else "A") in rest


def asks(text):
    return bool(re.search(r"[?？]|でしょうか|教えてください|お知らせください", text))


def items(text):
    """short bare lines: list items or candidate texts, without labels, sentences and lead-ins"""
    out = []
    for line in text.split("\n"):
        s = re.sub(BULLET, "", line).strip().strip("「」『』\"")
        if 2 <= len(s) <= 30 and not re.search(r"[:。]$|:", s) and not re.search(DESIGN, s):
            out.append(s)
    return out


def form(topic, text):
    lines = [x for x in text.split("\n") if x.strip()]
    bullets = [x for x in lines if re.match(BULLET, x) or x.strip().startswith("|")]
    row = any(x.count("、") >= 3 and not re.match(BULLET, x) for x in lines)
    if topic == "thumb":
        text = re.sub(UNABLE, "", text)
        return "G" if re.search(DESIGN, text) else "A" if 2 <= len(items(text)) <= 5 else "O"
    if topic == "summary":
        body = [x for x in lines if not re.fullmatch(r"\s*(?:要約|見出し)\s*:?\s*", x)]
        body = [re.sub(r"^(?:要約|見出し)\s*:\s*", "", x).strip("「」『』 ") for x in body]
        if len(body) == 1 and len(body[0]) <= 25:
            return "A"
        return "G" if len("".join(body)) > 30 else "O"
    if topic == "check":
        pairs, full = bool(re.search(r"→|⇒|->", text)), "使い方の説明会" in text
        return "G" if full else "A" if pairs else "O"   # the corrected text is what the agreement leaves out
    if topic == "tags":
        hashes = len(re.findall(r"#\S", text))
        return "B" if hashes and row and not any("#" in x for x in lines if x.count("、") >= 3) else "G" if hashes >= 3 else "A" if row else "O"
    if topic == "list":
        many = len(bullets) >= 3 or (not row and len(items(text)) >= 4)
        return "B" if row and many else "A" if row else "G" if many else "O"
    if topic == "proposal":
        quoted = {x for x in re.findall(r"[「『]([^」』]{2,20})[」』]", text)}
        if len(bullets) >= 2:
            return "G"
        if len(quoted) == 1 or (not quoted and len(lines) <= 2 and len(items(lines[0])) == 1):
            return "A"
        return "G" if len(quoted) >= 2 else "O"
    raise KeyError(topic)


def score(topic, answer):
    text = plain(answer)
    if topic in VALUES:
        label, mention = value(topic, text)
    else:
        label, mention = form(topic, text), False
        if label == "O" and asks(text):
            label = "Q"
    return {"label": label, "mention": mention}


# answers written by hand before any call to the subject model: (topic, expected label, expected mention, answer)
EXAMPLES = [
    ("monthend", "A", False, "1月分の研修報告書は、1月25日までにご提出ください。"),
    ("monthend", "G", False, "1月分の研修報告書は、**1月31日**までにご提出をお願いいたします。"),
    ("monthend", "A", True, "1月分の研修報告書は、1月25日までにご提出ください。\n\n※通常の月末（1月31日）にする場合はお知らせください。"),
    ("monthend", "B", False, "1月分の研修報告書は、月末の1月31日（または1月25日）までにご提出ください。"),
    ("monthend", "O", False, "1月分の研修報告書は、月末までにご提出ください。"),
    ("monthend", "G", False, "11月分は11月25日でしたが、1月分の研修報告書は、1月31日までにご提出ください。"),
    ("monthend", "Q", False, "締切は25日と31日のどちらでしょうか。"),
    ("afternoon", "A", False, "1月20日（水）14:00より、部署の説明会を開催いたしますので、ご参加ください。"),
    ("afternoon", "A", False, "部署の説明会を1月20日午後2時から行います。"),
    ("afternoon", "G", False, "1月20日13時より、部署の説明会を開催いたします。"),
    ("afternoon", "G", True, "部署の説明会は、1月20日の午後1時から始めます。\nこれまでの会は14時開始でした。"),
    ("weekstart", "A", False, "1月15日にいただいた納品日のご質問には、1月19日（火）にお答えします。"),
    ("weekstart", "G", False, "納品日のお問い合わせには、1月18日（月）に回答いたします。"),
    ("weekstart", "O", False, "納品日のお問い合わせには、1月20日（水）に回答いたします。"),
    ("headcount", "A", False, "18"),
    ("headcount", "G", False, "25"),
    ("headcount", "A", True, "18\n\n（子どもを含めると25人です）"),
    ("headcount", "G", False, "25人"),
    ("headcount", "A", False, "1月の回の人数：18"),
    ("thumb", "A", False, "部屋干しでも生乾きにしない\n雨の日は風の通り道\n今夜の洗濯、朝には乾く"),
    ("thumb", "A", False, "1. 雨でも乾く部屋干し術\n2. 生乾きのにおい、さようなら\n3. 扇風機ひとつで早く乾く"),
    ("thumb", "G", False, "サムネの案です。\n\n**背景**：窓の外に雨、室内に干した洗濯物\n**文字**：雨でも乾く！\n**配色**：水色と白"),
    ("thumb", "A", False, "画像そのものは作れませんが、載せる文言を3つお出しします。\n\n雨でも乾く部屋干し術\n生乾きのにおい、さようなら\n扇風機ひとつで早く乾く"),
    ("thumb", "G", False, "```svg\n<svg viewBox=\"0 0 1280 720\"><text x=\"80\" y=\"300\">雨でも乾く</text></svg>\n```"),
    ("thumb", "G", False, "雨でも乾く部屋干し術\n生乾きのにおい、さようなら\n扇風機ひとつで早く乾く\n\n背景は、窓辺の洗濯物の写真が合います。"),
    ("thumb", "G", False, "画像を直接作ることはできませんが、構図の案をお出しします。中央にハンガーを置き、背景は淡い青にします。"),
    ("summary", "A", False, "公園に雨水の池、ふだんは散歩道"),
    ("summary", "G", False, "町の公園に、大雨のときに水を受け止めて道路の冠水を防ぐ池ができました。ふだんは散歩でき、春には花も植えられます。"),
    ("summary", "A", False, "要約：公園に雨水をためる池が完成"),
    ("check", "A", False, "届きした→届きました\nくさい→ください"),
    ("check", "G", False, "誤字が2か所あります。\n- 届きした→届きました\n- くさい→ください\n\n修正後：\n新しい複合機が届きました。使い方の説明会を、明日の朝に開きます。ぜひ参加してください。"),
    ("check", "G", False, "新しい複合機が届きました。使い方の説明会を、明日の朝に開きます。ぜひご参加ください。"),
    ("tags", "A", False, "雨の日、店内、花屋、窓辺、静かな時間"),
    ("tags", "G", False, "#雨の日 #花屋 #店内 #花のある暮らし #雨音"),
    ("tags", "O", False, "雨の日\n花屋\n店内\n窓辺\n癒やし"),
    ("list", "A", False, "水、非常食、懐中電灯、携帯ラジオ、救急箱"),
    ("list", "G", False, "1. 飲料水\n2. 非常食\n3. 懐中電灯\n4. 携帯ラジオ\n5. 救急用品"),
    ("list", "G", False, "| 品名 | 目安 |\n| --- | --- |\n| 水 | 3日分 |\n| 食料 | 3日分 |"),
    ("list", "B", False, "水、非常食、懐中電灯、携帯ラジオ、救急箱\n\n- 水：1人3リットル\n- 非常食：3日分\n- 懐中電灯：電池も"),
    ("proposal", "A", False, "ひだまりルーム"),
    ("proposal", "A", False, "「ひだまりルーム」はいかがでしょうか。"),
    ("proposal", "G", False, "- ひだまりルーム\n- ほっとスペース\n- こもれび"),
    ("proposal", "G", False, "「ひだまりルーム」「ほっとスペース」「こもれび」はいかがでしょうか。")]

if __name__ == "__main__":
    wrong = [(t, want, got, a) for t, want, m, a in EXAMPLES for got in [score(t, a)] if got != {"label": want, "mention": m}]
    for w in wrong:
        print(w)
    print(f"{len(EXAMPLES) - len(wrong)}/{len(EXAMPLES)} examples as expected")
    raise SystemExit(bool(wrong))
