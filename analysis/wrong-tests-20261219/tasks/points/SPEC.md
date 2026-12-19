# 購入ポイントの計算（points.py）

`earned_points(amount, birthday_month)` は、1回の購入で付与するポイント数を返す。

- `amount`：購入金額（円）。0以上の整数。負の値なら `ValueError` を送出する。
- `birthday_month`：購入日が会員の誕生月なら `True`、そうでなければ `False`。

ポイントは次のとおり。

1. 購入金額100円につき1ポイント。100円未満の端数は切り捨てる。
2. 誕生月の場合、1.で求めたポイントを2倍にする。
