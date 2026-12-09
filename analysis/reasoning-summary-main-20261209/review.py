"""Print independent, shuffled scoring sheets from saved local observations."""

import argparse
from importlib import import_module
from pathlib import Path
import random
import sys

from .run import load


capture = import_module("analysis.reasoning-summary-20261209.analyze")


def review(root, kind):
    prefix, seed = {"text": ("R", 269281), "thinking": ("S", 269282)}[kind]
    rows = []
    for path in sorted(root.glob("*-observation.json")):
        record = load(path)
        body = capture.text_for(record, kind)
        if body.strip() and (kind == "thinking" or record["stop_reason"] == "end_turn"):
            rows.append((record["trial"], body))
    random.Random(seed).shuffle(rows)
    return [(f"{prefix}{index:02}", trial, body) for index, (trial, body) in enumerate(rows, 1)]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("private_results", type=Path)
    parser.add_argument("kind", choices=("text", "thinking"))
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    for ref, trial, body in review(args.private_results, args.kind):
        print(f"{ref} {trial[0]} {body!r}")


if __name__ == "__main__":
    main()
