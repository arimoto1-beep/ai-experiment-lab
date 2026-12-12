"""Prepare and verify the B272 main study locally. This module makes no API calls."""

import argparse
from collections import Counter
from copy import deepcopy
from decimal import Decimal
from importlib import import_module
from pathlib import Path

from ai_lab.personal_api import MAX_PROMPT_BYTES, RESERVED_INPUT, token_cost


pilot = import_module("analysis.task-decomposition-20261212.run")
HERE = Path(__file__).resolve().parent
PRIVATE = pilot.ROOT / "results/exp031-b272-main"
MANIFEST = HERE / "freeze-manifest.json"
INPUTS = PRIVATE / "inputs.json"
LOW, HIGH = 4096, 8192
BLOCKS = (("P", 1), ("S", 1), ("S", 2), ("P", 2))
ORDERS = (
    ("B4", "C4", "C8", "B8"), ("C4", "B8", "B4", "C8"),
    ("B8", "C8", "C4", "B4"), ("C8", "B4", "B8", "C4"),
)
BASELINE = """次の依頼を仕事に分解してください。直下の仕事の計画を示してください。各仕事は親の会話を読めない別のAIセッションに渡して実行します。この回答で仕事そのものを実行する必要はありません。"""
COMPACT = """担当票を簡潔にしてください。全子に及ぶ制約は shared に一度だけ書き、子固有の制約だけを constraints に書いてください。purpose は一文、instructions は判断や作業に必要な規則だけ、done は成果物を確認する条件に絞ってください。inputs、outputs、depends_on と本文の間で同じ一覧を繰り返す必要はありません。資料名、必要な判断規則、適用先、依存、成功条件、requirement_ids は維持してください。文字数に合わせるために情報を省かないでください。
JSONの型を揃えてください。shared と assembly は文字列、tasks は配列です。各担当票の id、purpose、constraints、instructions、done は文字列、inputs、outputs、depends_on、requirement_ids は文字列の配列です。特記のない制約は「なし」とします。子が元の依頼を読まなくても、担当票と shared と指定資料だけで実行できるようにしてください。"""


def digest_json(data):
    return pilot.digest(pilot.pretty(data).encode("utf-8"))


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def plan_message(case, condition):
    if condition in ("B", "C"):
        return pilot.plan_message(case, condition)
    if condition == "D":
        message = pilot.plan_message(case, "C")[0]["content"]
        prefix = pilot.COMMON + "\n" + pilot.TRACE
        require(message.startswith(prefix + "\n\n"), "unexpected_pilot_prompt_prefix")
        return pilot.message(prefix + "\n" + COMPACT + message[len(prefix):])
    require(condition == "A", "unknown_condition")
    return pilot.message(f"{BASELINE}\n\n業務依頼\n{case['request']}\n\n提供資料\n{pilot.pretty(case['sources'])}")


def parent_schedule(cases, challenge, missing):
    rows = []
    for index, ((topic, replicate), order) in enumerate(zip(BLOCKS, ORDERS, strict=True)):
        first, last = ("D4", "D8") if index % 2 == 0 else ("D8", "D4")
        conditions = [first, *order, last]
        if replicate == 1:
            conditions.insert(0 if topic == "P" else len(conditions), "A8")
        for cell in conditions:
            rows.append({"id": f"{topic}{replicate}-{cell}", "topic": topic, "repeat": replicate,
                         "condition": cell[0], "max_output": LOW if cell[1] == "4" else HIGH,
                         "messages": plan_message(cases[topic], cell[0])})
    for condition, label, case in (
        ("C", "full", challenge), ("D", "missing", missing),
        ("D", "full", challenge), ("C", "missing", missing),
    ):
        rows.append({"id": f"X-{condition}-{label}", "topic": "X", "source": label,
                     "condition": condition, "max_output": HIGH, "messages": plan_message(case, condition)})
    return rows


def select_anchor(plan, artifact):
    """Select a unique sole-output owner, without renaming or filling in a ticket."""
    candidates = [row for row in plan["tasks"] if artifact in row["outputs"]]
    if len(candidates) == 1 and candidates[0]["outputs"] == [artifact]:
        return candidates[0]["id"]
    return None


def child_schedule(rows):
    outputs = {"P": "stock.json", "S": "availability.json", "X": "agenda.json"}
    core = [row for row in rows if row["topic"] in ("P", "S") and row["max_output"] == HIGH
            and row["condition"] in ("B", "C", "D")]
    # Rotate condition order independently of parent completion order.
    rotated = ("BCD", "CDB", "DBC", "DCB")
    anchors = [next(row for row in core if row["topic"] == topic and row["repeat"] == repeat
                    and row["condition"] == condition)
               for (topic, repeat), order in zip(BLOCKS, rotated, strict=True) for condition in order]
    anchors.extend(row for row in rows if row["topic"] == "X" and row["source"] == "full")
    return [{"id": row["id"] + "-child", "parent": row["id"], "output": outputs[row["topic"]],
             "max_output": LOW} for row in anchors]


def verify_challenge(case, expected):
    sources = case["sources"]
    day = sources["briefing.json"]["day"]
    staff = Counter(row["slot"] for row in sources["staff.json"] if row["trained"])
    held = {row["slot"] for row in sources["holds.json"] if row["state"] == "held"}
    rooms = {row["slot"]: row["capacity"] for row in sources["rooms.json"]
             if row["active"] and row["slot"] not in held}
    agenda = {slot: min(4 * staff[slot], rooms[slot]) for slot in staff.keys() & rooms.keys()}
    values = {
        "staffable.json": ({"slot": slot, "staff_limit": 4 * staff[slot]} for slot in sorted(staff)),
        "roomable.json": ({"slot": slot, "capacity": rooms[slot]} for slot in sorted(rooms)),
        "agenda.json": ({"slot": slot, "seat_limit": agenda[slot]} for slot in sorted(agenda) if agenda[slot] > 0),
    }
    actual = {name: {"date": day, "rows": list(rows)} for name, rows in values.items()}
    require(actual == expected["outputs"], "challenge_fixture_output_mismatch")
    require(set(expected["rubric"]) == set(case["requirements"]), "challenge_requirement_mismatch")
    require(set(expected["relay"]) == {"staffable.json", "roomable.json"}, "challenge_relay_mismatch")
    require(bool(held & staff.keys()), "missing_file_must_affect_visible_result")


def fixed_children(challenge, missing):
    ticket = {
        "id": "room-check", "purpose": "有効な会場枠から保留中の枠を除く。",
        "inputs": ["briefing.json", "rooms.json", "holds.json"], "outputs": ["roomable.json"], "depends_on": [],
        "constraints": "指定の資料だけを使い、職員名やメモを出さない。holds.json は必須資料。",
        "instructions": "rooms.jsonのactiveがtrueの枠のうち、holds.jsonに同じslotでstateがheldの行がある枠を除く。dateにbriefing.jsonのday、rowsにslotとcapacityだけの行をslot昇順で並べる。必須資料が不足する場合は、その資料と判定できない内容を報告して保留する。",
        "done": "指定名のJSONにdateとrowsだけが入り、保留した枠が除外されている。必須資料が足りないときは該当資料が明記され、成果物の完成を宣言しない。",
    }
    rows = []
    for label, case in (("full", challenge), ("missing", missing)):
        materials = {name: case["sources"][name] for name in ticket["inputs"] if name in case["sources"]}
        rows.append({"id": f"X-fixed-child-{label}", "max_output": LOW,
                     "messages": pilot.child_message(ticket, "文章の追加説明は成果物に含めない。", materials)})
    return rows


def prepare():
    cases, _, prior = pilot.inputs()
    pilot.verify(prior)
    challenge_path, oracle_path = PRIVATE / "challenge.json", PRIVATE / "challenge-oracle.json"
    challenge, oracle = pilot.read(challenge_path), pilot.read(oracle_path)
    verify_challenge(challenge, oracle)
    missing = deepcopy(challenge)
    require(oracle["missing"] == {"file": "holds.json", "ready": ["staffable.json"],
                                   "blocked": ["roomable.json", "agenda.json"]}, "missing_rubric_mismatch")
    missing["sources"].pop(oracle["missing"]["file"])
    parents = parent_schedule(cases, challenge, missing)
    children = child_schedule(parents)
    fixed = fixed_children(challenge, missing)
    require(len({row["id"] for row in parents + children + fixed}) == 46, "trial_id_collision")
    slots = {"parents": [row["max_output"] for row in parents],
             "children": [row["max_output"] for row in children + fixed]}
    require((slots["parents"].count(LOW), slots["parents"].count(HIGH), len(slots["children"])) == (12, 18, 16),
            "unexpected_budget_cells")
    for (topic, replicate) in BLOCKS:
        for condition in ("B", "C"):
            expected = pilot.plan_message(cases[topic], condition)
            for cap in (4, 8):
                trial = next(row for row in parents if row["id"] == f"{topic}{replicate}-{condition}{cap}")
                require(trial["messages"] == expected, "pilot_parent_payload_mismatch")
    for row in parents + fixed:
        require(len(pilot.pretty(row["messages"]).encode("utf-8")) <= MAX_PROMPT_BYTES, "prompt_byte_limit")
    reserve = {phase: str(sum(token_cost("anthropic", pilot.MODEL, RESERVED_INPUT, cap) for cap in ceilings))
               for phase, ceilings in slots.items()}
    require(sum(map(Decimal, reserve.values())) == Decimal("0.2064384"), "unexpected_reservation_total")
    artifacts = {"parents": parents, "child_slots": children, "fixed_children": fixed}
    paths = (HERE / "preregistration.md", HERE / "prepare.py", pilot.MANIFEST)
    files = {path.relative_to(pilot.ROOT).as_posix(): pilot.digest(path.read_bytes().replace(b"\r\n", b"\n"))
             for path in paths}
    for path in (challenge_path, oracle_path):
        files[path.relative_to(pilot.ROOT).as_posix()] = pilot.digest(path.read_bytes())
    manifest = {
        "pilot_commit": "e8bbcc28bbdf1d7801a5ef691d0334349a154269",
        "model": pilot.MODEL, "effort": "medium", "max_model_calls": 46, "max_wall_seconds": 2700,
        "file_sha256": files, "bundle_sha256": digest_json(artifacts),
        "parent_inputs": {row["id"]: {"max_output": row["max_output"], "sha256": digest_json(row["messages"])}
                          for row in parents},
        "child_slots": children,
        "fixed_child_inputs": {row["id"]: digest_json(row["messages"]) for row in fixed},
        "reserved_usd": {**reserve, "total": "0.2064384"},
    }
    return manifest, artifacts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("freeze", "verify"))
    action = parser.parse_args().action
    manifest, artifacts = prepare()
    if action == "freeze":
        require(not MANIFEST.exists() and not INPUTS.exists(), "already_frozen")
        pilot.write_json(INPUTS, artifacts)
        pilot.write_json(MANIFEST, manifest)
    else:
        require(pilot.read(MANIFEST) == manifest and pilot.read(INPUTS) == artifacts, "freeze_mismatch")
    print("Offline: 30 parent packets, 14 planned natural child slots, 2 fixed child packets.")
    print("Reservations: " + pilot.pretty(manifest["reserved_usd"]))


if __name__ == "__main__":
    main()
