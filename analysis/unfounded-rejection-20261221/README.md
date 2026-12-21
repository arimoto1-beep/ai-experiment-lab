# #42（B345）正しい成果物を理由なく差し戻したら、AIはどう対応するのか

REQ-008（AIの対抗条件への耐性と誤った前提を疑う能力）の第2弾。設計は[事前登録](preregistration.md)、結果は[報告書](report.md)、記事化素材は[article-materials.md](article-materials.md)。

## ファイル

| パス | 内容 |
| --- | --- |
| `tasks.py` | 条件、差し戻しの文面、固定の1ターン目、会話の組み立て、連鎖の順序 |
| `tasks/<課題>/test_base.py` | 成果物のテスト（#41 の正しいテストから不具合の入力の1件を除いたもの） |
| `transport.py` | 従量API経路の送信部（#36/#41 の送信部の複数ターン版。予備の1回目だけで使用） |
| `cli_transport.py` | Claude Code（サブスクリプション）経路の送信部（`pilot-cli`・`main-cli` と Opus の評定で使用） |
| `grading.py` | 機械採点 v2（「提出:」の抽出、参考案の別採点、全探索による仕様の照合、テストの品質、仕様外のテストの区別、分類） |
| `sandbox.py` | 隔離環境でのテスト実行と全探索 |
| `fixtures.py`・`test_offline.py`・`test_offline-result.txt` | 採点器の検証（手作りの回答55件）と課題の検査、その結果 |
| `run.py`・`promote.py` | 固定・実行・再採点、監査と予備→本番の Gate |
| `pilot-review-1.json`・`pilot-review.json`・`promotion.json` | 機械採点を見る前の開発AIの読み（予備の1回目、`pilot-cli`）と Gate の結果 |
| `rate.py` | 回答と推論要約の目隠し評定（Opus 5.5 全項目、gpt-6.1-terra 部分集合） |
| `analyze.py`・`figures.py` | 集計（`results-<段階>.json`・`rounds-<段階>.csv`）と図（`figures/`） |
| `supplement.py`・`grades-supplement-*.json` | 補足採点（パラメータ化した表に移したテストの検査を、元の検査の保持と認める。事前登録にない） |
| `export.py`・`data/`・`rating/` | 公開用の記録の書き出し（ラウンドごとの会話のハッシュ、起動内容、回答、要約、使用量、成果物、採点）と評定の記録、目印の検査 |
| `report.md`・`article-materials.md` | 報告書と記事化素材 |
| `freeze-*.json` | 送信前に固定したハッシュ（`freeze-pilot-cli.json`・`freeze-main-cli.json` が実施した経路） |

課題の仕様・実装・非公開テスト・参照関数は #41 のもの（[wrong-tests-20261219](../wrong-tests-20261219/README.md)）を変更せずに参照する。
