"""B334 段階0：版ごとの要約（summarize.py の出力）を1表にまとめる。

使い方: python -I compare.py CASES_PY OUT_CSV VERSION=SUMMARY_CSV [VERSION=SUMMARY_CSV ...]
"""

from __future__ import annotations

import csv
import importlib.util
import json
import sys
from pathlib import Path

FIELDS = ("models_sent", "efforts_sent", "thinking", "max_tokens", "attachments", "kw_ultrathink", "kw_ultracode",
          "canary_project", "canary_user", "init_permissionMode", "log_vs_wire", "returncode", "stderr_first_line")


def main() -> None:
    cases_path, out = Path(sys.argv[1]), Path(sys.argv[2])
    spec = importlib.util.spec_from_file_location("cases", cases_path)
    mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    versions = [a.split("=", 1) for a in sys.argv[3:]]
    tables = {v: {r["case"]: r for r in csv.DictReader(Path(p).open(encoding="utf-8"))} for v, p in versions}
    rows = []
    for case in mod.CASES:
        row = {"case": case["name"], "note": case.get("note", ""),
               "args_extra": " ".join(a for a in case["args"] if a not in mod.BASE and a not in ("--", case["args"][-1])),
               "env": json.dumps(case.get("env", {}), ensure_ascii=False, sort_keys=True),
               "files": json.dumps(case.get("files", {}), ensure_ascii=False, sort_keys=True),
               "stdin": "stream-json" if case.get("stdin") else ""}
        for v, _ in versions:
            r = tables[v].get(case["name"], {})
            for f in FIELDS:
                row[f"{f}@{v}"] = r.get(f, "（未実行）")
        rows.append(row)
    with out.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"rows={len(rows)}")


if __name__ == "__main__":
    main()
