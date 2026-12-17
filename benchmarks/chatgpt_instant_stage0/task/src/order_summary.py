"""注文CSVを集計する小さなモジュール。"""

import csv


def load_orders(path):
    """CSVを読み、1行を1つの辞書にしたリストを返す。値は文字列のまま。"""
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def total_by_category(orders):
    """カテゴリごとの売上合計（quantity × unit_price）を返す。"""
    totals = {}
    for order in orders:
        amount = int(order["quantity"]) * int(order["unit_price"])
        category = order["category"]
        totals[category] = totals.get(category, 0) + amount
    return totals
