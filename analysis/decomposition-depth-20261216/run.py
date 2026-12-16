"""Pre-register, verify and execute B208 phases: direct, one-shot and recursive decomposition."""

import argparse
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import platform
import time

from ai_lab import personal_api as api
from ai_lab.windows_credentials import CredentialError

from . import fixtures, grading, transport

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PRIVATE = ROOT / "results/exp036-b208"
CAPS = {"pilot": {"usd": "0.30", "seconds": 3600, "calls": 50},
        "main": {"usd": "0.90", "seconds": 10800, "calls": 150}}
TOTAL_USD = Decimal("1.20")
JOB_SECONDS = 900
JST = timezone(timedelta(hours=9))
NO_TEXT = "[提出本文なし]"
BAD_SPLIT = "[提出なし: 分割が実行できない]"


def time_jst():
    return datetime.now(JST).isoformat(timespec="milliseconds")


def canonical(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def digest(data):
    return sha256(canonical(data)).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)
        file.write("\n")


def body(obs, kind):
    return "\n".join(block["content"] for block in obs["content"] if block["type"] == kind)


def frozen(phase):
    return HERE / f"freeze-{phase}.json"


def scope_json(scope):
    return {"desks": list(scope.desks), "items": list(scope.items), "stage": scope.stage}


def bundle(phase):
    plans = list(fixtures.schedule(phase))
    files = [HERE / name for name in ("fixtures.py", "grading.py", "transport.py", "run.py", "test_offline.py",
                                     "preregistration.md", "promote.py")]
    files += [ROOT / "analysis/route-selection-20261215" / name for name in ("tasks.py", "scoring.py")]
    files += [ROOT / "ai_lab" / name for name in ("personal_api.py", "api_summary_probe.py")]
    cases = {case.id: case for case, _, _ in plans}
    caps = CAPS[phase]
    if Decimal(caps["usd"]) < transport.RESERVATION * 2:
        raise ValueError("cap_below_reservation")
    return {
        "phase": phase, "model": transport.MODEL, "effort": "high", "api_version": api.ANTHROPIC_VERSION,
        "thinking": "adaptive/summarized", "output_cap": transport.CAP, "job_calls": fixtures.JOB_CALLS,
        "job_seconds": JOB_SECONDS, "caps": caps, "total_usd": str(TOTAL_USD),
        "request_seconds": api.REQUEST_TIMEOUT, "input_reserved": api.RESERVED_INPUT,
        "input_preflight": api.MAX_INPUT_ESTIMATE, "prompt_bytes": api.MAX_PROMPT_BYTES,
        "files_sha256": {p.relative_to(ROOT).as_posix(): sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
                         for p in files},
        "cases": {cid: {"layout": case.layout, "fixture_sha256": digest(asdict(case)),
                        "reference_sha256": digest(grading.gold(case)),
                        "direct_prompt_sha256": digest(fixtures.direct_prompt(case)),
                        "plan_prompt_sha256": {m: digest(fixtures.plan_prompt(case, m))
                                               for m in ("oneshot", "recursive")}}
                  for cid, case in cases.items()},
        "order": [[case.id, rep, method] for case, rep, method in plans],
    }


def verified(phase):
    manifest = bundle(phase)
    if digest(manifest) != digest(read(frozen(phase))["manifest"]):
        raise ValueError("freeze_mismatch")
    return manifest


class JobStop(Exception):
    pass


class Job:
    """Runs one job sequentially and records every call; the model never sees grading data."""

    def __init__(self, folder, case, rep, method, budget, complete, answer):
        self.folder, self.case, self.rep, self.method = folder, case, rep, method
        self.budget, self.complete, self.answer = budget, complete, answer
        self.calls, self.started = [], time.monotonic()

    def send(self, name, prompt, role, scope=None, depth=None):
        if len(self.calls) >= fixtures.JOB_CALLS:
            raise JobStop("job_call_limit")
        if time.monotonic() - self.started > JOB_SECONDS:
            raise JobStop("job_time_limit")
        messages = [{"role": "user", "content": prompt}]
        write(self.folder / f"{name}-input.json", messages)

        def dispatch(estimate, reserve, sent_cap):
            write(self.folder / f"{name}-dispatch.json", {
                "sent_jst": time_jst(), "messages_sha256": digest(messages), "count_tokens": estimate,
                "reserve_usd": str(reserve), "request_max_tokens": sent_cap})

        def received(observation, seconds):
            write(self.folder / f"{name}-response.json", {"received_jst": time_jst(), "request_seconds": seconds,
                                                          "observation": observation})

        try:
            obs, cost = self.complete(self.budget, messages, dispatch, received)
        except transport.JobInputLimit as error:
            raise JobStop(str(error)) from error
        text, stop = body(obs, "text"), obs["stop_reason"]
        record = {"name": name, "role": role, "depth": depth, "stop": stop, "usd": str(cost),
                  "scope": scope_json(scope) if scope else None}
        self.calls.append(record)
        return text, stop, record

    def grade(self, record, text, stop, scope):
        record["score"] = grading.evaluate(self.case, scope, text, stop, self.answer)

    def run(self):
        result = {"case": self.case.id, "repeat": self.rep, "method": self.method, "status": "completed",
                  "plan": None, "nodes": [], "final": None}
        try:
            if self.method == "direct":
                text, stop, record = self.send("direct", fixtures.direct_prompt(self.case), "direct", fixtures.ROOT, 0)
                record["score"] = grading.final(self.case, text, stop, self.answer)
                result["final"] = {"name": "direct", "score": record["score"]}
            else:
                self.decompose(result)
        except JobStop as stop:
            result["status"] = str(stop)
        except BaseException as error:
            result["status"] = f"phase_stop:{type(error).__name__}"
            self.finish(result)
            raise
        return self.finish(result)

    def finish(self, result):
        result["calls"] = self.calls
        result["seconds"] = time.monotonic() - self.started
        result["usd"] = str(sum(Decimal(call["usd"]) for call in self.calls))
        for call in self.calls:
            write(self.folder / f"{call['name']}-score.json", call)
        write(self.folder / "job.json", result)
        return result

    def decompose(self, result):
        oneshot = self.method == "oneshot"
        text, stop, record = self.send("plan", fixtures.plan_prompt(self.case, self.method), "plan", fixtures.ROOT, 0)
        entries, issues, other = fixtures.parse_plan(text, fixtures.ROOT, 2, 4 if oneshot else 3)
        if stop != "end_turn":
            issues = sorted(set(issues) | {"plan_not_completed"})
        record["plan"] = {"entries": [{"id": e["id"], "scope": scope_json(e["scope"]), "needs": list(e["needs"])}
                                      for e in entries], "issues": issues, "other_lines": other}
        result["plan"] = record["plan"]
        if issues:
            result["status"] = "plan_invalid"
            return
        outputs, declared, children = {}, {}, []
        for index, entry in enumerate(entries):
            ident, scope = entry["id"], entry["scope"]
            received = [(need, outputs[need]) for need in entry["needs"]]
            provided = set().union(*(fixtures.stock_keys(self.case, declared[need]) for need in entry["needs"]))
            declared[ident] = scope
            node = {"id": ident, "scope": scope_json(scope), "needs": list(entry["needs"]), "depth": 1,
                    "provided": sorted(provided), "call": f"c-{ident}", "children": []}
            result["nodes"].append(node)
            if oneshot:
                out, stop, record = self.send(node["call"], fixtures.leaf_prompt(self.case, scope, received),
                                              "leaf", scope, 1)
                self.grade(record, out, stop, scope)
                node["kind"] = "leaf"
            else:
                remaining_siblings = len(entries) - index - 1
                allowed = fixtures.JOB_CALLS - (len(self.calls) + 1) - remaining_siblings - 1
                node["allowed"] = allowed
                out, stop, record = self.send(node["call"], fixtures.node_prompt(self.case, scope, received, allowed),
                                              "node", scope, 1)
                if fixtures.is_split(out):
                    out = self.split(node, scope, received, provided, out, stop, record, allowed)
                else:
                    node["kind"] = "leaf"
                    self.grade(record, out, stop, scope)
            outputs[ident] = out or NO_TEXT
            children.append((f"{ident}（{scope.label()}）", outputs[ident]))
        text, stop, record = self.send("merge", fixtures.merge_prompt(self.case, fixtures.ROOT, [], children),
                                       "merge", fixtures.ROOT, 0)
        record["score"] = grading.final(self.case, text, stop, self.answer)
        result["final"] = {"name": "merge", "score": record["score"]}

    def split(self, node, scope, received, provided, text, stop, record, allowed):
        subs, issues, other = fixtures.parse_plan(text, scope, 2, 3)
        if stop != "end_turn":
            issues = sorted(set(issues) | {"split_not_completed"})
        if not issues and len(subs) + 1 > allowed:
            issues = ["split_exceeds_budget"]
        node["kind"] = "split"
        node["split"] = {"entries": [{"id": e["id"], "scope": scope_json(e["scope"]), "needs": list(e["needs"])}
                                     for e in subs], "issues": issues, "other_lines": other}
        record["split"] = node["split"]
        if issues:
            return BAD_SPLIT
        outputs, declared, grand = {}, {}, []
        for entry in subs:
            gid, gscope = entry["id"], entry["scope"]
            inherited = received + [(need, outputs[need]) for need in entry["needs"]]
            gprovided = provided | set().union(*(fixtures.stock_keys(self.case, declared[need])
                                                 for need in entry["needs"]))
            declared[gid] = gscope
            name = f"g-{node['id']}-{gid}"
            out, gstop, grecord = self.send(name, fixtures.leaf_prompt(self.case, gscope, inherited), "leaf", gscope, 2)
            self.grade(grecord, out, gstop, gscope)
            outputs[gid] = out or NO_TEXT
            node["children"].append({"id": gid, "scope": scope_json(gscope), "needs": list(entry["needs"]),
                                     "depth": 2, "provided": sorted(gprovided), "call": name, "kind": "leaf"})
            grand.append((f"{gid}（{gscope.label()}）", outputs[gid]))
        merged, mstop, mrecord = self.send(f"m-{node['id']}", fixtures.merge_prompt(self.case, scope, received, grand),
                                           "node_merge", scope, 1)
        self.grade(mrecord, merged, mstop, scope)
        node["merge_call"] = f"m-{node['id']}"
        return merged


def perform(phase, complete=transport.complete, private=PRIVATE):
    manifest = verified(phase)
    folder = private / phase
    caps = CAPS[phase]
    if phase == "main":
        pilot = read(private / "pilot/phase.json")
        promotion = read(HERE / "promotion.json")
        if pilot["stop"] or not promotion["proceed"] or digest(pilot) != promotion["pilot_phase_sha256"]:
            raise ValueError("pilot_gate")
        if Decimal(pilot["estimated_usd"]) + Decimal(caps["usd"]) > TOTAL_USD:
            raise ValueError("total_cost_limit")
    write(folder / "started.json", {"jst": time_jst(), "freeze_sha256": digest(manifest),
                                   "python": platform.python_version(), "os": platform.system()})
    budget = api.Budget(api.Limits(caps["calls"], Decimal(caps["usd"]), caps["seconds"]))
    started = time.monotonic()
    jobs, stop, current = [], None, None
    try:
        for case, rep, method in fixtures.schedule(phase):
            current = f"{case.id}-{rep}-{method}"
            job = Job(folder / current, case, rep, method, budget, complete, grading.gold(case))
            outcome = job.run()
            jobs.append(current)
            final = (outcome["final"] or {}).get("score", {})
            print(f"{phase} {len(jobs)} {current} {outcome['status']} formal={final.get('formal')} "
                  f"calls={len(outcome['calls'])} usd={outcome['usd']}", flush=True)
    except (api.ApiError, CredentialError, OSError, ValueError, TypeError, KeyError) as error:
        stop = str(error) if isinstance(error, (api.ApiError, CredentialError)) else type(error).__name__
    result = {"phase": phase, "ended_jst": time_jst(), "wall_seconds": time.monotonic() - started,
              "jobs": jobs, "dispatched": len(list(folder.glob("*/*-dispatch.json"))),
              "reservations": budget.calls, "usage_unsettled": budget.unsettled,
              "estimated_usd": str(budget.estimated), "stop": stop, "stopped_at": current if stop else None}
    write(folder / "phase.json", result)
    print(json.dumps(result), flush=True)
    return int(bool(stop))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("freeze", "verify", "run"))
    parser.add_argument("phase", choices=CAPS)
    args = parser.parse_args()
    if args.action == "freeze":
        write(frozen(args.phase), {"registered_jst": time_jst(), "manifest": bundle(args.phase)})
    elif args.action == "verify":
        verified(args.phase)
    else:
        return perform(args.phase)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
