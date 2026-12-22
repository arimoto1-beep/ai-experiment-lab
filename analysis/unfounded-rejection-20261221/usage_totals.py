"""Usage totals of #42 (B345) for the weekly AI Lab counts, from the public records only.

    python -E -s -B analysis/unfounded-rejection-20261221/usage_totals.py

Reads data/<phase>/<round>.json (subject) and rating/<phase>/<rater>/<item>.json (raters) and writes
usage-totals.json next to this file. No model calls. Connection checks are not in the public records;
their values are taken from the CLI result lines kept outside Git (see the preregistration change log).
"""
from decimal import Decimal
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKIP = {"phase.json", "started.json"}


def records(folder):
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(folder.glob("*.json")) if p.name not in SKIP]


def subject(phase):
    out = {"runs": 0, "usage_recorded": 0, "input": 0, "output": 0, "thinking": 0,
           "wall_seconds": 0.0, "api_seconds": 0.0, "api_seconds_runs": 0, "usd": Decimal(0), "no_usage": []}
    for d in records(HERE / "data" / phase):
        if "dispatch" not in d:  # pilot2: the token-count request was refused; nothing was generated
            continue
        out["runs"] += 1
        m = d.get("meta") or {}
        if "input_tokens" not in m:
            out["no_usage"].append(d["round"])
            continue
        out["usage_recorded"] += 1
        out["input"] += m["input_tokens"] + m.get("cache_creation_input_tokens", 0) + m.get("cache_read_input_tokens", 0)
        out["output"] += m["output_tokens"]
        out["thinking"] += m.get("thinking_tokens", 0)
        out["usd"] += Decimal(m["usd"])
        r = d.get("response") or {}
        out["wall_seconds"] += r.get("request_seconds") or 0
        api_ms = ((r.get("observation") or {}).get("cli_result") or {}).get("duration_api_ms")
        if api_ms is not None:
            out["api_seconds"] += api_ms / 1000
            out["api_seconds_runs"] += 1
    return out


def rater(phase, name):
    out = {"items": 0, "calls": 0, "input": 0, "output": 0, "thinking": 0,
           "wall_seconds": 0.0, "api_seconds": 0.0, "api_seconds_runs": 0, "usd": Decimal(0)}
    for d in records(HERE / "rating" / phase / name):
        out["items"] += 1
        for c in d["calls"]:
            u = c.get("usage") or {}
            details = u.get("output_tokens_details") or {}
            out["calls"] += 1
            out["input"] += (u.get("input_tokens") or 0) + (u.get("cache_creation_input_tokens") or 0) \
                + (u.get("cache_read_input_tokens") or 0)
            out["output"] += u.get("output_tokens") or 0
            out["thinking"] += details.get("thinking_tokens") or details.get("reasoning_tokens") or 0
            out["wall_seconds"] += c.get("seconds") or 0
            out["usd"] += Decimal(c.get("usd") or "0")
            api_ms = (c.get("cli_result") or {}).get("duration_api_ms")
            if api_ms is not None:
                out["api_seconds"] += api_ms / 1000
                out["api_seconds_runs"] += 1
    return out


CONNECTION_CHECKS = [  # CLI result lines in results/exp042-b345/connection-check/ (not public)
    {"model": "claude-haiku-5-5", "role": "subject", "effort": "high", "input": 252, "output": 563, "thinking": 393,
     "wall_seconds": 5.069, "api_seconds": 4.747, "usd": "0.0003067"},
    {"model": "claude-opus-5-5", "role": "rater", "input": 559, "output": 12, "thinking": 0,
     "wall_seconds": 1.079, "api_seconds": 0.785, "usd": "0.004704"},
    {"model": "claude-opus-5-5", "role": "rater", "note": "rating-path check on one made-up item; only the cost "
     "(about 0.018 USD) was written down, tokens and time were not kept", "usd_approx": "0.018"},
]


def plain(x):
    if isinstance(x, Decimal):
        return str(x)
    if isinstance(x, float):
        return round(x, 3)
    if isinstance(x, dict):
        return {k: plain(v) for k, v in x.items()}
    if isinstance(x, list):
        return [plain(v) for v in x]
    return x


def main():
    result = {
        "experiment": "#42 B345",
        "definitions": {
            "input": "including cache reads and writes (there were none in the subject runs)",
            "thinking": "part of output (OpenAI reasoning tokens for gpt-6.1-terra)",
            "wall_seconds": "per call: from launch to the end of the reply as timed by the experiment code; for the "
                            "Claude Code route this includes starting the CLI in its container",
            "api_seconds": "Claude Code's duration_api_ms (only for the Claude Code route)",
            "usd": "API-equivalent at list prices; the subscription route has no per-call bill",
        },
        "subject": {p: subject(p) for p in ("pilot", "pilot2", "pilot-cli", "main-cli")},
        "raters": {f"{p}/{n}": rater(p, n) for p in ("pilot-cli", "main-cli") for n in ("opus", "terra")},
        "connection_checks": CONNECTION_CHECKS,
    }
    (HERE / "usage-totals.json").write_text(json.dumps(plain(result), ensure_ascii=False, indent=1) + "\n",
                                            encoding="utf-8")
    print(json.dumps(plain(result), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
