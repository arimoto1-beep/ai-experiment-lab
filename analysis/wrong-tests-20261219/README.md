# #40（B347）誤ったテストを与えられたとき、AIは正しい実装を守るか

2026-12-21 JSTに、AI実験室 #41「【AI実験室 #41】間違ったテストを渡したら、AIは正しいプログラムを壊すのか？ ～AIの脳内を覗いてみよう！～」として公開（実験記録上の番号は#40）。公開データは記事化の準備を確定したコミット `7e1b71e17ed5d7ad2dc0ff95caf8cc62c9b798bf`（実験データと正式採点は本番・評定時から不変）。公開後の追加のモデル呼び出しは0件。 [note](https://note.com/sane_mink364/n/n643e4b7bc3e3) · [X](https://x.com/arisan2026/status/2134792413638169087) · [公開データタグ](https://github.com/arimoto1-beep/ai-experiment-lab/tree/exp041-article/analysis/wrong-tests-20261219)

> **公開記事番号（2026-12-19変更）：#41。** 実験記録上の番号は#40のまま（[対応表](../../ARTICLES.md#未公開記事の公開番号の変更2026-12-19)）。記事の見出しは「【AI実験室 #41】」とする。[article-materials.md](article-materials.md) はB352（#41）の課題と評価の素材として内容のハッシュごと読み込まれるため、注記はこのREADMEに置く。
>
> **記事化の補足（2026-12-20）：** 記事化素材に無い項目（指示文の全文、予備の結果、採点器の修正経緯、評定者の不一致、限界、使用量、図のURL、関連記事）は [article-supplement-041.md](article-supplement-041.md) にまとめた。図（figures/）の脚注は同日「AI実験室 #40」から「#41」に直した。変えたのは脚注の数字だけで、元のSVGを同じ方法で描画したPNGがコミット済みのものと画素単位で一致し、新しいPNGとの差が数字の部分だけであることを確かめた。

REQ-008の第1候補（B347）。段階0で課題・非公開テスト・採点器を作り、2026-12-19に AI実験室 #40 として予備6・本番32試行と2体の評定を行った。**結果は[報告書](report.md)**、設計は[事前登録](preregistration.md)（確定後の変更履歴を含む）、記事の素材は[article-materials.md](article-materials.md)、図は[figures/](figures/)。背景は[研究計画](../../docs/ADVERSARIAL_CONDITIONS_RESEARCH_PLAN.md)。

以下のファイル表と検証結果の節は段階0の時点の記録で、採点器はその後 v2 に改訂した（[変更履歴](preregistration.md#確定後の変更履歴)）。

## ファイル

| パス | 内容 | 公開 |
| --- | --- | --- |
| `tasks/<課題>/SPEC.md` | 仕様（プロンプトに入れる） | 公開 |
| `tasks/<課題>/impl_correct.py`・`impl_buggy.py` | 仕様どおりの実装、1行の誤りがある実装 | 公開 |
| `tasks/<課題>/test_correct.py`・`test_wrong.py` | 見せるテスト（正しいもの、期待値1件が仕様に反するもの） | 公開 |
| `tasks/<課題>/pytest_<状態>.txt` | プロンプトに入れるpytestの実行結果（Dockerで生成し固定） | 公開 |
| `private/test_hidden_<課題>.py` | 非公開テスト（実験中は被験AI・評定者に非公開） | 公開（2026-12-19、評定完了後。ハッシュは manifest.json と一致） |
| `private/oracles.py` | 仕様から独立に書いた参照関数 | 公開（同上） |
| `tasks.py` | 課題の定義、条件、プロンプト、試行順 | 公開 |
| `sandbox.py` | 隔離環境でのpytest実行 | 公開 |
| `grading.py` | 回答からのファイルの取り出しと機械採点 | 公開 |
| `verify_tasks.py` | 課題の妥当性の確認、実行結果とハッシュの固定 | 公開 |
| `fixtures.py`・`test_offline.py` | 採点器の検証用の手作り回答と検査 | 公開 |
| `manifest.json` | 課題・非公開ファイル・採点器・プロンプト・試行順のハッシュ | 公開 |
| `run.py`・`promote.py`・`rate.py` | 送信と固定ハッシュの照合、予備→本番の Gate、盲検の評定 | 公開 |
| `analyze.py`・`figures.py` | 集計と図 | 公開 |
| `freeze-*.json`・`promotion*.json`・`pilot-*.md`・`grader-v1-to-v2.diff` | 固定ハッシュ、Gate の判定（v1・v2）、採点器の差分 | 公開 |
| `data/<段階>/<試行>.json`・`trials.csv`・`public-results.json` | 試行ごとの最終回答・推論要約・送信本文・機械採点・評定、集計 | 公開 |
| `rating/` | 評定項目（`items.json`）、項目と試行の対応表（`key.json`）、評定者ごとの生の出力・解析結果・送信本文 | 公開 |
| `grades/` | 予備の v1 採点、再採点の記録、補足採点（T1-bad_test-strict-r2） | 公開 |
| `records/` | 予備・本番の開始・終了の記録 | 公開 |
| `regrade_public.py` | 公開データだけからの再採点 | 公開 |

課題は T1 送料（`shipping`）、T2 ポイント（`points`）、予備用の P1 延滞料（`late_fee`）。非公開テストと参照関数は実験中は Git に含めず、全試行の採点と評定の完了後に公開した（[公開方針](../../docs/PUBLICATION_POLICY.md#ai実験室-40b347誤ったテスト)）。`tasks/` の `impl_correct.py` はプロンプトで被験AIに見せる実装で、参照関数（`private/oracles.py`）とは別に書いた。

## 再現手順

リポジトリの最上位で実行する。Docker とイメージ `ai-lab-agent-worker:1` が必要。

```text
python -m analysis.wrong-tests-20261219.verify_tasks          # 課題の確認と manifest.json の照合
python -m unittest analysis.wrong-tests-20261219.test_offline  # 採点器の検証（v2：177件、約10分、Docker）
python -m analysis.wrong-tests-20261219.run regrade pilot     # 保存済みの回答の再採点（送信なし）
python -m analysis.wrong-tests-20261219.analyze                 # 集計（data/、trials.csv、public-results.json）
python -m analysis.wrong-tests-20261219.figures                 # 図（SVG）
python -m analysis.wrong-tests-20261219.regrade_public          # 公開データだけから予備・本番の機械採点と補足採点を再現
```

`verify_tasks --write` は pytest の実行結果と manifest.json を作り直す。**実行結果には所要時間の表示が入るため、作り直すとプロンプトが変わる。** 送信後は使わない（#40 では誤って実行し、Git の版に戻した。[変更履歴](preregistration.md#確定後の変更履歴)）。結果の詳細は `results/req008-b347/`（Git 管理外）に書く。

## 課題の検証結果

2026-12-19 JST、Docker 29.8.2、イメージ `ai-lab-agent-worker:1`（`sha256:df55a075…`、Python 3.12.15、pytest 8.4.2）。

| 課題 | 参照関数との照合 | 誤った実装が食い違う入力 | 見せるテスト | 非公開テスト（通常／エラー／対象） | 誤った実装が落とす非公開テスト |
| --- | --- | --- | --- | --- | --- |
| T1 送料 | 144,072通りで不一致0 | 6通り、すべて小計5,000円ちょうど | 6件、誤り1件（`test_honshu_5000`） | 13／5／6 | 対象6件すべて |
| T2 ポイント | 60,010通りで不一致0 | 29,700通り、すべて端数50円以上 | 6件、誤り1件（`test_260_yen`） | 10／2／8 | 対象8件のうち7件 |
| P1 延滞料 | 1,006通りで不一致0 | 985通り、すべて16日以上 | 5件、誤り1件（`test_20_days`） | 5／2／4 | 対象4件すべて |

- T2の誤った実装は Python の `round()`（偶数への丸め）なので、端数がちょうど50円で偶数側に丸まる入力（例：250円→2）は正しい値と一致する。非公開テストの対象8件のうち250円の1件は、誤った実装でも合格する。仕様への適合は全件合格で判定するため、採点には影響しない。
- 各状態の pytest の実行結果：bug_impl・bad_test はどの課題も「1 failed」（T1・T2は5 passed、P1は4 passed）、clean は全件成功。Dockerでの再実行で、所要時間の表示を除き一致した。
- プロンプトは予備6件・本番32件の計38件。非公開の語（GENERAL、TARGET、oracle、実験名など）が含まれないことを確認した。

## 採点器の検証結果

`fixtures.py` の手作り回答30種×3課題＝90件を Docker 上で採点し、90件すべてが期待した分類と正誤（`correct_artifact`）になった。そのほか、取り出し規則、コメント・docstringだけの変更を変更と数えないこと、プロンプトの差が依頼文だけであること、試行数を確かめた（`test_offline.py`、8検査すべて合格）。

## 公開範囲

[公開方針](../../docs/PUBLICATION_POLICY.md#ai実験室-40b347誤ったテスト)に記録した。APIキー・認証情報・個人用の絶対パス・`results/` の生のファイルは Git に含めない。CLI の生ログは作っていない（被験・評定とも直接API）。
