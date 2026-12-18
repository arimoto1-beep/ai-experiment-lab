# Claude Codeのオプション一覧

[研究計画](../CLAUDE_CODE_OPTIONS_RESEARCH_PLAN.md)の付録。2026-12-18 JSTに作成。

| ファイル | 内容 |
| --- | --- |
| [settings_keys.csv](settings_keys.csv) | 2.1.351のVS Code拡張に同梱された設定スキーマの全188項目 |
| [cli_flags.csv](cli_flags.csv) | 2.1.299・2.1.351の `--help` と公式CLIリファレンスに載るフラグ全89項目 |
| [make_inventory.py](make_inventory.py) | 上の2表を再生成するスクリプト（モデル呼び出しなし） |

## 列の意味

- `mechanism`：設定が効く仕組み。M1 プロンプト、M2 APIリクエストのパラメータ、M3 Claude Code側の処理、M4 AI呼び出し回数、M5 使用モデル、M6 コンテキスト構成、M7 ツール・権限・実行環境、M8 計測・記録。
- `relevance`：A＝実験で直接操作する候補、B＝条件として固定・記録が必要、C＝間接的。空欄は実験の主対象外。
- `backlog`：登録先のバックログID。「実験保留」は研究計画に理由を記載。
- `schema_default`：スキーマに既定値の項目がある場合だけ記入。多くの既定値は説明文中にしかなく、主要なものは研究計画の本文に記載した。
- `deprecated_in_schema`：スキーマの説明が非推奨と明記している項目。
- `in_official_cli_reference`：公式CLIリファレンス（2026-12-18取得）への掲載。`--allowed-tools`・`--disallowed-tools`・`--background` は掲載フラグの別名。

公式の説明文は転載していない。各項目の説明は[公式の設定一覧](https://code.claude.com/docs/en/settings-reference)、[CLIリファレンス](https://code.claude.com/docs/en/cli-reference)を参照する。

## 再生成

```
claude --help > help_old.txt        # 比較したい旧版
<新しい版の claude> --help > help_new.txt
python -I make_inventory.py <拡張のフォルダ>/claude-code-settings.schema.json help_old.txt help_new.txt .
```

作成時の入力のSHA-256：スキーマ `d5a8f087cc731c99fc189f2c050200303cfd62065791fd4448bdc7a9893b1760`、2.1.299の `--help` 出力 `550db4f88ae1d97bf7244ca96dc89554aabd3978241ceb69f79001e816c35f09`、2.1.351の `--help` 出力 `100f8f9208f95af0f67577fd789889a5d55b699ae68ba9fe1af8b3d2dad8e354`。`--help` の出力とスキーマ本体は公式配布物のため保存していない。
