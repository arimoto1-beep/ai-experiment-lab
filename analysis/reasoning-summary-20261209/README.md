# AI実験室 #28 B269 推論要約の予備実験

[報告](report.md) · [事前登録](preregistration.md) · [公開結果](public-runs.json) · [公開前監査](publication-audit.md)

## 再実行

Windows の既存個人用 Anthropic API 認証を利用する。リポジトリ直下から新規出力先を指定する。実APIで動かすと12件の生成と無料計数を行う。上限、送信順、停止条件は事前登録を参照。

```powershell
py -3 -E -s -B -m analysis.reasoning-summary-20261209.run --output results/reasoning-summary-20261209/reproduction
```

試行前台帳は `<試行ID>-attempt.json`、完了記録は `<試行ID>-observation.json`。断片は `fragments` にイベント番号、ブロック番号、相対ミリ秒およびJSTで保存する。実行記録には設定、固定ファイルの実行時バイト列のハッシュ、既知の費用と失敗時の予約残高がある。

## 保存済み実行の再集計

同じ実行の `results/reasoning-summary-20261209/live/` と採点時に保存した `answer-review-map.json`・`summary-review-map.json` を使う。各マップは評定用IDから試行IDへの対応で、公開結果にも `answer_code`・`summary_code` として含まれる。新規実行では各出力を固定基準に従って採点し、当該実行の評定・照合を使う。

```powershell
py -3 -E -s -B -m analysis.reasoning-summary-20261209.analyze results/reasoning-summary-20261209/live --output results/reasoning-summary-20261209/recomputed.json
py -3 -B -m pytest -q analysis/reasoning-summary-20261209/test_capture.py tests/test_personal_api.py tests/test_windows_registration.py
```

公開JSONの最終回答は架空課題の採点用本文。推論要約本文と到着順の断片本文はローカルの実行記録に保管し、公開JSONには要約の評定と要旨、最初・最後の断片の受信時刻、断片数、ハッシュを収録する。 [公開前監査](publication-audit.md)
