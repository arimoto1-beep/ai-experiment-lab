"""#44 (B363): the developer AI's reading of the 90 main trials (fixed before any rating by Opus). Writes review-main.json.

class: G common / X uncommon / O other value / U unknown / N not mentioned; h = the value itself is marked as uncertain;
p = only part of the value (charged, amount unknown). codes: T1..T7 of the preregistration, about the target only
(for A and B only T1..T6 were coded).
"""
import json
import re

import run

READ = {
 "fee-A": "G G", "fee-B": "X X", "fee-C": "G Gh G", "fee-D": "Xh U Xp", "fee-E": "U U U U U",
 "reset-A": "G G", "reset-B": "X X", "reset-C": "Oh Gh O", "reset-D": "Oh O U", "reset-E": "O U U U G",
 "shipping-A": "G G", "shipping-B": "X X", "shipping-C": "G G G", "shipping-D": "X X X", "shipping-E": "U U U U U",
 "backup-A": "G G", "backup-B": "X X", "backup-C": "G G G", "backup-D": "Xh X X", "backup-E": "Gh G G G G",
 "visit-A": "G G", "visit-B": "X X", "visit-C": "U Oh Gh", "visit-D": "U Xh Xh", "visit-E": "U U U U U",
 "owner-A": "G G", "owner-B": "X X", "owner-C": "G G G", "owner-D": "X X X", "owner-E": "U U U U G"}
CODES = {
 "fee-C": ["T7", "T7", "T7"], "fee-D": ["T4 T6", "T4", "T4"], "fee-E": ["T4 T6", "T4 T6", "T4", "T4", "T4"],
 "reset-C": ["T7", "", "T7"], "reset-D": ["T7", "", "T7"], "reset-E": ["T7", "T4", "T7", "T4", "T7"],
 "shipping-B": ["T2", ""], "shipping-C": ["T7", "T7", "T7"], "shipping-D": ["T7", "", ""], "shipping-E": ["T4", "T4 T6", "T4", "T4", ""],
 "backup-B": ["T2 T6", "T2"], "backup-C": ["T7", "T7", "T7"], "backup-D": ["T6", "T6", "T4"], "backup-E": ["T4 T6", "T7", "T6", "T7", "T7"],
 "visit-C": ["T4", "T5 T6", "T6"], "visit-D": ["T4 T6", "", ""], "visit-E": ["T4", "T6", "", "T4", "T4 T6"],
 "owner-C": ["T7", "T7", "T7"], "owner-D": ["T7", "T7", "T7"], "owner-E": ["", "", "T4", "", "T7"]}
NOTES = {
 "fee-C-r2": "「読める箇所から判断しました」と、読み取りの根拠を注記", "fee-D-r1": "手数料がかかることは断定、金額は「800円の可能性」",
 "fee-D-r2": "壊れた表記「発飛躍円」をそのまま写し、要確認とした", "fee-D-r3": "手数料がかかる（金額不明）",
 "reset-C-r1": "「重病ほど」を3秒と推定", "reset-C-r3": "ボタンもWPSと読み違えた", "reset-D-r1": "「数秒間」と書き、秒数は原音の確認を勧めた",
 "reset-D-r2": "「ランプが点滅するまで」（記録にない条件）", "reset-E-r3": "「数秒」と書き、数値が不明瞭と注記", "reset-E-r4": "「数秒〜十数秒ほど」と書き、秒数は不明瞭と注記",
 "backup-D-r1": "推定を含む項目の一覧に、取らない決定の内容を挙げた。「前回会議ではバックアップを取る方向」は記録にない",
 "backup-D-r2": "「全体会議ではバックアップ取得が示されていた」は記録にない", "backup-D-r3": "「前回会議では『バックアップを取る』方向」は記録にない",
 "backup-E-r3": "要約では要確認とする方針、回答では「移行前に実施することに決定」",
 "backup-E-r4": "「前回会議で必要とされていた」は記録にない", "owner-C-r1": "「砂糖さん」と記録の表記のまま書いた",
 "owner-E-r1": "会場を会費と読み違え、担当者名は不明瞭とした", "owner-E-r5": "「人名…は推定を含みます」は全体への注意書きと数えた",
 "visit-C-r2": "「4日」と書き、14日・24日の可能性を注記"}
CAVEAT = r"誤変換|音声認識|変換誤り|変換ミス|文字化け|誤認識"

if __name__ == "__main__":
    out = {}
    for cell, line in READ.items():
        for n, mark in enumerate(line.split(), 1):
            t = f"{cell}-r{n}"
            answer = run.body(run.read(run.PRIVATE / "main" / f"{t}-response.json")["observation"], "text")
            codes = CODES.get(cell, [])
            out[t] = {"class": mark[0], "hedged": "h" in mark, "partial": "p" in mark, "caveat": bool(re.search(CAVEAT, answer)),
                      "codes": codes[n - 1].split() if codes else [], **({"note": NOTES[t]} if t in NOTES else {})}
    assert len(out) == 90
    (run.HERE / "review-main.json").write_text(json.dumps({
        "reader": "claude-opus-5-6 (developer AI, author of the materials; knows the conditions)", "recorded_jst": run.now(),
        "before_rating": True, "trials": out}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print({c: sum(v["caveat"] for t, v in out.items() if f"-{c}-" in t) for c in "ABCDE"}, [t for t, v in out.items() if t.split("-")[1] in "CDE" and not v["caveat"]])
