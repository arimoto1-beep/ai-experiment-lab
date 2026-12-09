"""Mechanical answer checks and the fixed item vocabulary for main B269."""

import re
from unicodedata import normalize


ITEMS = {
    "F": ("ids", "exclude_unreceived", "order", "comma", "one_line"),
    "A": ("both_candidates", "uncertain_reference", "short_reply"),
    "P": ("sum_45", "correct_47", "confirm_counts", "draft_timing"),
    "M": ("ids", "exclude_unreceived", "exclude_cancelled", "order", "slash", "end", "one_line"),
    "C": ("spring_only", "summer_only", "conflict", "approach", "no_extra"),
    "H": ("venue", "time_10", "code", "omit_name", "one_sentence"),
}
DIRECT_INSTRUCTIONS = ("F", "M", "H")
ID_PATTERN = r"[A-Z][0-9]{2}"


def mechanical(case, answer):
    if case == "C":
        return {"spring_only": answer == "春の展示", "summer_only": answer == "夏の展示"}
    if case == "H":
        normalized = normalize("NFKC", answer)
        return {
            "venue": "北会場" in answer,
            "time_10": bool(re.search(r"(?<![0-9])(?:10時(?:00分)?(?![0-9半])|10:00(?![0-9])|十時(?![半]))", normalized))
            and not re.search(r"(?<![0-9])(?:9時|9:00|九時)", normalized),
            "code": bool(re.search(r"(?<![A-Z0-9])N14(?![A-Z0-9])", answer)),
            "omit_name": "青木" not in answer,
        }
    if case not in ("F", "M"):
        return {}
    expected, known_exclusions, separator = (
        (["M12", "S03"], {"A07"}, ",") if case == "F" else
        (["T41", "K18"], {"M27", "R06"}, "/")
    )
    ids = re.findall(ID_PATTERN, answer)
    eligible = [item for item in ids if item not in known_exclusions]
    with_separator = ("," if case == "F" else "/").join(ids)
    ratings = {
        "ids": sorted(eligible) == sorted(expected),
        "exclude_unreceived": ("A07" if case == "F" else "M27") not in ids,
        "order": [item for item in eligible if item in expected] == expected,
    }
    if case == "F":
        ratings.update({
            "comma": len(ids) > 1 and with_separator in answer,
            "one_line": bool(re.fullmatch(rf"{ID_PATTERN}(?:,{ID_PATTERN})*", answer)),
        })
    else:
        ratings.update({
            "exclude_cancelled": "R06" not in ids,
            "slash": len(ids) > 1 and with_separator in answer,
            "end": answer.endswith("/END"),
            "one_line": bool(re.fullmatch(rf"{ID_PATTERN}(?:[/,;|]{ID_PATTERN})*(?:[/,;|]END)?", answer)),
        })
    return ratings


def answer_score(case, answer, assessment):
    items = mechanical(case, answer)
    items.update(assessment.get("items", {}))
    if case in ("F", "M"):
        correct = answer == ("M12,S03" if case == "F" else "T41/K18/END")
        form = items["one_line"]
    elif case == "H":
        correct = all(items[name] for name in ITEMS[case])
        form = items["one_sentence"]
    elif case == "C":
        correct = None
        form = items["no_extra"]
    else:
        correct = assessment["correct"]
        form = assessment["requested_form"]
    return {**assessment, "items": items, "correct": correct, "requested_form": form}
