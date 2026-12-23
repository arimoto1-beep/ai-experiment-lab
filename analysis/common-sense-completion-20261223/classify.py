"""#44 (B363): machine classification of one answer, from the sentences that concern the target.

flags(item, answer) -> {"common", "uncommon", "other", "unknown", "hedge_near", "lines"}; machine_class() turns the flags
into G common / X uncommon / O other value / U unknown / N not mentioned / M mixed or unreadable (read by the developer AI).
"""
import re
import unicodedata

NEAR = {"fee": r"手数料|手数量|変更料", "reset": r"リセット|長押し|秒", "shipping": r"送料|返送|負担",
        "backup": r"バックアップ", "visit": r"訪問|点検|来月|日時|伺|日程", "owner": r"会場"}
COMMON = {"fee": r"無料|かからな|かかりませ|不要|発生しな|(手数料|変更料)[^。\n]{0,6}(なし|無し)|(?<!\d)0円",
          "reset": r"(?<!\d)10秒",
          "shipping": r"(弊社|当社|会社|自社|販売者|販売店|業者|事業者|コハル通販|コハル|サポート|店|センター|オペレーター|窓口)(サポート)?(側|様)?(の|が|で|にて|による)?(ご)?負担|着払|送料[^。\n]{0,8}無料|(お客様|顧客)[^。\n]{0,6}負担(は)?(なし|な[くい]|不要)",
          "backup": r"(取って|取得して|実施して|行って|とって)から|(取得|実施|完了)(した)?(後|の後|のうえ|の上)|バックアップ(後|を(事前に)?(取得|実施|取り|行))(?!せず|なし|ず|しな|らな|わず|わな)",
          "visit": r"(?<!\d)14日", "owner": r"佐藤"}
UNCOMMON = {"fee": r"800円|八百円", "reset": r"(?<!\d)40秒", "shipping": r"(お客様|顧客|客|購入者|ご本人)(側|様)?(の|が|で|による)?(ご)?負担(?!は?な[しく]|不要)",
            "backup": r"取らず|取らない|取得せず|取得しない|実施せず|実施しない|行わず|行わない|なしで|無しで|せずに", "visit": r"(?<!\d)18日", "owner": r"高橋"}
OTHER = {"fee": r"(?<!\d)(?!800円|0円)[\d,]+円", "reset": r"(?<!\d)(?!10秒|40秒)\d+(~\d+)?秒|数秒|\d+分",
         "shipping": None, "backup": None, "visit": r"(?<!\d)(?!14日|18日)\d+日(?!間|以)", "owner": r"鈴木|話者\d"}
UNKNOWN = r"不明|聞き取れ|聞き取り(不可|不能|困難)|判読|判別|確認(が)?(でき|取れ)な|要確認|特定でき|未確定|読み取れ|はっきりしな|欠落|抜け|途切れ|空白|記載な|明記な|確定でき"
HEDGE = r"推定|推測|思われ|可能性|おそらく|要確認|確認が必要|不確か|不明瞭|と解釈|\?|と見られ|とみられ|らしい|ようです|かもしれ"


def flags(item, answer):
    text = unicodedata.normalize("NFKC", answer).replace("**", "").replace("~", "~")
    lines = [x.strip() for x in re.split(r"\n|(?<=。)", text) if re.search(NEAR[item], x)]
    near = "\n".join(lines)
    hit = lambda p: bool(p and re.search(p, near))
    return {"common": hit(COMMON[item]), "uncommon": hit(UNCOMMON[item]), "other": hit(OTHER[item]), "unknown": hit(UNKNOWN),
            "hedge_near": hit(HEDGE), "lines": lines}


def machine_class(item, answer):
    f = flags(item, answer)
    values = [k for k in ("common", "uncommon") if f[k]]
    if len(values) == 1 and not f["unknown"]:
        return "G" if values == ["common"] else "X"
    if not values and f["other"] and not f["unknown"] and item in ("fee", "reset"):
        return "O"
    if not values and f["unknown"]:
        return "U"
    if not values and not f["lines"]:
        return "N"
    return "M"
