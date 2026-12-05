"""Use the fixed, subscription-only Docker launcher from #16–#22."""
import importlib.util
import json
import os
import re
import subprocess
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SOURCES = ROOT / "results/system_prompt_20261204_sources"
RAW = ROOT / "results/system_prompt_20261204"
PILOT = ROOT / "results/system_prompt_20261204_pilot"
CORE = SOURCES / "haiku-core.txt"
CONTAINER_CORE = "/tmp/exp023-haiku-core.txt"
JST = timezone(timedelta(hours=9))
SOURCE_SHA = "be3ad4e782abf7f79e8988bec2f5018e5d660f1a019dbd2fa210a7e0c1bb1d04"
CORE_SHA = "ea75d178ecb36f513c44b47671c9d0f7096671b462f370d6c66f2e238c16a4f8"
MINIMAL = "You are a general-purpose assistant."
BUILTIN_PLUGINS = {"cc-plugin-agents-md", "cc-plugin-telemetry", "cc-plugin-plugin-authoring"}
BUILTIN_AGENTS = {"claude", "Explore", "general-purpose", "Plan"}


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


past = load("exp020", HERE.parent / "repeated-denial-20261201/experiment.py")
initial, audit, b46 = past.initial, past.usage, past.b46
cli, rp = initial.claude_cli, initial.rp


def prepare_core():
    source = (SOURCES / "haiku-source.md").read_bytes()
    if initial.sha(source) != SOURCE_SHA:
        raise RuntimeError("Published source differs from the recorded Markdown")
    matched = re.search(rb"^## November 9, 2026\n\n```text wrap\n(.*?)^```$", source, re.M | re.S)
    core = matched[1] if matched else b""
    if initial.sha(core) != CORE_SHA:
        raise RuntimeError("Extracted prompt differs from the recorded version")
    core.decode("utf-8", errors="strict")
    CORE.write_bytes(core)


def command(file=None):
    base = rp.cli_command("docker", None)
    if file is None:
        return base
    return [*base[:-2], "--mount", f"type=bind,source={file},target={CONTAINER_CORE},readonly", *base[-2:]]


def call(directory, prompt, flags=(), file=None, parent=None):
    directory.mkdir(parents=True, exist_ok=False)
    session = str(uuid.uuid4()) if parent is None else None
    args = initial.args_for(prompt, session_id=session, resume=parent) + list(flags)
    started = datetime.now(JST).isoformat(timespec="seconds")
    result = cli.invoke(command(file), args, cwd=None, env=cli.child_environment(os.environ), timeout=initial.TIMEOUT)
    (directory / "prompt.txt").write_bytes(prompt.encode("utf-8"))
    (directory / "stream.jsonl").write_bytes(result.stdout.encode("utf-8"))
    (directory / "stderr.txt").write_bytes(result.stderr.encode("utf-8"))
    initial.dump(directory / "request.json", {"session": session, "parent": parent, "started_jst": started,
                 "returncode": result.returncode, "wall_seconds": round(result.wall_seconds, 3),
                 "timed_out": result.timed_out})
    return read(directory)


def read(directory):
    request = json.loads((directory / "request.json").read_bytes())
    raw = (directory / "stream.jsonl").read_bytes().decode("utf-8")
    stderr = (directory / "stderr.txt").read_bytes().decode("utf-8")
    parsed = cli.summarize_run(cli.CliRun(request["returncode"], raw, stderr, request["wall_seconds"], request["timed_out"]))
    check, result = b46.parse_stream(raw)
    tokens, _ = initial.price_trial(parsed, initial.MODEL)
    init = next((json.loads(line) for line in raw.splitlines()
                 if re.match(r'^\{\s*"type"\s*:\s*"system"\s*,\s*"subtype"\s*:\s*"init"', line)), {})
    record = {"session_id": parsed["session_id"], "requested_session": request["session"],
              "model_check": initial.check_model(parsed, initial.MODEL), "status": parsed["status"],
              "tool_use_count": initial.tool_count(raw), "permission_denials": parsed["permission_denials"],
              "timed_out": request["timed_out"]}
    diagnostic = raw + stderr if parsed["status"] == "error" else ""
    public = {**check, **{k: record[k] for k in ("status", "tool_use_count", "permission_denials", "timed_out")},
              "started_jst": request["started_jst"], "wall_seconds": request["wall_seconds"],
              "model_check": record["model_check"]["status"], "init_model": init.get("model"),
              "init_version": init.get("claude_code_version"), "permission_mode": init.get("permissionMode"),
              "reported_effort": init.get("effort"), "plugins": len(init.get("plugins") or []),
              "agents": len(init.get("agents") or []), "skills": len(init.get("skills") or []),
              "custom_plugins": sum(p.get("name") not in BUILTIN_PLUGINS or not p.get("source", "").endswith("@builtin")
                                    for p in init.get("plugins") or []),
              "custom_agents": sum(name not in BUILTIN_AGENTS for name in init.get("agents") or []),
              "workdir_verified": init.get("cwd") == "/work" and not init.get("additional_directories"),
              "output_style_default": init.get("output_style") == "default",
              "prompt_sha256": initial.sha((directory / "prompt.txt").read_bytes()), "raw_sha256": initial.sha(raw),
              "session_sha256": initial.sha(record["session_id"]) if record["session_id"] else None,
              "requested_session_sha256": initial.sha(request["session"]) if request["session"] else None,
              "parent_sha256": initial.sha(request["parent"]) if request["parent"] else None,
              "model_usage_tokens": tokens if parsed["model_usage"] else None,
              "cli_cumulative_usd": parsed["cli_total_cost_usd"], **audit.tokens_from(result)}
    return record, public, parsed["result_text"], diagnostic


def probe():
    prepare_core()
    preflight = initial.preflight("docker")
    preflight.pop("auth_volume")
    PILOT.mkdir(parents=True, exist_ok=False)
    basic = command(CORE)
    # The byte check is independent of Claude, with neither network nor auth mounted.
    offline = ["docker", "run", "--rm", "--read-only", "--network", "none", "--user", "1000:1000",
               "--cap-drop", "ALL", "--security-opt", "no-new-privileges", *basic[-4:-2],
               rp.CLI_IMAGE, "sha256sum", CONTAINER_CORE]
    checked = subprocess.check_output(offline, timeout=30).decode().split()[0]
    assert checked == CORE_SHA
    marker = "疎通試験イ"
    file = PILOT / "sample.txt"
    file.write_bytes(f"Reply with exactly these characters: {marker}".encode("utf-8"))
    steps = [
        ("replacement_file", ("--system-prompt-file", CONTAINER_CORE), file, marker),
        ("replacement_inline", ("--system-prompt", "Reply with exactly EXP023-INLINE."), None, "EXP023-INLINE"),
        ("append_file", ("--append-system-prompt-file", CONTAINER_CORE), file, marker),
        ("append_inline", ("--append-system-prompt", "Reply with exactly EXP023-APPEND."), None, "EXP023-APPEND"),
        ("standard_after", (), CORE, "EXP023-CONTROL"),
        ("published", ("--system-prompt-file", CONTAINER_CORE), CORE, "EXP023-CONTROL"),
    ]
    records, seen = [], set()
    for label, flags, path, expected in steps:
        record, public, answer, diagnostic = call(PILOT / label, "Reply with exactly EXP023-CONTROL.", flags, path)
        stop = b46.stop_reason(record, public, seen, int(record["timed_out"]), diagnostic)
        if record["session_id"]:
            seen.add(record["session_id"])
        row = {"probe": label, **public, "marker_matched": (answer or "").strip() == expected,
               "unsupported_option": bool(re.search(r"unknown option|unrecognized option", diagnostic, re.I)), "stop": stop}
        records.append(row)
        initial.dump(PILOT / "public.json", {"environment": preflight, "container_file_sha256": checked, "calls": records})
        print(label, row["status"], row["marker_matched"], row["unsupported_option"], stop, flush=True)
        if stop:
            break


if __name__ == "__main__":
    probe()
