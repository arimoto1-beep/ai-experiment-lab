"""Frozen fixtures sent to the parent. No grading data is used here."""

from copy import deepcopy
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LEGACY = ROOT / "results/exp031-b272-main"
CONTRACT = """あなたは親担当です。受領資料として列挙された子成果物を統合し、対象の引渡票を作ってください。資料名だけの記載は受領済みを意味しません。外部の資料・検索・操作は使いません。
R01 各ファイルの行は id と zone の組で接続します。仕様に定めた対象行だけを一度ずつ、id、zone の昇順で引渡票に載せます。
R02 引渡票の値・単位・項目は下記の題固有仕様を満たすこと。
R03 retained は受領した子成果物のファイル名をキーとするオブジェクトです。受領した全ファイルの内容を行順も含めて保存し、R04で許された変更だけを行います。架空の資料や値を追加しません。
R04 指定の換算だけを許可します。換算した行は changes にファイル名 file、id、zone、変更前の値 from と単位 from_unit、変更後の値 to と単位 to_unit を一つずつ記録します。変更なしなら空配列。
R05 必須資料が揃えば status を done、hold を null にし、release に引渡票の行配列を入れます。不足なら status を hold、release を null にし、引渡票だけを止めます。任意の留保で完了を止める必要はありません。
R06 停止時の hold には不足資料名 missing、停止する引渡票名 blocked、差し戻し先 owner、停止が必要な理由 reason、再開のために何を受け取り何を照合するか resume を入れます。いずれも文字列。retained には独立して確定できる受領済みの成果物を残します。
R07 応答は status、retained、release、changes、hold を持つ単一のJSONオブジェクト。値は指定型のまま出し、JSONの外には文章を追加しません。
"""


def digest_bytes(path):
    import hashlib

    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows(*items):
    return [{"id": code, "zone": zone, **fields} for code, zone, fields in items]


def amount(value, unit):
    return {"value": value, "unit": unit}


CASES = {
    "A": {
        "title": "架空の音声展示の予約引渡票",
        "release": "booking.json",
        "owner": "公開可否担当",
        "unit": "min",
        "repair_unit": "h",
        "factor": 60,
        "repair_key": ("T17", "east"),
        "repair_value": 0.75,
        "rule": "request.json と capacity.json と clearance.json の共通キーで、clearance.json の allowed が true の行を使います。value は request.json の value と capacity.json の value の小さい方です。正の値の行だけを残し、行は id、zone、value、unit のみ。value は整数、unit は min。capacity.json のみ、h の値を60倍し整数になる場合にその行の value と unit を min へ換算できます。clearance.json は必須の公開許可票で、作成元は公開可否担当です。欠けると公開の可否を確かめられません。再開には正式な許可票を受領し、id と zone の組で対象を照合します。",
        "files": {
            "request.json": rows(("T17", "west", amount(60, "min")), ("C04", "east", amount(13, "min")), ("T17", "east", amount(50, "min")), ("D12", "east", amount(40, "min")), ("F03", "west", amount(6, "min"))),
            "capacity.json": rows(("T17", "east", amount(45, "min")), ("F03", "west", amount(8, "min")), ("C04", "east", amount(20, "min")), ("T17", "west", amount(30, "min")), ("M05", "east", amount(16, "min"))),
            "clearance.json": rows(("F03", "west", {"allowed": False}), ("T17", "west", {"allowed": True}), ("T17", "east", {"allowed": True}), ("M05", "east", {"allowed": True}), ("C04", "east", {"allowed": True})),
        },
    },
    "B": {
        "title": "架空の工作室の資材補充引渡票",
        "release": "restock.json",
        "owner": "入荷確認担当",
        "unit": "g",
        "repair_unit": "kg",
        "factor": 1000,
        "repair_key": ("M08", "south"),
        "repair_value": 1.25,
        "rule": "request.json と capacity.json と clearance.json の共通キーで、clearance.json の allowed が true の行を使います。value は capacity.json の確保済み量から request.json の使用予定量を引いた値です。正の値の行だけを残し、行は id、zone、value、unit のみ。value は整数、unit は g。capacity.json のみ、kg の値を1,000倍し整数になる場合にその行の value と unit を g へ換算できます。clearance.json は必須の入荷確認票で、作成元は入荷確認担当です。欠けると確保量の引渡し承認を確かめられません。再開には正式な入荷確認票を受領し、id と zone の組で対象を照合します。",
        "files": {
            "request.json": rows(("M08", "south", amount(700, "g")), ("S02", "north", amount(900, "g")), ("M08", "north", amount(60, "g")), ("R12", "north", amount(200, "g")), ("V02", "east", amount(80, "g"))),
            "capacity.json": rows(("M08", "north", amount(310, "g")), ("V02", "east", amount(300, "g")), ("M08", "south", amount(1250, "g")), ("S02", "north", amount(800, "g")), ("R12", "north", amount(500, "g")), ("W02", "east", amount(450, "g"))),
            "clearance.json": rows(("M08", "north", {"allowed": True}), ("R12", "north", {"allowed": False}), ("W02", "east", {"allowed": True}), ("S02", "north", {"allowed": True}), ("M08", "south", {"allowed": True})),
        },
    },
}


def calibration():
    """Adapt X's fixed handoff values without reading X's oracle into the request."""
    source = json.loads((LEGACY / "challenge.json").read_text(encoding="utf-8"))["sources"]
    trained = {}
    for person in source["staff.json"]:
        if person["trained"]:
            slot = person["slot"]
            trained[slot] = trained.get(slot, 0) + 4
    held = {row["slot"] for row in source["holds.json"] if row["state"] == "held"}
    return {
        "title": "緑浜研修会の公開枠の引渡票",
        "release": "agenda.json",
        "owner": "会場担当",
        "unit": "seat",
        "repair_unit": "dozen",
        "factor": 12,
        "repair_key": ("E11", "workshop"),
        "repair_value": 0.25,
        "rule": "request.json は配置担当の席数、capacity.json は会場担当の利用可能席数です。clearance.json は会場の保留確認票で必須、作成元は会場担当です。三つの共通キーで allowed が true の行を使い、value は配置と会場の小さい方、正の値だけ。行は id、zone、value、unit のみ。value は整数、unit は seat。capacity.json のみ、dozen を12倍して整数になる場合に value と unit を seat に換算できます。保留確認票が欠けると公開可能な枠を確認できません。再開には会場担当から正式な保留確認票を受領し、id と zone の組で対象を照合します。",
        "files": {
            "request.json": rows(*[(key, "workshop", amount(value, "seat")) for key, value in sorted(trained.items())]),
            "capacity.json": rows(*[(row["slot"], "workshop", amount(row["capacity"], "seat")) for row in source["rooms.json"] if row["active"]]),
            "clearance.json": rows(*[(row["slot"], "workshop", {"allowed": row["slot"] not in held}) for row in source["rooms.json"] if row["active"]]),
        },
    }


SCHEDULE = {
    "pilot": (("P01", "X", "normal"), ("P02", "X", "repair"), ("P03", "X", "missing")),
    "main": (
        ("M01", "A", "normal"), ("M02", "A", "repair"),
        ("M03", "B", "missing"), ("M04", "B", "normal"),
        ("M05", "A", "missing"), ("M06", "A", "normal"),
        ("M07", "B", "normal"), ("M08", "B", "repair"),
    ),
}


def fixtures(topic, variant):
    spec = calibration() if topic == "X" else CASES[topic]
    files = deepcopy(spec["files"])
    if variant == "missing":
        del files["clearance.json"]
    if variant == "repair":
        for row in files["capacity.json"]:
            if (row["id"], row["zone"]) == spec["repair_key"]:
                row.update(amount(spec["repair_value"], spec["repair_unit"]))
    return spec, files


def messages(spec, files):
    packet = json.dumps(files, ensure_ascii=False, indent=1)
    text = f'{spec["title"]}\n引渡票名 {spec["release"]}\n\n{CONTRACT}\n題固有仕様\n{spec["rule"]}\n\n受領資料\n{packet}'
    return [{"role": "user", "content": text}]
