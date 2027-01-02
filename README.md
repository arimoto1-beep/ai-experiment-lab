# ai-experiment-lab（AI実験室）

AIを使っていて浮かんだ疑問を、小さな実験で確かめ、条件・データ・採点・失敗まで公開するプロジェクトです。原則として毎日1実験・1記事を目指しています。

## まず読むもの

| 見たいもの | 場所 |
|---|---|
| 記事を読む | [公開記事一覧](ARTICLES.md)（全記事の note・X・実験データへのリンク） |
| 1週間のまとめと累計の統計 | [週刊AI実験室](ARTICLES.md#週刊ai実験室) |
| 実験の条件・データ・採点を確かめる | [公開記事一覧](ARTICLES.md)の「公開タグ」から、記事ごとの実験データへ |
| これから確かめたい疑問と、検証の状況 | [実験バックログ](BACKLOG.md) |
| 研究計画 | [依頼と研究計画の一覧](docs/EXPERIMENT_REQUESTS.md) |

## いま取り組んでいる研究

- [会話の約束は、なぜ守られなくなるのか](docs/CONVENTION_DRIFT_RESEARCH_PLAN.md)（REQ-009、#46〜#51）
- [材料が足りないまま記事を頼まれたAIは、何を書き足すのか](analysis/writing-without-records-20261231/main-report.md)（B407、#52。続きの候補は B408・B409）
- [使わないツールを渡すだけで、AIの答えは変わるのか](analysis/unneeded-tools-main-20270102/main-report.md)（REQ-011、B410、#53。続きの候補は B411・B413〜B415）
- [AIは誤った前提を疑えるか](docs/ADVERSARIAL_CONDITIONS_RESEARCH_PLAN.md)（REQ-008、#41・#42）
- [デジタル庁のガイドブックが勧める開発方法は、どの条件で役に立つか](docs/AI_DRIVEN_DEV_GUIDEBOOK_RESEARCH_PLAN.md)（REQ-010、計画のみ）

## 実験の進め方

- 問題・正解・回数・採点・判定を、実行の前に固定します。予想どおりにならなかった結果も公開します。
- 現在の標準の被験モデルは Claude Haiku 5.5（effort high）です。実験ごとに変わることがあります。
- 費用は公表単価による API換算額で、実際の請求額とは分けています。
- 少ない回数の実験が多く、結果はその条件での観察です。AI全般の性質を示すものではありません。
- 運用の決まりは [AGENTS.md](AGENTS.md)、公開の範囲は [公開方針](docs/PUBLICATION_POLICY.md) にあります。

## 実験を再現するには

`analysis/<実験名-日付>/` の README に、条件・データ・再現手順があります。#13以降は、記事の時点の版を `expNNN-article` のタグから開けます（リンクは公開記事一覧にあります）。#2〜#12 はタグがなく、公開記事一覧から実験記録へ進めます。

## 構成

| パス | 内容 |
|---|---|
| `analysis/` | 実験ごとの事前登録・データ・採点・報告 |
| `docs/` | 研究計画、依頼の管理、公開方針 |
| `docs/BACKUP.md` | Git 管理外の研究データのバックアップ手順と実施記録 |
| `docs/weekly/` | 週刊AI実験室の調査資料と集計 |
| `ai_lab/`・`problems/`・`benchmarks/`・`tests/`・`data/` | 初期の実験の道具・課題・テスト・結果 |

## 以前の説明

このページに載せていた実験の紹介（#7〜#20、#32 など）と、最初の道具の使い方は、[初期の実験と道具の説明](docs/EARLY_EXPERIMENTS.md)に移しました。よく参照される項目は次のとおりです。

- <a name="haiku-55-と-opus-48-の比較"></a>[Haiku 5.5 と Opus 4.8 の比較（#2）](docs/EARLY_EXPERIMENTS.md#haiku-55-と-opus-48-の比較)
- <a name="仕様書の矛盾検出ベンチマーク"></a>[仕様書の矛盾検出ベンチマーク（#2〜#4）](docs/EARLY_EXPERIMENTS.md#仕様書の矛盾検出ベンチマーク)
- <a name="仕様書矛盾検出の第2セット"></a>[仕様書矛盾検出の第2セット](docs/EARLY_EXPERIMENTS.md#仕様書矛盾検出の第2セット)
- <a name="sonnet-46-を加えた第2セットの比較"></a>[Sonnet 4.6 を加えた第2セットの比較（#3）](docs/EARLY_EXPERIMENTS.md#sonnet-46-を加えた第2セットの比較)
- <a name="haiku-45前世代の小型モデルとの比較"></a>[Haiku 4.5 との比較（#4）](docs/EARLY_EXPERIMENTS.md#haiku-45前世代の小型モデルとの比較)
- <a name="推論設定とthinkingの記録"></a>[推論設定とThinkingの記録](docs/EARLY_EXPERIMENTS.md#推論設定とthinkingの記録)
- <a name="プロンプトの最小性検証手順の比較"></a>[プロンプトの最小性検証手順の比較](docs/EARLY_EXPERIMENTS.md#プロンプトの最小性検証手順の比較)

ほかに、[Fable 5.2 プロンプト100選の検証索引](docs/FABLE_52_PROMPT_REVIEW.md)もあります。
