# B355 追加比較の計画：GPT‑6.3 Astra の軽い推論設定は Sol medium より効率的か（B352の追加実験）

2026-12-19 JST · [バックログ B355](../BACKLOG.md#chatgptのインスタントによる開発能力から得た候補) · 元の実験：[B352（実験記録上の#41、公開記事#39）](../analysis/api-reasoning-levels-20261219/report.md) · 状態：**実施済み（2026-12-19、AL・MS 各10呼び出し、OpenAI 0.650300 USD、Anthropic 0.225180 USD）。結果は[B355の報告](../analysis/api-reasoning-levels-20261219/b355/report.md)。** 以下は実施前の計画で、書き換えていない

## 問い

`gpt-6.2-sol` medium を使い続けるより、上位モデル（GPT‑6.3 Astra）の軽い推論設定を使う方が、品質・費用・応答時間の面で効率的になる可能性はあるか。

- B352の既存3条件（I・M・H）の結果は変更しない。本計画の条件は**別の時点に実行する追加比較**で、同時に交互実行した比較ではない。
- ChatGPTの画面との同等性は確認できていない（下記）。結果はAPI条件の比較として扱う。

## 公式情報の確認結果（2026-12-19）

| 項目 | 確認結果 | 出典 |
| --- | --- | --- |
| APIでの提供 | 提供あり。モデル一覧で「GPT-6.3 Astra, our flagship model for complex reasoning and coding」。APIの利用制限（組織の認証・プレビュー等）の記述はない | [Models](https://developers.openai.com/api/docs/models)、[GPT‑6.3 Astra](https://developers.openai.com/api/docs/models/gpt-6.3-astra) |
| モデルID | `gpt-6.3-astra`（モデルページの「Model IDs」はこれだけ。日付付きスナップショットの記載なし） | 同上 |
| 推論設定 | Responses API の `reasoning.effort` は low・medium・high・xhigh・max。省略時は medium。none・minimal はない。推論要約の対応は本文で確認できず（未確認） | [Reasoning](https://developers.openai.com/api/docs/guides/reasoning) |
| ChatGPTの画面との対応 | 画面ではAstraに Light・Medium がある。ヘルプには「For a quick task in ChatGPT or Codex, try Light (Low in the Codex CLI)」とあるが、**APIの設定との対応は記載なし** | [Choosing a model in ChatGPT](https://help.openai.com/en/articles/20001354-choosing-a-model-in-chatgpt) |
| 単価（USD／百万トークン、標準・272K以下） | 入力8.00、キャッシュ入力0.40、出力40.00（キャッシュ書き込み 30分10.00・12時間20.00）。参考：`gpt-6.2-sol` は2.00・0.10・10.00で、Astraは入力・出力とも4倍 | [Pricing](https://developers.openai.com/api/docs/pricing) |
| その他 | コンテキスト1,050,000、最大出力128,000、Responses API対応 | モデルページ |
| 現在のAPIキーでの利用 | **利用可能。** 無料のモデル照会 `GET /v1/models/gpt-6.3-astra` が HTTP 200（2026-12-19 21:49 JST、記録は非公開の `results/exp041/astra-check/`） | — |

**「軽い推論設定」の扱い。** APIで最も軽い設定は `reasoning.effort: low`（none・minimal はない）。画面の Light と同じかは確認できないため、条件名は「Astra low」とし、「ChatGPTのLight相当かは未確認」と明記する。

## 条件

| 条件 | 設定 | 備考 |
| --- | --- | --- |
| AL（追加） | `gpt-6.3-astra`、`reasoning.effort: low`、`reasoning.summary: auto` | 本計画の主条件 |
| M′（任意の同時対照、推奨） | `gpt-6.2-sol`、`reasoning.effort: medium`、`reasoning.summary: auto` | B352のMと同じ設定。ALと交互に実行し、時点による応答時間・挙動の違いを見る |
| M（既存） | B352のM（2026-12-19 21:11〜21:15 JST に実行済み） | 結果は変更せず、比較に引用する |

共通：B352の固定した依頼文（[prompts.json](../analysis/api-reasoning-levels-20261219/prompts.json)、ハッシュは manifest.json）・レビュー8項目と記事2本・順序（A1、R1、R7、R4、R2、A2、R8、R5、R3、R6）・採点（[scoring.py](../analysis/api-reasoning-levels-20261219/scoring.py)）・出力上限（レビュー12,000、記事20,000。M・Hと同じ）・`store: false`・システムプロンプトなし・各試行は独立した1回の呼び出し。`prompt_cache_options` はM・Hと同じく送り、拒否された場合は `chat-latest` と同じ扱い（送らずに記録）とする。

## 評価

- **レビュー：** B352と同じ機械採点（正式合格、判定、重大な問題の検出・重要度・根拠・修正指示、誤検出、不要な追加作業、見落とし）。R3・R4の範囲外の既存の不具合（`TypeError`）の指摘の有無を、B352と同じ補足の観点で別に記録する（正式採点は変えない）。
- **記事：** 機械判定A1〜A7と、Opus 5.5の盲検評価（B352と同じ評価基準・依頼文・設定（effort medium、出力上限8,192）、評価者には条件を伏せる）。評価は AL の2本。M′ を行う場合、その2本は機械判定のみとする（盲検評価はB352のMの2本を引用）。
- **費用・時間：** 入力・キャッシュ入力・出力・推論トークン、回答の長さ、応答時間、API換算費用、合格1件あたりの費用。B352と同じく、単価の効果とトークン数の効果に分けて分析する。

**「効率的になる可能性がある」の判断。** 事前に次のどちらかを満たす場合に「可能性あり」とする（試行数が少ないため、効率が高いとは断定しない）。

1. 品質で M（B352）を上回る：レビューで M が不合格・見落とし・誤検出をした項目を AL が正しく扱い、かつ記事で事実の誤り・一般化・字数の問題が M 以下。
2. 品質が同じ水準で、費用または応答時間が M（M′ を行う場合は M′）を下回る。

単価が4倍のため、2の費用で下回るには、AL の出力（推論を含む）が M の約4分の1以下である必要がある。

## 費用見積もり

B352の実測トークン数（`gpt-6.2-sol` の入力）に Astra の単価を当てはめた。出力の量は未知のため、B352の各条件の出力量を仮定した3通りで示す。

| AL 10呼び出し（レビュー8＋記事2）の仮定 | 見込み |
| --- | --- |
| 出力が M と同程度 | 0.47 USD |
| 出力が H と同程度 | 0.54 USD |
| 出力が I と同程度 | 0.57 USD |

| 区分 | 見込み | 上限（案） |
| --- | --- | --- |
| 接続確認（AL の最小の呼び出し1回。effort・要約・`prompt_cache_options` の受理を確認） | 0.002 USD 未満 | 0.02 USD |
| 本番 AL のみ | 0.47〜0.57 USD | **1.20 USD** |
| 本番 AL＋M′（推奨） | 0.59〜0.70 USD | **1.40 USD** |
| Opusの盲検評価（AL の記事2本） | 0.19〜0.27 USD（B352の実績 1本0.091〜0.135） | **0.40 USD**（Anthropic） |

- 上限が見込みより大きいのは、B352と同じ予約方式（各ラウンドの前に、出力上限まで使った場合の最大額を確保できなければ止める）のため。Astraの記事1本の最大額は約0.83 USD で、上限1.00では2本目の記事の前に止まる。上限は予約に必要な額で、見込みの支出は上の表のとおり。
- OpenAI API残高の推定約2.53 USD に対し、AL＋M′ の上限1.40 USD と接続確認を合わせても収まる。
- 停止規則・失敗時の扱い（再試行しない、2回続けて失敗したら止める）、途中終了は無効試行とすることはB352と同じ。

## 実行手順（承認後）

1. 事前登録をB352の追加として確定（本計画の条件・判断基準・上限）。クライアントには `gpt-6.3-astra` の単価と effort を追加済み（[ai_lab/openai_responses.py](../ai_lab/openai_responses.py)、オフライン検査成功）。
2. 接続確認（C1）：effort low・要約 auto・`prompt_cache_options` が受理されるか、応答の effort と推論トークン、要約の有無を記録。
3. 本番：AL（と M′）を交互に10ラウンド。
4. 採点、盲検評価、集計。B352の報告書には追記の節を加え、既存3条件の数値は変えない。

所要時間の目安：本番5〜10分、評価約2分、集計と報告の追記を含めて1時間程度。

## 限界（予定）

- 既存3条件とは別時点の実行。M′ を行わない場合、応答時間の比較は時点の違いを含む。
- 各条件1〜2回。差が見えなくても同等とは結論しない。
- 「Astra low」と画面の Light の対応は未確認。
- 盲検評価はClaude 1体で、素材もClaudeが書いた。
