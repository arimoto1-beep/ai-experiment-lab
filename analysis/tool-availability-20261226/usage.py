"""#47 (B200): usage of every phase, from data/ only (after export.py).   python -E -s -B -X utf8 usage.py   -> usage-totals.json"""
from decimal import Decimal
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SUBJECT = {"connection check": ("check", "check-follow"), "pilot": ("pilot", "pilot-notice"), "pilot, follow-ups": ("pilot-follow",), "main": ("main",), "main, follow-ups": ("main-follow",)}
EVALUATION = {"design review before the pilot": ("review",), "independent reading of the main trial": ("rate",)}
PRICE = {"claude-haiku-5-5": ("0.10", "0.50"), "claude-opus-5-5": ("4", "20")}


def tally(phases):
    rows = [json.loads(p.read_text(encoding="utf-8")) for ph in phases for p in sorted((HERE / "data" / ph).glob("*.json"))]
    out = {"runs": len(rows), "input": 0, "output": 0, "thinking": 0, "wall_seconds": 0.0, "api_seconds": 0.0, "usd_api_equivalent": Decimal(0), "cli_usd": 0.0}
    for r in rows:
        u, cli = r["usage"], r.get("cli_result") or {}
        a = sum(u.get(k) or 0 for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
        i, o = map(Decimal, PRICE[r["model"]])
        out["input"] += a
        out["output"] += u["output_tokens"]
        out["thinking"] += (u.get("output_tokens_details") or {}).get("thinking_tokens") or 0
        out["wall_seconds"] += r["request_seconds"]
        out["api_seconds"] += (cli.get("duration_api_ms") or 0) / 1000
        out["usd_api_equivalent"] += (a * i + u["output_tokens"] * o) / 1_000_000
        out["cli_usd"] += cli.get("total_cost_usd") or 0
    return {k: round(v, 7) if isinstance(v, float) else v for k, v in out.items()}


def group(parts):
    each = {n: tally(p) for n, p in parts.items()}
    each["total"] = {k: round(sum(x[k] for x in each.values()), 7) for k in next(iter(each.values()))}
    return {n: {**x, "usd_api_equivalent": str(x["usd_api_equivalent"].normalize()), "wall_seconds": round(x["wall_seconds"], 3), "api_seconds": round(x["api_seconds"], 3)} for n, x in each.items()}


if __name__ == "__main__":
    out = {"experiment": "#47 B200", "route": "Claude Code 2.1.302, subscription (no per-call bill)",
           "definitions": {"runs": "one CLI launch, one model request", "thinking": "part of output", "wall_seconds": "sum over launches, container start included; up to six side by side", "usd_api_equivalent": "list prices", "cli_usd": "cost reported by the CLI"},
           "subject (claude-haiku-5-5, high)": group(SUBJECT), "evaluation (claude-opus-5-5, medium)": group(EVALUATION)}
    (HERE / "usage-totals.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: v for k, v in out.items() if k.startswith(("sub", "eva"))}, indent=1))
