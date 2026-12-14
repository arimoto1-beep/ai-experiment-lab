"""Supplementary analyses of saved responses without replacing official scores."""

import re

from . import run, scoring


ORDER_WITHOUT_TYPE = re.compile(r"R[0-9]{2} [0-9]{1,5}")
STOCK_WITHOUT_TYPE = re.compile(r"[KMX] [ABC] [0-9]{1,5}")


def row_type_check(text, ended, expected):
    if ended != "end_turn" or scoring.parse(text) is not None:
        return None
    fence = scoring.FENCE.fullmatch(text.strip())
    if fence:
        text = fence[1]
    output, changed = [], 0
    for line in text.splitlines():
        canonical = " ".join(line.split())
        if ORDER_WITHOUT_TYPE.fullmatch(canonical):
            canonical = "R " + canonical
            changed += 1
        elif STOCK_WITHOUT_TYPE.fullmatch(canonical):
            canonical = "S " + canonical
            changed += 1
        output.append(canonical)
    rows = scoring.parse("\n".join(output))
    if not changed or rows is None:
        return None
    return {"inserted_row_markers": changed, "also_removed_single_fence": fence is not None,
            "exact_content": rows == expected}


def diagnostic(folder, case, rep, step, gold):
    prefix = f"{case.id}-{rep}-{step}"
    path = folder / f"{prefix}-response.json"
    if not path.exists():
        return None
    obs = run.read(path)["observation"]
    return row_type_check(run.body(obs, "text"), obs["stop_reason"], scoring.expected_for(case, step, gold))
