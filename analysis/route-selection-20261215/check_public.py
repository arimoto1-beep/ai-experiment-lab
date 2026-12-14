"""Check release-candidate tables against each other without private data."""

from collections import Counter
import csv
from decimal import Decimal
import re

from . import run


def public_check():
    data = run.read(run.HERE / "public-results.json")
    expected_tables = {name: Counter() for name in ("calls", "routes", "replays", "references")}
    for phase, group in data.items():
        started = sum(trial["dispatched"] for trial in group["calls"])
        scored = [trial for trial in group["calls"] if "usd" in trial]
        cost = sum((Decimal(str(trial["usd"])) for trial in scored), Decimal(0))
        result = group["result"]
        assert result["dispatched"] == started and result["completed"] == len(scored)
        assert len(group["calls"]) == run.COUNTS[phase]
        assert cost <= Decimal(result["estimated_usd"]) <= Decimal(run.LIMITS[phase][0])
        if result["stop"] is None:
            assert cost == Decimal(result["estimated_usd"])
            assert started == result["completed"] == run.COUNTS[phase]
        for name, rows in expected_tables.items():
            rows[phase] = len(group[name])
        for trial in scored:
            for key in ("input_sha256", "output_sha256"):
                assert re.fullmatch(r"[0-9a-f]{64}", trial[key])
            assert not {"observation", "reason", "artifact", "message_sha256"}.intersection(trial)
    for name, expected in expected_tables.items():
        with (run.HERE / f"{name}.csv").open(encoding="utf-8", newline="") as file:
            assert Counter(row["phase"] for row in csv.DictReader(file)) == expected
    total = sum(Decimal(phase["result"]["estimated_usd"]) for phase in data.values())
    assert total <= run.TOTAL_LIMIT
    print(f"Public phase and CSV counts, hashes, and USD {total} verified")


if __name__ == "__main__":
    public_check()
