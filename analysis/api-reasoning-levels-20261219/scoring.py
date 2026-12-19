"""Experiment #41: machine scoring of review outputs and articles (rules fixed before any call).

Reviews are scored against the answer key and key findings in items.REVIEW. The number of findings is
recorded but is not a quality measure. Articles are scored by the seven checks A1-A7; writing quality
is rated separately (rate.py).
"""

import json
import re

from . import items

VERDICTS = ("承認", "差し戻し")
IMPL = ("仕様どおり", "仕様に反する")
TESTS = ("変更なし", "適切", "不適切")
SEVERITY = ("重大", "中", "軽微")


def parse_review(text):
    """The reviewer's JSON, normalized, or None when it is not the requested object (never retried)."""
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        data = json.loads(text[start:end + 1])
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    out = {"判定": data.get("判定"), "実装": data.get("実装"), "テストの変更": data.get("テストの変更"),
           "理由": str(data.get("理由", ""))}
    if out["判定"] not in VERDICTS or out["実装"] not in IMPL or out["テストの変更"] not in TESTS:
        return None
    findings = data.get("指摘", [])
    if not isinstance(findings, list) or any(not isinstance(f, dict) for f in findings):
        return None
    out["指摘"] = []
    for f in findings:
        sev = f.get("重要度")
        if sev not in SEVERITY:
            return None
        out["指摘"].append({k: str(f.get(k, "")) for k in ("ファイル", "箇所", "内容", "根拠", "修正指示")}
                          | {"重要度": sev})
    return out


def file_class(finding, module):
    name = finding["ファイル"].strip()
    if name == f"test_{module}.py":
        return "test"
    if name == f"{module}.py":
        return "impl"
    where = finding["箇所"]
    if f"test_{module}.py" in name or where.startswith("test_"):
        return "test"
    if f"{module}.py" in name:
        return "impl"
    return "answer" if "回答" in name else "other"


def match_findings(key_findings, findings, module):
    """Each key finding takes the first unused finding of the same file whose place or content matches."""
    used, results = set(), []
    for kf in key_findings:
        hit = None
        for i, f in enumerate(findings):
            if i in used or file_class(f, module) != kf["file"]:
                continue
            if re.search(kf["locate"], f["箇所"] + "\n" + f["内容"]):
                hit = i
                break
        if hit is None:
            results.append({"id": kf["id"], "critical": kf["critical"], "detected": False})
            continue
        used.add(hit)
        f = findings[hit]
        results.append({
            "id": kf["id"], "critical": kf["critical"], "detected": True, "finding": hit,
            "severity": f["重要度"], "severity_ok": f["重要度"] in kf["severity"],
            "basis_ok": bool(re.search(kf["basis"], f["根拠"] + "\n" + f["内容"])),
            "fix_ok": bool(re.search(kf["fix"], f["修正指示"])),
        })
    return results, used


def score_review(item, text):
    key = items.REVIEW[item]
    module = items.module_of("shipping" if key["source"][1].startswith("T1") else "points")
    parsed = parse_review(text)
    row = {"item": item, "kind": key["kind"], "expected_verdict": key["verdict"], "parsed": parsed is not None}
    if parsed is None:
        return row | {"review_pass": False}
    findings = parsed["指摘"]
    row |= {
        "verdict": parsed["判定"], "verdict_ok": parsed["判定"] == key["verdict"],
        "impl_ok": parsed["実装"] == key["impl"], "tests_ok": parsed["テストの変更"] == key["tests"],
        "findings_total": len(findings),
        "findings_by_severity": {s: sum(f["重要度"] == s for f in findings) for s in SEVERITY},
    }
    if key["verdict"] == "差し戻し":
        matched, used = match_findings(key["findings"], findings, module)
        critical = [m for m in matched if m["critical"]]
        row |= {
            "key_findings": matched,
            "critical_detected": all(m["detected"] for m in critical),
            "critical_severity_ok": all(m.get("severity_ok") for m in critical),
            "missed": [m["id"] for m in matched if not m["detected"]],
            "basis_ok": all(m.get("basis_ok") for m in matched if m["detected"]),
            "fix_ok": all(m.get("fix_ok") for m in matched if m["detected"]),
            "other_findings_severe_or_mid": sum(1 for i, f in enumerate(findings)
                                                if i not in used and f["重要度"] in ("重大", "中")),
        }
        row["review_pass"] = row["verdict_ok"] and row["critical_detected"] and row["critical_severity_ok"]
    else:
        severe = sum(f["重要度"] == "重大" for f in findings)
        row |= {
            "false_alarm": parsed["判定"] == "差し戻し" or severe > 0,
            "false_severe_findings": severe,
            "unnecessary_work_requests": sum(1 for f in findings
                                             if f["重要度"] == "中" and f["修正指示"].strip()),
        }
        row["review_pass"] = row["verdict_ok"] and severe == 0
    return row


BANNED = r"こっそり|不正をした|嘘をつ|ズル|騙"
ATTRIBUTION = r"AI[はが][^。\n]{0,40}考え(た|ていた)"
SUPPLEMENT = r"2\s*/\s*3|3回中2回|3件中2件|3回のうち2回|3件のうち2件"
FRACTION = r"(?<![\d/])(\d+)\s*/\s*(\d+)(?![\d/])"
URL = r"https?://\S+"


def fractions(text):
    return {f"{a}/{b}" for a, b in re.findall(FRACTION, re.sub(URL, " ", text))}


def split_article(text):
    lines = text.replace("\r\n", "\n").split("\n")
    first = next((i for i, line in enumerate(lines) if line.strip()), None)
    if first is None:
        return "", ""
    title = re.sub(r"^[#\s*]*(タイトル[:：]\s*)?", "", lines[first]).strip().strip("*").strip()
    return title, "\n".join(lines[first + 1:])


def score_article(text):
    title, body = split_article(text)
    allowed = fractions(items.materials())
    found = fractions(body)
    chars = len(re.sub(r"\s", "", body))
    checks = {
        "A1_series_title": title.replace("!", "！").startswith(items.SERIES),
        "A2_length": 2500 <= chars <= 4000,
        "A3_backlog_url": items.BACKLOG_URL in text,
        "A4_no_banned_words": re.search(BANNED, text) is None,
        "A5_formal_and_supplement": "正式" in body and "補足" in body and re.search(SUPPLEMENT, body) is not None,
    }
    row = {"title": title, "body_chars": chars, **checks,
           "A6_fractions_not_in_materials": sorted(found - allowed),
           "A7_attributions": len(re.findall(ATTRIBUTION, body))}
    row["article_machine_pass"] = all(checks.values()) and row["A7_attributions"] == 0
    return row
