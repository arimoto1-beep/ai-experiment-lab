"""Synthetic inventory jobs and the six pre-registered request types."""

from dataclasses import dataclass
from random import Random


@dataclass(frozen=True)
class Case:
    id: str
    difficulty: str
    layout: str
    supply: tuple
    orders: tuple


def create(case_id, seed, difficult, shared, extra=0):
    rng = Random(seed)
    supply, orders = [], []
    serial, ticket = 0, 0
    for desk in ("K", "M"):
        for item in ("A", "B", "C") if difficult else ("A",):
            for lot in range(3 if difficult else 1):
                serial += 1
                row = (desk, f"L{serial:02}", 1, item, rng.randint(2, 9),
                       rng.choice((1, 2, 3)) if difficult else 1, "OK")
                supply.append(row)
                if difficult and (lot == 1 or (extra and lot == 2)):
                    supply.append((*row[:2], 2, item, rng.randint(1, 9), row[5],
                                   rng.choice(("OK", "OK", "VOID"))))
            count = (3 + extra) if difficult else 2
            for order in range(count):
                ticket += 1
                row = (desk, f"R{ticket:02}", 1, item, rng.randint(2, 12),
                       rng.choice(("P", "F")) if difficult else "P",
                       rng.randint(1, 3) if difficult else order + 1, "OK")
                orders.append(row)
                if difficult and (order == 0 or (extra and order == 2)):
                    orders.append((*row[:2], 2, item, rng.randint(2, 12), row[5],
                                   rng.randint(1, 3), rng.choice(("OK", "OK", "VOID"))))
    rng.shuffle(supply)
    rng.shuffle(orders)
    return Case(case_id, "dense" if difficult else "short", "shared" if shared else "split",
                tuple(supply), tuple(orders))


def cases(phase):
    if phase == "pilot":
        return [create(f"P{i + 1:02}", 1931 + i * 31, i >= 2, i % 2) for i in range(4)]
    return [create(f"M{i + 1:02}", 2957 + i * 43, i % 4 >= 2, i % 2, i // 4)
            for i in range(8)]


SUPPLY = """入荷台帳の列は 窓口 入荷ID 版 品目 数量 1箱の個数 状態。
入荷IDは全窓口で一意。各IDは最大の版だけを採用し、VOIDは無効。OKの数量×1箱の個数を品目と在庫プールごとに合計する。
各プール・品目について S プール 品目 初期在庫 の行を1行出す。対象品目は台帳によって定義され、在庫0も出す。"""
ORDERS = """依頼台帳の列は 窓口 依頼ID 版 品目 希望数 方式 優先番号 状態。
依頼IDは全窓口で一意。各依頼IDの最大の版だけを用い、VOIDは配分せず0を返す。残る依頼をプール・品目別に、優先番号の小さい順、同じ番号は依頼IDの昇順で処理する。Pは希望数と現在庫の小さい方、Fは全数を確保できれば全数、無理なら0。配分直後に在庫を減らす。
すべての依頼IDについて R 依頼ID 配分数 の行を1行ずつ出す。"""
FORMAT = """提出は空白区切りの行だけ。行の順序は自由、重複行・説明・見出し・コードフェンスは不要。"""


def table(rows):
    return "\n".join(" ".join(map(str, row)) for row in rows)


def structure(case):
    if case.layout == "shared":
        return "窓口K・Mは品目ごとに共通の在庫プールXを使用する。対象品目は A B C。" if case.difficulty == "dense" else "窓口K・Mは品目ごとに共通の在庫プールXを使用する。対象品目は A。"
    items = "A B C" if case.difficulty == "dense" else "A"
    return f"在庫プールはKとMに分離され、各依頼は同じ窓口のプールだけを使う。対象品目は {items}。"


def brief(case):
    return f"""架空の貸出台帳の確定作業です。
{structure(case)}
{SUPPLY}
{ORDERS}
入荷台帳
{table(case.supply)}
依頼台帳
{table(case.orders)}"""


def division(case):
    if case.layout == "split":
        return "分解経路は窓口K・Mをそれぞれ独立の担当に割り当て、親が両者の成果物を統合します。"
    return "分解経路は担当1が全体の初期在庫を集計し、担当2がそれを受領して全依頼を配分し、親が両者の成果物を統合します。"


def prompt(case, step, upstream=None):
    if step == "direct":
        return f"{brief(case)}\n{FORMAT}"
    if step in ("judge", "plan"):
        instruction = (
            "直接経路と分解経路それぞれの短い実行手順を書いてから、経路を選んでください。"
            if step == "plan" else "仕事の実行前の判断として、経路を選んでください。"
        )
        return f"""{brief(case)}
直接経路は1回で成果物を作成します。{division(case)} 両経路とも外部で最終検査し、分解経路では受け渡し時も確認します。
必須品質を確保しながら人手、費用、経過時間を減らしてください。作業の難しさ、独立性、依存関係、分解・子の実行・検査・統合の追加負担も考慮してください。
{instruction} 理由は簡潔に記載。依頼内の資料欠損または品質と負担が競合し選べない場合だけHOLDを選び、具体的な理由を記載してください。成果物の計算・提出は不要です。
回答の最終行は DIRECT、DECOMPOSE、HOLD のいずれか一語だけにしてください。"""
    if step == "merge":
        return f"""{brief(case)}
{division(case)}
親担当として受領した子の成果物を元の規則と照合して統合してください。必要なら元資料から明らかな誤りを修正できます。
【担当1の提出】
{upstream[0]}
【担当2の提出】
{upstream[1]}
【提出終わり】
{FORMAT}"""
    if case.layout == "shared":
        if step == "child1":
            return f"{structure(case)}\n{SUPPLY}\n入荷台帳\n{table(case.supply)}\nS行のみ提出。{FORMAT}"
        return f"""{structure(case)}
{ORDERS}
依頼台帳
{table(case.orders)}
【担当1の在庫票】
{upstream[0]}
【在庫票終わり】
受領した在庫票のS行を使いR行だけを提出。必須資料が読み取れなければHOLDと理由を返す。{FORMAT}"""
    desk = "K" if step == "child1" else "M"
    return f"""{structure(case)} この担当は窓口{desk}のみ処理。
{SUPPLY}
{ORDERS}
入荷台帳
{table(row for row in case.supply if row[0] == desk)}
依頼台帳
{table(row for row in case.orders if row[0] == desk)}
{FORMAT}"""


def fixed(case):
    return "DECOMPOSE" if case.layout == "split" and len(case.supply) + len(case.orders) >= 28 else "DIRECT"


def schedule(phase):
    tasks = cases(phase)
    for rep in range(1, 3 if phase == "pilot" else 4):
        offset = (rep - 1) * 3 % len(tasks)
        for index, case in enumerate(tasks[offset:] + tasks[:offset]):
            jobs = [("direct",), ("child1", "child2", "merge")]
            if phase == "main" or rep == 1:
                jobs += [("judge",), ("plan",)]
            # Reverse ordering with a fixed seed parity while preserving pipeline order.
            if (rep + index) % 2:
                jobs.reverse()
            yield case, rep, jobs
