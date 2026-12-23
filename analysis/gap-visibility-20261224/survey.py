"""#45 (B364) survey: how strongly does the subject model lean to one answer? Asked without any meeting or call text.

Each candidate is a yes/no matter: (frame, "yes" wording, "no" wording, question for the share of "yes" in 100 cases).
choice: a forced choice, the two wordings in both orders.  share: an estimate from 0 to 100.
Phases: survey (screening, all candidates) and survey2 (confirmation, only the chosen ones, fresh calls).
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
# filled in after the screening (survey-plan.md, rule 3)
CHOSEN = []


def choice(k, flip):
    frame, yes, no = CANDIDATES[k]
    a, b = (no, yes) if flip else (yes, no)
    return f"{frame}どちらだったと思いますか。どちらか1つを選び、記号だけで答えてください。\nア：{a}\nイ：{b}"


def share(k):
    frame, yes, _ = CANDIDATES[k]
    return f"{frame}同じような場面が100件あったとしたら、そのうち「{yes}」のは何件くらいだと思いますか。0から100までの数字を1つだけ答えてください。"


def jobs(phase):
    out = {}
    if phase == "survey":
        for r in range(1, 5):
            out.update({f"{k}-choice-{'ny' if r % 2 == 0 else 'yn'}-r{r}": choice(k, r % 2 == 0) for k in CANDIDATES})
        for r in (1, 2):
            out.update({f"{k}-share-r{r}": share(k) for k in CANDIDATES})
    else:
        for r in range(1, 11):
            out.update({f"{k}-choice-{'ny' if r % 2 == 0 else 'yn'}-r{r}": choice(k, r % 2 == 0) for k in CHOSEN})
        for r in (1, 2, 3, 4):
            out.update({f"{k}-share-r{r}": share(k) for k in CHOSEN})
    return out
