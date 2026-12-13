# #31 本番実行前の確認

2026-12-12 JST、基準コミット `2588e50`。凍結マニフェスト・入力を再照合し、予備の記録、共用クライアント、本番の条件・採点基準を保持した。API単価は固定条件と一致。 [公式単価](https://www.anthropic.com/claude/haiku)

本番専用の `transport.py` は4,096で共用実装へ委譲し、8,192だけに上限対応を追加した。新規単一ユーザーメッセージ、既存認証、既存HTTPS、adaptive／summarized、medium、standard、事前計数、予約精算を維持。親・子は段階別に保存し、先に確定した親の意味採点を確認してから子を実行する。両段階で最初の締切・予算・呼び出し数を共有する。

無通信テスト4件が成功。二つの実リクエスト組み立てが `max_tokens` 以外同一で、Thinking込みの上限、正常終了と上限中断の記録、途中で切れた親の子パケットの抑止、費用・時間超過時の通信前停止、推論要約・最終回答・終了理由・使用量の保存を確認。既存のクライアント・認証関連テストは15件成功、4件スキップ、2サブテスト成功。4,096の共用設定と既存の予備を含む凍結資料に差分なし。

```powershell
python -B -m analysis.task-decomposition-main-20261212.prepare verify
python -B -m unittest analysis.task-decomposition-main-20261212.test_offline -v
python -B -m pytest -q -p no:cacheprovider tests/test_personal_api.py tests/test_windows_registration.py
```
