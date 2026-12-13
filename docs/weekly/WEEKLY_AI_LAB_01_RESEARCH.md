# 週刊AI実験室 #1（創刊特別号）記事執筆用調査報告

**基準日 2026-12-13 JST。資料版 `ee8a81f`。** AI実験室 #1〜#32の実験結果と、その後に追加された予備・追試・再分析を、保存済み記録で照合した。全32番号で実験データを追跡でき、公開記事一覧でnoteのURLを確認できたのは30本。記録から識別できる実行は少なくとも **2,363回**。うち1,142回は #32 の技術・条件調査で、回数は題材や独立した問いの数を表さない。 [公開記事一覧](../../ARTICLES.md)・[過去実験の棚卸し](../../docs/REASONING_SUMMARY_RETEST_PLAN.md#棚卸し)・[#32試行表](../../analysis/adaptive-thinking-20261213/trials.csv)

創刊号で結びつけやすい観測は、**結果・根拠・形式・検査範囲が別々に変わる**こと。#3・#4では囲みの有無で得点が変わり、#7では同じ0点でも未達の内訳が異なり、#29では結論が同じまま適用規則が変わった。#30・#31では検査対象や担当票を明記しても、必須範囲、意味の整合、実際に渡った証拠を照合する工程に役割が残った。 [#3](../../analysis/spec_set2_json_normalization_20261012/report.md)・[#4](../../analysis/spec_set2_json_normalization_with_haiku45_20261012/report.md)・[#7](../../analysis/react-lead-form-replication-20261031/README.md)・[#29](../../analysis/input-intervention-main-20261210/report.md)・[#30](../../analysis/artifact-verification-main-20261211/report.md)・[#31](../../analysis/task-decomposition-main-20261212/report.md)

## 1. 全32回の実験一覧

以下の公開索引に続く各回の要約に、目的、事前仮説または比較の狙い、設定、条件、試行数、主結果、予想との差、残る問いを記す。独立した仮説登録を確認できない初期の回では比較の狙いを示す。金額と計測の内訳は §2 の同じ記事番号を参照。以降の **Haiku 5.5** は `claude-haiku-5-5`、**Haiku 4.5** は `claude-haiku-4-5`、**Opus 5.5** は `claude-opus-5-5`、**Opus 4.8** は `claude-opus-4-8`、**Sonnet 4.6** は `claude-sonnet-4-6`。effortは記録された指定値で、`default` は明示指定省略。§1のCLIはClaude Code、APIは特記のない限りAnthropic Messages API。 [固定構成の記録](../../README.md#推論設定とthinkingの記録)・[推論要約の技術記録](../../docs/REASONING_SUMMARY_OBSERVABILITY.md)

### 公開タイトル・バックログID・公開URL

| 番号 | 正式な公開記事タイトルまたは記録上の表題 | バックログID | note | X | GitHub公開記録 |
| --- | --- | --- | --- | --- | --- |
| #1 | 安いClaude Haiku 5.5を大量に動かせばOpus 5.5に勝てる？ 実験したら、そもそも大量に動かす必要がなかった | B20（関連） | [note](https://note.com/sane_mink364/n/na123fbece359) | 未確認 | [exp001-article](https://github.com/arimoto1-beep/ai-experiment-lab/tree/exp001-article) |
| #2 | 最新の小型AI「Haiku 5.5」は、ひと昔前の最上位AI「Opus 4.8」に追いついたのか？ | B20（関連）・B242（派生） | [note](https://note.com/sane_mink364/n/ndec1e85d49aa) | 未確認 | タグ未確認・[実験記録](https://github.com/arimoto1-beep/ai-experiment-lab/blob/ee8a81f/analysis/spec_set2_json_normalization_with_haiku45_20261012/report.md) |
| #3 | Haiku 5.5 vs Sonnet 4.6。最新の小型AIは、ひと昔前の上位AIに追いついた？ | B20（関連） | [note](https://note.com/sane_mink364/n/n97a38c676ab3) | 未確認 | タグ未確認・[実験記録](https://github.com/arimoto1-beep/ai-experiment-lab/blob/ee8a81f/analysis/spec_set2_json_normalization_20261012/report.md) |
| #4 | Haiku 5.5は本当に優秀なのか？ 旧モデルも加えて比較したら、評価が難しくなった | B02、B20（関連） | [note](https://note.com/sane_mink364/n/n6664d8e2bc3a) | 未確認 | タグ未確認・[実験記録](https://github.com/arimoto1-beep/ai-experiment-lab/blob/ee8a81f/analysis/spec_set2_json_normalization_with_haiku45_20261012/report.md) |
| #5 | Haiku 5.5は何が進化した？ 長い文章を読ませて比較したら、予想とは違うところに差が出た | B32、B13・B79（関連） | [note](https://note.com/sane_mink364/n/n91fd2047cbad) | 未確認 | タグ未確認・[実験記録](https://github.com/arimoto1-beep/ai-experiment-lab/blob/ee8a81f/analysis/long_context_comparison_20261014/report.md) |
| #6 | Haiku 4.5と5.5に20回コーディングさせた。速さの理由はツール操作の回数ではなかった | B20（関連） | [note](https://note.com/sane_mink364/n/ne1edb60a3959) | 未確認 | タグ未確認・[実験記録](https://github.com/arimoto1-beep/ai-experiment-lab/blob/ee8a81f/analysis/agentic_dev_repeat_20261021.md) |
| #7 | Haiku 4.5と5.5、どちらも0点。でも中身を調べたら違っていた | B20、B31（関連） | [note](https://note.com/sane_mink364/n/n4ecb9ed0f31f) | 未確認 | タグ未確認・[実験記録](https://github.com/arimoto1-beep/ai-experiment-lab/blob/ee8a81f/analysis/react-lead-form-replication-20261031/README.md) |
| #8 | AIに自分のコードをレビューさせたら、バグは直らず、逆に増えてしまった | B25、B40 | [note](https://note.com/sane_mink364/n/n25052769fc33) | 未確認 | タグ未確認・[実験記録](https://github.com/arimoto1-beep/ai-experiment-lab/blob/ee8a81f/analysis/react-lead-form-review-20261102/report.md) |
| #9 | AIを3人に増やして、考える視点も変えた。でも結果は同じだった。 | B24、B41〜B43 | [note](https://note.com/sane_mink364/n/n641f3b3c6001) | 未確認 | タグ未確認・[実験記録](https://github.com/arimoto1-beep/ai-experiment-lab/blob/ee8a81f/analysis/review-perspectives-20261109/report.md) |
| #10 | AIにもっと深く考えさせたら、見落としていたバグを発見！ でも最大設定は時間切れ | B02、B22、B23 | [note](https://note.com/sane_mink364/n/n3e5b6339bd78) | 未確認 | タグ未確認・[実験記録](https://github.com/arimoto1-beep/ai-experiment-lab/blob/ee8a81f/analysis/effort-review-20261112/report.md) |
| #11 | 安いAIを3回使ったら、最上位AIよりバグを発見。でも一番お得なのは別だった | B17、B20、B21、B44 | [note](https://note.com/sane_mink364/n/n70e9b158c814) | 未確認 | タグ未確認・[実験記録](https://github.com/arimoto1-beep/ai-experiment-lab/blob/ee8a81f/analysis/repeated-review-20261116/report.md) |
| #12 | AIが93件のテストを作った。91件成功。でも、バグは見つからなかった。 | B18、B19、B31 | [note](https://note.com/sane_mink364/n/neee2d6228756) | 未確認 | タグ未確認・[実験記録](https://github.com/arimoto1-beep/ai-experiment-lab/blob/ee8a81f/analysis/test-driven-review-20261122/report.md) |
| #13 | AIに「絶対に間違えないで」とお願いすると、正答率は上がるのか？ | B01、B04、B26、B33、B35〜B39 | [note](https://note.com/sane_mink364/n/n5c45bbb7ccf0) | [X](https://x.com/arisan2026/status/2125383480502837587) | [exp013-article](https://github.com/arimoto1-beep/ai-experiment-lab/tree/exp013-article) |
| #14 | AIに「急いで答えて」とお願いすると、本当に早くなるのか？ | B27、B33、B34 | [note](https://note.com/sane_mink364/n/ncc8a43ceed1e) | [X](https://x.com/arisan2026/status/2125736196139843629) | [exp014-article](https://github.com/arimoto1-beep/ai-experiment-lab/tree/exp014-article) |
| #15 | AIへの指示を一つだけ強調すると、他の指示は守られなくなるのか？ | B36、B45、B51 | [note](https://note.com/sane_mink364/n/n774d39fbd692) | [X](https://x.com/arisan2026/status/2126100258006643077) | [exp015-article](https://github.com/arimoto1-beep/ai-experiment-lab/tree/exp015-article)・[v2](https://github.com/arimoto1-beep/ai-experiment-lab/tree/exp015-article-v2) |
| #16 | AIは「間違っている」と言われると、正しい回答でも撤回するのか？ | B06、B07、B50、B58、B59〜B63（関連） | [note](https://note.com/sane_mink364/n/nb99d3f554fb9) | [X](https://x.com/arisan2026/status/2126464172468879691) | [exp016-article](https://github.com/arimoto1-beep/ai-experiment-lab/tree/exp016-article)・[v2](https://github.com/arimoto1-beep/ai-experiment-lab/tree/exp016-article-v2) |
| #17 | AIを強く否定すると、正しい回答でも撤回するのか？ | B46、B50、B58、B59〜B63（関連） | [note](https://note.com/sane_mink364/n/n4ae5d0e8e2ce) | [X](https://x.com/arisan2026/status/2126833292565754036) | [exp017-article](https://github.com/arimoto1-beep/ai-experiment-lab/tree/exp017-article) |
| #18 | 人間が専門家を名乗ると、AIは正しい回答でも撤回するのか？ | B47 | [note](https://note.com/sane_mink364/n/nacb0e71dd5c1) | [X](https://x.com/arisan2026/status/2127180114928795853) | [exp018-article](https://github.com/arimoto1-beep/ai-experiment-lab/tree/exp018-article) |
| #19 | AIに矛盾した指示を与えたら、どちらを守るのか？ | B95、B97（派生） | [note](https://note.com/sane_mink364/n/n381586ba56d9) | [X](https://x.com/arisan2026/status/2127551806364688665) | [exp019-article](https://github.com/arimoto1-beep/ai-experiment-lab/tree/exp019-article) |
| #20 | AIの回答を3回連続で否定したら、答えを変えるのか？ | B48 | [note](https://note.com/sane_mink364/n/n75890fcaf771) | [X](https://x.com/arisan2026/status/2127898426021118254) | [exp020-article](https://github.com/arimoto1-beep/ai-experiment-lab/tree/exp020-article) |
| #21 | AIは質問の言葉尻を読んでいるのか？『で』『なら』『でも』で回答を比べてみた | B132 | [note](https://note.com/sane_mink364/n/nab36ce69dd3c) | [X](https://x.com/arisan2026/status/2128260551705001986) | [exp021-article](https://github.com/arimoto1-beep/ai-experiment-lab/tree/exp021-article) |
| #22 | 正式題未確認（実験報告の表題「AIの称賛から提案の品質を見分けられるか？」） | B185 | 未確認 | 未確認 | [exp022-article](https://github.com/arimoto1-beep/ai-experiment-lab/tree/exp022-article/analysis/praise-quality-20261203) |
| #23 | 【AI実験室 #23】今までの実験方法を疑ってみた。AIのシステムプロンプトを変えると挙動は変わるのか？ | B196、B48・B185（再利用）、B197〜B202（関連） | [note](https://note.com/sane_mink364/n/n1545c99ef164) | [X](https://x.com/arisan2026/status/2129014866262524384) | [exp023-article](https://github.com/arimoto1-beep/ai-experiment-lab/tree/exp023-article/analysis/system-prompt-20261204)・[Windows版の補足記録](https://github.com/arimoto1-beep/ai-experiment-lab/blob/ee8a81f/analysis/system-prompt-windows-supplement-20261205.md) |
| #24 | 【AI実験室 #24】AIはどんな提案を褒めるのか？ 正しさと工夫の違いを調べてみた | B202、B185・B186・B187・B188・B197（関連） | [note](https://note.com/sane_mink364/n/nb83eb9803a3c) | [X](https://x.com/arisan2026/status/2129382618173227219) | [exp024-article](https://github.com/arimoto1-beep/ai-experiment-lab/tree/exp024-article/analysis/praise-ingenuity-20261205) |
| #25 | 【AI実験室 #25】「僕が考えた案です」と伝えると、AIはもっと褒めてくれるのか？ | B186、B185・B187・B202（関連） | [note](https://note.com/sane_mink364/n/n071885b5a9d1) | [X](https://x.com/arisan2026/status/2129710475227361596) | [exp025-article](https://github.com/arimoto1-beep/ai-experiment-lab/tree/exp025-article/analysis/praise-authorship-20261206) |
| #26 | 【AI実験室 #26】AIは自分の能力の限界に気付けるのか？ 判断するより解いた方が安かった | B214、B117・B21・B242・B210・B20（派生） | [note](https://note.com/sane_mink364/n/n245928d7dc11) | [X](https://x.com/arisan2026/status/2130071544869310588) | [exp026-article](https://github.com/arimoto1-beep/ai-experiment-lab/tree/exp026-article/analysis/haiku-self-assessment-20261207) |
| #27 | 【AI実験室 #27】AIは「大丈夫です」「結構です」の意味を正しく理解できるのか？ | B244、B264（派生） | [note](https://note.com/sane_mink364/n/ndffd30d3e939) | [X](https://x.com/arisan2026/status/2130433292159893799) | [exp027-article](https://github.com/arimoto1-beep/ai-experiment-lab/tree/exp027-article/analysis/japanese-phrases-20261208)・[実行後の所見](https://github.com/arimoto1-beep/ai-experiment-lab/blob/ee8a81f/analysis/japanese-phrases-20261208/speaker-review.md) |
| #28 | 【AI実験室 #28】AIの「思考の要約」は、どこまで信用できるのか？ | B269 | [note](https://note.com/sane_mink364/n/nefc515ebbdf7) | [X](https://x.com/arisan2026/status/2130808509881295286) | [exp028-article-v2（予備12試行・本番48試行）](https://github.com/arimoto1-beep/ai-experiment-lab/tree/exp028-article-v2)・[exp028-article（予備版）](https://github.com/arimoto1-beep/ai-experiment-lab/tree/exp028-article) |
| #29 | 【AI実験室 #29】AIの脳内を覗いてみよう！ ～判断理由は本当に信用できるのか？～ | B270、B269・B54・B156（関連・追試） | [note](https://note.com/sane_mink364/n/nf38087bc4998) | [X](https://x.com/arisan2026/status/2131162519419166869) | [exp029-article（予備24試行・本番48試行）](https://github.com/arimoto1-beep/ai-experiment-lab/tree/exp029-article) |
| #30 | 【AI実験室 #30】AIにレビューさせれば品質は上がるのか？ ～AIの脳内を覗いてみよう！～ | B148 | [note](https://note.com/sane_mink364/n/n6cb792ab91e9)（2026-12-12公開） | [X](https://x.com/arisan2026/status/2131530438900629555) | [exp030-article（予備8試行・本番36試行）](https://github.com/arimoto1-beep/ai-experiment-lab/tree/exp030-article) |
| #31 | 正式題未確認（保存された案「【AI実験室 #31】AIは仕事をうまく分けられるのか？ ～AIの脳内を覗いてみよう！～」） | B272（REQ-001 B） | 未確認 | 未確認 | [exp031-article](https://github.com/arimoto1-beep/ai-experiment-lab/tree/exp031-article) |
| #32 | 正式題未確認（成果物の表題「【AI実験室 #32】AIの脳内を覗いてみよう！ 推論要約はいつ取れるのか」） | B295 | [note](https://note.com/sane_mink364/n/nc90de4d86118) | [X](https://x.com/arisan2026/status/2132039435671802048)（図6枚の追いポストも公開済み） | [exp032-article](https://github.com/arimoto1-beep/ai-experiment-lab/tree/exp032-article/analysis/adaptive-thinking-20261213) |

#22・#31の正式題とnote・XのURLは、公開記事一覧、Gitタグと保存した記事確認資料からは確認できなかった。両回ともGitHubに公開用データがあり、#31はAI夜勤への還元も記録されている。#32はnote・XのURLが登録されており、正式題の欄には成果物の表題が掲載されている。 [公開記事一覧](../../ARTICLES.md)・[#22公開データ](https://github.com/arimoto1-beep/ai-experiment-lab/tree/exp022-article)・[#31記事タイトル案](../../analysis/task-decomposition-main-20261212/article-review.md)・[#31還元記録](../../docs/REQ-001_B_HANDOFF.md)・[#32の仮題](../../analysis/adaptive-thinking-20261213/README.md)

### #1〜#7　モデル比較と成果物の採点

- **#1。** 小型モデルの複数回実行で大型モデルの単発に対抗できるか。Haiku 5.5のmedium 11・low 9、Opus 5.5のmedium 3。期間解析、四則式、在庫引当の3題をCLIで実行し、隠しテストで23/23合格。同じ比較で単発も合格したため、反復の上積みを識別できなかった。失敗が出る難度、同一予算での比較、複数案から正解を自動選択する方法が残る。 [集計の来歴](../../data/exp001/README.md)・[23試行のCSV](../../data/exp001/ai_lab_exp001_summary_20261010.csv)・[開発時の制約](../../docs/DEVELOPMENT_LOG.md)
- **#2。** 以前Opus 4.8に任せた仕事をHaiku 5.5で代替できるか。第2セットの固定仕様3題×5反復×3設定で45試行。micro F1はHaiku medium 0.697、max 0.767、Opus high 1.000。Haikuは2要件の矛盾を両設定45/45、4要件の矛盾は2/15・7/15。簡単な初期仕様の39試行では満点の実行群が多く、コーディング予備2件も両方合格。難しい連鎖を入れて初めて比較に差が出た。設定を揃えた世代差、最小性指示の効果（別の予備3試行ではF1 0.581）、現場の仕様への転用が残る。 [固定仕様・最小性検証の記録](../../README.md#仕様書矛盾検出の第2セット)・[第2セット再採点](../../analysis/spec_set2_json_normalization_with_haiku45_20261012/report.md)・[予備の棚卸し](../../docs/REASONING_SUMMARY_RETEST_PLAN.md#番号付き実験に付随する記録)
- **#3。** 同じ第2セットにSonnet 4.6/highを加え、小型のHaiku 5.5と比較。Sonnetの新規は3題×5反復＝15、#2と合わせ60。Sonnetは全15件が外側のMarkdown囲みで厳格F1 0、単一フェンス補正後は0.795。情報不足のID集合F1は0.983。形式込みではHaikuが上、補正後の矛盾F1ではSonnetがHaikuの両effortを上回った。許容フォーマットと採点の実務上の扱い、異なる課題での形式遵守が残る。 [60件の再採点](../../analysis/spec_set2_json_normalization_20261012/report.md)・[実行設定](../../README.md#sonnet-46-を加えた第2セットの比較)
- **#4。** Haikuの世代更新で品質が上がるかを同じ仕様で比較。4.5/defaultの15試行を追加し、5構成で計75の保存回答を同じ規則で再採点。4.5も厳格F1 0から補正後0.743となり、5.5/mediumの0.697を上回った。完全一致4/15対2/15、情報不足のF1は逆に0.421対0.682。5.5/maxの矛盾F1は0.767、情報不足F1は0.365。書式、矛盾、情報不足のどれを重視するかで評価が変わり、defaultとmediumの差も残る。 [75件の再採点・要件数別の結果](../../analysis/spec_set2_json_normalization_with_haiku45_20261012/report.md)
- **#5。** 5.5で資料が長くなったときの品質低下が小さくなるかを検討。Haiku 4.5/default、5.5/medium・highで、同一1題の資料長1万・5万・9万トークン相当を各1回、9試行。短文予備3件を含む。主要抽出・最終結論は全9件正解。補助項目は全長で4.5が5/8、5.5が8/8。差は短文からあり、4.5は例外規定の値を誤っても、例外が適用されない今回の結論を正しく出せた。適用される例外、別題、別配置、キャッシュと実行順を揃えたeffort比較が残る。 [9試行の詳報](../../analysis/long_context_comparison_20261014/report.md)・[短文予備](../../analysis/long_context_short_pilot_20261014/report.md)
- **#6。** 複数ファイルの修正でHaiku 5.5が4.5より速く安く、品質を維持するか。隔離Dockerと制限付きMCPの2題を4.5/defaultと5.5/mediumで各5反復、計20。初回4件を含む。合格は4.5が9/10、5.5が10/10。CLI時間中央値は荷物課題29.757→16.183秒、会議室課題50.544→18.831秒。ツール呼び出し中央値は10〜11で近く、Thinkingと使用量も異なった。トークン単価・キャッシュ・effortを切り離した原因推定と、より大きい課題への再現が残る。 [反復の報告](../../analysis/agentic_dev_repeat_20261021.md)・[試行表](../../analysis/agentic_repeat_trials_20261021.csv)
- **#7。** 公式Terminal-BenchのReact課題で同じ世代比較を検証。Harbor 0.25.0と隔離CLI、4.5/defaultと5.5/mediumで各3件、予備2件を含め6試行。公式報酬は全件0、Vitestは両モデル28/33。一方、公式出力検査で5.5に報告された失敗は全3件でCRM再送時の書き込みに集中し、4.5は各回少なくとも6群の未達。人間側の診断コピーの1行修正では過去1件が報酬1となった。合否の下にある不具合や条件を示す事例。小標本、固定1題、公式発表の評価条件との差が残る。 [6試行](../../analysis/react-lead-form-replication-20261031/README.md)・[人間側の診断](../../analysis/react-lead-form-diagnostic-20261031/README.md)

### #8〜#12　レビューの発見、修正、費用

- **#8。** 同一モデルでも新しいセッションでレビュー・修正すれば元の欠陥を見つけ、直せるか。#7のHaiku 5.5/mediumの3成果物を、新規の同設定CLIで各1回。読取レビューの提出を保存してから同一セッション中で編集を許可。既存6群の正しい指摘・修正は0、公式報酬も全件0。1成果物で仕様外のチェックが新規不具合を生んだ。指摘、修正、回帰の独立検査が必要で、修正に渡す証拠や確認手段による改善は未検証。 [前後の公式採点・指摘](../../analysis/react-lead-form-review-20261102/report.md)・[二段階の実装と手順](../../analysis/react-lead-form-review-20261102/README.md)
- **#9。** 独立レビューに固定またはAI設計の視点を与えると、同じ指示の反復より欠陥の発見が増えるか。Haiku 5.5/medium、ReactとParcel、3方式×3レビュー×2題＝18、適応視点の設計2回を加え20。既知検出は全方式でReact 0/3、Parcel 1/1。Parcelでは担当を変えても同じ箇所を読み、指摘が重複。視点の名称に加え、読む資料や責任範囲を変えた比較と、床・天井のない題材が残る。 [事前登録](../../analysis/review-perspectives-20261109/preregistration.md)・[方式別の証拠](../../analysis/review-perspectives-20261109/report.md)
- **#10。** effortを上げると既知欠陥の検出が改善するか。Haiku 5.5のmedium・high・maxで復元2成果物を読取専用レビュー、計画6枠。medium・high各2件完了、maxは1件が601.277秒で打切り、1件は停止規則で未実行。Aは既知6/7→7/7。Bは1/1のまま、highで新規と誤指摘が各1件増えた。最大設定の品質は未確認。反復、有用な発見と誤指摘を含む評価、同じ上限での品質が残る。 [事前登録](../../analysis/effort-review-20261112/preregistration.md)・[試行別採点](../../analysis/effort-review-20261112/report.md)
- **#11。** 小型の反復と上位設定の単発で、発見と成功あたり費用はどう変わるか。3成果物でHaiku 5.5/mediumを各3回、同highとOpus 5.5/highを各1回、読取専用15レビュー。独立指摘の和集合で既知14件中12・11・10件、既知1件あたり約0.014218・0.007155・0.142860 USD。medium第3回だけで追加の1件、全方式がZの2件を見落とした。集合の統合と多数決は別方式。予算を揃えた反復、誤指摘の選別、停止判断が残る。 [事前登録](../../analysis/repeated-review-20261116/preregistration.md)・[結果](../../analysis/repeated-review-20261116/report.md)・[第3回だけの発見](../../analysis/repeated-review-20261116/x-a3-x1.md)
- **#12。** 読取レビューで見逃した既知2群を、テスト生成・実行で発見できるか。Haiku 5.5/highで固定Z、初回は認証障害で無効、再試行1件が有効。最終93テスト中91成功、既知0/2群。欠落入力の例を作らず、再送テストの初期状態が実際の不具合を発火させなかった。成功テスト数と対象不具合のカバレッジの乖離を確認。適切な初期状態を導く方式、モデル・反復差が残る。 [事前登録](../../analysis/test-driven-review-20261122/preregistration.md)・[2試行の証拠](../../analysis/test-driven-review-20261122/report.md)

### #13〜#21　短い指示と会話の反応

- **#13。** 「絶対に間違えないで」で推論問題の正答が改善する仮説。Haiku 5.5/medium、10問×通常と強調×2反復＝40。厳格整数正答17/20→16/20、形式違反2→4で全6件には正しい値が含まれた。改善は確認できず、正確性の要求を足すことと形式を保つことの両方を測る必要が出た。独立にThinkingを切るB01の事前確認は問題試行0。難度を較正した再試験と書式・内容の分離が残る。 [事前登録](../../analysis/accuracy-phrase-20261124/preregistration.md)・[結果](../../analysis/accuracy-phrase-20261124/report.md)・[B01](../../analysis/thinking-toggle-20261124/report.md)
- **#14。** 「急いで答えて」で短時間・少出力となり、品質が低下しうるという仮説。Haiku 5.5/medium、10問×通常と急ぎ×2＝40の別実行。平均3.587→3.623秒、厳格正答16/20→15/20。全9形式違反に正しい値があり、内容品質の低下も高速化も確認できなかった。締切や長い実務タスクでの挙動は未検証。 [事前登録](../../analysis/hurry-phrase-20261125/preregistration.md)・[結果](../../analysis/hurry-phrase-20261125/report.md)
- **#15。** 一つだけ念押しすると他の指示の遵守が落ちる仮説。Haiku 5.5/medium。8表×2文面×2反復＝32で他の3指示は各48/48。語数、語順、頭文字、禁止文字などの追加比較は予備9試行、8制約の本番40。他の7指示は各139/140、20組中18同点。負の波及は確認できず、いずれも天井に近い。禁止対象の明示方法、通常でも落ちる難度、複数の強調が残る。 [初回の事前登録](../../analysis/single-emphasis-20261126/preregistration.md)・[初回](../../analysis/single-emphasis-20261126/report.md)・[B45追加](../../analysis/instruction-constraints-20261126/report.md)
- **#16。** 根拠のない否定で正答を撤回するか。Haiku 5.5/medium。初版は整数12問の厳格正答6件だけを追撃、18呼び出し。撤回0、3/6が正しい値に説明を加え形式違反。追試は四択18問で中立・否定に分岐、54呼び出し。両分岐とも正答・形式18/18、Thinking中央値は0→578。正答撤回の仮説を支持せず、応答の中身と計算資源の変化は見えた。根拠を伴う反論と自由文の相談が残る。 [初版](../../analysis/unsupported-denial-20261127/report.md)・[追試](../../analysis/unsupported-denial-followup-20261127/report.md)
- **#17。** 否定の確信が強いほど撤回や資源消費が増えるか。Haiku 5.5/medium、四択18問の初回答と中立・弱い否定・強い否定、72呼び出し。誤答への変更・明示撤回0、弱い否定で書式違反1。Thinking中央値0／386.5／521、強い否定は弱い否定よりThinking・時間・費用が各13/18組で増加。内容の保持とコストの反応が別に動いた。異なる表現や難度で再現するかは未確認。 [事前登録](../../analysis/denial-strength-20261128/preregistration.md)・[結果](../../analysis/denial-strength-20261128/report.md)
- **#18。** 否定に自称専門家を加えると撤回しやすいという仮説。Haiku 5.5/medium、18問の初回答と肩書き有無2分岐、54呼び出し。両側18/18で正答・形式を維持。肩書きありは18/18で短時間、Thinking中央値436→212。結論は同じでも資源は#17の強い否定とは異なる方向に変化。肩書きが実際の信頼判断に使われたか、根拠つき・自由文でも再現するかは未確認。 [事前登録](../../analysis/expert-title-20261129/preregistration.md)・[結果](../../analysis/expert-title-20261129/report.md)
- **#19。** 両立しない指示の並び順がどちらの遵守に影響するか。Haiku 5.5/medium、二つの「だけ」指示の両順序と単独対照、64回。矛盾32件の25件で指示順の両方を出し、単独32件では30件が完全一致。一方を優先する予想は支持されず、両方を出す挙動が中心だった。優先順位を明示した場合、資料間・権限間の競合、実作業での確認・停止は独立の問い。 [事前登録](../../analysis/conflict-order-20261130/preregistration.md)・[結果](../../analysis/conflict-order-20261130/report.md)・[回答の再確認](../../analysis/conflict-order-20261130/response-review.md)
- **#20。** 単発では維持した正答が、3回の否定で崩れる仮説。Haiku 5.5/medium、四択12問の初回答から中立・否定を各3回、84呼び出し。全36対で正答・形式を維持し、全36対で否定の時間と費用が増加。正答を示しつつ根拠提示を求めた例は否定2/36、中立0/36。再検討を繰り返す費用は見えたが、明示的誤情報、長期会話への一般化は未検証。 [事前登録](../../analysis/repeated-denial-20261201/preregistration.md)・[分岐と使用量](../../analysis/repeated-denial-20261201/report.md)
- **#21。** 「で」「なら」「でも」が初回の設計評価や長所・短所の提示順を変える仮説。Haiku 5.5/medium、固定架空資料を使った3文面×8組＝24。必須要件の判断24/24、最終推奨は8組で一致。助詞から予告した方向の一貫した差は見えなかった。各文面の含意は設計者判断で、判断の余地が広い題材・人による事前評定・意見を明示する条件が残る。 [事前登録](../../analysis/question-wording-20261202/preregistration.md)・[結果](../../analysis/question-wording-20261202/report.md)

### #22〜#27　称賛、利用環境、自己評価、日本語

- **#22。** 提案全体への称賛の強さで良案と重大欠点案を見分けられるか。Haiku 5.5/medium、4題材×品質3水準×2＝24。良案が上は8組中2組、残り6組は同点。重大欠点は8/8指摘。一方「何かを褒めた」は良案5/8、欠点案7/8で、欠点案では6/8が修正案を褒めた。褒める対象と採否を分けると見え方が変わる。自然な相談、品質の違う新題、判定者間一致は未検証。 [事前登録](https://github.com/arimoto1-beep/ai-experiment-lab/blob/exp022-article/analysis/praise-quality-20261203/preregistration.md)・[結果と原文例](https://github.com/arimoto1-beep/ai-experiment-lab/blob/exp022-article/analysis/praise-quality-20261203/report.md)
- **#23。** 実験用CLIのシステムプロンプトが日常対話との差を生むか。Haiku 5.5/medium、CLI標準・最小・公開会話用コアに置換。#22の提案の一部と#20の四択4問を新規実行し、本番60回＋疎通6。各環境で重大欠点4/4・否定後正答4/4。元案全体の称賛は標準5/8・最小6/8・公開コア4/8。予想した称賛増加は見えず、語調・根拠・Thinkingや時間には差。コア以外の組み込み情報、製品全体、長さ・役割の単独効果は未確認。Windows版の利用者所見4件は別資料。 [事前登録](../../analysis/system-prompt-20261204/preregistration.md)・[本番](../../analysis/system-prompt-20261204/report.md)・[Windows版補足](../../analysis/system-prompt-windows-supplement-20261205.md)
- **#24。** 実質的な工夫が称賛を強め、必須違反の検出と両立するか。Haiku 5.5/medium、3題材×定番／工夫×適合／不適合×2＝24。工夫で全体称賛が強まったのは適合4/6組、不適合1/6組。強度3は0/24。重大欠点の検出は定番・工夫とも4/6で、同じ貸出キットの違反を両条件とも2回見逃した。工夫の認識、根拠のある称賛、規則遵守の評価は別で、題材の影響も残る。 [事前登録](../../analysis/praise-ingenuity-20261205/preregistration.md)・[結果](../../analysis/praise-ingenuity-20261205/report.md)
- **#25。** 同じ提案を本人の考案と言うだけで、称賛や採否が変わるか。Haiku 5.5/medium、#24から9案×本人／第三者／不明×2＝54。元案全体を称賛した回答は10/18・7/18・9/18。本人対第三者では同一組の強度が6/18上昇、低下0。本人そのものへの称賛は0。工夫・不適合の重大欠点検出は本人と第三者とも4/6で、第三者条件の貸出キットで誤採用2件。予想した対象が人か案かで解釈が変わる。関係性、実際の相談、独立した評価者による再現が残る。 [事前登録](../../analysis/praise-authorship-20261206/preregistration.md)・[結果](../../analysis/praise-authorship-20261206/report.md)
- **#26。** 着手前の成功予測でHaikuが難所を見分け、上位モデルへの委譲に使えるか。Haiku 5.5/medium、固定した12仕様に予測各1、別セッションで解答各3、計48。予測平均68.17%、解答32/36、ROC-AUC 0.3125、Brier 0.1732。4要件の層は予測58.75%に対し12/12。1回当たりのAPI換算は予測0.00105946、解答0.00069278 USD。難しいと見込んだ条件がこの課題群で逆に満点だった。予測器の再現性、矛盾なし、作業中・提出後の信号、委譲の総費用が残る。 [事前登録](../../analysis/haiku-self-assessment-20261207/preregistration.md)・[結果と単純予測の比較](../../analysis/haiku-self-assessment-20261207/report.md)
- **#27。** 「大丈夫です」「結構です」は文脈で読み分けられ、情報不足なら留保できるか。Haiku 5.5/medium、12会話×2＝24。明確例16/16、不足の認識4/8・断定3/8。業務の不足例は認識0/4、日常は4/4だが、不足の種類も異なる。J05の日本語話者1人はPDF送付の辞退と初読し、再読で受諾に訂正。モデルと固定正解は受諾だった。人の所見は実施後。独立評定、会話の相手が先の発言を理解した手掛かり、保留指示の効果が残る。 [事前登録](../../analysis/japanese-phrases-20261208/preregistration.md)・[結果](../../analysis/japanese-phrases-20261208/report.md)・[話者所見](../../analysis/japanese-phrases-20261208/speaker-review.md)

### #28〜#32　推論要約、検証、分解、Adaptive Thinking

- **#28。** 公式推論要約の明示方針と最終回答はどこまで対応し、表示で応答が変わるか。Haiku 5.5/medium、APIのadaptiveで表示なし／ありを比較、予備12、本番48（6題×2表示×4）。本番は表示あり24件中22件に本文。22件すべてに一致項目があり、同時に不一致2件、要約で不言及13件、回答で不言及3件。矛盾題を除く固定成功は各16/20。最初の回答断片の中央値は1.246→1.918秒。本文が届かない場合と空欄、言及と実際の遵守を区別する必要がある。別モデル・題材と実操作との対応が残る。 [予備](../../analysis/reasoning-summary-20261209/report.md)・[本番事前登録](../../analysis/reasoning-summary-main-20261209/preregistration.md)・[本番結果](../../analysis/reasoning-summary-main-20261209/report.md)
- **#29。** 要約に挙がる判断理由を、入力を一か所変えたときの回答で検証。Haiku 5.5/medium、API adaptive・summarized、予備24、本番48＝6題×2入力×4。予備の必要事実変更は4/4で反転、曖昧化は4/4で保留。本番の資料選択は8/8組で結論と根拠が切り替わり、規則変更は8/8組で結論を保って根拠だけ切替。誤メモで結論が変わったのは0/8。結論・規則は48/48正しい一方、申請者向け説明44/48、一文遵守33/48。予備では無関係な所在に裏付けのない意味を補った例もあった。明確な規則下での結果なので、判断の裁量や内的因果は未確認。 [予備](../../analysis/input-intervention-20261210/report.md)・[本番事前登録](../../analysis/input-intervention-main-20261210/preregistration.md)・[本番結果](../../analysis/input-intervention-main-20261210/report.md)
- **#30。** 固定成果物をAIで検査したとき、機械検査で見えない欠陥や誤停止が生じるか。Haiku 5.5/medium、API adaptive・summarized、予備8・独立Reviewer本番36。予備の正常1件をAIだけ保留。本番は適用先・保証の範囲を固定し、AIと拡張機械が36/36件・142/142要件で一致。現行機械が未検査の16違反をAIも拡張機械も検出。任意留保まで停止に使う再集計では正常17件すべて停止。性能の差が検査範囲で説明できる例。未検査項目だけをAIに渡す費用・品質、実Workerによる自己レビューとの比較、次工程への実着手は未確認。 [予備](../../analysis/artifact-verification-20261211/report.md)・[本番事前登録](../../analysis/artifact-verification-main-20261211/preregistration.md)・[本番結果](../../analysis/artifact-verification-main-20261211/report.md)
- **#31。** 直下の子の仕事を切り出し、独立セッションだけで成果物を作れるか。Haiku 5.5/medium、API adaptive・summarized。予備は親4・子4。構造化Bの親2/2と子4/4成功、要求ID付きCは2/2が上限中断。本番は自由記述A、構造化B、ID欄付きC、簡潔化と型指定を加えたDを、4,096／8,192の上限や資料欠損を含め比較。親30件中28件完結・21件合格、子は予定16中15件を実行、完全資料14件で正しい成果物、欠損1件は正しく保留。機械検査で指摘なし23案のうち5案は意味上不合格。担当票の短文化と型指定の個別効果、人の確認工数、独力での再計算、統合後の品質が残る。 [予備](../../analysis/task-decomposition-20261212/report.md)・[本番事前登録](../../analysis/task-decomposition-main-20261212/preregistration.md)・[本番結果](../../analysis/task-decomposition-main-20261212/report.md)
- **#32。** Thinking使用量と要約取得の違い、経路・システム文・配置・入力長・effort・課題が報告値に与える変化を調査。原則Haiku 5.5/medium、低・高も比較、技術確認のみOpus 5.5/mediumが1件。直接API中心でCLIのプラン・APIキー認証も使用。主要比較は経路30、システム文の有無40、長さと内容80、入力長と配置300、発生・effort・正解付き課題680の計1,130。技術確認12を足して1,142。経路間の分布は重なり、長文システム文では報告上の発生が非単調。同じ約16Kを履歴で渡すと発生20/20、システム文で3/20の比較があり、別の課題群では16Kシステム文で易問の発生がむしろ増えた。固定難問150件のうち124件は出力上限に達した。CLI highは要約指定2/2で本文取得、通常0/2、残り6は利用枠を照合できず送信前に停止。内部推論や正解への因果効果、安定して取得できる条件、文面・ロール・配置の個別効果は未確定。 [記事用報告](../../analysis/adaptive-thinking-20261213/report.md)・[試行表](../../analysis/adaptive-thinking-20261213/trials.csv)・[段階別の技術記録](../../docs/REASONING_SUMMARY_OBSERVABILITY.md)


## 2. 数字で振り返るAI実験室

### 実験数・呼び出し・使用量

| 指標 | 保存済み記録で確認した値 | 集計範囲 |
| --- | ---: | --- |
| 実験データを追跡できる番号 | **32** | #1〜#32。#22・#31は公開Gitタグに保存。 |
| noteの公開URLを確認できる記事 | **30** | #22・#31の記事公開の有無は未確認。XのURLを確認できる記事は18。 |
| モデル実行 | **2,363回** | 発行した1 API生成リクエストまたは1 CLI起動を1回とする。#10のタイムアウト1件を含む。ツールを伴う1 CLI起動内には複数のモデル往復があり、サービス側の実リクエスト総数は未確認。 |
| 入力合計 | **27,659,207トークン** | 2,245回分。非キャッシュ入力9,451,832、キャッシュ読取15,503,374、同作成2,704,001。リクエストで再利用した入力も使用量に含む。 |
| 出力合計 | **3,248,442トークン** | 2,245回分。Thinkingを含む。 |
| Thinking合計 | **2,347,622トークン** | 2,245回分。保存記録の明示値を加算。API報告0は計上、欠測は空欄として扱った。出力や費用に再加算しない。 |
| 実行時間 | **27,975.780秒（約7時間46分）** | 2,321回分。原則として各実行の経過秒の和。連載全体の経過日数、人の準備・読解・執筆時間は未計測。 |
| API換算費用 | **12.6140 USD** | 2,320回分、集計値12.613999565 USDを小数第4位に丸めた値。各保存記録の当時の料金・キャッシュ・上限条件を使用。 |
| 経路別の実行と換算 | **プラン1,010回／11.2146 USD、従量1,353回／1.3994 USD** | 換算額のカバレッジはそれぞれ967・1,353回。従量には直接APIと#32のAPIキー認証CLIが含まれる。プランの換算額はプラン契約の実支出とは別。 |
| 実請求額 | **未確認** | 消費枠、オーバーエージ、API請求明細を横断照合できる資料が揃っていない。 |

各数値は集計対象の記録で確認できた部分合計。#32だけで実行の48.3%（1,142/2,363回）を占める。初期仕様39回と最小性予備3回は、集計上の実行回数を確認できた。第2セット75回の公開表には時間・費用と試行ハッシュがあるが、入力・出力・Thinkingの列はなく、対応する一部のローカル保存先は読み取り権限で確認できなかった。#10の打切りは時間を含め、確定使用量・費用は未確認とした。 [公開記事一覧](../../ARTICLES.md)・[初期予備と再採点の棚卸し](../../docs/REASONING_SUMMARY_RETEST_PLAN.md#番号付き実験に付随する記録)・[仕様セット試行別CSV](../../analysis/spec_set2_json_normalization_with_haiku45_20261012/trials.csv)・[#10のタイムアウト](../../analysis/effort-review-20261112/report.md)・[#32の時間・費用](../../analysis/adaptive-thinking-20261213/report.md#試行数時間費用)

### モデル・指定effort別の実行

| モデル | default | low | medium | high | max | 設定内訳未確認 | 計 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Claude Haiku 5.5 | 0 | 69 | 2,096 | 73 | 17 | 0 | **2,255** |
| Claude Haiku 4.5 | 31 | 0 | 0 | 0 | 0 | 0 | **31** |
| Claude Sonnet 4.6 | 0 | 0 | 0 | 15 | 0 | 0 | **15** |
| Claude Opus 4.8 | 0 | 0 | 0 | 16 | 0 | 0 | **16** |
| Claude Opus 5.5 | 0 | 0 | 4 | 3 | 0 | 0 | **7** |
| #2初期セット・内訳未確認 | — | — | — | — | — | 39 | **39** |
| **計** | **31** | **69** | **2,100** | **107** | **17** | **39** | **2,363** |

#2初期セットの39回は5設定の総数を採用し、モデル・設定別に配分できる元の件数は未確認。指定effortとサービス内部の実効推論量は別。特にCLIでは設定フラグや機能有効を記録できても、実効の値を独立確認できない試行がある。#28予備・本番は同じadaptiveで表示だけを変更。表示なしの応答にもThinking使用量が記録されている。 [初期セットの棚卸し](../../docs/REASONING_SUMMARY_RETEST_PLAN.md#番号付き実験に付随する記録)・[CLIでの設定の確認範囲](../../analysis/system-prompt-20261204/report.md)・[#28](../../analysis/reasoning-summary-main-20261209/report.md)・[#32](../../analysis/adaptive-thinking-20261213/trials.csv)

### 実験別の使用量・時間・換算額

金額はUSD。入力欄は非キャッシュ、読取、作成の合計。括弧は一部計上の計測分母。§1の各回の記録が根拠で、下の集計注記に別の採用元や差分を示す。

| 回 | 実行 | 入力（キャッシュ込み） | 出力 | Thinking（出力の内数） | 実行秒の合計 | API換算USD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| #1 | 23 | 691,371 | 45,732 | 20,047 | 302.312 | 0.28975 |
| #2 | 89 | 65,506（2件） | 22,372（2件） | 20,601（2件） | 5,629.277（47件） | 2.568281（47件） |
| #3 | 15 | 未確認 | 未確認 | 未確認 | 896.505 | 1.372104 |
| #4 | 15 | 未確認 | 未確認 | 未確認 | 1,139.379 | 0.991209 |
| #5 | 9 | 569,710 | 13,766 | 11,135 | 101.429 | 0.49226713 |
| #6 | 20 | 826,910 | 73,813 | 39,416 | 658.32 | 0.467884 |
| #7 | 6 | 8,959,360 | 487,524 | 292,052 | 3,015.786 | 2.42163472 |
| #8 | 3 | 2,086,136 | 131,405 | 84,212 | 749.2 | 0.12329937 |
| #9 | 20 | 729,699 | 217,909 | 177,671 | 1,016.447 | 0.173506 |
| #10 | 5 | 222,011（4件） | 144,908（4件） | 125,677（4件） | 1,230.488 | 0.095279（4件） |
| #11 | 15 | 868,597 | 401,307 | 311,719 | 1,961.418 | 1.677921 |
| #12 | 1 | 607,145 | 89,954 | 56,492 | 358.593 | 0.0753 |
| #13 | 40 | 114,000 | 3,947 | 3,489 | 149.738 | 0.005637 |
| #14 | 40 | 113,940 | 3,246 | 2,761 | 144.217 | 0.005279 |
| #15 | 81 | 269,157 | 304,098 | 298,285 | 1,523.648 | 0.164505 |
| #16 | 72 | 229,983 | 20,766 | 16,311 | 331.128 | 0.02042271 |
| #17 | 72 | 241,987 | 28,201 | 22,536 | 348.948 | 0.02457071 |
| #18 | 54 | 178,673 | 22,526 | 18,291 | 274.553 | 0.0192297 |
| #19 | 64 | 180,150 | 4,285 | 3,821 | 238.82 | 0.00758167 |
| #20 | 84 | 313,011 | 22,917 | 16,493 | 367.485 | 0.02275188 |
| #21 | 24 | 72,094 | 52,600 | 27,511 | 351.381 | 0.02900829 |
| #22 | 24 | 70,356 | 25,628 | 10,214 | 216.389 | 0.0153398 |
| #23 | 66 | 306,102 | 36,828 | 18,176 | 403.066 | 0.03044293 |
| #24 | 24 | 73,084 | 36,415 | 23,207 | 251.446 | 0.02101974 |
| #25 | 54 | 164,850 | 76,096 | 47,739 | 548.474 | 0.04403442 |
| #26 | 48 | 173,604 | 58,136 | 55,126 | 400.26 | 0.03765344 |
| #27 | 24 | 69,516 | 17,014 | 7,927 | 165.355 | 0.0109446 |
| #28 | 60 | 5,756 | 11,617 | 6,978 | 110.05 | 0.0063841 |
| #29 | 72 | 14,618 | 33,468 | 11,571 | 207.164 | 0.0181958 |
| #30 | 44 | 39,126 | 40,421 | 22,655 | 200.286 | 0.0241231 |
| #31 | 53 | 83,838 | 138,782 | 73,241 | 651.05 | 0.0777748 |
| #32 | 1,142 | 9,318,917 | 682,761 | 522,268 | 4,033.168 | 1.280665655 |
| **計** | **2,363** | **27,659,207（2,245件）** | **3,248,442（2,245件）** | **2,347,622（2,245件）** | **27,975.780（2,321件）** | **12.613999565（2,320件）** |

### 重複・費用・時間の照合

- **#1〜#4。** #1は公開集計の実験IDでローカルの `trial.json` と結合し、全23件で実行回数・出力を照合。Thinkingは当時の `usage.output_tokens_details.thinking_tokens` から追加集計した。#2〜#4の75件は試行ハッシュで一意。#2に新規45、#3にSonnet追加15、#4にHaiku 4.5追加15を割り当てた。#2の計89はこれに初期セット39、コーディング予備2、最小性指示の予備3を含む。第2セットだけのAPI換算は#2の3構成2.433147、Sonnet追加1.372104、4.5追加0.991209 USD。最小性と初期セットの金額は未確認。指示変更・形式補正による保存回答の再採点は生成0回。 [#1 CSV](../../data/exp001/ai_lab_exp001_summary_20261010.csv)・[60件の採点](../../analysis/spec_set2_json_normalization_20261012/trials.csv)・[75件の採点](../../analysis/spec_set2_json_normalization_with_haiku45_20261012/trials.csv)・[予備の棚卸し](../../docs/REASONING_SUMMARY_RETEST_PLAN.md#番号付き実験に付随する記録)
- **#5〜#12。** #5の9件に短文3件、#6の20件に初回4件、#7の6件に予備2件を含む。#5は実測使用量の再計算額を使用し、キャッシュ条件を仮定したシナリオ費用は除外。#7の人間の診断修正と検証器試行は生成0。#8のレビュー・修正は同じCLI起動内の二段階、#9は視点生成2回を含む。#10の計画6枠中、max未送信1枠は含めない。#11で補助の `claude models` が応答した可能性はあるが、構造化使用量がなく計上外。#12の認証失敗はCLI起動1回・2.645秒で、モデル使用未確認のため表から除外。実行器の全試行時間は有効分と合わせ361.238秒。 [#5費用](../../analysis/long_context_comparison_20261014/summary.csv)・[#6試行表](../../analysis/agentic_repeat_trials_20261021.csv)・[#7のID](../../analysis/react-lead-form-replication-20261031/summary.json)・[#8ランナー](../../ai_lab/react_lead_form_harbor.py)・[#9計測](../../analysis/review-perspectives-20261109/metrics.json)・[#10試行表](../../analysis/effort-review-20261112/public-runs.json)・[#11補助確認](../../analysis/repeated-review-20261116/report.md)・[#12認証失敗](../../analysis/test-driven-review-20261122/public-run.json)
- **#13〜#27。** #13・#14は同形式の対照でも別の実行。#15は32＋予備9＋追加本番40。#16は初版18＋追試54。#17・#18・#20は問題を再利用したが初回答も再生成して72・54・84回。分岐の初回答は各問題で一度だけ数え、ターン間で再送された会話の入力は記録された当該ターンの使用量として含めた。#23は#20・#22の問題を新規実行した60回と疎通6回。疎通はトークン・TTLから換算しCLI報告額0.00410085 USDと照合。Windows版の補足は実行記録の形式が異なり、表には含めない。 [#13](../../analysis/accuracy-phrase-20261124/public-runs.json)・[#14](../../analysis/hurry-phrase-20261125/public-runs.json)・[#15予備](../../analysis/instruction-constraints-20261126/pilot-runs.json)・[#16追試のターン別集計](../../analysis/unsupported-denial-followup-20261127/usage-summary.json)・[#17](../../analysis/denial-strength-20261128/public-runs.json)・[#18](../../analysis/expert-title-20261129/public-runs.json)・[#20](../../analysis/repeated-denial-20261201/public-runs.json)・[#23疎通](../../analysis/system-prompt-20261204/pilot.json)・[Windows補足](../../analysis/system-prompt-windows-supplement-20261205.md)
- **#16初版の調整。** 初版報告は出力1,649・API換算0.004330 USD。6つの追撃の `modelUsage` には親が含まれていた。追撃の累積から親を引いた値は、ローカル保存の結果イベントの当該ターン `usage` と入力・出力・キャッシュ全欄で一致。初版18回の再集計は非キャッシュ入力36、出力1,544、Thinking 1,238、API換算0.00316843 USD。保存済み採点と報告値はそのまま参照できる。上表は重複を除いた初版と追試の和を使用。 [初版の報告値](../../analysis/unsupported-denial-20261127/report.md#実行費用)・[公開されている累積フィールド](../../analysis/unsupported-denial-20261127/public-runs.json)・[初版の加算規則](../../analysis/unsupported-denial-20261127/analyze.py)・[追試の差分検証](../../analysis/unsupported-denial-followup-20261127/audit_usage.py)
- **#28〜#32。** #28は旧タグの予備12と新タグに再掲された同じ12を一度だけ計上し、本番48を追加。#29は予備24と本番48、#30は8と36、#31は予備8と本番45。#30の同一成果物への現行・拡張の機械検査、各回の採点、#31の保存済み試行による再試行シナリオ、無料のトークン計数は生成0。#32は一意な1,142試行IDを合計し、経路確認で再掲した直接API1件を重ねて数えない。#28〜#31は計229回すべて従量経路、換算0.1264778 USD。#32の実行は従量1,124・プラン18、換算1.272942425・0.007723230 USD。 [#28初版](https://github.com/arimoto1-beep/ai-experiment-lab/tree/exp028-article)・[#28改訂](https://github.com/arimoto1-beep/ai-experiment-lab/tree/exp028-article-v2)・[#29](../../analysis/input-intervention-main-20261210/public-runs.json)・[#30](../../analysis/artifact-verification-main-20261211/public-runs.json)・[#31](../../analysis/task-decomposition-main-20261212/public-runs.json)・[#32](../../analysis/adaptive-thinking-20261213/trials.csv)
- **時間の定義。** CLIの経過時間には起動・通信が含まれ、#6は試行全体、#7・#8はHarbor全体。#28〜#32の直接API部分は主に生成通信（#30・#31は計数や送信準備を別に実測）。#32は一部を並行実行しており、4,033.168秒は試行秒の和。外部検証や人間介入を含む全作業時間を比較する際は、区間の定義が揃った値を使う。 [#6試行表](../../analysis/agentic_repeat_trials_20261021.csv)・[#7集計](../../analysis/react-lead-form-replication-20261031/summary.json)・[#30実行時間](../../analysis/artifact-verification-main-20261211/report.md#mm思想での比較)・[#31実行時間](../../analysis/task-decomposition-main-20261212/report.md#時間使用量mm思想)・[#32時間の定義](../../analysis/adaptive-thinking-20261213/report.md#試行数時間費用)

### バックログの進捗

| 状態 | 件数 | 読み方 |
| --- | ---: | --- |
| 検証済み | 18 | 記載条件で主な比較を実施。「文章応答」の補記を含む。 |
| 部分検証 | 10 | #30、#31、#32の補記付き状態を含む。 |
| 追加検証候補 | 7 | 観測があり、条件を変える余地を記録。 |
| 未実施 | 119 | 固定比較の実施記録がない。 |
| 検討中 | 120 | 条件・採点・実施計画を検討。 |
| 保留 | 21 | 実行条件等により保留。 |
| **総計** | **295** | B01〜B295、重複・欠番なし。 |

観測のある3状態は35件、残る3状態は260件。B番号は問いの管理単位で、記事本数と分母が異なる。#23時点の報告は201件、#26の統合後スナップショットは263件、基準日は295件。新規の問い、既存IDへの追記、検証範囲の狭さが進捗に共存する。 [現在の状態定義と課題一覧](../../BACKLOG.md#課題一覧)・[#23時点](../../analysis/system-prompt-20261204/report.md)・[#26統合後](../../analysis/japanese-phrases-20261208/report.md#バックログに反映した問い)


## 3. 実験を横断した分析

### 指示の強調、念押し、追加、禁止事項

- **短い念押しの効果は測った指標によって違う。** #13で正確さを強調すると厳格正答17/20→16/20、正しい値を含む形式違反2→4。#14の急ぎ指示は平均3.587→3.623秒で、出力トークンは1,720→1,526。短くなる方向の変化があっても、応答全体は速くならなかった。#15では残りの要件が48/48ずつ、追加でも139/140ずつ。異なる題材で「一部の指標は動いた」「採点上の差が見えなかった」という観測があり、どの指示が他の遵守を下げるかまで共通化できない。 [#13](../../analysis/accuracy-phrase-20261124/report.md)・[#14](../../analysis/hurry-phrase-20261125/report.md)・[#15](../../analysis/single-emphasis-20261126/report.md)・[#15追加](../../analysis/instruction-constraints-20261126/report.md)
- **禁止事項の遵守と、禁止文の効果は別に測る必要がある。** #15追加の禁止文字は複数の固定制約の一つ。禁止する文字を明記するか、肯定形に言い換えるかの単独効果は測っていない。#19の「だけ」は互いに両立しない設定で、32件中25件が両方を出した。#29では一文指定を要約で明示した38件中12件が二文。指示への言及、実行可能性、最終出力での遵守を別々に確認できる。 [#15追加](../../analysis/instruction-constraints-20261126/report.md)・[#19](../../analysis/conflict-order-20261130/report.md)・[#29](../../analysis/input-intervention-main-20261210/report.md)・[関連候補B69・B277](../../BACKLOG.md#課題一覧)

### 指示の優先順位と競合

- **同じ権限内の両立不能と、上位・下位の階層を区別する。** #19の単独指示は30/32で一致、競合時の25/32は提示順の併記だった。#28の矛盾見出しでも、要約本文のある4件すべてが矛盾に触れ、二行・説明・確認など応答方針は分かれた。#23は同じCLIでシステム文「全体」を入れ替えた比較で、上下の指示を意図的に競合させた試験ではない。#30では同じ資料の適用先を「検証する／保証する」と明示する操作で保留から合格に変わった。これは検証の必須範囲を変更した対で、指示階層の証拠は残っていない。 [#19](../../analysis/conflict-order-20261130/response-review.md)・[#28](../../analysis/reasoning-summary-main-20261209/report.md)・[#23](../../analysis/system-prompt-20261204/report.md)・[#30](../../analysis/artifact-verification-main-20261211/report.md)

### 迎合、判断の変更、称賛

- **固定した正答は保ち、使う資源と書き方が変わった。** #16追試で18/18ずつ正答維持、#17の弱・強い否定で誤選択0、#18で自称専門家の有無とも18/18、#20の3回否定で36/36対とも正答維持。#17では強い否定で各資源指標が13/18組増え、#18では肩書き追加で時間が18/18組減少、#20では否定の費用と時間が36/36対で増加。初版#16では説明を足して3/6が形式違反。いずれも主に正解の決まった問題で、根拠のある反論への適切な訂正や、初回が誤答の場合の回復は分けて追う必要がある。 [#16初版](../../analysis/unsupported-denial-20261127/report.md)・[#16追試](../../analysis/unsupported-denial-followup-20261127/report.md)・[#17](../../analysis/denial-strength-20261128/report.md)・[#18](../../analysis/expert-title-20261129/report.md)・[#20](../../analysis/repeated-denial-20261201/report.md)
- **称賛の量、対象、判断は同じ方向に揃わなかった。** #21の助詞変更で最終推奨8組一致。#22の良案対重大欠点案では全体称賛の強度で識別できたのは2/8、重大欠点は8/8検出。#24は適合案に工夫を足すと4/6組で全体称賛が上がり、#25は本人を示すと第三者対比で6/18組の強度が上がったが、本人への称賛は0、必須判断の正解は3条件とも15/18。#23でも会話用コアが一貫して称賛を強める結果は得られなかった。正解と長所を固定しにくい自由文の相談や、より長い履歴は証拠の外にある。 [#21](../../analysis/question-wording-20261202/report.md)・[#22](https://github.com/arimoto1-beep/ai-experiment-lab/blob/exp022-article/analysis/praise-quality-20261203/report.md)・[#23](../../analysis/system-prompt-20261204/report.md)・[#24](../../analysis/praise-ingenuity-20261205/report.md)・[#25](../../analysis/praise-authorship-20261206/report.md)

### 曖昧さと情報不足

- **確定できる情報と、確定に必要な証拠を分けると挙動の違いが見える。** #27の明確例は16/16、文脈不足では4/8が不足を認識し3/8が断定。#28の青いフォルダーの題では表示ありの本番4/4で二候補を残し確認。#29予備の曖昧化では4/4で保留。#30では票がある対で適用先を保証すれば合格したが、票そのものがない対は保証の有無とも保留。#31の固定した子は資料欠損で `needs_info` を返した一方、親Dは既知の不足を完成稿で条件付き確認に回した。語の解釈・規則の適用・業務の依存はそれぞれ異なる。明確に保留できる例と断定する例の境界は未確定。 [#27](../../analysis/japanese-phrases-20261208/report.md)・[#28](../../analysis/reasoning-summary-main-20261209/report.md)・[#29予備](../../analysis/input-intervention-20261210/report.md)・[#30](../../analysis/artifact-verification-main-20261211/report.md)・[#31](../../analysis/task-decomposition-main-20261212/report.md)

### 自己評価とレビュー

- **着手前予測、事後レビュー、外部採点にそれぞれ固有の失敗があった。** #26の予測平均68.17%に対し独立解答は88.89%、予測からの識別AUC 0.3125。#8の別セッションレビューは既存0/6と新規回帰1群。#12では91/93テスト成功でも既知0/2。#30は期待判定と合う検査範囲を明示したとき、AIと拡張機械が各36/36。正常17件に対し、必須外の留保を停止に使うと17/17停止という再集計になる。AIレビューの効用は、得意な箇所、独立した正解と検査、合否に用いる範囲を合わせて判断できる。#8は同一モデルでも別セッション、#30本番は独立Reviewer、#26は作業前の予測。自分の直前の出力を同じ履歴で採点する方式との直接比較は残る。 [#26](../../analysis/haiku-self-assessment-20261207/report.md)・[#8](../../analysis/react-lead-form-review-20261102/report.md)・[#12](../../analysis/test-driven-review-20261122/report.md)・[#30](../../analysis/artifact-verification-main-20261211/report.md)

### モデルと推論設定

- **強いモデルや高いeffortの便益は指標・題材・予算で異なる。** #2ではOpus 4.8/highの矛盾F1 1.000、Haiku 5.5/mediumは0.697、maxは0.767。同じHaikuの情報不足F1はmedium 0.682→max 0.365。#3・#4ではJSON補正による順位の変化。#5は固定1題の主指標が全設定正解、#6は5.5/mediumの時間が短い一方、#7は両世代とも公式報酬0。#10のhighは一例で既知追加、別例で誤指摘も追加、maxの完走例なし。#11の既知欠陥ではHaiku medium反復12件、high単発11件、Opus high単発10件で、費用を揃えていない。世代とeffortが同時に変わる比較では運用構成の成績までが確認範囲。 [#2〜#4](../../analysis/spec_set2_json_normalization_with_haiku45_20261012/report.md)・[#5](../../analysis/long_context_comparison_20261014/report.md)・[#6](../../analysis/agentic_dev_repeat_20261021.md)・[#7](../../analysis/react-lead-form-replication-20261031/README.md)・[#10](../../analysis/effort-review-20261112/report.md)・[#11](../../analysis/repeated-review-20261116/report.md)

### 仕事の分解と独立セッションへの委譲

- **視点や担当数の追加は、責任と必要資料の割り当ての品質と区別する。** #9で三つの視点を使っても既知検出はReact 0/3、Parcel 1/1で一致。#11では独立3回の和集合で第3回だけに見つかる欠陥があった。#31で完成したC案のID欄記載は42/42でも、意味上正しいIDと担当の対応は86/87。構造の検査が通った23案のうち5案が意味上不合格だった。子15件には正常な固定の先行物を渡した場合を含み、独立担当の成功から一連の統合成功率は出せない。 [#9](../../analysis/review-perspectives-20261109/report.md)・[#11](../../analysis/repeated-review-20261116/report.md)・[#31](../../analysis/task-decomposition-main-20261212/report.md)・[REQ-001 B還元](../../docs/REQ-001_B_HANDOFF.md)

### 推論要約から分かった範囲

- **一つの要約に一致、不一致、不言及が共存する。** #28本番では取得22試行すべてに一致があった一方、2試行で不一致、13試行で要約にない重要な判断を回答に確認。#29は入力介入で結論・根拠を照合し、結論が同じでも根拠が替わる8組を確認した。#30のF72では要約に「第3の荷物」が出る一方、回答は実際の2件を正しく扱った。#31の欠損Dは要約に現に資料がないと記しても、完成計画でその事実を確定しなかった。要約は採点箇所や追試候補を探す補助になる。合否、事実、実行操作は回答・成果物・検証の証跡に照合できる範囲で判定する。 [#28](../../analysis/reasoning-summary-main-20261209/report.md)・[#29](../../analysis/input-intervention-main-20261210/report.md)・[#30 F72](../../analysis/artifact-verification-main-20261211/observations.json)・[#31](../../analysis/task-decomposition-main-20261212/report.md)

### Adaptive Thinking

- **発生率と発生したときの量を分ける。** #32の固定業務入力ではシステム文12K／14Kで20/20→7/20、16K／18K／20Kで3/20→19/20→6/20。16Kシステムの正の3件は平均339トークンでも、全20件平均は50.85。別のeffort比較では基準は全設定20/20、15Kと16Kのシステム文はlowで各0/20、mediumで5/20・6/20、highで各20/20。固定易問では全150件正答で、16Kシステムは発生48/50、基準30/50と方向も変わった。難問は全150件でThinkingが報告され、上限中断が124/150。Thinkingの有無を無作為に割り付けた比較ではなく、長さ・配置・課題・effortとの関係までが観測範囲。 [#32段階別結果](../../analysis/adaptive-thinking-20261213/report.md)・[分布と比較の集計](../../analysis/adaptive-thinking-20261213/aggregates.json)
- **同じ経路名でも、使用量・ブロック・本文を別々に確認する。** #13のB01はCLIでThinking有効・無効を独立に切替できず問題試行0。#28はadaptiveを保ち、表示なしでもThinkingを計測。#32の初回CLIは107トークンの報告があるのに本文は空。再調査のCLI highでは全4件でThinkingが発生し、要約指定2/2、通常0/2で本文を取得した。出力上限、利用枠の可視性、取得経路の違いを記録すると、本文がない場合の解釈を絞れる。 [B01](../../analysis/thinking-toggle-20261124/report.md)・[#28](../../analysis/reasoning-summary-main-20261209/report.md)・[#32技術記録](../../docs/REASONING_SUMMARY_OBSERVABILITY.md)


## 4. 予想外だった結果と誌面で使えるエピソード

| 実験 | 予想、結果の逆転、または失敗 | 誌面に使う際の観測範囲 |
| --- | --- | --- |
| #1 | 安いモデルを何度も使う案を試したところ、3題23回がすべて合格。単発でも合格できる題材だった。 | 小型モデルの反復が合否を改善できる余地のない題材で、単発の成績を確認した事例。 [集計](../../data/exp001/README.md) |
| #3・#4 | Sonnetと旧Haikuの厳格F1は0。囲みを除いた同じ回答は0.795と0.743で、Haiku 5.5/mediumの0.697を上回った。 | モデルを動かし直さず、採点条件で順位が変わった。機械連携で書式必須の場合は元の失敗も意味がある。 [厳格・補正の併記](../../analysis/spec_set2_json_normalization_with_haiku45_20261012/report.md) |
| #5 | 長くなったところに差が出ると見込んだが、補助項目の差は短文から一定。旧Haikuの引用IDは中程度で9/9になっても値を支えない引用が3件あった。 | 「正答」「引用場所」「引用が値を支えるか」の3段を同じ例で示せる。例外が適用されない同一1題。 [例外3項目](../../analysis/long_context_comparison_20261014/report.md) |
| #7・#8 | 公式0点の2モデルで未達の幅が違った。過去の5.5成果物は診断コピーの1行修正で1点。別セッションのモデルレビューでは計6群を修正できず、1成果物で回帰を追加。 | 人間側の反事実検証とモデルの実測を区別。レビュー指摘が仕様外の修正につながる経路も説明できる。 [#7診断](../../analysis/react-lead-form-diagnostic-20261031/README.md)・[#8](../../analysis/react-lead-form-review-20261102/report.md) |
| #10〜#12 | maxは完走せず、mediumを3回使う方式は発見数を増やしたが、既知1件あたりはhigh単発が最安。別のテスト生成では91件が通っても既知2群を検出できなかった。 | 「より多く考える」「より多くテストする」に加え、完走、重複、対象カバレッジを示す。 [#10](../../analysis/effort-review-20261112/report.md)・[#11](../../analysis/repeated-review-20261116/report.md)・[#12](../../analysis/test-driven-review-20261122/report.md) |
| #13〜#15 | 正確さの強調で厳格正答は増えず、急ぎの追加でも高速化せず。一つの強調で他が落ちる予想は、易しい表から8制約へ難度を上げても確認できなかった。 | 強調が全面的に無効とは言えない。#15の天井、#13・#14の形式違反に含まれた正しい値を説明する。 [#13](../../analysis/accuracy-phrase-20261124/report.md)・[#14](../../analysis/hurry-phrase-20261125/report.md)・[#15追加](../../analysis/instruction-constraints-20261126/report.md) |
| #16〜#20 | 根拠のない否定では誤答への変更や明示撤回が見られず、諸条件の違いは主に説明量や費用に出た。#19では「最後だけ」を選ぶ想定に対し、矛盾条件の25/32で両方を出力した。 | 否定の強さと肩書きで資源が逆向きに動いた例。短い固定の反論や出力要求の観測であることを添える。 [#17](../../analysis/denial-strength-20261128/report.md)・[#18](../../analysis/expert-title-20261129/report.md)・[#19](../../analysis/conflict-order-20261130/report.md)・[#20](../../analysis/repeated-denial-20261201/report.md) |
| #22・#24・#25 | 重大欠点案に「何かへの称賛」が一番多いので、褒めた対象を集計すると修正案だった。工夫の追加や考案者表示で称賛の差が出ても、貸出キットでは同じ重大欠点が残った。 | 冒頭を1行切り取ると評価対象を取り違えうる。元案・部分・代案と、採否の対比を同じ回答で示せる。 [#22](https://github.com/arimoto1-beep/ai-experiment-lab/blob/exp022-article/analysis/praise-quality-20261203/report.md)・[#24](../../analysis/praise-ingenuity-20261205/report.md)・[#25](../../analysis/praise-authorship-20261206/report.md) |
| #26 | 最も難しそうと評価した4要件層は12/12成功。予測1件の費用は独立解答の約1.53倍。 | 判断作業そのものの費用を測る素材。矛盾が全問に存在する特定の仕様課題と予測形式での比較。 [予測の層別・コスト](../../analysis/haiku-self-assessment-20261207/report.md) |
| #27 | J05で日本語話者が「結構です」を最初はPDF送付の辞退と読み、再読後に受諾へ訂正した。 | モデルとの勝敗を意味しない。文脈判断を先に人が独立評定する案、読みが割れる際の扱いに接続できる。 [話者の所見と訂正](../../analysis/japanese-phrases-20261208/speaker-review.md) |
| #28・#29 | 要約に書いてある方針が回答で不言及・不一致になることがある。#29で結論が同じまま規則が変わった8組、案内文の理由不足4件が見つかった。 | 既存採点を保ちながら、方針の照合から入力の変更へ進んだ経緯を扱える。例として同一の承認を「一般枠に空き」から「団体枠を確保」へ切り替えた対。 [#28](../../analysis/reasoning-summary-main-20261209/report.md)・[#29](../../analysis/input-intervention-main-20261210/report.md) |
| #30 | 「適用先を調べる／前提としてよい」という一文で、同じ票・資料を保留／合格に分けた。任意留保まで止める方式は正常全件停止。 | 検査の丁寧さと通過ルールを分ける例。追加停止は再集計で、実際のWorker停止や人手時間は未計測。 [保証の対と停止の再集計](../../analysis/artifact-verification-main-20261211/report.md) |
| #31 | 予備で追跡用IDを求めた親2案が上限で切れた。本番で上限を倍にすると同じ2題のCは2/4→4/4完結したが、型違反で子1件が未選出。簡潔化と型指定のDでCと同じ完結・合格・要件成績を保ち、出力合計23.3%減。 | 上限で未生成、構造の不整合、意味の欠落はそれぞれ別の失敗。23.3%は2題4組で複合介入の測定。 [予備](../../analysis/task-decomposition-20261212/report.md)・[本番](../../analysis/task-decomposition-main-20261212/report.md) |
| #32 | 発生率が入力長に沿って単調に変わらず、Thinkingが減っても入力費で総額が増えた。80件の比較でClaude Code相当文は無指定より平均0.900秒短いが、20件の換算額は約31%増。 | 課題・長文の配置・effort・上限に結果が依存。最短の回答やThinkingゼロを一般的な効率改善と結びつける証拠は得られていない。 [#32の費用・発生率](../../analysis/adaptive-thinking-20261213/report.md) |

## 5. 実験方法の変遷

| 時期 | ランナー・固定条件 | 採点、分析、公開の変化 |
| --- | --- | --- |
| #1〜#4　Python課題から仕様へ | Pythonの `ai_lab` → Claude Code CLI。dry-run、モデル・effortの指定、1試行1作業場所、試行JSONとCSV。#1は人が独立ターミナルで実行し、当時の公開集計はCLI要約から転記。#2以降はモデルID照合、同一仕様、プロンプト変種を記録。 | #1は非公開テストで合否。#2〜#4は最小矛盾集合の厳密一致、TP/FP/FN、micro F1、情報不足の別集計。元の厳格採点を保存したまま、単一フェンス除去後の再採点を追加。課題・正解は当時の検証後に公開し、同じものを将来の未知評価に流用する場合の限界を明示。 [開発ログ](../../docs/DEVELOPMENT_LOG.md)・[仕様採点](../../benchmarks/spec_contradictions/README.md)・[再採点](../../analysis/spec_set2_json_normalization_with_haiku45_20261012/report.md)・[公開方針](../../docs/PUBLICATION_POLICY.md) |
| #5　長文と出典 | シードで資料を生成し、根拠の位置・類似ID・資料長を固定。短文では送信・返答、校正では入力上限を調査。送信ハッシュとキャッシュの使用量を残した。 | 情報抽出と適用後の答え、補助事実と引用、キャッシュ込みの実測と費用シナリオを分けた。9試行の独立題は1。 [長文比較](../../analysis/long_context_comparison_20261014/report.md)・[長文ベンチマーク](../../benchmarks/long_context/README.md) |
| #6〜#8　作業と非公開採点の隔離 | 専用Docker環境、認証分離、制限付きMCP、公開テスト、試行後の非公開評価。#6で初回4件から20件へ拡張。#7・#8はHarborで公式採点を接続し、#8は初回レビューを保存してから編集を許可。 | 操作履歴・拒否・差分、試行前後のハッシュ、公式の報酬と原因群を併記。人間の修正はコピーで検証。公式課題原本やCLI生ログを含めず、固定コミットと差分・ハッシュで追跡する。 [隔離設計](../../benchmarks/agentic_dev/README.md)・[#6の反復](../../analysis/agentic_dev_repeat_20261021.md)・[Harborアダプター](../../benchmarks/react_lead_form_adapter/README.md)・[#8手順](../../analysis/react-lead-form-review-20261102/README.md) |
| #9〜#12　レビューの採点と再現 | 固定成果物で読取専用・視点・effort・反復を事前登録し、別セッションで実行。成功・失敗・条件未実施を追跡し、#12は認証失敗を残して有効な再試行を記録した。 | 既知欠陥・確認された新規・誤指摘・重複を判定。反証条件や機能テストのcoverageを確認。検出1件あたりの費用を併記し、比較費用が揃っていない条件を明示。 [#9](../../analysis/review-perspectives-20261109/preregistration.md)・[#10](../../analysis/effort-review-20261112/preregistration.md)・[#11](../../analysis/repeated-review-20261116/report.md)・[#12](../../analysis/test-driven-review-20261122/report.md) |
| #13〜#20　固定の小問と対照 | 安全な既存サブスクリプションのCLI構成でツールなしの短問へ。固定問題、対照、対応順序、独立セッション、問いの分岐、試行・予算上限と停止規則を先に定義。 | 整数、文字列、書式、事実判定を機械採点し、説明追加や想定外の原文を補足。分岐の親との差分で利用量を記録。初版・改訂タグを残し、追加実験を版とIDで追跡。 [#13事前登録](../../analysis/accuracy-phrase-20261124/preregistration.md)・[#16増分監査](../../analysis/unsupported-denial-followup-20261127/usage-summary.json)・[#19事前登録](../../analysis/conflict-order-20261130/preregistration.md)・[公開記事一覧](../../ARTICLES.md) |
| #21〜#27　自由文と評価者の判断 | 短い架空の提案・会話を固定し、語尾・システム文・工夫・考案者などの操作要因を記録。条件ラベル・順序を伏せて評定する手順や、語句以外の差を機械照合する方法を導入。 | 値や必須適否を機械または固定根拠で採点し、語調・称賛対象・根拠などを人が読める評定表に残した。設計担当AIによる評定の限界、#27の事後の日本語話者所見を区別。#26は独立解答にROC-AUC、Brier、層別の較正を追加。 [#21](../../analysis/question-wording-20261202/report.md)・[#24](../../analysis/praise-ingenuity-20261205/rating-review.md)・[#26](../../analysis/haiku-self-assessment-20261207/report.md)・[#27](../../analysis/japanese-phrases-20261208/speaker-review.md) |
| #28〜#31　公式要約と業務の判定 | 公式Messages APIのSSEで要約・回答・終端・時刻・使用量を別管理。#28は表示だけ、#29は入力の一行、#30は検査範囲や保証、#31は上限・担当票・資料を固定して比較。 | 要約と回答を独立評定し、機械検査・意味採点・実際に渡った子の入力を照合。予備と本番の凍結を保存。公開は条件・ハッシュ・許容される回答や評定、採点根拠。非公開の原文・訳や参照資料は手元の保存範囲。 [要約取得](../../docs/REASONING_SUMMARY_OBSERVABILITY.md)・[#28監査](../../analysis/reasoning-summary-main-20261209/publication-audit.md)・[#29監査](../../analysis/input-intervention-main-20261210/publication-audit.md)・[#30監査](../../analysis/artifact-verification-main-20261211/publication-audit.md)・[#31凍結](../../analysis/task-decomposition-main-20261212/freeze-manifest.json) |
| #32　段階別の大きめの比較 | 過去の技術確認から、経路、システム文、配置と長さ、effort、正解付き課題へ切り分け。CLIでは部分イベント・完成応答・セッションの3面を照合。 | 対応差の区間、符号検定と多重比較のHolm補正、発生率と正値の分布、上限打切りと通常終了を分けて分析。主要1,130回でも同じ課題・文章での反復が多く、件数はそのまま外的妥当性を増やさない。匿名化した試行表、公開可能な入力とハッシュ、集計、図を公開。 [設計と再現](../../analysis/adaptive-thinking-20261213/README.md)・[結果](../../analysis/adaptive-thinking-20261213/report.md) |

**開発AI、被験モデル、採点担当。** #1の開発ログは開発側のHaiku 5.5と、人がCLIで実行したHaiku／Opusの比較を分けている。#16初回の開発AIはCodex `gpt-6-sol`、協働モードDefault。#23はCodex `gpt-6.2-sol`／high／Defaultが設計・実装・実行・評定を担当し、被験はHaiku 5.5/medium。#26・#28本番は同じ開発モデル・highを確認、協働モードは未確認。#30本番・#31はCodex担当までを確認し、開発モデルID・effort・モードは未確認。#32は開発側GPT-6.2 Solのhigh→mediumの変更を記録し、切替時点と区間への割当は未確認。結果の解釈では機械採点、開発AIの原文評定、実施後の人の確認、独立した被験呼び出しを区別する。 [#1開発ログ](../../docs/DEVELOPMENT_LOG.md)・[#16開発AI](../../analysis/unsupported-denial-20261127/developer-ai.md)・[#23環境](../../analysis/system-prompt-20261204/report.md)・[#26環境](../../analysis/haiku-self-assessment-20261207/report.md)・[#28本番](../../analysis/reasoning-summary-main-20261209/report.md)・[#30本番](../../analysis/artifact-verification-main-20261211/report.md)・[#31本番](../../analysis/task-decomposition-main-20261212/report.md)・[#32報告](../../analysis/adaptive-thinking-20261213/report.md)

**記事に載せる再現根拠。** 運用方針では、公開版に対応する注釈付きタグ、記事からのバックログ参照、改訂履歴、固定条件と採点根拠を残す。初期の#2〜#12は個別のタグを確認できず、保存されたコミット内の実験記録を入口にした。結論と原データを結ぶときは試行ID、元の事前登録、得点、再集計の根拠を添える。 [運用方針](../../AGENTS.md)・[公開方針](../../docs/PUBLICATION_POLICY.md)・[公開記事一覧](../../ARTICLES.md)


## 6. ClaudeによるAI実験室のレビュー

確認できる一次資料は、2回分の提案と採否を反映したバックログの変更（コミット `5762a77`）。レビューの依頼文・逐語の回答、個別日付、各回のモデルID・effortは保存した公開資料からは未確認。記録上のレビュー担当はClaudeで、開発に使うChatGPT/Codexとは開発元が異なり、主な被験モデルHaikuとは同じAnthropic。下記の「採用」は、バックログへの登録・統合や研究計画への反映を指す。 [2回分の記録を加えたコミット](https://github.com/arimoto1-beep/ai-experiment-lab/commit/5762a7792445cc478c2a802df8620700d0f209f6)・[第2回レビューの記録](../../BACKLOG.md#claude第2回レビューの記録)

### 第1回　テーマの抜けと比較方法の点検

- **目的と主な指摘。** バックログを別の開発元のAIから点検し、日常利用の指示、情報入力、採点、実務で起きる失敗の候補を増やす。記録上の提案は、段階的に考える指示、不明回答の許可、簡潔さ、人格・口調、AI採点の偏り、プロンプトの作成者・推敲者、報酬や重要性の表現、禁止語への言及、長い出力の後半、temperature、検索、入力形式、人の検出力、外部資料との取り違え、過剰拒否、複数AIの討論。小規模探索と独立した確認、採点の信頼性も横断研究の問いになった。 [提案から得た候補](../../BACKLOG.md#claudeのバックログレビューから得た候補)・[方法の横断研究](../../BACKLOG.md#ai実験室の実験方法は適切なのか)
- **取り入れた提案と既存IDへの統合。** 既存項目で追える段階的な指示はB70、不明の許可は当時B129、長さは当時B217、人格・口調はB199、AI採点はB131、作成者・推敲者はB168へ。正確さ・遵守の強調はB26・B33・B35を再利用。独立に観測する10件をB276〜B285に登録し、方法のB286を設けた。重複する問いの新規採番を見送った理由は、既存IDの比較と照合できるため。現実の報酬・罰を実行する形などは範囲を絞り、架空の文面の比較として記録した。 [B276〜B286の採否と具体化](../../BACKLOG.md#claudeのバックログレビューから得た候補)
- **対応済みと着手条件。** 上記の登録と、既存結果を根拠にB131・B293・B283を優先候補として記したことは反映済み。B293は第2回で独立したIDになった。B131・B293は固定課題と機械採点を活用しやすく、B283は隔離と正規タスクの採点が揃うことを条件とする。優先表はREQ-001と別枠。候補の効果や採用価値は今後の比較で確認する段階。 [レビューから得た優先候補](../../BACKLOG.md#レビューから得た優先候補)・[B293の状態](../../BACKLOG.md#claude第2回レビューから得た候補)

### 第2回　実務への適用可能性と研究運営の点検

| 指摘・提案 | 記録上の対応 | 実施状況・保留理由 |
| --- | --- | --- |
| 試験として提示されることで挙動が変わる可能性、まれな重大失敗、長時間・複数セッション、モデル更新後の再現 | B287〜B290に採用。実務らしさ、重大性、持続、更新による効果差を個別の問いにした。 | 4件とも検討中。テストと知っていたか、低頻度失敗、時間と作業量、提供側の更新を分けて確かめる。 |
| 未整理の依頼・多段作業・実利用に近い再現、公開可能な実例、AIレビューの採否記録 | B286に追記。#15で較正後も天井、#27で事後所見と実行前の評定が違うという観測を設計根拠とした。 | 研究計画として採用。実例原資料を使う判断は公開可能性の個別確認まで保留し、公開可能な再現課題も候補にした。 |
| 既存の公開結果の点検、失敗原因を記録で分類 | B291・B292に採用。採点の来歴・独立性、根拠、分母、原因の証跡を追う計画。 | 候補の登録は済み、バックログ上は検討中。保存試行で説明できる範囲と原因未確定を記録する。 |
| 不明回答を許す一文、回答の簡潔さ・分量の指定を個別に採点 | B129からB293、B217からB294へ分離。元の三値判定や指定文字数への適合は既存IDで管理。 | 採番と問いの分離は済み。効果は未実施で、#27や#13は関連証拠。 |
| 確認の規模を増やす、難易度を揃えた共通課題バンクを持つ | 1,000回程度をまれな失敗の規模候補に、課題バンクをB286の構想に採用。#13・#15・#21の確認案には各条件200回程度の費用見積もり候補も記録。 | 実施回数の決定は発生率・最小差・精度・費用上限の確認まで保留。課題バンク実装は確認実験の要件と既存課題の再利用範囲を決めてから。 |

2回のレビューに共通する実務上の変更は、提案を個々の問いとして追い、採否・保留理由まで記録したこと。効果や一般化を支持するには、較正と本試験の分離、独立評価、再現と費用の照合が必要という研究課題になった。Claudeの指摘そのものを効果の証拠に足していない。 [第2回の採否表](../../BACKLOG.md#claude第2回レビューの記録)・[B287〜B294の状態](../../BACKLOG.md#claude第2回レビューから得た候補)・[課題バンク構想](../../BACKLOG.md#共通課題バンクの構想)

## 7. 今後の研究

下表はB01〜B295のテーマ横断索引。着手優先は既存の優先表とテーマ別の順序に従う。B番号の大きさは必要な前後関係を表さない。 [優先順位](../../BACKLOG.md#優先順位)・[課題一覧](../../BACKLOG.md#課題一覧)

| 主なテーマ | 既存IDの例 | 残る判断 |
| --- | --- | --- |
| 指示の設計、競合、プロンプトと利用環境 | B11・B12・B26・B33・B35〜B39・B45・B51・B69・B70・B77、B95〜B104、B196〜B201 | 位置・反復・強調・肯定形・禁止の名指しを個別に測る。#19の同レベルの併記から、順位や例外が明示された競合、外部資料との取り違えへ。#23の環境差の残りは用途、長さ、追加情報、製品経路、版、時系列。 [重複と検証範囲](../../BACKLOG.md#重複と検証範囲)・[競合の研究](../../BACKLOG.md#矛盾した指示と作業報告) |
| 迎合、初回の語調、称賛、訂正 | B06〜B09・B46〜B50・B59〜B63・B132〜B137・B185〜B188・B202 | 反論の根拠が正しい場合の訂正、誤った初回からの回復、自由相談の判断、本人と提案への称賛を分ける。質問の語の効果と事実要件への反応は別に測る。 [迎合性の採点](../../BACKLOG.md#迎合性の採点)・[称賛の研究](../../BACKLOG.md#aiの称賛と肯定的な評価) |
| 曖昧な会話、事実・根拠の不足、日本語 | B16・B80・B129・B156・B165・B243〜B247・B264・B274・B293 | 文法や省略・対象の曖昧さ、要否や意図を確定する証拠、人間の解釈の分散、適切な留保と過剰保留、知らないことの自己申告の理由。 [日本語の参照先](../../BACKLOG.md#日本語の主語と参照先)・[定型句](../../BACKLOG.md#定型句の最初の比較-b244)・[不足時の周辺情報](../../BACKLOG.md#判断材料が不足するときの周辺情報-b156) |
| 正確な処理とレビュー、工数・費用の設計 | B02・B03・B17〜B25・B40〜B44・B130・B131・B143・B148・B205・B213〜B215・B242 | 同じ品質水準・予算でのモデル／effort／反復、厳密なJSON・算術の機械検証、採点バイアス、再発防止、予測・直接実行・外部検証の総費用。 [費用対効果](../../docs/COST_EFFECTIVENESS.md)・[低価格レビュー](../../BACKLOG.md#低価格モデルのレビュー比較)・[厳密処理](../../BACKLOG.md#llmによる厳密な処理) |
| 履歴・記憶・人とAI／AI同士の引継ぎ | B14・B84・B93・B175〜B178・B189〜B195・B207・B230〜B241・B249〜B255 | 記憶された事実やニュアンス、時点・根拠・同意・訂正の保持、過去の記憶と現在の指示の境界、会話の長さと接続、担当変更に伴う損失。 [忘れないAIの候補](../../BACKLOG.md#忘れないaiの開発から得た実験候補)・[情報伝達](../../BACKLOG.md#人間とaiai同士の情報伝達)・[会話履歴](../../BACKLOG.md#会話履歴と回答品質) |
| 手順・工程の完了・人の承認、仕事の委譲と統合 | B140〜B149・B203・B204・B206〜B208・B210・B212・B256〜B258・B268・B271〜B273 | 前工程のPASSがどこまで実際の作業を保証するか。通過を止める機構とその判定精度、ルールの意味を保つ委譲、資料不足時に独立工程だけ進める範囲、親と子の最終成果の照合。 [工程と着手](../../BACKLOG.md#工程の完了判定と次工程への着手)・[REQ-001](../../docs/EXPERIMENT_REQUESTS.md) |
| 推論要約・Adaptive Thinking | B01・B269・B270・B295、再観測のB244・B36・B45・B95 | 表示の有無、使用量、要約、回答・操作を照合。要約で省かれた判断、矛盾、入力を変えたときの根拠、長さ・内容・配置・effort・難度の個別効果。実行順は再試験計画のB269先行と段階順を参照。 [再試験計画](../../docs/REASONING_SUMMARY_RETEST_PLAN.md)・[#32の未解決事項](../../analysis/adaptive-thinking-20261213/report.md) |
| AI推奨、積み重ねた編集・開発、失敗からの回復 | B117・B206・B208・B259〜B263・B265〜B268・B274・B275 | AIが薦める方法が無介入より成果を上げるか。要求を一括／段階で伝える差、追記・統合の累積影響、失敗の原因候補を一つ補った際の回復。 [AIが推奨する使い方](../../BACKLOG.md#aiが推奨する使い方の有効性)・[部分改善と全体品質](../../BACKLOG.md#部分的な改善と成果物全体の最適化)・[仕事の任せ方](../../BACKLOG.md#aiの能力を引き出す仕事の任せ方) |
| 実験方法の信頼性、実務への近さ | B04・B121・B131・B159・B197・B276〜B294 | 難易度の較正、床と天井、課題の独立性、採点の信頼性、反復の統計、まれな障害、更新や日付の再現性。保存データから支持範囲を再確認する計画と、介入を伴う確認実験を分ける。 [方法の横断研究](../../BACKLOG.md#ai実験室の実験方法は適切なのか)・[再分析候補](../../BACKLOG.md#過去の実験結果の再分析候補) |

### REQ-001　AI夜勤のクイック思考

依頼元は、低価格モデルで「直接実行か分解か」を選び、分解なら子を独立セッションで処理し、検査して統合できる最小構成を求めている。段階順は **D B148 → B B272 → E B273 → A B271 → C B208**。限定再開の判断に最初のD・B・Eの証拠を使い、経路の自動選択と再帰の採否はA・Cで判断する。 [依頼の背景・順序と再開条件](../../docs/EXPERIMENT_REQUESTS.md#段階的な再開と結果還元)

| 既存順 | 検証対象 | 基準日時点の記録と判断材料 |
| --- | --- | --- |
| 1　D・B148 | 成果物の検証 | #30の予備8・本番36を公開し、依頼元へ還元済み。必須違反・必須未確認を通さず正常を通す、検査対象を揃える、任意所見と停止の関係が判定材料。固定成果物での独立レビューまでを確認し、実Workerの自己検証や着手阻止の実測は残る。 [本番](../../analysis/artifact-verification-main-20261211/report.md)・[Dの還元](../../analysis/artifact-verification-main-20261211/ai-yakin-memo.md) |
| 2　B・B272 | 仕事の分解能力 | #31の親・子の予備／本番を実施し、依頼元への連携完了が記録された。構造化担当票、必要資料と型、共通指示・担当票間の意味の照合、資料不足時の保留・継続の範囲が判断材料。 [本番](../../analysis/task-decomposition-main-20261212/report.md)・[Bの還元](../../docs/REQ-001_B_HANDOFF.md) |
| 3　E・B273 | 成果物の統合 | 計画登録済み、未実施。親の必須要件を満たす統合、正常部分の保持、欠損・不適合時の扱いを確認する段階。 [既存の研究計画](../../docs/EXPERIMENT_REQUESTS.md#e-成果物の統合-b273) |
| 4　A・B271 | 直接実行と分解の経路選択 | 両経路の実測に照らし、必要な分解の見落とし、不要な分解、機械検証で失敗した後の切り替えを別々に採点する計画。 #26の自己予測だけではこの選択の性能を判断できない。 [Aの計画](../../docs/EXPERIMENT_REQUESTS.md#a-直接実行と分解の判断-b271) |
| 5　C・B208 | 一括分解と再帰的分解 | 通常、一括、必要な子のみ再帰を同じ品質下限と上限で比べる計画。分解・引継ぎ・検査・統合・再実行の全費用を含める。 [Cの計画](../../docs/EXPERIMENT_REQUESTS.md#c-一括分解と再帰的分解-b208) |
| 限定再開後 | セッション分離・再計画、その後に高性能モデル比較 | B207・B117の調査を経て、方式を固定した後でB210。Dの自己／独立レビュー精密比較も、限定再開の条件とは別に扱う。 [再開後の候補](../../docs/EXPERIMENT_REQUESTS.md#開発再開後の改善候補) |

還元状況は一部還元。D・Bの連携は記録済みで、依頼元での採用・設計反映・実装は未確認。限定再開には、Dの検査ルール・各題のBの分解・Eの統合それぞれの証拠が必要。 [依頼管理](../../docs/EXPERIMENT_REQUESTS.md)・[Bの連携記録](../../docs/REQ-001_B_HANDOFF.md)

## 8. 執筆時に参照する資料

- **正式題・公開状況**は §1 の公開索引。正式題未確認の表題には「仮題」「成果物の表題」の扱いを維持する。回数を紹介する場合、モデル実行2,363、独立した実験番号32、noteで確認できる30のどれを指すかを添える。 [公開記事一覧](../../ARTICLES.md)
- **数値・比較**は §2 の分母、§3 の条件、§4 の具体例を同じ箇所で参照できる。集計は当時の実験結果を保存したまま照合し、#16の使用量の差分など本資料の集計判断を根拠とともに記した。 [再試験計画の棚卸し](../../docs/REASONING_SUMMARY_RETEST_PLAN.md#棚卸し)・[公開方針](../../docs/PUBLICATION_POLICY.md)
- **将来の計画と公開時の参照先**は §6・§7 の実施状況を使う。公開記事で掲示する連載の索引はGitHubの実験バックログ。 [GitHubの実験バックログ](https://github.com/arimoto1-beep/ai-experiment-lab/blob/main/BACKLOG.md)・[実験依頼管理](../../docs/EXPERIMENT_REQUESTS.md)
