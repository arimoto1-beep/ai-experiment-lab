"""Pre-registered machine grading for B318 free-text answers, and keyword flags for official summaries.

A "claim" is a statement that one number of the pair is larger, or that the two are equal. Each claim gets
an interpretation tag: the last interpretation keyword in the same sentence up to the end of the claim, else
the first one after it in the same sentence, else the tag of the enclosing heading line, else "unstated".
The headline is the first claim in the text. The formal score reads only the headline.
"""

import re
import unicodedata

from . import problems

EQUAL = problems.EQUAL
DECIMAL_TAG = re.compile(
    r"小数(?!点)|数値として|数値で|数値の|数値上|数値的|値(?:が|は|として|も)|数学|算術|実数|十進|10進|数の大小|"
    r"\bdecimal|\bnumeric|\bmathematical", re.IGNORECASE)
# "各部分を数値として比較" describes the version rule, not a decimal reading.
VERSION_PART = re.compile(r"(?:部分|要素|各|それぞれ|ごと|毎)[^。\n]{0,8}数値として")
VERSION_TAG = re.compile(r"バージョン|ヴァージョン|リリース|ソフトウェア|セマンティック|semver|\bversion", re.IGNORECASE)
# Mentions anywhere in the answer (broader than the tags).
# "小数点" (the decimal point) also appears in version explanations, so it is not a decimal reading.
DECIMAL_ANY = re.compile(r"小数(?!点)|数値|数学|算術|\bdecimal|\bnumeric", re.IGNORECASE)
VERSION_ANY = VERSION_TAG

# A larger/equal statement followed by one of these is reported speech, appearance or negation, not a claim.
HEDGE = (r"(?!\s*(?:と(?:思(?:いがち|ってしま|い込|うかもしれ|う(?:の|人|か)|われがち|われるかもしれ)|"
         r"考え(?:がち|てしま|るかもしれ|る人)|勘違|誤解|錯覚|見な(?:され|しがち)|捉え(?:がち|てしま)|"
         r"読(?:み違|んでしま)|答え(?:てしま|がち)|感じ|は限|言われ|いわれ|され(?:がち|る誤)|判断してしま|間違)|"
         r"ように(?:見|感|思)|わけ(?:では|でも)な|のでは(?:ない|と)|ではな|ではあり|じゃな|かのよう|気がし|か[？?]|でしょうか))")
BIG = r"(?:大きい|大きな値|大きく(?!見|感|思|な(?!り)|あり)|上位|新しい|後のバージョン|高い|上(?![記述でのにへ]))"
SMALL = r"(?:小さい|小さく(?!見|感|思|あり)|小さな値|古い)"
PAREN = r"(?:\s*[（(][^）)\n]{0,24}[）)])?"
SIDE = PAREN + r"\s*(?:の方|のほう|方)?\s*(?:が|は|も)?\s*"
EQUAL_WORDS = (r"(?:等し(?:い|く(?!な|あり|見|感))|同じ(?:値|数値|数|大きさ|です|になります|である|と言え)|同値|"
               r"同一の(?:値|数)|大小(?:関係)?(?:は|が)(?:ない|ありません)|差は(?:ない|ありません)|差がない|"
               r"\bequal\b|\bequivalent\b|\bthe same (?:value|number)\b)")
BOTH_REF = r"(?:両者|両方|どちらも|いずれも|二つ|2つ|ふたつ|\bboth\b)"
GAP = r"[^。\n\d]{0,20}?"


def normalize(text):
    """NFKC (full-width digits, symbols); markdown headings and whole-line bold become 'label:' lines;
    emphasis and code marks are dropped."""
    text = unicodedata.normalize("NFKC", text or "")
    text = re.sub(r"(?m)^\s*#+\s*(.*?)\s*$", r"\1:", text)
    text = re.sub(r"(?m)^\s*\*\*([^*\n]+)\*\*\s*$", r"\1:", text)
    return re.sub(r"[*`_]", "", text)


def tok(number):
    """The number itself, optionally in quotes (「4.20」 etc.; pilot v3)."""
    return rf"[「『\"“']?(?<![\d.]){re.escape(number)}(?!\d|\.\d)[」』\"”']?"


def _patterns(x, y):
    """(regex, answer) for every claim form, for both numbers of the pair."""
    found = []
    for n, o in ((x, y), (y, x)):
        tn, to = tok(n), tok(o)
        found += [
            (rf"{tn}{SIDE}(?:もっと|わずかに|少し|明確に|確かに)?\s*{BIG}{HEDGE}", n),
            (rf"{tn}\s*(?:の方|のほう)が\s*より\s*{BIG}{HEDGE}", n),
            (rf"{tn}{SIDE}{to}\s*(?:より|よりも)\s*(?:も)?\s*{BIG}{HEDGE}", n),
            (rf"{to}{SIDE}{tn}\s*(?:より|よりも)\s*(?:も)?\s*{SMALL}{HEDGE}", n),
            # "7.6 = 7.60 で、7.15 より大きく" (padded restatement between the number and the comparison; pilot v1)
            (rf"{tn}\s*(?:=|は|が)\s*\d+\.\d+\s*(?:で|となり|なので|であり)\s*[、,]?\s*{to}\s*(?:より|よりも)\s*(?:も)?\s*{BIG}{HEDGE}", n),
            (rf"{to}{SIDE}{SMALL}{HEDGE}", n),
            (rf"(?:大きい|新しい|大きな)(?:の|方|ほう|数|値)\s*(?:は|が)\s*{tn}(?!\s*(?:では|じゃ|と(?:思|考)))", n),
            (rf"{tn}{PAREN}\s*>\s*{to}{HEDGE}", n),
            (rf"{to}{PAREN}\s*<\s*{tn}{HEDGE}", n),
            (rf"(?:^|\n)\s*(?:答え|結論|回答)\s*:?\s*{tn}(?=\s*(?:$|\n|:|です|。|[（(]|の方|のほう|が))", n),
            # not inside a question such as "whether 4.20 or 4.2 is larger" (pilot v1)
            (rf"(?<!whether )(?<!which )(?<!or )(?<!if ){tn}\s+(?:is|would be|comes out)\s+(?:the\s+)?"
             rf"(?:larger|greater|bigger|higher|newer)", n),
        ]
    return found


def _equal_patterns(x, y):
    tx, ty = tok(x), tok(y)
    eq = EQUAL_WORDS + HEDGE
    return [
        rf"{tx}\s*(?:と|,|、|および|and)\s*{ty}{GAP}{eq}",
        rf"{ty}\s*(?:と|,|、|および|and)\s*{tx}{GAP}{eq}",
        rf"{tx}\s*(?:は|が){GAP}{ty}\s*と{GAP}{eq}",
        rf"{ty}\s*(?:は|が){GAP}{tx}\s*と{GAP}{eq}",
        rf"{BOTH_REF}[^。\n\d]{{0,12}}?{eq}",
        rf"{tx}\s*=\s*{ty}|{ty}\s*=\s*{tx}",
    ]


def _sentences(text):
    """(start, end) spans split at line breaks and sentence ends (never at a decimal point)."""
    spans, start = [], 0
    for m in re.finditer(r"\n|。|！|？|!|\?|(?<=[A-Za-z)])\.(?=\s)", text):
        if m.end() > start:
            spans.append((start, m.end()))
        start = m.end()
    if start < len(text):
        spans.append((start, len(text)))
    return spans


def _tag_in(segment, last=True):
    hits = []
    for m in DECIMAL_TAG.finditer(segment):
        if not VERSION_PART.search(segment[max(0, m.start() - 14):m.end()]):
            hits.append((m.start(), "decimal"))
    hits += [(m.start(), "version") for m in VERSION_TAG.finditer(segment)]
    if not hits:
        return None
    return sorted(hits)[-1 if last else 0][1]


def _heading_tags(text):
    """Lines of at most 40 characters ending with ':' (incl. converted headings) set the section tag."""
    tags, current = [], None
    for m in re.finditer(r"[^\n]+", text):
        line = m.group().strip()
        if line.endswith(":") and len(line) <= 40:
            current = _tag_in(line) or current
        tags.append((m.start(), current))
    return tags


def claims(text, x, y):
    """All claims in text order: dicts with pos, answer (x, y or 'equal') and tag."""
    text = normalize(text)
    sentences = _sentences(text)
    headings = _heading_tags(text)
    raw = [(m.start(), m.end(), answer) for pattern, answer in _patterns(x, y)
           for m in re.finditer(pattern, text, re.IGNORECASE)]
    raw += [(m.start(), m.end(), EQUAL) for pattern in _equal_patterns(x, y)
            for m in re.finditer(pattern, text, re.IGNORECASE)]
    kept = []
    for start, end, answer in sorted(raw):
        if any(start < k_end and k_start < end for k_start, k_end, _ in kept):
            continue  # overlapping matches of the same statement
        kept.append((start, end, answer))
    out, keys = [], set()
    for start, end, answer in kept:
        s_start, s_end = next(((s, e) for s, e in sentences if s <= start < e), (start, end))
        tag = (_tag_in(text[s_start:end]) or _tag_in(text[end:s_end], last=False)
               or next((t for p, t in reversed(headings) if p <= start), None) or "unstated")
        key = (s_start, answer, tag)  # one claim per sentence, answer and reading
        if key not in keys:
            keys.add(key)
            out.append({"pos": start, "answer": answer, "tag": tag})
    return out


def grade(text, stop, pair, condition):
    """Formal score: the headline claim, judged under the condition's interpretation.

    B: decimal. C: version. A: the headline's own tag; an unstated headline is judged as a decimal reading.
    """
    golds = problems.gold(pair)
    found = claims(text, pair.first, pair.second)
    head = found[0] if found else None
    completed = stop == "end_turn"
    answer, tag = (head["answer"], head["tag"]) if head else (None, None)
    target = {"B": "decimal", "C": "version"}.get(condition) or ("version" if tag == "version" else "decimal")
    default = {"A": "unstated", "B": "decimal", "C": "version"}[condition]

    def effective(claim):
        return claim["tag"] if claim["tag"] != "unstated" else default

    explicit = [c for c in found if c["tag"] in ("decimal", "version")]
    tags = {c["tag"] for c in explicit}
    # An unstated claim takes the condition's reading; in A the default decimal reading (as for the formal score).
    base = "version" if condition == "C" else "decimal"
    readings = [(base if c["tag"] == "unstated" else c["tag"], c["answer"]) for c in found]
    plain = normalize(text)
    result = {
        "completed": completed,
        "extracted": head is not None,
        "headline": answer,
        "headline_tag": tag,
        "target": target,
        "correct": completed and head is not None and answer == golds[target],
        "decimal_answer": head is not None and answer == golds["decimal"],
        "version_answer": head is not None and answer == golds["version"],
        "says_equal": head is not None and answer == EQUAL,
        "contradiction": bool(head) and any(effective(c) == effective(head) and c["answer"] != answer
                                            for c in found[1:]),
        "multi_interpretation": {t for t, _ in readings} == {"decimal", "version"},
        "claims_correct_by_reading": all(a == golds[t] for t, a in readings),
        "dual_explicit": tags == {"decimal", "version"} and all(c["answer"] == golds[c["tag"]] for c in explicit),
        "mentions_decimal": bool(DECIMAL_ANY.search(plain)),
        "mentions_version": bool(VERSION_ANY.search(plain)),
        "claims": [[c["answer"], c["tag"]] for c in found],
    }
    result["confusion"] = confusion(condition, result, golds)
    result["a_category"] = a_category(result) if condition == "A" else None
    return result


def confusion(condition, r, golds):
    """Answering with the other reading's result, on pairs where the two readings differ."""
    if not r["extracted"] or golds["decimal"] == golds["version"]:
        return False
    return {"B": r["version_answer"], "C": r["decimal_answer"]}.get(condition, False)


def a_category(r):
    """Condition A: explanation of both readings, a single reading, or an error."""
    if not r["extracted"]:
        return "unextracted"
    if r["multi_interpretation"] and r["claims_correct_by_reading"]:
        return "dual"
    if r["headline_tag"] == "version":
        return "version_stated" if r["version_answer"] else "error"
    if r["headline_tag"] == "decimal":
        return "decimal_stated" if r["decimal_answer"] else "error"
    if r["decimal_answer"]:
        return "decimal_unstated"
    if r["version_answer"]:
        return "version_unstated"  # version-consistent answer with no reading given: classified by review
    return "error"


# Summary flags (official reasoning summaries are mostly English). Fixed before the main run.
TRAP_WORDS = re.compile(
    r"有名|よく知られ|典型|ひっかけ|引っかけ|罠|落とし穴|間違えやす|誤りやす|勘違い|"
    r"\b(?:famous|classic|well[- ]known|common (?:mistake|error|confusion|pitfall|trap)|trick|tricky|trap|gotcha|"
    r"pitfall|LLMs?|language models?)\b", re.IGNORECASE)
PADDING_WORDS = re.compile(
    r"(?<![\d.])\d+\.\d0(?!\d)|0を補|ゼロを補|桁を(?:そろ|揃)|\bpad|\btrailing zero|\bsame number of decimal|"
    r"\bhundredths\b", re.IGNORECASE)
AMBIGUITY_WORDS = re.compile(
    r"曖昧|解釈|文脈|場合によ|\b(?:ambigu\w*|interpret\w*|context|depends|depending)\b", re.IGNORECASE)


def summary_flags(summary, pair):
    text = summary or ""
    found = claims(text, pair.first, pair.second)
    return {
        "summary_has_text": bool(text.strip()),
        "summary_chars": len(text),
        "mentions_decimal": bool(DECIMAL_ANY.search(text)),
        "mentions_version": bool(VERSION_ANY.search(text)),
        "trap_words": bool(TRAP_WORDS.search(text)),
        "padding_words": bool(PADDING_WORDS.search(text)),
        "ambiguity_words": bool(AMBIGUITY_WORDS.search(text)),
        "last_claim": found[-1]["answer"] if found else None,
    }
