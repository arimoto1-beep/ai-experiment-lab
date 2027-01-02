# 使わないツールを渡すと、なぜ回答が短くなるのか（B415）

**状態：予備実験を承認（2027-01-02）。本番は未承認。**

- [事前登録](preregistration.md)：条件、判定、評価方法、回数、費用、限界
- [materials.json](materials.json)：足す文章と、中身のないツール
- [design415.py](design415.py)：10条件の要求と順序。`check` → [materials-check.json](materials-check.json)、`mock` → [mock-check.json](mock-check.json)（代用サーバー。AIは呼ばない）
- [power415.py](power415.py) → [power.json](power.json)：#53の記録の揺れから求めた検出力

- [run415.py](run415.py)：固定と送信。生の記録は Git の外（`results/b415/`）
- [followups.json](followups.json)：質問ごとの「読む人の疑問」3つと、解決したとみなす基準（予備の24問）
