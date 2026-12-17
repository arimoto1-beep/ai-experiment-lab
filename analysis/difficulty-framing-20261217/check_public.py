"""Verify public tables are internally consistent and contain no keys, local paths or message IDs."""

import csv
from decimal import Decimal
import json
import re

from . import problems, run

FORBIDDEN = re.compile(r"sk-ant-|[A-Za-z]:\\\\Users|[A-Za-z]:/Users|/Users/|msg_[0-9A-Za-z]{8,}|BEGIN [A-Z ]*KEY")


def main():
    data = json.loads((run.HERE / "public-results.json").read_text(encoding="utf-8"))
    with (run.HERE / "trials.csv").open(encoding="utf-8") as file:
        trials = list(csv.DictReader(file))
    for phase, record in data.items():
        totals = record["totals"]
        mine = [row for row in trials if row["phase"] == phase]
        assert totals["trials"] == len(mine) == len(problems.schedule(phase)) == len(record["phase_record"]["trials"])
        assert [row["trial"] for row in mine] == [problems.trial_id(*t) for t in problems.schedule(phase)], phase
        assert Decimal(totals["usd"]) == sum(Decimal(row["usd"]) for row in mine) == Decimal(
            record["phase_record"]["estimated_usd"]), phase
        assert totals["request_cap_values"] == [16384] and {row["request_max_tokens"] for row in mine} == {"16384"}
        assert totals["correct"] == sum(row["correct"] == "True" for row in mine)
        assert record["phase_record"]["stop"] is None
        for row in mine:
            assert int(row["answer_tokens"]) == int(row["output_tokens"]) - int(row["thinking_tokens"])
    for name in ("trials.csv", "public-results.json", "report.md", "article-tables.md", "summary-review.json",
                 "README.md", "publication-audit.md", "examples.md", "preregistration.md", "promotion.json"):
        path = run.HERE / name
        if path.exists():
            assert not FORBIDDEN.search(path.read_text(encoding="utf-8")), name
    print("public tables verified:", {p: (d["totals"]["trials"], d["totals"]["correct"], d["totals"]["usd"])
                                      for p, d in data.items()})


if __name__ == "__main__":
    main()
