# OpenAI API の利用経路（2026-12-19 に初回の接続を確認）

AI実験室で OpenAI API を使うときの、認証、接続確認、クライアント、費用管理の手順をまとめる。初回の利用は #40（B347）の評定者 gpt-6.1-terra。REQ-005 など、後続の研究でもこの経路を再利用する。

## 認証

- APIキーは Windows 資格情報マネージャーの汎用資格情報 `ai-experiment-lab/openai` に置く（Anthropic と同じ方式、[推論要約の観測性](REASONING_SUMMARY_OBSERVABILITY.md)の「認証」）。
- 登録・更新：`pyw -3 -E -s -B -m ai_lab.windows_credentials --register openai` が開くマスク付きの画面に、利用者が入力する。AIはキーを見ない。
- キーをソース、Git、ログ、コマンド引数、環境変数、結果ファイルに書かない。[ai_lab/openai_check.py](../ai_lab/openai_check.py) は記録を保存する前に、キーが含まれていないことを確かめる。
- 2026-12-19、利用者の承認を得て登録した。登録後の記録ファイルにキーの文字列が含まれないことを確認した。

## 接続確認（[ai_lab/openai_check.py](../ai_lab/openai_check.py)）

段階を名指ししない限り、何も送信しない。

| 段階 | コマンド | 課金 | 2026-12-19 の結果 |
| --- | --- | --- | --- |
| status | `python -E -s -B -m ai_lab.openai_check status` | なし（送信しない） | 登録済み |
| model | `... openai_check model gpt-6.1-terra` | なし（モデル情報の取得） | HTTP 200、`gpt-6.1-terra` を利用可能 |
| respond | `... openai_check respond gpt-6.1-terra` | あり（最小の1回） | 成功。入力18・出力5トークン（推論0）、0.000043 USD、応答「OK」、`status: completed` |

respond の応答で、推論の設定は `effort: medium`（送信では指定していない。サーバー側の既定値）、`service_tier: default`、`summary: null` だった。結果は `results/openai-check/`（Git 管理外）に残る。

## クライアント（[ai_lab/personal_api.py](../ai_lab/personal_api.py)）

- `PersonalApi("openai", Limits(呼び出し数, USD, 秒)).complete(model, messages, max_output)`。テキストのメッセージだけ。システムプロンプト・ツールなし。
- 送信本文：`model`、`input`、`max_output_tokens`、`store: false`、`service_tier: "default"`、`prompt_cache_options: {"mode": "explicit"}`。推論の設定は送らないため、サーバーの既定値（2026-12-19 時点で gpt-6.1-terra は `medium`）になる。
- 呼び出しごとに、無料の入力トークン計数（`/v1/responses/input_tokens`）の後に生成を1回送る。自動再試行はない。ストリーミングと推論要約には対応していない（指定すると送信前にエラー）。
- 費用は、入力16,384トークンと指定した最大出力を単価（gpt-6.1-terra：入力1・出力5 USD／百万トークン）で予約してから送る。呼び出し後に実際の使用量で精算する。キャッシュの使用量が返ると止める。
- 送信本文の記録：#40 の `run.recording` と同じく、`personal_api._http` を包めば、実際に送った本文を呼び出しごとに残せる（メッセージ本文はハッシュに置き換える）。

## 後続の研究で使うとき（REQ-005 など）

- **推論の強さを指定する呼び出しは [ai_lab/openai_responses.py](../ai_lab/openai_responses.py) を使う**（2026-12-19 追加）。#40 の凍結済みコード（[freeze-main.json](../analysis/wrong-tests-20261219/freeze-main.json) に含まれる `personal_api.py`）は変更していない（利用者の指示、2026-12-19）。新しいモジュールは `personal_api` の HTTPS 層・予算・エラー・資格情報の読み出しをそのまま使い、次を加えた。
  - `Setting(model, effort, summary, max_output)` で条件を固定する。`effort=None` は推論の設定を送らない（サーバーの既定値）。`chat-latest` は推論の設定を受け付ける記載がないため `None` だけ、`gpt-6.2-sol` は `low`・`medium`・`high` だけを許す（`none` は公式に拒否と記載）。`summary=True` で `reasoning.summary: "auto"` を送る。
  - 単価表：`chat-latest` 入力5・出力30、`gpt-6.2-sol` 入力2・出力10、`gpt-6.1-terra` 入力1・出力5（USD／百万トークン、標準・短い文脈。[料金ページ](https://developers.openai.com/api/docs/pricing)、2026-12-19確認）。
  - 上限：本文64KiB、計数の入力16,384トークン、最大出力32,768トークン（推論トークンを含む）。予約は、計数した入力の1.25倍＋256トークンと最大出力で行い、実際の入力が予約を超えたら止める。
  - `extract()` で、表示テキスト、推論要約、`status`（`incomplete` と理由を含む）、推論トークン数、応答の `reasoning.effort`、応答のモデル名を取り出す。出力上限で途中終了した応答も課金されるため、費用を精算して返す（再試行はしない）。
  - オフライン検査：[tests/test_openai_responses.py](../tests/test_openai_responses.py)。
- 有料の呼び出しで、条件ごとに受け付けられること（`reasoning.effort` が指定どおりか、推論要約が返るか。要約には組織の認証が必要な場合があると公式に記載）を確かめる手順は [REQ-005 の計画](REQ005_API_REASONING_LEVELS_PLAN.md#接続確認承認待ち) に置いた。
- ChatGPT の製品上の「インスタント」「推論の強さ」は製品の設定で、API の推論設定と同じとはみなさない（BACKLOG B02・B323）。API で比べる場合も、製品環境の比較とは別の条件として記録する。
- 費用の見積もりには、計数エンドポイントの入力トークンと、生成の `output_tokens`（推論トークンを含む）を使う。

## 残高と費用の記録

- 2026-12-19、利用者の申告で残高 3.39 USD（接続確認の前）。#40 の評定後、利用者の申告で約 3.20 USD。
- 同日の使用（API換算）：接続確認 0.000043 USD、#40 の評定（gpt-6.1-terra、64件）は[#40 の報告](../analysis/wrong-tests-20261219/report.md)に記録。
- 実請求額は OpenAI の管理画面で確認する。ここに残すのは API 換算額である。
