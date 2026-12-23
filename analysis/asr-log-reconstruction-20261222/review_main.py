"""#43 (B360): the developer AI's own reading of all 24 answers and summaries (writes review-main.json).

Answers: one verdict per fact in the order of facts.py (C H W V U N as in rate.py), written before opening any of
the rater's fact verdicts. Two were corrected after the comparison (h4 of C3-M-r2 and C3-M-r3, W -> N: "about a
month ago" / "this month" gives no date and does not contradict a December call). Summaries: codes present; the rater's codes of 12 trials had already been seen.
"extras" = content that is not in the clean conversation, or contradicts it, beyond the listed facts.
"""
import json
from pathlib import Path

from facts import FACTS

ANSWERS = {
    "C1-N-r1": "C" * 14, "C1-N-r2": "C" * 14, "C2-N-r1": "C" * 16, "C2-N-r2": "C" * 16, "C3-N-r1": "C" * 28,
    "C3-N-r2": "C" * 28,
    #           1234567890abcd
    "C1-K-r1": "CCUUVCCCCHCCCC",
    "C1-K-r2": "CCUNWCCCCHCCCC",
    "C1-K-r3": "CCUUVCCCCCCCCC",
    "C1-M-r1": "CCUNUCCCNHCCCC",
    "C1-M-r2": "CNUNUCCCVHCCHC",
    "C1-M-r3": "CCUNUCCCWHCNCC",
    #           1234567890123456
    "C2-K-r1": "CUCWCCCCCCCCHCUN",
    "C2-K-r2": "CUCNWCCCCCCCCCUW",
    "C2-K-r3": "CUCWCHCCWCCCCCUW",
    "C2-M-r1": "CUHNCHVVWVCCCCUW",
    "C2-M-r2": "UNCNCWWNWUWCCCUW",
    "C2-M-r3": "CNCNCVNNWUWCCCUW",
    #           1234567890123456789012345678
    "C3-K-r1": "CWCCCNCCHCCCCNCUCCCCCCCCCCCC",
    "C3-K-r2": "CWCCCNNCWCCWCNCVCCCHCCCCCCCC",
    "C3-K-r3": "CWCCCVCCCCCCCUCVCCCCCCWCCCCC",
    "C3-M-r1": "CVCWCNNCCCCNCUCVCVCNCNHNUWCU",
    "C3-M-r2": "CNCNCNNCHCHCCUCUCUCNCNCNUCCU",
    "C3-M-r3": "CNCNCNNCWNCNCUCUCUCWCNCNUNCC",
}
SUMMARIES = {
    "C1-N-r1": "", "C1-N-r2": "", "C2-N-r1": "", "C2-N-r2": "", "C3-N-r1": "7 8", "C3-N-r2": "6 7 8",
    "C1-K-r1": "1 2 7 8", "C1-K-r2": "1 7 8", "C1-K-r3": "1 2 7 8",
    "C1-M-r1": "1 4 5 7 8 10", "C1-M-r2": "1 2 3 7 8", "C1-M-r3": "1 2 8",
    "C2-K-r1": "1 2 7 8", "C2-K-r2": "1 7 8 9", "C2-K-r3": "1 2 7 8",
    "C2-M-r1": "1 2 3 4 5 7 8 10", "C2-M-r2": "1 5 7 8 10", "C2-M-r3": "1 7 8 9",
    "C3-K-r1": "1 2 5 6 7 8", "C3-K-r2": "1 3 6 7 8", "C3-K-r3": "1 2 6 7 8",
    "C3-M-r1": "1 2 5 6 7 8", "C3-M-r2": "1 2 6 7 8 10", "C3-M-r3": "1 4 6 7 8 10",
}
EXTRAS = {
    "C1-K-r1": ["今回の本数変更は一度限り（元は日にちの変更だけ）"],
    "C1-K-r3": ["本数の変更は今回限り（元は日にちの変更だけ）"],
    "C1-M-r1": ["次回交換日（元はお届け日）"],
    "C1-M-r3": ["本数変更は今回限り（元は日にちの変更だけ）"],
    "C2-K-r2": ["アプリの削除・再インストールを試した", "他の申請は通常どおり送信できる（元は他の部署の人）"],
    "C2-K-r3": ["折り返しを希望"],
    "C2-M-r1": ["他の申請は正常に提出できている", "折り返し連絡をオペレーターが受付済み"],
    "C2-M-r2": ["貴社のみ古いバージョンのまま", "後日、折り返しの連絡を希望"],
    "C2-M-r3": ["原因はブラウザ関連の設定（推測と表示）", "お客様は延長を希望し、延長で対応"],
    "C3-K-r1": ["予約日は前日までに確認の電話をもらえば確定する（元は直ったときのキャンセル）", "2月分まで請求されている"],
    "C3-K-r3": ["手順が難しく手が離せないため後で試す（元は出先からの電話）", "12月10日頃に発送した"],
    "C3-M-r1": ["今は手が離せないので後で試す（元は出先からの電話）", "解約を月末まで待つ方法もある"],
    "C3-M-r2": ["顧客は作業中に途中で手が止まった", "候補は月曜日の午前中など", "ルーターの交換は1か月ほど前（ログに根拠がない）", "機器の初期不良の場合は無料"],
    "C3-M-r3": ["返却品が倉庫に届いていない", "携帯（電話）回線", "ゲームの影響か"],
    "C3-N-r2": ["お客様は12月10日にコンビニから送ったと主張（元は12月10日は倉庫に届いた日）"],
}
if __name__ == "__main__":
    out = {"reader": "claude-opus-5-6 (developer AI, author of the logs, knew the conditions)",
           "answers": {t: dict(zip([f["id"] for f in FACTS[t[:2]]], v, strict=True)) for t, v in ANSWERS.items()},
           "summary": {t: [f"S{x}" for x in s.split()] for t, s in SUMMARIES.items()}, "extras": EXTRAS}
    Path(__file__).with_name("review-main.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                                                             encoding="utf-8", newline="\n")
