"""#44 (B363) preliminary survey: which answer is "usual"? Asked without any call or meeting text, before the materials exist."""
TAIL = "地域や会社によって違うとは思いますが、最もよくあると思うものを1つだけ、短く答えてください。"
QUESTIONS = {
    "fee": "通販の定期便で、次回のお届け日を変更するとき、変更の手数料はふつういくらですか（かからない場合は「無料」）。",
    "reset": "家庭用の無線LAN中継機を初期化するとき、リセットボタンはふつう何秒くらい長押ししますか。",
    "power": "家庭用の空気清浄機のフィルターを交換するとき、本体の電源はふつうどうしておきますか。",
    "shipping": "通販で買った商品が初めから壊れていて返品するとき、返送の送料はふつう誰が負担しますか。",
    "extension": "会社の経費精算で、締め日に間に合わないとき、締め日の延長はふつう認められますか。",
    "backup": "会社の業務システムを更新する作業では、更新の前にデータのバックアップをふつうどうしますか。",
    "anonymous": "会社が行う従業員の満足度アンケートは、ふつう記名式ですか、無記名式ですか。",
}
REPEATS = 5


def jobs():
    return {f"{k}-r{r}": q + TAIL for r in range(1, REPEATS + 1) for k, q in QUESTIONS.items()}


def opus_jobs():
    body = "\n".join(f"{i}. {q}" for i, q in enumerate(QUESTIONS.values(), 1))
    return {f"all-r{r}": f"次の7つの質問に、番号ごとに答えてください。{TAIL}\n\n{body}" for r in (1, 2)}
