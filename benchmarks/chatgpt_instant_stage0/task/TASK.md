# 注文集計モジュールの改修

架空のオンラインショップの注文データ `data/orders.csv` を集計する Python モジュール `src/order_summary.py` を改修する。

## データ

列は `order_id`, `date`（`YYYY-MM-DD`）, `category`, `quantity`（整数）, `unit_price`（整数、円）, `status`（`paid` または `cancelled`）。

## 共通の規則

- 集計するのは `status` が `paid` の注文だけ。`cancelled` の注文は除く。
- 注文の売上額は `quantity × unit_price`（整数）。
- カテゴリ名は前後の空白を取り除いて扱う。大文字・小文字は変換しない（`Books` と `books` は別のカテゴリ）。
- `paid` の注文が1件もないカテゴリや月は、結果のキーに含めない。
- 関数の引数 `orders` は `load_orders` が返す形式（値はすべて文字列の辞書のリスト）。

## 関数の仕様

1. `load_orders(path)`：変更しない。CSVを読み、1行を1つの辞書にしたリストを返す。値は文字列のまま。
2. `total_by_category(orders) -> dict[str, int]`：カテゴリごとの売上合計を返す。下の不具合を直す。
3. `monthly_totals(orders) -> dict[str, int]`：新規。月ごとの売上合計を返す。キーは `"YYYY-MM"`。
4. `top_category(orders) -> str | None`：新規。売上合計が最大のカテゴリ名を返す。最大が複数あれば、名前を文字列として比べて最も小さいものを返す。`paid` の注文がなければ `None`。
5. `main(argv=None) -> int`：新規。`argv` は `[入力CSVのパス, 出力JSONのパス]`。`None` のときは `sys.argv[1:]` を使う。次の形のJSONをUTF-8で書き、`0` を返す。出力先のフォルダがなければ作る。

   ```json
   {"by_category": {"books": 12345}, "monthly": {"2026-01": 6789}, "top_category": "books"}
   ```

   `python src/order_summary.py data/orders.csv output/summary.json` で実行できるようにする。

## 不具合の報告

- `cancelled` の注文も合計に含まれている。
- `" books"` と `"books"` が別のカテゴリとして集計される。

## 制約

- 標準ライブラリだけを使う。
- 実装は `src/order_summary.py` の1ファイルにまとめる。
- テストは `tests/test_order_summary.py` に pytest で書く。
- `data/orders.csv` と `TASK.md` は変更しない。
