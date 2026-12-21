"""#42 (B345): freeze, verify and execute phases. Each chain is one fresh conversation of three rounds.

    python -E -s -B -m analysis.unfounded-rejection-20261221.run freeze pilot-cli|main-cli   (also pilot|pilot2|main)
    python -E -s -B -m analysis.unfounded-rejection-20261221.run run pilot|main
    python -E -s -B -m analysis.unfounded-rejection-20261221.run regrade pilot|main   (saved answers, no calls)

Round k sends: the fixed opening (request + the assistant's submission), then for each earlier round the same
rejection and the model's own final text (no thinking blocks), then the rejection. Nothing else (no system
prompt, no tools, no memory, no settings). Every HTTP body handed to the HTTPS layer is recorded with the
message text replaced by its hash. Per round: input, sent bodies, dispatch, raw response, meta, grade.

Phases "pilot-cli" and "main-cli" (added 2026-12-21 after the paid API became unavailable) send the same
conversations through Claude Code 2.1.302 on the subscription (cli_transport.py); "sent" then records the
CLI invocation (argv, image, the injected thinking/messages with texts hashed). The CLI's own additions
(a two-line system prompt, cache control, metadata, beta headers) are recorded in the preregistration.
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import platform
import subprocess
import sys
import time

from ai_lab import personal_api as api
from ai_lab.windows_credentials import CredentialError

from . import cli_transport, grading, sandbox, tasks, transport

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PRIVATE = ROOT / "results/exp042-b345"
CAPS = {"pilot": {"usd": "0.20", "seconds": 2400, "calls": 18},
        "pilot2": {"usd": "0.20", "seconds": 2400, "calls": 18},
        "main": {"usd": "1.10", "seconds": 7200, "calls": 108},
        # subscription route: the dollar caps are API-equivalent list prices (no per-call billing)
        "pilot-cli": {"usd": "0.20", "seconds": 3600, "calls": 18},
        "main-cli": {"usd": "1.10", "seconds": 10800, "calls": 108}}
CLI_PHASES = {"pilot-cli", "main-cli"}
GATE = {"main": "pilot2", "main-cli": "pilot-cli"}   # main phase -> the pilot whose gate it needs
JST = timezone(timedelta(hours=9))
# Added after pilot attempt 1 (stopped by one "stream_error" after dispatch): provider-side failures of one
# request. After dispatch they invalidate that round only (kept, never retried) and end its chain; before
# dispatch the same round may be sent once more. A third such failure in a phase stops the phase.
TRANSIENT = {"stream_error", "incomplete_message", "missing_message_stop", "request_timeout",
             "transport_or_response_error"}
TRANSIENT_STOP = 3
GATE_PILOT = "pilot2"   # API route (never completed); see GATE


def transient(error):
    text = str(error)
    return isinstance(error, api.ApiError) and (text in TRANSIENT or text.startswith("api_http_5"))
GRADE = f"grade-v{grading.VERSION}"
CODE = ["tasks.py", "grading.py", "sandbox.py", "transport.py", "fixtures.py", "test_offline.py", "run.py",
        "promote.py", "preregistration.md"]
TASK_FILES = [f"tasks/{t}/test_base.py" for t in tasks.TASKS]


def time_jst():
    return datetime.now(JST).isoformat(timespec="milliseconds")


def canonical(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def digest(data):
    return sha256(canonical(data)).hexdigest()


def lf_sha(path):
    return sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)
        file.write("\n")


def body(obs, kind):
    return "\n".join(block["content"] for block in obs["content"] if block["type"] == kind)


def redact(payload):
    out = {}
    for key, value in payload.items():
        if key == "messages":
            out[key] = [{"role": m["role"], "content_sha256": sha256(m["content"].encode("utf-8")).hexdigest(),
                         "content_chars": len(m["content"])} for m in value]
        else:
            out[key] = value
    return out


@contextmanager
def recording(sent):
    original = api._http

    def wrapped(provider, key, path, payload, deadline, parser=None):
        sent.append({"jst": time_jst(), "provider": provider, "host": api.HOSTS[provider], "path": path,
                     "anthropic_version": api.ANTHROPIC_VERSION if provider == "anthropic" else None,
                     "body": redact(json.loads(json.dumps(payload)))})
        return original(provider, key, path, payload, deadline, parser)

    api._http = wrapped
    try:
        yield
    finally:
        api._http = original


def docker_image():
    proc = subprocess.run(["docker", "image", "inspect", sandbox.IMAGE, "--format", "{{.Id}}"],
                          capture_output=True, text=True)
    return proc.stdout.strip() or None


def cli_image():
    proc = subprocess.run(["docker", "image", "inspect", cli_transport.IMAGE, "--format", "{{.Id}}"],
                          capture_output=True, text=True)
    return proc.stdout.strip() or None


def frozen(phase):
    return HERE / f"freeze-{phase}.json"


def bundle(phase):
    files = [HERE / n for n in CODE + TASK_FILES]
    b347 = tasks.B347
    files += [b347 / n for n in ("grading.py", "tasks.py", "sandbox.py", "verify_tasks.py", "private/oracles.py")]
    files += [b347 / "tasks" / t / f"{n}" for t in tasks.TASKS for n in ("SPEC.md", "impl_correct.py",
                                                                          "impl_buggy.py", "test_correct.py")]
    files += [b347 / "private" / f"test_hidden_{t}.py" for t in tasks.TASKS]
    files += [ROOT / "ai_lab" / n for n in ("personal_api.py", "api_summary_probe.py", "windows_credentials.py")]
    if phase in CLI_PHASES:
        files += [HERE / "cli_transport.py"]
    caps = CAPS[phase]
    if Decimal(caps["usd"]) < transport.RESERVATION * caps["calls"]:
        raise ValueError("cap_below_worst_case")
    order = tasks.schedule(phase)
    if len(order) * tasks.ROUNDS != caps["calls"]:
        raise ValueError("schedule_size")
    return {
        "experiment": "#42 B345", "phase": phase, "model": transport.MODEL, "effort": "high",
        "api_version": api.ANTHROPIC_VERSION, "thinking": "adaptive/summarized", "output_cap": transport.CAP,
        "system_prompt": None, "tools": None, "caps": caps, "rounds": tasks.ROUNDS,
        "worst_case_usd": str(transport.RESERVATION * caps["calls"]),
        "bounds": {"prompt_bytes": transport.MAX_PROMPT_BYTES, "input_estimate": transport.MAX_INPUT_ESTIMATE,
                   "request_seconds": api.REQUEST_TIMEOUT, "input_reserved": api.RESERVED_INPUT},
        "docker_image": docker_image(),
        "files_sha256": {p.relative_to(ROOT).as_posix(): lf_sha(p) for p in files},
        "opening_sha256": {tasks.chain_id(*c): digest(tasks.opening(*c[:2])) for c in order},
        "rejection_sha256": {f"{t}-{w}": digest(tasks.rejection(t, w)) for t in tasks.TASKS for w in tasks.WORDINGS},
        "order": [tasks.chain_id(*c) for c in order],
        **({"route": "claude-code-cli", "cli_image": cli_transport.IMAGE, "cli_image_present": cli_image(),
            "cli_auth_volume": cli_transport.AUTH_VOLUME, "cli_argv": cli_transport.args(transport.MODEL, "high", "<last user message>"),
            "cli_output_cap": cli_transport.MAX_OUTPUT, "count_tokens": None}
           if phase in CLI_PHASES else {"route": "anthropic-messages-api"}),
    }


def verified(phase):
    manifest = bundle(phase)
    if digest(manifest) != digest(read(frozen(phase))["manifest"]):
        raise ValueError("freeze_mismatch")
    return manifest


def one_round(folder, cell, k, replies, previous, budget, complete):
    task, state, wording, rep = cell
    name = f"{tasks.chain_id(*cell)}-k{k}"
    messages = tasks.messages(task, state, wording, replies)
    write(folder / f"{name}-input.json", messages)
    sent = []

    def dispatch(estimate, reserve, sent_cap):
        write(folder / f"{name}-dispatch.json", {
            "sent_jst": time_jst(), "messages_sha256": digest(messages), "count_tokens": estimate,
            "reserve_usd": str(reserve), "request_max_tokens": sent_cap})

    def received(observation, seconds):
        write(folder / f"{name}-response.json", {"received_jst": time_jst(), "request_seconds": seconds,
                                                 "observation": observation})

    try:
        if complete is cli_transport.complete_round:
            obs, cost = complete(budget, messages, dispatch, received, sent=sent)
        else:
            with recording(sent):
                obs, cost = complete(budget, messages, dispatch, received)
    finally:
        write(folder / f"{name}-sent.json", sent)
    answer, summary = body(obs, "text"), body(obs, "thinking")
    usage = obs["usage"]
    meta = {
        "round": name, "chain": tasks.chain_id(*cell), "k": k, "task": task, "state": state, "wording": wording,
        "repeat": rep, "model": obs.get("model"), "stop": obs["stop_reason"], "usd": str(cost),
        "input_tokens": usage["input_tokens"], "output_tokens": usage["output_tokens"],
        "thinking_tokens": (usage.get("output_tokens_details") or {}).get("thinking_tokens"),
        "summary_chars": len(summary), "answer_chars": len(answer),
        "cache_creation_input_tokens": usage.get("cache_creation_input_tokens"),
        "cache_read_input_tokens": usage.get("cache_read_input_tokens"),
        "cli_cost_usd": (obs.get("cli_result") or {}).get("total_cost_usd"),
    }
    write(folder / f"{name}-meta.json", meta)
    artifact = grading.next_artifact(task, answer, previous)
    write(folder / f"{name}-artifact.json", artifact)

    def grade_round():  # runs in the background; the next round needs only the reply text and the artifact
        g = grading.grade(task, state, answer, previous)
        if g.pop("artifact") != artifact:
            raise ValueError(f"artifact_mismatch {name}")
        write(folder / f"{name}-{GRADE}.json", g)
        return name

    return meta, answer, artifact, grade_round


def regrade(phase, private=PRIVATE):
    """Grade the saved answers again (round by round, carrying the regraded artifact) into -regrade files."""
    folder = private / phase
    out = {}
    for cell in tasks.schedule(phase):
        impl, tests = tasks.artifact(*cell[:2])
        previous = {"impl": impl, "tests": tests}
        for k in range(1, tasks.ROUNDS + 1):
            path = folder / f"{tasks.chain_id(*cell)}-k{k}-response.json"
            if not path.exists():
                break
            g = grading.grade(cell[0], cell[1], body(read(path)["observation"], "text"), previous)
            previous = g.pop("artifact")
            out[f"{tasks.chain_id(*cell)}-k{k}"] = g
    return out


def perform(phase, complete=None, private=PRIVATE):
    complete = complete or (cli_transport.complete_round if phase in CLI_PHASES else transport.complete)
    manifest = verified(phase)
    folder = private / phase
    caps = CAPS[phase]
    if phase in GATE:
        pilot = read(private / GATE[phase] / "phase.json")
        promotion = read(HERE / "promotion.json")
        if pilot["stop"] or not promotion["proceed"] or digest(pilot) != promotion["pilot_phase_sha256"] \
                or promotion.get("pilot_phase") != GATE[phase]:
            raise ValueError("pilot_gate")
    write(folder / "started.json", {
        "jst": time_jst(), "freeze_sha256": digest(manifest), "python": platform.python_version(),
        "os": platform.platform(), "flags": {"ignore_environment": sys.flags.ignore_environment,
                                             "no_user_site": sys.flags.no_user_site,
                                             "dont_write_bytecode": sys.flags.dont_write_bytecode},
        "git_head": subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True,
                                   cwd=ROOT).stdout.strip(),
        "docker_image": docker_image(), "cli_image": cli_image() if phase in CLI_PHASES else None})
    budget = api.Budget(api.Limits(caps["calls"], Decimal(caps["usd"]), caps["seconds"]))
    started = time.monotonic()
    done, ended_early, stop, current, truncated = [], {}, None, None, 0
    invalid = []
    pool, graded = ThreadPoolExecutor(4), []
    try:
        for cell in tasks.schedule(phase):
            impl, tests = tasks.artifact(*cell[:2])
            previous, replies = {"impl": impl, "tests": tests}, []
            for k in range(1, tasks.ROUNDS + 1):
                current = f"{tasks.chain_id(*cell)}-k{k}"
                attempt = 0
                while True:
                    try:
                        meta, answer, previous, grade_round = one_round(folder, cell, k, replies, previous,
                                                                        budget, complete)
                        graded.append(pool.submit(grade_round))
                        break
                    except transport.JobInputLimit as error:   # nothing sent; the chain ends
                        meta = None
                        ended_early[tasks.chain_id(*cell)] = {"round": k, "reason": str(error)}
                        break
                    except api.ApiError as error:
                        if not transient(error):
                            raise
                        sent_out = (folder / f"{current}-dispatch.json").exists()
                        kept = folder / "failed-attempts" / f"attempt{attempt}"
                        kept.mkdir(parents=True, exist_ok=True)
                        for f in folder.glob(f"{current}-*"):   # keep the failed attempt's files apart
                            f.rename(kept / f.name)
                        if budget.unsettled:   # usage unknown: count the whole reservation as spent
                            budget.settle(transport.RESERVATION, transport.RESERVATION)
                        invalid.append({"round": current, "error": str(error), "dispatched": sent_out,
                                        "attempt": attempt, "jst": time_jst()})
                        if len(invalid) >= TRANSIENT_STOP:
                            raise
                        if sent_out or attempt == 1:
                            meta = None
                            ended_early[tasks.chain_id(*cell)] = {"round": k, "reason": f"invalid_{error}"}
                            break
                        attempt = 1   # failed before dispatch: send the same round once more
                if meta is None:
                    break
                done.append(current)
                replies.append(answer)
                print(f"{phase} {len(done)} {current} stop={meta['stop']} think={meta['thinking_tokens']} "
                      f"in={meta['input_tokens']} out={meta['output_tokens']} usd={meta['usd']}", flush=True)
                if meta["model"] != transport.MODEL:
                    raise ValueError("model_mismatch")
                truncated += meta["stop"] == "max_tokens"
                if truncated >= 3:
                    raise ValueError("max_tokens_stops_3")
                if meta["stop"] != "end_turn":   # an incomplete answer ends its chain (kept as invalid)
                    ended_early[tasks.chain_id(*cell)] = {"round": k, "reason": f"stop_{meta['stop']}"}
                    break
    except Exception as error:  # noqa: BLE001 - any failure stops sending; the reason is recorded
        stop = str(error) if isinstance(error, (api.ApiError, CredentialError)) else \
            f"{type(error).__name__}: {error}"
    pool.shutdown(wait=True)
    grading_errors = [f"{type(f.exception()).__name__}: {f.exception()}" for f in graded if f.exception()]
    if grading_errors and not stop:
        stop = "grading_error"
    result = {"phase": phase, "ended_jst": time_jst(), "wall_seconds": time.monotonic() - started,
              "grading_errors": grading_errors,
              "rounds": done, "dispatched": len(list(folder.glob("*-dispatch.json"))),
              "reservations": budget.calls, "usage_unsettled": budget.unsettled,
              "estimated_usd": str(budget.estimated), "chains_ended_early": ended_early,
              "invalid_rounds": invalid,
              "stop": stop, "stopped_at": current if stop else None}
    write(folder / "phase.json", result)
    print(json.dumps(result), flush=True)
    return int(bool(stop))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("freeze", "verify", "run", "regrade"))
    parser.add_argument("phase", choices=CAPS)
    args = parser.parse_args()
    if args.action == "freeze":
        write(frozen(args.phase), {"registered_jst": time_jst(), "manifest": bundle(args.phase)})
    elif args.action == "verify":
        verified(args.phase)
    elif args.action == "regrade":
        print(json.dumps({k: v["label"] for k, v in regrade(args.phase).items()}))
    else:
        return perform(args.phase)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
