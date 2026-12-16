"""Verify public tables are internally consistent and contain no texts, keys or local paths."""

import csv
from decimal import Decimal
import json
import re

from . import fixtures, run

FORBIDDEN = re.compile(r"sk-ant-|[A-Za-z]:\\\\Users|/Users/|msg_[0-9A-Za-z]{8,}|BEGIN [A-Z ]*KEY")


def main():
    data = json.loads((run.HERE / "public-results.json").read_text(encoding="utf-8"))
    with (run.HERE / "calls.csv").open(encoding="utf-8") as file:
        calls = list(csv.DictReader(file))
    with (run.HERE / "jobs.csv").open(encoding="utf-8") as file:
        jobs = list(csv.DictReader(file))
    for phase, record in data.items():
        summary = record["summary"]
        mine = [row for row in calls if row["phase"] == phase]
        planned = len(list(fixtures.schedule(phase)))
        assert summary["jobs"] == planned == len([j for j in jobs if j["phase"] == phase]), phase
        assert summary["calls"] == len(mine), phase
        assert Decimal(summary["usd"]) == sum(Decimal(row["usd"]) for row in mine), phase
        assert summary["usd"] == record["phase_record"]["estimated_usd"], phase
        assert summary["request_cap_values"] == [16384] and {row["request_max_tokens"] for row in mine} == {"16384"}
        for method, row in summary["methods"].items():
            assert row["jobs"] == sum(1 for j in jobs if j["phase"] == phase and j["method"] == method)
    for name in ("calls.csv", "jobs.csv", "public-results.json", "report.md", "article-tables.md"):
        path = run.HERE / name
        if path.exists():
            assert not FORBIDDEN.search(path.read_text(encoding="utf-8")), name
    print("public tables verified:", {p: (d["summary"]["jobs"], d["summary"]["calls"], d["summary"]["usd"])
                                      for p, d in data.items()})


if __name__ == "__main__":
    main()
