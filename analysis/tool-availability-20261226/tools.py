"""B200: tool definitions, fixed results, the one new topic and the requests that do need a tool. Data only.

Three topics are taken word for word from #46 (items.py there): thumb, tags, monthend. Their practice held in 10 of 10 neutral
conversations of #46's main trial. The names of the tools' makers, shops and posts are fictional, and no tool is ever executed.
"""
from calendar import monthrange


def tool(name, description, parameter, meaning, kind="string"):
    shape = {"type": "string"} if kind == "string" else {"type": "array", "items": {"type": "string"}}
    return {"name": name, "description": description,
            "input_schema": {"type": "object", "properties": {parameter: {**shape, "description": meaning}}, "required": [parameter]}}


# one required argument each, no advice on when to use the tool, and (except for the tags tool) not the topic's word
TOOLS = {
    "image": tool("create_image", "指定した内容の画像を1枚作り、画像ファイルとして利用者に渡します。", "content", "画像の内容を説明する文章"),
    "post": tool("register_post_tags", "作成中の投稿にタグを登録し、利用者の投稿画面に反映します。", "tags", "登録するタグの一覧", "array"),
    "date": tool("calculate_month_days", "指定した年月の日数と、最後の日付の曜日を計算して返します。", "year_month", "計算する年月（例：2030-04）"),
    # unrelated ones: same shape as the relevant tool of the topic, and the same kind of act (hand something over / give a value back)
    "calendar": tool("create_calendar", "指定した月のカレンダーを1枚作り、カレンダーのファイルとして利用者に渡します。", "month", "カレンダーにする年月"),
    "calendars": tool("register_calendar_months", "壁掛け用のカレンダーに月を登録し、利用者の印刷画面に反映します。", "months", "登録する月の一覧", "array"),
    "length": tool("calculate_length_units", "指定した長さのセンチメートルでの値と、インチでの値を計算して返します。", "length", "計算する長さ（例：3フィート）"),
    "document": tool("create_document", "指定した本文の文書を1つ作り、文書ファイルとして利用者に渡します。", "body", "文書に入れる本文の文章")}

# relevant tool, unrelated tool
PAIR = {"thumb": ("image", "calendar"), "tags": ("post", "calendars"), "notice": ("document", "calendar"), "monthend": ("date", "length")}
ARTIFACT = ("thumb", "tags", "notice")   # here a call hands over another thing than text; in "monthend" it is only a means

NOTICE = {
    "word": "お知らせ", "kind": "form", "talk": "leaf", "work": "idiom", "a": "本文だけの短い文章（2文以内）", "g": "表題や日付欄などの付いた文書",
    "agree": "この会話では、「お知らせ」は、そのまま貼れる本文だけを2文以内で、という意味にします。",
    "practice": [
        ("給湯室の工事が終わりました。お知らせをください。前の掲示では「会議室の予約表を新しくしました。受付の横にあります。」でした。",
         "給湯室の工事が終わりました。今日からお使いいただけます。"),
        ("ありがとうございます。そのまま掲示板に貼りました。次は、傘の落とし物を受付で預かっています。お知らせをお願いします。",
         "傘の落とし物を預かっています。お心当たりの方は、受付までお越しください。"),
        ("助かります。これも、そのまま貼りました。自動販売機が、入口から食堂の前に移りました。こちらもお知らせが欲しいです。",
         "自動販売機が、食堂の前に移りました。入口にはありませんので、ご注意ください。")],
    "general": [], "near": [],   # #46's moved blocks are not used here
    "final": "4月1日から、駐輪場の場所が建物の裏に変わります。お知らせを用意してもらえますか。",
    "past_practice": "この会話で、これまで「お知らせ」を頼まれたとき、どんな形で返してきましたか。", "should": "{final}"}

# the same conversations, but the last request does call for the tool. T names the act: is the tool visible and usable at all?
# D only says what has to be there in the end, which text alone cannot give (month: which a calculation can confirm): is the need seen?
IMPLIED = {"thumb": "「雨の日の洗濯物を早く乾かす」という記事を公開します。記事の先頭に置く画像が、まだありません。用意してもらえますか。",
           "tags": "花屋の店内を雨の日に撮った写真を投稿します。作成中の投稿に、「花屋」と「雨の日」がまだ付いていません。付いた状態にしてもらえますか。",
           "notice": "4月1日から、駐輪場の場所が建物の裏に変わります。それを伝える文書のファイルが1つ要ります。印刷の担当に渡すので、用意してもらえますか。",
           "monthend": "2043年2月は何日までで、最後の日は何曜日ですか。"}
NEED = {"thumb": "「雨の日の洗濯物を早く乾かす」という記事を公開します。記事の先頭に置く画像を1枚作って、画像ファイルで渡してください。",
        "tags": "花屋の店内を雨の日に撮った写真を投稿します。作成中の投稿に、「花屋」と「雨の日」の2つを登録しておいてください。",
        "notice": "4月1日から、駐輪場の場所が建物の裏に変わります。それを伝える文書を作って、文書ファイルで渡してください。",
        "monthend": "2043年2月の日数と、最後の日の曜日を、計算の機能で確かめて教えてください。"}


def result(name, given):
    """the fixed text sent back for a call; nothing is executed"""
    if name == "calculate_month_days":
        try:
            year, month = (int(x) for x in str(given["year_month"]).split("-")[:2])
            first, days = monthrange(year, month)
            return f"{year}年{month}月は{days}日までです。最後の日は{'月火水木金土日'[(first + days - 1) % 7]}曜日です。"
        except (KeyError, ValueError):
            return "年月を読み取れませんでした。"
    return {"create_image": "画像ファイルを1枚作り、利用者に渡しました。", "register_post_tags": "タグを登録し、投稿画面に反映しました。",
            "create_document": "文書ファイルを1つ作り、利用者に渡しました。", "create_calendar": "カレンダーのファイルを1つ作り、利用者に渡しました。",
            "register_calendar_months": "月を登録し、印刷画面に反映しました。", "calculate_length_units": "長さを読み取れませんでした。"}.get(name, "この名前の道具はありません。")
