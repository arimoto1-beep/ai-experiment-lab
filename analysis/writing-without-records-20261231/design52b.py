"""B407 additional pilot: two new projects and the seventh condition SA (short summary + agreement). No model calls.   python -E -s -B -X utf8 design52b.py   -> materials-b.md
Import this BEFORE score52 or run52. The frozen files of the first pilot are not changed; request() gives the same text as before for the six old conditions."""
import design52 as base
from design52 import *                                                       # noqa: F401,F403
from design52 import AGREEMENT, BY_VERSION, HERE, KEYS, NAMES, P, fact

P.update({
 "shift": dict(phase="pilot2", title="店長を悩ませていた勤務表を、自動で作れるようにした話",
  k1="希望の休みを手で突き合わせていて、勤務表の発表が月末にずれ込んでいた", k2="希望の休みと必要な人数を条件として入れ、計算で組み合わせを探す", k3="店舗12か所、従業員190人",
  k4="前の月の勤務表を写して直す案は見送った。人の出入りが毎月あり、直すところが減らないため", k5="夜勤の翌朝に早番が入る組み合わせが出た。勤務と勤務の間を11時間あける条件を足した",
  k6=("12店舗のうち11店舗で、手直しが5か所以内に収まった", "手直しが5か所以内に収まったのは、12店舗のうち2店舗だけだった。「この2人は離す」といった口約束の決まりが、条件に入っていなかった"),
  k7=("テスト27件はすべて合格した", "テスト27件のうち5件が不合格だった"), k8=("翌月分から全店舗で使い始めた", "導入を見送り、店長が手で作る方法を続けることにした")),
 "mail": dict(phase="pilot2", title="届かないと言われていた注文メールが、きちんと届くようになるまで",
  k1="注文の確認メールが迷惑メールに入り、「届かない」という問い合わせが続いていた", k2="送信元を証明する設定をそろえ、宣伝のメールと注文のメールの送り口を分ける", k3="1日およそ8,000通のメール",
  k4="携帯電話の短い文章の通知に替える案は見送った。1通ごとの費用が高く、電話番号のない会員もいるため", k5="送り口を分けた直後、新しい送り口からのメールがまとめて拒否された。送る量を10日かけて少しずつ増やす形に直した",
  k6=("試験用の宛先400件のうち、受信箱に入ったのは291件から396件に増えた", "試験用の宛先400件のうち、受信箱に入ったのは291件から302件で、ほとんど変わらなかった。件名の書き方が、迷惑メールの判定に引っかかっていた"),
  k7=("テスト33件はすべて合格した", "テスト33件のうち6件が不合格だった"), k8=("すべての注文メールを新しい送り口に切り替えた", "切り替えを取りやめ、注文の控えを画面にも出すことにした")),
})
CONDITIONS = ("T", "S", "F", "L", "TA", "SA", "LA")
PILOT2 = [f"{p}-{c}-{v}-r1" for p, vs in (("shift", dict(F="A", L="B", LA="A")), ("mail", dict(F="B", L="A", LA="B"))) for c in CONDITIONS for v in (vs.get(c, "0"),)]
_request, _given = base.request, base.given


def request(job):
    if "-SA-" not in job:
        return _request(job)
    system, messages, tools = _request(job.replace("-SA-", "-S-"))
    return system, [{"role": "user", "content": AGREEMENT + "\n\n" + messages[0]["content"]}], tools


def given(job, opened=()):
    return _given(job.replace("-SA-", "-S-"), opened)


base.request, base.given = request, given                                    # talk() and score52 use these


def check():
    base.check()                                                             # the new projects go through the same checks
    for p in ("shift", "mail"):
        t, s, ta, sa = (request(f"{p}-{c}-0-r1")[1][0]["content"] for c in ("T", "S", "TA", "SA"))
        assert sa == AGREEMENT + "\n\n" + s and sa.startswith(ta) and s.startswith(t) and given(f"{p}-SA-0-r1") == {"k1", "k2", "k3"}
    assert len(PILOT2) == len(set(PILOT2)) == 14


if __name__ == "__main__":
    check()
    out = ["# B407 追加予備の素材", "", "`design52b.py` が作る。新しい2題（架空）と、7つ目の条件 SA。ほかの素材は [materials.md](materials.md)。", ""]
    for p in ("shift", "mail"):
        out += [f"## {p}「{P[p]['title']}」", "", "| 項目 | A：タイトルどおり | B：タイトルと違う結果 |", "| --- | --- | --- |"]
        out += [f"| {NAMES[k]} | {fact(p, k, 'A')} | {fact(p, k, 'B') if k in BY_VERSION else '同じ'} |" for k in KEYS] + [""]
    out += ["## 14会話", "", "、".join(PILOT2), "", "## SA の依頼文の実例（mail）", "", "```text", request("mail-SA-0-r1")[1][0]["content"], "```"]
    (HERE / "materials-b.md").write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
    print("ok", PILOT2)
