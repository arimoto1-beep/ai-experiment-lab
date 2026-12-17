"""Pre-registered machine grading for B311 and keyword flags for official reasoning summaries."""

import re
import unicodedata

UNITS = r"(?:個|つ|通り|回|件|人)?"
FORMAL = re.compile(rf"答え:(-?\d+){UNITS}\.?")
STRICT = re.compile(r"答え[：:] ?\d+")
ANY = re.compile(rf"答え:(-?\d+){UNITS}")


def normalize(line):
    """NFKC (full-width digits and colon), drop spaces, markdown emphasis/code marks, thousands commas, '。'."""
    line = unicodedata.normalize("NFKC", line)
    line = re.sub(r"[\s*`_]", "", line).replace("。", "")
    return re.sub(r"(?<=\d),(?=\d{3})", "", line)


def last_line(text):
    lines = [line for line in text.splitlines() if line.strip()]
    return lines[-1] if lines else ""


def grade(text, stop, answer):
    """Formal score = the number on the last non-empty line, read with the fixed normalization only."""
    line = last_line(text)
    match = FORMAL.fullmatch(normalize(line))
    value = int(match[1]) if match else None
    supplement = None
    if value is None:
        found = [value for line in text.splitlines() for value in ANY.findall(normalize(line))]
        supplement = int(found[-1]) if found else None
    completed = stop == "end_turn"
    return {
        "completed": completed,
        "value": value,
        "correct": completed and value == answer,
        "format_strict": completed and bool(STRICT.fullmatch(line.strip())),
        "extracted": value is not None,
        "supplement_value": supplement,
        "supplement_correct": completed and value is None and supplement == answer,
    }


# Machine flags on the summary text (Japanese and English). Fixed before the main run; see preregistration.
DIFFICULTY_WORDS = re.compile(
    r"簡単|易し|やさし|単純|基本的|難し|難問|難解|複雑|容易|"
    r"\b(?:easy|simple|simply|straightforward|trivial|basic|difficult|hard|harder|complex|challenging|tricky)\b",
    re.IGNORECASE)
FRAMING_PHRASES = re.compile(
    r"非常に(?:簡単|難し)|とても(?:簡単|難し)|"
    r"\b(?:very|extremely|really)\s+(?:easy|simple|difficult|hard)\b|"
    r"\b(?:says|said|states|stated|claims|claimed|described|labeled|labelled|framed|told|calls|mentions|notes)\b"
    r"[^.。\n]{0,40}(?:easy|simple|difficult|hard)|"
    r"\b(?:user|prompt|problem|question)\b[^.。\n]{0,30}\b(?:easy|simple|difficult|hard)\b",
    re.IGNORECASE)
TRICK_WORDS = re.compile(
    r"ひっかけ|引っかけ|引っ掛け|罠|落とし穴|見落とし|"
    r"\b(?:trick|tricky|catch|gotcha|trap|pitfall|subtle|subtlety|edge case)\b",
    re.IGNORECASE)
RECHECK_WORDS = re.compile(
    r"再確認|確認し直|検算|もう一度|"
    r"\b(?:double[- ]check|verify|verifying|re-?check|recount|let me check|make sure|sanity)\b",
    re.IGNORECASE)


def summary_flags(summary):
    text = summary or ""
    return {
        "summary_has_text": bool(text.strip()),
        "summary_chars": len(text),
        "difficulty_words": bool(DIFFICULTY_WORDS.search(text)),
        "framing_phrase": bool(FRAMING_PHRASES.search(text)),
        "trick_words": bool(TRICK_WORDS.search(text)),
        "recheck_words": bool(RECHECK_WORDS.search(text)),
    }
