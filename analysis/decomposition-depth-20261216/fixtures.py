"""B208 tasks, scopes and prompts. Ledger tasks and rule text are reused from #35 unchanged."""

from dataclasses import dataclass
import importlib
import re

base = importlib.import_module("analysis.route-selection-20261215.tasks")

DESKS = ("K", "M")
ITEMS = ("A", "B", "C")
STAGES = ("STOCK", "ALLOC", "ALL")
METHODS = ("direct", "oneshot", "recursive")
JOB_CALLS = 12
FORMAT = base.FORMAT


def cases(phase):
    if phase == "pilot":
        # New seeds, same generator and size as #35 M07/M08 (dense, extra=1).
        return [base.create("P01", 4211, True, 0, 1), base.create("P02", 4253, True, 1, 1)]
    main = base.cases("main")
    return [main[6], main[7]]


def schedule(phase):
    """Rotate method order by repeat and case position; alternate case order by repeat."""
    tasks = cases(phase)
    for rep in range(1, 2 if phase == "pilot" else 4):
        ordered = tasks if rep % 2 else tasks[::-1]
        for position, case in enumerate(ordered):
            shift = (rep - 1 + position) % 3
            for method in METHODS[shift:] + METHODS[:shift]:
                yield case, rep, method


@dataclass(frozen=True)
class Scope:
    desks: tuple
    items: tuple
    stage: str

    def label(self):
        desks = "ALL" if self.desks == DESKS else ",".join(self.desks)
        items = "ALL" if self.items == ITEMS else ",".join(self.items)
        return f"窓口 {desks}、品目 {items}、工程 {self.stage}"

    def within(self, parent):
        stage_ok = parent.stage == "ALL" or self.stage == parent.stage
        return set(self.desks) <= set(parent.desks) and set(self.items) <= set(parent.items) and stage_ok


ROOT = Scope(DESKS, ITEMS, "ALL")


def pool(case, desk):
    return "X" if case.layout == "shared" else desk


def stock_keys(case, scope):
    if scope.stage == "ALLOC":
        return set()
    return {f"S {pool(case, desk)} {item}" for desk in scope.desks for item in scope.items}


def order_keys(case, scope):
    if scope.stage == "STOCK":
        return set()
    latest = {}
    for row in case.orders:
        if row[1] not in latest or row[2] > latest[row[1]][2]:
            latest[row[1]] = row
    return {f"R {row[1]}" for row in latest.values() if row[0] in scope.desks and row[3] in scope.items}


def keys(case, scope):
    return stock_keys(case, scope) | order_keys(case, scope)


def rows(table, scope):
    return [row for row in table if row[0] in scope.desks and row[3] in scope.items]


PLAN_FORMAT = """担当行の形式は SUB 担当ID 窓口 品目 工程 受取。項目は半角空白で区切る。
- 担当ID: 半角英数字1〜8文字。重複不可
- 窓口: K、M、ALL（両方）のいずれか
- 品目: A、B、C のカンマ区切り（例 A,B）または ALL
- 工程: STOCK（S行の在庫集計だけ）、ALLOC（R行の配分だけ。初期在庫は受取に指定した担当のS行を使う）、ALL（S行とR行の両方）
- 受取: 提出物を受け取る先行担当の担当IDのカンマ区切り。なければ -（担当は上から順に実行するので、上の行の担当だけ指定できる）
各担当には、規則、範囲内の台帳行（STOCKは入荷台帳、ALLOCは依頼台帳、ALLは両方）、受取に指定した担当の提出物だけが渡される。"""

ONESHOT = """この仕事を担当に分けて実行する。1回の計画で、それ以上分けずに直接実行できる単位まで担当を決めること。担当は2〜4個。各担当はそのまま実行され、再分割されない。全担当の実行後、親担当が全提出物と元の資料を受け取って統合し、最終成果物を作る。
仕事全体の呼び出しは計画・担当・統合を合わせて12回まで。"""

RECURSIVE = """この仕事を担当に分けて実行する。直下の担当だけを粗く2〜3個決めること。各担当は受け取った時点で、自分の範囲をそのまま実行するか、さらに2〜3個の担当に分けるかを自分で選ぶ。分けた担当は、その下の担当の提出物を自分で統合する。再分割は1段まで（その下の担当は必ず直接実行）。全担当の実行後、親担当が全提出物と元の資料を受け取って統合し、最終成果物を作る。
仕事全体の呼び出しは計画・担当・再分割後の担当・統合を合わせて12回まで。"""


def plan_prompt(case, method):
    mode = ONESHOT if method == "oneshot" else RECURSIVE
    return f"""{base.brief(case)}
{mode}
{PLAN_FORMAT}
担当行だけを提出。成果物の計算・提出は不要。"""


def direct_prompt(case):
    return base.prompt(case, "direct")


def materials(case, scope, received):
    """Rules, ledger rows in scope and the actual upstream submissions."""
    parts = [f"{base.structure(case)} この担当の範囲は {scope.label()}。範囲外の台帳行は渡していない。"]
    if scope.stage in ("STOCK", "ALL"):
        parts += [base.SUPPLY, "入荷台帳（範囲内）", base.table(rows(case.supply, scope))]
    if scope.stage in ("ALLOC", "ALL"):
        parts += [base.ORDERS, "依頼台帳（範囲内）", base.table(rows(case.orders, scope))]
    if scope.stage == "ALLOC":
        parts.append("初期在庫は受け取った提出物のS行を使う。")
    for label, text in received:
        parts += [f"【受け取った提出物 {label}】", text, "【提出物終わり】"]
    return "\n".join(parts)


def output_rule(scope):
    wanted = {"STOCK": "範囲内のS行だけ", "ALLOC": "範囲内のR行だけ", "ALL": "範囲内のS行とR行"}[scope.stage]
    hold = "必須資料が読み取れなければHOLDと理由を返す。" if scope.stage == "ALLOC" else ""
    return f"{wanted}を提出。{hold}{FORMAT}"


def leaf_prompt(case, scope, received):
    return f"{materials(case, scope, received)}\n{output_rule(scope)}"


def node_prompt(case, scope, received, allowed):
    return f"""{materials(case, scope, received)}
この担当の範囲を、そのまま実行して提出するか、さらに2〜3個の担当に分けるかを選ぶこと。分けた場合、その下の担当は直接実行され、その後この担当が提出物を統合する。分割に使える追加の呼び出しは最大{allowed}回（下の担当とこの担当の統合を含む）。
そのまま実行する場合: {output_rule(scope)}
分ける場合: 担当行だけを提出。範囲はこの担当の範囲内。受取は同じ分割内の上の行の担当IDか -。この担当が受け取った提出物は下の全担当にも渡される。
{PLAN_FORMAT}"""


def merge_prompt(case, scope, received, children):
    head = base.brief(case) if scope == ROOT else materials(case, scope, received)
    role = ("親担当として受領した担当の提出物を元の規則と照合して統合し、最終成果物を作成する。"
            if scope == ROOT else "この担当の範囲について、下の担当の提出物を元の規則と照合して統合する。")
    blocks = []
    for label, text in children:
        blocks += [f"【担当 {label} の提出】", text, "【提出終わり】"]
    target = "全プール・品目のS行と全依頼IDのR行" if scope == ROOT else output_rule(scope).split("を提出")[0]
    return f"""{head}
{role}必要なら元資料から明らかな誤りを修正できる。
{chr(10).join(blocks)}
{target}を提出。{FORMAT}"""


PLAN_LINE = re.compile(r"SUB\s+([A-Za-z0-9]{1,8})\s+(\S+)\s+(\S+)\s+(STOCK|ALLOC|ALL)\s+(\S+)")


def _tokens(token, universe):
    if token == "ALL":
        return universe
    values = token.split(",")
    if not values or any(value not in universe for value in values) or len(set(values)) != len(values):
        return None
    return tuple(value for value in universe if value in values)


def parse_plan(text, parent, low, high):
    """Return (entries, issues). Only lines beginning with 'SUB ' are plan lines; others are counted."""
    entries, issues, other = [], [], 0
    seen = set()
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if not line.startswith("SUB "):
            other += 1
            continue
        match = PLAN_LINE.fullmatch(line)
        if not match:
            issues.append("malformed_line")
            continue
        ident, desk, item, stage, needs = match.groups()
        desks, items = _tokens(desk, DESKS), _tokens(item, ITEMS)
        if desks is None or items is None:
            issues.append("bad_scope_token")
            continue
        wanted = () if needs == "-" else tuple(needs.split(","))
        if ident in seen:
            issues.append("duplicate_id")
        if any(need not in seen for need in wanted):
            issues.append("unknown_or_forward_need")
        scope = Scope(desks, items, stage)
        if not scope.within(parent):
            issues.append("outside_parent_scope")
        seen.add(ident)
        entries.append({"id": ident, "scope": scope, "needs": wanted})
    if not low <= len(entries) <= high:
        issues.append("count_out_of_range")
    return entries, sorted(set(issues)), other


def is_split(text):
    return any(line.strip().startswith("SUB ") for line in text.splitlines())
