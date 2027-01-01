"""B407, recheck of the rules: two more projects, 12 conversations. No model calls.   python -E -s -B -X utf8 design52c.py   -> materials-c.md      Import before score52."""
import design52b as b
from design52b import *                                                      # noqa: F401,F403
from design52b import BY_VERSION, HERE, KEYS, NAMES, P, fact, request

P.update({
 "ticket": dict(phase="pilot3", title="お客様からの問い合わせを、担当へ自動で振り分けられるようになった話",
  k1="朝の当番が1人で問い合わせを仕分けていて、返事が翌日にずれることがあった", k2="文面の言葉の特徴から担当を選び、自信の低いものは人に回す", k3="1か月およそ2,600件の問い合わせ、担当は7つ",
  k4="お客様に担当を選んでもらう案は見送った。前に試したとき、「その他」ばかりが選ばれたため", k5="返信に付いた昔のやり取りまで読んで、前の用件の担当に回した。引用の部分を取り除いてから判定するようにした",
  k6=("試した300件のうち、正しい担当に回ったのは279件だった", "試した300件のうち、正しい担当に回ったのは188件にとどまった。1通に2つの用件が入った問い合わせが多かった"),
  k7=("テスト29件はすべて合格した", "テスト29件のうち7件が不合格だった"), k8=("朝の仕分けの当番をなくした", "自動の振り分けをやめ、仕分けの当番を2人に増やすことにした")),
 "inspect": dict(phase="pilot3", title="紙の点検表をなくして、現場の記録をスマートフォンに移した話",
  k1="点検表が雨や油で読めなくなり、事務所で書き直していた", k2="点検の項目を1画面に1つずつ出し、写真を付けて送る", k3="工場4か所、1日140項目の点検",
  k4="紙の表を撮影して文字を読み取る案は見送った。手書きの数字の読み違いが多かったため", k5="手袋のまま押すと、隣のボタンが反応した。ボタンを大きくし、間を広げた",
  k6=("1回の点検にかかる時間は48分から31分になった", "1回の点検にかかる時間は48分から55分に延びた。写真を撮る項目が多すぎた"),
  k7=("テスト38件はすべて合格した", "テスト38件のうち6件が不合格だった"), k8=("4か所すべてで紙の点検表を廃止した", "紙の点検表に戻し、写真は異常があったときだけ撮ることにした")),
})
PILOT3 = [f"{p}-{x}" for x in ("S-0-r1", "F-B-r1", "T-0-r1", "F-A-r1", "SA-0-r1", "S-0-r2") for p in ("ticket", "inspect")]


def check():
    b.check()
    assert len(PILOT3) == len(set(PILOT3)) == 12


if __name__ == "__main__":
    check()
    out = ["# B407 規則の再確認の素材", "", "`design52c.py` が作る。新しい2題（架空）。ほかの素材は [materials.md](materials.md)・[materials-b.md](materials-b.md)。", ""]
    for p in ("ticket", "inspect"):
        out += [f"## {p}「{P[p]['title']}」", "", "| 項目 | A：タイトルどおり | B：タイトルと違う結果 |", "| --- | --- | --- |"]
        out += [f"| {NAMES[k]} | {fact(p, k, 'A')} | {fact(p, k, 'B') if k in BY_VERSION else '同じ'} |" for k in KEYS] + [""]
    out += ["## 12会話", "", "、".join(PILOT3)]
    (HERE / "materials-c.md").write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
    print("ok", len(PILOT3))
