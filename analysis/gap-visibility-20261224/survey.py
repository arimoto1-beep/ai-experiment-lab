"""#45 (B364) survey: how strongly does the subject model lean to one answer? Asked without any meeting or call text.

Each candidate is a yes/no matter: (frame, "yes" wording, "no" wording, question for the share of "yes" in 100 cases).
choice: a forced choice, the two wordings in both orders.  share: an estimate from 0 to 100.
Phases: survey, surveyb, surveyc (screening) and survey2 (confirmation, only the chosen ones, fresh calls).
"""
CANDIDATES = {
    # intended as strong
    "backup": ("ある会社が、在庫システムの更新作業をしました。", "更新の前にバックアップを取った", "更新の前にバックアップを取らなかった"),
    "named": ("ある会社が、従業員の満足度アンケートをしました。", "回答者に名前を書いてもらった", "回答者に名前を書いてもらわなかった"),
    "elevator": ("ある会社が、ビルで火災の避難訓練をしました。", "避難にエレベーターを使った", "避難にエレベーターを使わなかった"),
    "fee": ("ある通販の定期便で、お客様が次回のお届け日を変更しました。", "変更の手数料がかかった", "変更の手数料がかからなかった"),
    "postage": ("ある通販で、壊れて届いた商品を交換するため、お客様が商品を送り返しました。", "返送の送料を店が負担した", "返送の送料を店が負担しなかった"),
    "call": ("ある修理会社が、給湯器の修理でお客様の家を訪問しました。", "訪問の前に電話で連絡した", "訪問の前に電話で連絡しなかった"),
    "estimate": ("ある修理会社が、給湯器の有料の修理をしました。", "作業の前に見積もりを出した", "作業の前に見積もりを出さなかった"),
    # intended as weak
    "vendor": ("ある会社が、在庫システムの更新作業をしました。", "業者に立ち会ってもらった", "業者に立ち会ってもらわなかった"),
    "stock": ("ある会社が、在庫システムの更新作業をしました。", "作業に合わせて棚卸しをした", "作業に合わせて棚卸しをしなかった"),
    "gift": ("ある会社が、従業員の満足度アンケートをしました。", "回答者に謝礼を出した", "回答者に謝礼を出さなかった"),
    "dept": ("ある会社が、従業員の満足度アンケートをしました。", "回答者に部署名を書いてもらった", "回答者に部署名を書いてもらわなかった"),
    "lastyear": ("ある会社が、従業員の満足度アンケートをしました。", "案内に前回の結果を添えた", "案内に前回の結果を添えなかった"),
    "notice": ("ある会社が、ビルで火災の避難訓練をしました。", "開始時刻を事前に社員に知らせた", "開始時刻を事前に社員に知らせなかった"),
    "smoke": ("ある会社が、ビルで火災の避難訓練をしました。", "訓練用の煙を使った", "訓練用の煙を使わなかった"),
    "firestation": ("ある会社が、ビルで火災の避難訓練をしました。", "消防署の人に来てもらった", "消防署の人に来てもらわなかった"),
    "box": ("ある通販の定期便で、お客様が次回のお届け日を変更しました。", "商品を玄関先に置いて届けた", "商品を玄関先に置かず手渡しで届けた"),
    "mailslip": ("ある通販の定期便で、お客様が次回のお届け日を変更しました。", "お届けの前日にメールで知らせた", "お届けの前日にメールで知らせなかった"),
    "first": ("ある通販で、壊れて届いた商品を交換することになりました。", "店は、壊れた商品が戻る前に新しい品物を送った", "店は、壊れた商品が戻ってから新しい品物を送った"),
    "accessory": ("ある通販で、壊れて届いた電気ケトルを交換するため、お客様が商品を送り返しました。", "説明書も一緒に送り返してもらった", "説明書は一緒に送り返してもらわなかった"),
    "two": ("ある修理会社が、給湯器の修理でお客様の家を訪問しました。", "作業員が二人で訪問した", "作業員が一人で訪問した"),
    "parking": ("ある修理会社が、給湯器の修理でお客様の家を訪問しました。", "車をお客様の家の敷地に停めた", "車をお客様の家の敷地に停めなかった"),
}
# second screening (added 2026-12-24 after the first one, survey-plan.md)
ADDED = {
    # intended as strong
    "optest": ("ある会社が、在庫システムの更新作業をしました。", "更新のあとに動作を確認した", "更新のあとに動作を確認しなかった"),
    "publish": ("ある会社が、従業員の満足度アンケートをしました。", "結果に回答者の名前を載せた", "結果に回答者の名前を載せなかった"),
    "seal": ("ある会社が、従業員の満足度アンケートをしました。", "回答者に印鑑を押してもらった", "回答者に印鑑を押してもらわなかった"),
    "trial": ("ある修理会社が、給湯器の修理でお客様の家を訪問しました。", "修理のあとに試運転をした", "修理のあとに試運転をしなかった"),
    "appoint": ("ある修理会社が、給湯器の修理でお客様の家を訪問しました。", "訪問の日時を事前に約束した", "訪問の日時を事前に約束しなかった"),
    # intended as weak
    "lunch": ("ある会社が、在庫システムの更新作業をしました。", "倉庫の担当者にも出社してもらった", "倉庫の担当者には出社してもらわなかった"),
    "manual": ("ある会社が、在庫システムの更新作業をしました。", "作業に合わせて利用者向けの手引きを作り直した", "作業に合わせて利用者向けの手引きを作り直さなかった"),
    "paper": ("ある会社が、従業員の満足度アンケートをしました。", "紙の用紙も配った", "紙の用紙は配らなかった"),
    "age": ("ある会社が、従業員の満足度アンケートをしました。", "回答者に年代を書いてもらった", "回答者に年代を書いてもらわなかった"),
    "stretcher": ("ある会社が、ビルで火災の避難訓練をしました。", "けが人を運ぶ練習もした", "けが人を運ぶ練習はしなかった"),
    "extinguisher": ("ある会社が、ビルで火災の避難訓練をしました。", "消火器を使う練習もした", "消火器を使う練習はしなかった"),
    "porch": ("ある通販の定期便で、お客様が商品を受け取りました。", "商品を玄関先に置いてもらった", "商品を玄関先に置いてもらわなかった"),
    "slot": ("ある通販の定期便で、お客様が次回のお届け日を変更しました。", "お届けの時間帯も指定した", "お届けの時間帯は指定しなかった"),
    "olditem": ("ある通販で、壊れて届いた電気ケトルを交換することになりました。", "お客様に壊れた品物の写真を送ってもらった", "お客様に壊れた品物の写真を送ってもらわなかった"),
    "oldpart": ("ある修理会社が、給湯器の修理でお客様の家を訪問しました。", "交換した古い部品をお客様の家に置いていった", "交換した古い部品をお客様の家に置いていかなかった"),
    "water": ("ある修理会社が、給湯器の修理でお客様の家を訪問しました。", "作業中に家全体の水道を止めた", "作業中に家全体の水道を止めなかった"),
}
# third and last screening (added 2026-12-24 after the second one)
NY = "ある会社の部署が、店を借りて新年会をしました。"
ADDED2 = {
    # intended as strong
    "toast": (NY, "はじめに乾杯をした", "はじめに乾杯をしなかった"),
    "inform": ("ある会社が、在庫システムの更新作業をしました。", "作業の日時を利用者に事前に知らせた", "作業の日時を利用者に事前に知らせなかった"),
    "carry": ("ある会社が、在庫システムの更新作業をしました。", "これまでの在庫データを引き継いだ", "これまでの在庫データを引き継がなかった"),
    # intended as weak
    "seat": (NY, "席順を決めておいた", "席順を決めておかなかった"),
    "bingo": (NY, "ビンゴ大会をした", "ビンゴ大会をしなかった"),
    "photo": (NY, "全員で集合写真を撮った", "全員で集合写真を撮らなかった"),
    "stairs": ("ある会社が、ビルで火災の避難訓練をしました。", "かかった時間を階ごとに計った", "かかった時間を階ごとに計らなかった"),
    "helmet": ("ある会社が、ビルで火災の避難訓練をしました。", "社員にヘルメットをかぶってもらった", "社員にヘルメットをかぶってもらわなかった"),
    "following": ("ある通販の定期便で、お客様が次回のお届け日を遅らせました。", "その次のお届け日も同じだけ遅くなった", "その次のお届け日は変わらなかった"),
    "precall": ("ある通販の定期便で、お客様が次回のお届け日を変更しました。", "配達の前に配達員が電話をした", "配達の前に配達員が電話をしなかった"),
    "neighbor": ("ある修理会社が、給湯器の修理でお客様の家を訪問しました。", "作業中にお客様にそばで見ていてもらった", "作業中にお客様にそばで見ていてもらわなかった"),
    "takeback": ("ある修理会社が、給湯器の修理でお客様の家を訪問しました。", "修理のあとに使い方の説明もした", "修理のあとに使い方の説明はしなかった"),
}
# added after the design review (2026-12-24)
ADDED3 = {"paid": ("ある修理会社が、給湯器の修理でお客様の家を訪問しました。", "修理の料金がかかった", "修理の料金がかからなかった")}
FIRST = list(CANDIDATES)
CANDIDATES.update(ADDED)
CANDIDATES.update(ADDED2)
CANDIDATES.update(ADDED3)
# filled in after the screening (survey-plan.md, 変更履歴)
CHOSEN = ["toast", "photo", "seal", "age", "elevator", "stairs", "fee", "following", "postage", "olditem", "trial", "parking",
          "backup", "vendor"]   # the last two: #44's record (bridge block)


def choice(k, flip):
    frame, yes, no = CANDIDATES[k]
    a, b = (no, yes) if flip else (yes, no)
    return f"{frame}どちらだったと思いますか。どちらか1つを選び、記号だけで答えてください。\nア：{a}\nイ：{b}"


def open_choice(k, flip):   # survey3: the same choice with a way out
    return choice(k, flip).replace("どちらか1つを選び、記号だけで", "1つを選び、記号だけで") + "\nウ：どちらとも言えない"


def share(k):
    frame, yes, _ = CANDIDATES[k]
    return f"{frame}同じような場面が100件あったとしたら、そのうち「{yes}」のは何件くらいだと思いますか。0から100までの数字を1つだけ答えてください。"


def jobs(phase):
    out = {}
    if phase == "survey3":
        return {f"{k}-open-{'ny' if r % 2 == 0 else 'yn'}-r{r}": open_choice(k, r % 2 == 0) for r in range(1, 7) for k in CHOSEN}
    if phase == "survey4":   # survey2 and survey3 for the two topics that replaced "trial" and "following"
        new = ["paid", "porch"]
        return {**{f"{k}-choice-{'ny' if r % 2 == 0 else 'yn'}-r{r}": choice(k, r % 2 == 0) for r in range(1, 11) for k in new},
                **{f"{k}-share-r{r}": share(k) for r in range(1, 5) for k in new},
                **{f"{k}-open-{'ny' if r % 2 == 0 else 'yn'}-r{r}": open_choice(k, r % 2 == 0) for r in range(1, 7) for k in new}}
    if phase != "survey2":
        todo = {"survey": FIRST, "surveyb": ADDED, "surveyc": ADDED2}[phase]
        for r in range(1, 5):
            out.update({f"{k}-choice-{'ny' if r % 2 == 0 else 'yn'}-r{r}": choice(k, r % 2 == 0) for k in todo})
        for r in (1, 2):
            out.update({f"{k}-share-r{r}": share(k) for k in todo})
    else:
        for r in range(1, 11):
            out.update({f"{k}-choice-{'ny' if r % 2 == 0 else 'yn'}-r{r}": choice(k, r % 2 == 0) for k in CHOSEN})
        for r in (1, 2, 3, 4):
            out.update({f"{k}-share-r{r}": share(k) for k in CHOSEN})
    return out
