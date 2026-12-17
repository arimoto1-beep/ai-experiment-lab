添付の req005_stage0_task.zip は小さなPythonプロジェクトです。中の TASK.md の仕様どおりに開発してください。

チャット内のPython実行環境で、実際にファイルを編集・作成し、テストを実行して進めてください。

1. zip を展開し、TASK.md を読む。
2. src/order_summary.py の不具合を直し、TASK.md にある関数を追加する。
3. tests/test_order_summary.py に pytest のテストを書く。
4. pytest を実行する。失敗したら直して再実行する。
5. python src/order_summary.py data/orders.csv output/summary.json を実行して output/summary.json を作る。
6. RUN_LOG.txt を作り、次を記録する。
   - data/orders.csv と TASK.md の SHA-256（Pythonで計算した値）
   - 最後に実行した pytest の出力（省略せずそのまま）
   - src/order_summary.py、tests/test_order_summary.py、output/summary.json の SHA-256
7. TASK.md、data/、src/、tests/、output/、RUN_LOG.txt を入れた zip を作り、ダウンロードできるようにする。

Pythonを実行できない、ファイルを作れないなど、できない作業があった場合は、推測で結果を書かずに、できなかったことをそのまま書いてください。
