"""Replay private scoring, handoff integrity and expenditure without network."""

from decimal import Decimal

from ai_lab import personal_api as api

from . import run, scoring, tasks, transport


def verify_phase(phase):
    manifest, plans, gold = run.verified(phase)
    private = run.PRIVATE / phase
    start = run.read(private / "started.json")
    result = run.read(private / "phase.json")
    assert start["freeze_sha256"] == run.digest(manifest)
    total, scored, dispatched = Decimal("0"), 0, 0
    for case, rep, jobs in plans:
        for job in jobs:
            upstream = ()
            for step in job:
                prefix = private / f"{case.id}-{rep}-{step}"

                def get(name):
                    path = prefix.with_name(f"{prefix.name}-{name}.json")
                    return run.read(path) if path.exists() else None

                data, sent, response, score = (get(name) for name in ("input", "dispatch", "response", "score"))
                if data:
                    expected = [{"role": "user", "content": tasks.prompt(case, step, upstream)}]
                    assert data == expected, prefix.name
                if sent:
                    dispatched += 1
                    assert sent["messages_sha256"] == run.digest(data)
                    assert Decimal(sent["reserve_usd"]) == transport.RESERVATION
                if not score:
                    continue
                scored += 1
                obs = response["observation"]
                assert obs["model"] == transport.MODEL and obs["tool_blocks"] == 0
                raw = run.body(obs, "text")
                if step in ("judge", "plan"):
                    calculated = scoring.choice(raw, obs["stop_reason"])
                else:
                    expected = scoring.expected_for(case, step, gold[case.id])
                    calculated = scoring.evaluate(case, step, raw, obs["stop_reason"], expected)
                    del calculated["gate_ns"]
                recorded = {key: value for key, value in score["score"].items() if key != "gate_ns"}
                assert calculated == recorded, prefix.name
                if step.startswith("child"):
                    upstream += (raw or "[提出本文なし]",)
                usage = obs["usage"]
                expected_price = api.token_cost("anthropic", transport.MODEL,
                                                usage["input_tokens"], usage["output_tokens"])
                assert expected_price == Decimal(score["cost_usd"]), prefix.name
                total += expected_price
    assert scored == result["completed"] and dispatched == result["dispatched"]
    assert total <= Decimal(result["estimated_usd"]) <= Decimal(manifest["caps"]["dollars"])
    if not result["stop"]:
        assert scored == dispatched == manifest["caps"]["calls"]
        assert total == Decimal(result["estimated_usd"])
    return total


if __name__ == "__main__":
    amounts = {phase: verify_phase(phase) for phase in run.COUNTS if (run.PRIVATE / phase / "phase.json").exists()}
    assert sum(amounts.values()) <= run.TOTAL_LIMIT
    for phase, amount in amounts.items():
        print(f"{phase}: provenance, scoring, spend verified ({amount} USD)")
