# 研究データのバックアップ

Git で管理していない研究データ（実験の生データ、非公開テストなど）を、作業用とは別の物理ディスクへ保存する手順です。Git で管理しているファイルは GitHub に控えがあるため、対象にしません。

## 使い方

主フォルダーで実行します。終了コードが 0 で、「成功」「合格」と表示されたときだけ、できたものとして扱います。

```
python -X utf8 -m ai_lab.backup create --dest F:\ai-experiment-lab-backup
python -X utf8 -m ai_lab.backup verify <ZIP>
python -X utf8 -m ai_lab.backup restore-test <ZIP> --into <リポジトリの外の空のフォルダー> --compare-source
```

- 1回ごとに、`ai-experiment-lab-日付-時刻.zip`、ファイル単位の SHA-256 一覧（`.manifest.json`、ZIP の中にも同じもの）、ZIP 自体の SHA-256（`.zip.sha256`）ができます。
- `create` は、書き込んだ ZIP を読み直して全ファイルを照合し、その間に元のデータが変わっていないことも確かめます。
- 読めない場所、作業中の変化、照合の不一致、容量不足があれば失敗とし、途中のファイルを `.partial` という名前で残します。`.partial` はバックアップとして数えません。

## いつ行うか

- 記事公開後のクローズ処理のたびに `create` を行います（[AGENTS.md](../AGENTS.md) のクローズ手順）。worktree を削除する前に済ませます。
- 復元テストは、3か月ごとと、スクリプトや保存先を変えたときに行います。次回は2027年4月の最初のクローズ処理です。
- 名前に `INCOMPLETE-DO-NOT-RESTORE` が付いた世代は不完全です。復元には使いません。
- 世代は当面削除しません。スクリプトにも、既存の世代を消したり上書きしたりする処理はありません。

## 対象と除外

対象は、主フォルダーにある Git 管理外のファイルの全部です。新しい実験のフォルダーも自動で入ります。除外するのは次のものだけで、場所と理由を一覧に残します。

- キャッシュ（`__pycache__`、`.pytest_cache` など）と Python の仮想環境
- 内容を確かめたうえで、場所を名指しした再生成可能なもの（過去の pytest の一時フォルダーと、テスト用の依存パッケージ）
- 認証情報とみられる名前または文字列を含むファイル。研究データが誤って除外されることがあるため、`create` の表示を毎回確認します
- 権限不足で読めない6フォルダー（下記）。これ以外に読めない場所があれば、失敗になります

リポジトリの外にあるもの（開発AIのセッション記録と記憶、Docker の認証 volume）は対象外です。ZIP には非公開テストと生ログが含まれるため、公開しません。

## 実施記録

**2027-01-02（初回）**

- 正式な世代：`ai-experiment-lab-20270102-203935.zip`（44,256件、233,593,240バイト、ZIP は 87,895,599バイト）。
- 復元テスト：空のフォルダーへ復元した全件が、一覧とも元のデータとも一致した。新しいクローンと組み合わせ、#53 の集計が復元した生データから再現し（改行コードを除き一致）、非公開テストを使う `tests/test_agentic_dev.py` も合格した。元のデータには書き込んでいない。テスト用の復元先は不要で、削除の承認も得たが、開発AIの環境の保護機能で削除できず、利用者の手作業に残した。
- **復元に使わない世代**：`ai-experiment-lab-20270102-203828-INCOMPLETE-DO-NOT-RESTORE.zip`。モデル応答の署名を認証情報と誤って判定し、34件の生データが抜けた。判定を直して、上の正式な世代を取り直した。世代を削除しない方針のため残し、承認を得てファイル名に不完全と明示した（元の名前は `ai-experiment-lab-20270102-203828.zip`、ZIP の中身は変更なし）。
- わざと1バイト壊した ZIP は、失敗と判定された。

## 検討課題

- **外部媒体への保存**：今の保存先は同じ PC の別ディスクで、PC の故障・盗難・災害・ランサムウェアでは元のデータと同時に失うおそれがある。外付けディスクやクラウドを使うか、暗号化、頻度、費用を今後検討する。

### 権限不足で読めない6フォルダー

`results/` の次の6つは、Codex の隔離環境で動かした pytest の一時フォルダーとみられますが、中身は確認できていません。権限変更と削除は行いません。

- `inventory-validation`、`inventory-full-validation`（2026-10-10）
- `commit-validation-20261014-22c07b9f793e427bb2919bf45e673033`（2026-10-14）
- `pytest-agentic-dev`、`pytest-agentic-full`（2026-10-17）
- `pytest_exp020_20261201`（2026-12-01）

調べるときは、スタートメニューで「PowerShell」を右クリックして「管理者として実行」を選び、次を貼り付けます。`robocopy` の `/L` は一覧を出すだけの指定で、コピー・権限変更・削除は行いません。`/B` は、管理者のバックアップ用の権限で読む指定です。

```powershell
$results = 'D:\work\ai-experiment-lab\results'
$out = 'F:\ai-experiment-lab-unreadable-check'
New-Item -ItemType Directory -Force $out | Out-Null
$names = 'inventory-validation', 'inventory-full-validation',
  'commit-validation-20261014-22c07b9f793e427bb2919bf45e673033',
  'pytest-agentic-dev', 'pytest-agentic-full', 'pytest_exp020_20261201'
foreach ($n in $names) {
  robocopy "$results\$n" "$out\not-created" /L /E /B /XJ /R:0 /W:0 /FP /TS /BYTES /NP "/UNILOG:$out\$n.txt" | Out-Null
  "$n  終了コード $LASTEXITCODE"
  icacls "$results\$n" *> "$out\$n-acl.txt"
}
```

- 終了コードが 0〜7 なら一覧を取れています（1 は「ファイルがある」という意味）。8 以上は読めなかったことを示すので、そこで止めます。
- `F:\ai-experiment-lab-unreadable-check` にできた一覧で、`test_` で始まる pytest のフォルダー以外のものがないか、件数と大きさとともに確認します。`-acl.txt` には、読める場合に権限の設定が入ります。
- 一覧を見たうえで、残す・複製する・削除するのどれにするかを決めます。権限変更（`takeown`、`icacls /grant`）と削除には、別途承認が必要です。
