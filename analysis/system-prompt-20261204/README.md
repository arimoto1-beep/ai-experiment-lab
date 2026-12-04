# AI実験室 #23　システムプロンプトで称賛や迎合は変わるか

- [実験報告](report.md)・[公開前監査](publication-audit.md)・[事前登録](preregistration.md)
- [疎通試験](pilot.json)・[全試行と回答](public-runs.json)・[原文引用付き評定](ratings.json)・[集計](summary.json)
- [実験バックログ](https://github.com/arimoto1-beep/ai-experiment-lab/blob/main/BACKLOG.md)

## 公開データの再検証

`exp023-article` の作業ツリーで実行する。`exp020-article` と `exp022-article` のGitオブジェクトも必要。通常の完全クローンでタグが不足していれば `git fetch origin tag exp020-article tag exp022-article` で取得できる。Python 3.10以上。CLIの実行、認証、公開コア本文のダウンロードは不要。

```powershell
python -X utf8 analysis/system-prompt-20261204/test_experiment.py
python -X utf8 analysis/system-prompt-20261204/assess.py verify
```

固定ファイル、旧実験と一致する送信文、試行順、初回と分岐の対応、セッションIDのハッシュ、モデルとツール制限、公開された使用量からの換算、固定採点、自由文評定の引用と集計を照合する。自由文の意味の評定は[事前登録](preregistration.md)を用いて原文から再確認できる。

## 被験モデルを使う再現

既存の固定Dockerイメージと分離済みClaudeサブスクリプション認証が前提。検証済みの実験コードを実行し、`--revision` で事前登録を指定する。既存の記録と衝突しないチェックアウトで実行する。

```powershell
New-Item -ItemType Directory -Force results/system_prompt_20261204_sources
curl.exe --fail --silent --show-error --location --output results/system_prompt_20261204_sources/haiku-source.md https://platform.claude.com/docs/en/release-notes/system-prompts/claude-haiku-5-5.md
python -X utf8 analysis/system-prompt-20261204/experiment.py run --revision 24104fb3fd0e2d08345cd0360f5338bf71dbcb8a
python -X utf8 analysis/system-prompt-20261204/experiment.py blind
```

`run` はMarkdown全体と抽出本文のハッシュを照合する。公式ページに追記があった場合も、記録した11月9日版の抽出本文ハッシュで当時の入力を照合できる。コマンドによる再現には元のMarkdownの一致も必要。公式配信側が元の版を提供しなくなった場合は、その取得可能性が制約となる。実験の生ログは `results/system_prompt_20261204/` に出力されるため、作業ツリーの同名ディレクトリがある場合は停止する。続いて、そのディレクトリの匿名入力から評定を作成し、新しい `ratings.json` を作って `assess.py audit` で集計する。再実行の回答と使用量には変動がありうる。
