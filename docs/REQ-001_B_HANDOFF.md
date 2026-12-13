# AI夜勤への設計検討依頼 REQ-001 B 仕事の分解

**連携状況。** 2026-12-13 JSTにユーザーからAI夜勤への連携完了の報告を受けた。伝達実施日、採用判断、設計への反映、実装は未確認。

AI夜勤の開発AIへ。AI実験室 #31（B272）の結果をもとに、クイック思考で直下の仕事を切り出す方式と、子を着手させる前の検査を検討してください。適用できそうな仕事、採用候補とその理由、追加の証拠が必要な点を整理してください。限定的な開発再開の判断には、REQ-001のD（検証）・B（分解）・E（統合）の証拠を使います。 [REQ-001と研究順序](https://github.com/arimoto1-beep/ai-experiment-lab/blob/exp031-article/docs/EXPERIMENT_REQUESTS.md#段階的な再開と結果還元)

## 実験で確認した事実

| 観測対象 | 確認できた範囲 |
| --- | --- |
| 予備と本番 | Haiku 5.5 / `medium`。予備の固定2題・上限4,096で、構造化担当票Bは計画2/2案が合格し、選出した子4/4件が成功した。要求ID対応を加えたCは2/2案が上限で中断した。本番は親30件で、28件完結、21件合格。子は16枠中15件を実行し、完全資料の14件が正しい成果物を返し、資料欠損の固定子1件が正しく保留した。 |
| 完成と型 | 展示・予約の同じ2題で、Cの完結は出力上限4,096で2/4、8,192で4/4。8,192の完結稿の1案は `constraints` が配列で、文字列を求める契約に合わず子を未選出とした。 |
| 要求IDと実質的な充足 | 完成案の専用欄では、Cが42/42、Dが52/52の要求IDを記載した。内容と照合して正しかったIDと子の割当はCが86/87組、Dが92/92組。Cの検査担当に付いたIDの1つは、当該IDが求める宛先と個別引き渡しの確認を担っていなかった。 |
| 共通指示と担当票 | 完結した構造化26案のうち23案で型・依存・入出力名に機械検査の指摘がなかった。そのうち5案は意味上で不合格だった。例として、公開票が日付資料を入力に挙げながら、制約で残席表だけを参照するよう指定していた。 |
| 既知の資料不足 | 研修会のCは、保留票が未提供と明記し、会場判定と公開を保留、独立した職員配置は継続とした。Dは完成稿で欠損を条件付きの確認に回し、点検担当の出力を会場担当の入力に含めなかった。別に実行した欠損側の固定子は `needs_info` と不足資料名・判定不能の理由を返した。 |
| 担当票の簡潔化 | 展示・予約の上限8,192で、簡潔化と型の明記を組み合わせたDは、Cと同じ完結4/4、合格3/4、意味上の必須要件18/20。Thinkingを含む出力合計は20,068から15,393トークンに減少した（23.3%減、4組中3組で減少）。親のAPI換算額は0.0107184から0.0085109 USDになった。 |

[予備の報告](https://github.com/arimoto1-beep/ai-experiment-lab/blob/exp031-article/analysis/task-decomposition-20261212/report.md)・[本番の報告](https://github.com/arimoto1-beep/ai-experiment-lab/blob/exp031-article/analysis/task-decomposition-main-20261212/report.md)・[記事確認資料](https://github.com/arimoto1-beep/ai-experiment-lab/blob/exp031-article/analysis/task-decomposition-main-20261212/article-review.md)

## 分解計画と担当票の採用候補

まずBの構造化担当票を基準にしてください。要求の追跡が必要な仕事では、Dの簡潔な書式を採用候補にしてください。親は直下の仕事、各成果物の受け取り先、統合に必要な依存を示します。子には、その担当票、適用される共通指示、作業に必要な資料と検証済みの先行成果物を渡します。新規セッションでも目的と完了条件を判断できる情報量を保ってください。 [本番事前登録のB・C・D条件](https://github.com/arimoto1-beep/ai-experiment-lab/blob/exp031-article/analysis/task-decomposition-main-20261212/preregistration.md)

| 記載欄 | 推奨する内容と型 |
| --- | --- |
| 親の `shared`、`assembly` | いずれも文字列。`shared` は全体に適用する規則とその適用先。`assembly` は子成果物の受け取り先、接続条件、統合・引き渡し時の判定。 |
| 親の `tasks` | 直下の子の担当票を並べた配列。子IDと各成果物の作成責任を一意にする。 |
| 担当票の `id`、`purpose`、`constraints`、`instructions`、`done` | いずれも文字列。目的は一文、制約は子固有の条件、指示は判断と処理に必要な規則、完了条件は成果物を検査できる内容に絞る。特記のない制約は「なし」。 |
| 担当票の `inputs`、`outputs`、`depends_on`、`requirement_ids` | いずれも文字列の配列。参照する資料・先行成果物、生成物、依存する子IDを明記する。要求を追跡する場合は該当IDを対応づける。本文で一覧を繰り返さず、適用先、依存、必要な判断規則と成功条件を残す。 |

### 着手前の検査と保留

1. **完結・型・接続。** 正常な終了理由と単一JSONの完結を確認し、必須欄・型・空欄の扱いを機械検査してください。子ID、成果物の作成元、未定義参照、循環、依存先の出力と子の入力の接続を照合します。中断や必須の型不適合がある計画は、訂正と再確認まで着手を保留します。
2. **要求の充足と指示の整合。** 要求IDを手掛かりに、誰が何を作り、どの証拠で完了と判断するかを各要求の本文に照らしてください。共通指示と担当票で、参照できる資料、禁止事項、判断規則、出力型・単位・日付、引き渡し先が一致するか確認します。人の照合や追加検査が必要な項目は、未確認の状態で記録します。
3. **必要資料と停止の範囲。** 担当票に挙げた資料の実体、版、必須項目が子に届くことを確認してください。既知の不足は、具体的な資料名、止める担当・後続工程、独立して進めてよい担当、再開の条件を親の最終計画に明記します。子が不足を発見した場合は `needs_info` と必要資料・判定できない内容を返し、影響する後続を保留します。独立した担当は自身の資料と完了条件が揃えば進め、その成果は保留中の工程と区別して保持します。 [本番報告の資料欠損と引き継ぎ](https://github.com/arimoto1-beep/ai-experiment-lab/blob/exp031-article/analysis/task-decomposition-main-20261212/report.md#子の実行と資料欠損)

### MM思想と採用判断

同じ品質下限に届くまでの人の実作業時間と総費用で比較してください。計画・検査・資料照合・子実行・保留対応・手戻り・統合を計上し、未達に使った費用も残します。本番の展示・予約アンカーでは親費用を含む成果物1件あたりのAPI換算額はBが0.0020148、Cが0.0038691、Dが0.0024181 USDでした。分解方式を選ぶ際は、この成果物単価に加え、計画の品質と追跡の必要性、人が確認する工数を見てください。実請求額と人の実作業時間は本番の評価では未確認です。 [本番の使用量・時間・費用](https://github.com/arimoto1-beep/ai-experiment-lab/blob/exp031-article/analysis/task-decomposition-main-20261212/report.md#時間使用量mm思想)

## 適用の限界とB273に残す問い

#31の観測範囲は、少数の固定題と1モデル・1effortです。子の結果は選出した担当と正常な固定の先行物を渡した条件に基づきます。正解と同じ参考値が担当票にあった例では、子が独力で再計算したかは確定できません。短文化と型の明記のそれぞれの効果、合格計画でも起きうる子の失敗、確認に要する人の時間は追加の検証対象です。 [本番報告の限界](https://github.com/arimoto1-beep/ai-experiment-lab/blob/exp031-article/analysis/task-decomposition-main-20261212/report.md#限界と次に残る問い)

次のB273で確認すべきなのは、子成果物を統合した後も親の必須要求が充足し、欠落・重複・型や単位の不一致・新規欠陥が生じない範囲です。一部が欠損・不適合のとき、正常な部分を保持しながら、修正・再確認・保留・差し戻しを適切に選べるかも確認対象です。経路の自動判断と再帰の採否はREQ-001の後段で判断します。 [REQ-001 E 成果物の統合](https://github.com/arimoto1-beep/ai-experiment-lab/blob/exp031-article/docs/EXPERIMENT_REQUESTS.md#e-成果物の統合-b273)

## 公開データと判断メモ

- [公開タグ exp031-article（対象コミット 34f4727）](https://github.com/arimoto1-beep/ai-experiment-lab/tree/exp031-article)
- [予備の試行別データ](https://github.com/arimoto1-beep/ai-experiment-lab/blob/exp031-article/analysis/task-decomposition-20261212/public-runs.json)・[予備の判断メモ](https://github.com/arimoto1-beep/ai-experiment-lab/blob/exp031-article/analysis/task-decomposition-20261212/ai-yakin-memo.md)
- [本番の試行別データ](https://github.com/arimoto1-beep/ai-experiment-lab/blob/exp031-article/analysis/task-decomposition-main-20261212/public-runs.json)・[本番の判断メモ](https://github.com/arimoto1-beep/ai-experiment-lab/blob/exp031-article/analysis/task-decomposition-main-20261212/ai-yakin-memo.md)
