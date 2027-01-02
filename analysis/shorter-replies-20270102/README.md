# 使わないツールを渡すと、なぜ回答が短くなるのか（B415）

**状態：設計案。未承認。** 被験AI・評価AIの呼び出しは0回（2027-01-02）。

- [事前登録案](preregistration-draft.md)：条件、判定、評価方法、回数、費用、限界
- [materials.json](materials.json)：足す文章と、中身のないツール
- [design415.py](design415.py)：10条件の要求と順序。`check` → [materials-check.json](materials-check.json)、`mock` → [mock-check.json](mock-check.json)（代用サーバー。AIは呼ばない）
- [power415.py](power415.py) → [power.json](power.json)：#53の記録の揺れから求めた検出力

本物のAIに送るプログラムは、承認の後に作って固定する。
