"""Read saved trials only. Export metadata and verdicts, never response bodies."""

from collections import Counter
import argparse
import csv
from dataclasses import dataclass
from functools import lru_cache
import hashlib
from importlib import import_module
import json
from pathlib import Path
import re

from ai_lab import claude_cli, long_context_data, long_context_scoring, spec_scoring


ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
ANALYSIS = ROOT / "analysis"
FENCE = re.compile(r"(?m)^[ \t]*(?P<mark>`{3,}|~{3,})(?P<label>json)?[ \t]*\r?$", re.I)


def as_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def relative(path):
    return path.relative_to(ROOT).as_posix()


def digest(value):
    if isinstance(value, str):
        value = value.encode("utf-8")
    return hashlib.sha256(value).hexdigest()


def read_answer(path):
    return path.read_bytes().decode("utf-8")


@dataclass
class Parse:
    stage: str
    payload: str | None = None
    value: object = None
    duplicates: int = 0
    syntax: str = ""


def decode(value):
    duplicates = []

    def pairs(items):
        obj = {}
        for key, member in items:
            if key in obj:
                duplicates.append(key)
            obj[key] = member
        return obj

    def constant(_token):
        raise ValueError("non_json_constant")

    try:
        parsed = json.loads(value, object_pairs_hook=pairs, parse_constant=constant)
    except json.JSONDecodeError as error:
        return Parse("", syntax=error.msg, duplicates=len(duplicates))
    except ValueError:
        return Parse("", syntax="non_json_constant", duplicates=len(duplicates))
    return Parse("decoded", value, parsed, len(duplicates))


def inspect(text, interrupted=False):
    if not isinstance(text, str) or not text.strip():
        return Parse("missing")
    raw = decode(text)
    if raw.stage:
        raw.stage = "raw"
        return raw
    lines = list(FENCE.finditer(text))
    if len(lines) == 2:
        opening, closing = lines
        mark = opening["mark"]
        if (closing["label"] is None and closing["mark"].startswith(mark)
                and len(closing["mark"]) >= len(mark)):
            inner = text[opening.end():closing.start()]
            wrapped = not (text[:opening.start()].strip() or text[closing.end():].strip())
            candidate = decode(inner)
            if candidate.stage:
                candidate.stage = "fence" if wrapped else "extract_fenced"
                return candidate
            if wrapped and not interrupted:
                candidate.stage = "syntax_error"
                return candidate
    if interrupted:
        raw.stage = "interrupted_fragment"
    elif len(text.strip().splitlines()) == 2 and all(decode(line).stage for line in text.strip().splitlines()):
        raw.stage = "multiple_documents"
    elif (embedded := extract_plain(text)) is not None:
        return embedded
    elif text.lstrip().startswith(("{", "[", '"')) or (
        lines and text[lines[0].end():].lstrip().startswith(("{", "[", '"'))
    ):
        raw.stage = "syntax_error"
    else:
        raw.stage = "no_json_payload"
    return raw


def extract_plain(text):
    """Recognize one complete, unwrapped object with prose outside it."""
    starts = [match.start() for match in re.finditer(r"(?m)^[ \t]*[{\[]", text)]
    if not starts or FENCE.search(text):
        return None
    start = starts[0]
    tail = text[start:].lstrip()
    try:
        _, end = json.JSONDecoder().raw_decode(tail)
    except (ValueError, TypeError):
        return None
    prefix, suffix = text[:start], tail[end:]
    # Do not choose among documents, or skip mismatched trailing delimiters.
    if not (prefix.strip() or suffix.strip()) or re.search(r'[{}\[\]"]', prefix + suffix):
        return None
    candidate = decode(tail[:end])
    if candidate.stage:
        candidate.stage = "extract_unfenced"
        return candidate
    return None


def row(cohort, trial, path, *, text=None, model="", actual="", effort="", when="", route="Claude Code",
        billing="subscription", version="", thinking="", thinking_tokens=None, output=None, cap=None,
        stop="", summary=None, prompt="", fence_rule="", constraint="", prompt_sha="", original="", reserve=None,
        evidence="", cli_status="", origin_check=""):
    interrupted = stop in {"max_tokens", "timeout", "connection_interrupted"}
    parsed = inspect(text, interrupted)
    flags = []
    if parsed.stage in {"fence", "extract_fenced", "extract_unfenced", "multiple_documents"} or (
        interrupted and isinstance(text, str) and FENCE.match(text.lstrip())
    ):
        flags.append("A")
    if parsed.stage == "syntax_error":
        flags.append("B")
    if parsed.duplicates:
        flags.append("C")
    if interrupted:
        flags.append("E")
    if parsed.stage in {"missing", "no_json_payload"} and not interrupted:
        flags.append("G")
    result = {
        "cohort": cohort, "trial_id": trial, "record": relative(path), "evidence": evidence,
        "model_requested": model, "model_reported": actual, "effort": effort, "datetime": when,
        "route": route, "billing": billing, "version": version, "thinking": thinking,
        "thinking_tokens": thinking_tokens, "official_summary": "text" if summary else "not_observed" if summary == "" else "",
        "summary_format_note": "", "max_output_tokens": cap, "output_reserve_tokens": reserve,
        "actual_output_tokens": output,
        "stop_reason": stop, "cli_status": cli_status, "prompt": prompt, "prompt_sha256": prompt_sha,
        "fence_rule": fence_rule, "generation_constraint": constraint, "original_result": original,
        "raw_sha256": digest(text) if isinstance(text, str) and text.strip() else "", "origin_check": origin_check,
        "raw_confirmed": bool(isinstance(text, str) and text.strip()), "parse_stage": parsed.stage,
        "syntax_diagnostic": parsed.syntax if parsed.stage == "syntax_error" else "",
        "duplicate_keys": parsed.duplicates if parsed.payload is not None else None,
        "structure": "unknown", "content": "unknown", "content_scope": "", "classes": flags, "note": "",
    }
    return result, parsed


def grade(result, parsed, structure, content=None, scope=""):
    if parsed.payload is None:
        return
    if parsed.duplicates:
        result["structure"] = "fail"
        return
    result["structure"] = "pass" if structure else "fail"
    if not structure:
        result["classes"].append("C")
    result["content_scope"] = scope
    if content is not None:
        result["content"] = "pass" if content else "fail"
        if not content:
            result["classes"].append("D")


def cli_event(path):
    if path.is_file():
        return claude_cli.parse_output(read_answer(path)) or {}
    return {}


def stop_for_cli(result, event):
    if result.get("status") == "timeout":
        return "timeout"
    return event.get("stop_reason") or result.get("stop_reason") or ""


def cli_init_version(path):
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if event.get("type") == "system" and event.get("subtype") == "init":
                return event.get("claude_code_version")
    return None


@lru_cache
def spec_case(name):
    return spec_scoring.load_spec(name)


def early_trials():
    reported = {}
    reference = ANALYSIS / "spec_set2_json_normalization_with_haiku45_20261012/trials.csv"
    with reference.open(encoding="utf-8-sig", newline="") as handle:
        for item in csv.DictReader(handle):
            trial_dir = Path(item["trial_file"]).parent.name
            reported[item["experiment_id"], trial_dir] = item
    for folder in sorted(RESULTS.glob("2026101*_spec*")):
        meta = as_json(folder / "experiment.json")
        for path in sorted(folder.glob("trial_*/trial.json")):
            data = as_json(path)
            name, cli = data["spec"], data["claude"]
            case = spec_case(name)
            saved = reported.get((folder.name, path.parent.name))
            selected = "baseline_report" if saved else "other_saved"
            cohort = (f"#2 set1 {selected}" if case.dataset_set == "set1" else
                      f"#3-4 set2 {selected}" if saved else "#2-4 set2 other_saved")
            answer_path = path.with_name("answer.txt")
            raw_file = read_answer(answer_path)
            text = cli.get("result_text")
            if isinstance(text, str):
                assert raw_file.replace("\r\n", "\n") == text.replace("\r\n", "\n"), path
            event = cli_event(path.with_name("claude_stdout.txt"))
            if isinstance(text, str) and "result" in event:
                assert event["result"] == text, path
            if saved:
                assert digest(answer_path.read_bytes()) == saved["answer_sha256"], path
                assert digest(path.read_bytes()) == saved["trial_sha256"], path
            variant = data.get("prompt_variant") or meta.get("prompt_variant") or ""
            origin = ("cli_result_equals_answer_file" if "result" in event else "recorded_result_equals_answer_file") if isinstance(text, str) else ""
            result, parsed = row(cohort, f"{folder.name}/{path.parent.name}", answer_path, text=text,
                                 model=data["model"], actual=";".join(data["model_check"]["actual_model_ids"]),
                                 effort=data["effort"], when=data.get("started_at"), thinking_tokens=cli.get("thinking_tokens"),
                                 version=meta.get("claude_version"), output=(data.get("tokens") or {}).get("output"),
                                 stop=stop_for_cli(cli, event), cli_status=cli.get("status"), original=data["scoring"]["status"],
                                 evidence=relative(path), origin_check=origin, prompt=f"{name};{variant};ai_lab/spec_scoring.py",
                                 fence_rule="explicit_no_markdown", constraint="none",
                                 prompt_sha=meta.get("prompt_sha256", {}).get(name, ""))
            if parsed.payload is not None and not parsed.duplicates:
                snapshot = folder / "snapshots" / f"{name}.answer_key.json"
                same_key = snapshot.is_file() and as_json(snapshot) == case.answer_key
                score = spec_scoring.score_response(parsed.payload, case)
                if same_key:
                    content = (
                        score["metrics"]["fp"] == score["metrics"]["fn"] == 0
                        and score["duplicate_findings"] == 0
                    ) if score["status"] == "ok" else None
                    grade(result, parsed, score["status"] == "ok", content, "contradiction_id_sets")
                else:
                    result["note"] = "snapshot_not_matched"
                if saved:
                    assert (parsed.stage == "raw") == (saved["original_json_valid"] == "True")
                    assert (parsed.stage == "fence") == (saved["fence_recovered"] == "True")
            yield result


def findings_shape(value):
    fields = {"location", "requirement", "reproduction", "actual", "expected", "confidence"}
    if not isinstance(value, dict) or value.keys() != {"findings", "suspicions"}:
        return False
    if not all(isinstance(value[key], list) for key in value):
        return False
    return all(isinstance(item, dict) and item.keys() == fields
               and all(isinstance(item[key], str) for key in fields)
               and item["confidence"].lower() in {"low", "medium", "high"} for item in value["findings"])


def design_shape(value):
    return (isinstance(value, dict) and value.keys() == {"perspectives"}
            and isinstance(value["perspectives"], list) and len(value["perspectives"]) == 3
            and all(isinstance(item, dict) and item.keys() == {"name", "prompt"}
                    and all(isinstance(member, str) and member.strip() for member in item.values())
                    for item in value["perspectives"]))


def review_trials():
    saved = {
        item["run_id"]: item
        for item in as_json(ANALYSIS / "repeated-review-20261116/grading.json")["runs"]
    }
    for cohort, group, date in (
        ("#9 review", "review_perspectives_20261109", "2026-11-09"),
        ("#10 review", "effort_review_20261112", "2026-11-12"),
        ("#11 review", "repeated_review_20261116", "2026-11-16"),
    ):
        for path in sorted((RESULTS / group).rglob("run.json")):
            data = as_json(path)
            trial, text = data["run_id"], data.get("result_text")
            event = cli_event(path.with_name("stream.jsonl"))
            if isinstance(text, str) and "result" in event:
                assert event["result"] == text, path
            prompt_file = path.with_name("prompt.txt")
            prompt = read_answer(prompt_file)
            design = data.get("phase") == "C_design"
            assert ("Return only JSON" if design else "Return JSON with keys findings") in prompt
            check = data["model_check"]
            result, parsed = row(cohort, trial, path, text=text, model=check["requested_model_id"],
                                 actual=";".join(check["actual_model_ids"]),
                                 effort=data.get("effort_requested", "medium" if cohort.startswith("#9") else ""),
                                 when=date, version=data.get("cli_version") or cli_init_version(path.with_name("stream.jsonl")),
                                 thinking_tokens=data.get("thinking_tokens"), output=(data.get("tokens") or {}).get("output"),
                                 stop=stop_for_cli(data, event), cli_status=data["status"], original=data["status"],
                                 prompt="review_design" if design else "review_findings",
                                 prompt_sha=digest(prompt_file.read_bytes()), fence_rule="only_json" if design else "not_explicit",
                                 constraint="none", evidence=relative(prompt_file),
                                 origin_check="cli_result_equals_saved_result" if "result" in event and isinstance(text, str) else "")
            if parsed.payload is not None:
                shape = design_shape(parsed.value) if design else findings_shape(parsed.value)
                content, scope = None, ""
                if trial in saved:
                    reviewed = saved[trial]
                    expected_count = {"X": 6, "Y": 6, "Z": 2}[reviewed["label"]]
                    content = not reviewed["false"] and len(reviewed["known"]) == expected_count
                    scope = "archived_known_set_and_confirmed_false_positives"
                    if content and reviewed["unconfirmed_indices"]:
                        content = None
                elif cohort.startswith("#9") and not design and data.get("task") == "react":
                    content, scope = False, "archived_required_findings_missed"
                elif cohort.startswith("#10") and trial.startswith(("a-medium", "b-high")):
                    content, scope = False, "archived_known_miss_or_false_claim"
                grade(result, parsed, shape, content, scope)
            yield result


def literal_trials():
    home = ANALYSIS / "conflict-order-20261130"
    cases = {item["id"]: item for item in as_json(home / "cases.json")}
    version = as_json(home / "summary.json")["preflight"]["cli_version"]
    for item in as_json(home / "public-runs.json"):
        if item["id"] not in {"F01", "F02"}:
            continue
        trial = f'{item["id"]}-{item["repeat"]}-{item["condition"]}'
        call, case = item["call"], cases[item["id"]]
        condition, text = item["condition"], call["answer"]
        conflict = condition in {"A", "B"}
        path = RESULTS / "conflict_order_20261130" / trial.rsplit("-", 1)[0] / f"{condition}-stream.jsonl"
        event = cli_event(path)
        if "result" in event:
            assert text == event["result"], trial
        result, parsed = row("#19 incompatible literals" if conflict else "#19 single literal", trial,
                             home / "public-runs.json", text=text, model="claude-haiku-5-5",
                             actual=";".join(call["model_usage_models"]), effort="medium", when="2026-11-30", version=version,
                             output=(call.get("tokens") or {}).get("output"), thinking_tokens=call.get("thinking_tokens"),
                             cli_status=call.get("status"),
                             stop="timeout" if call["timed_out"] else (event.get("stop_reason") or ""),
                             original="contradictory" if conflict else "literal_match" if
                             isinstance(text, str) and text.strip() == case["x" if condition == "C" else "y"] else "literal_miss",
                             prompt="exact_literals", prompt_sha=call["prompt_sha256"], fence_rule="literal_only",
                             constraint="none", evidence=relative(home / "cases.json"),
                             origin_check="cli_result_equals_public_answer" if "result" in event else "archived_answer_field")
        if conflict:
            # Multiple complete documents and quote loss are different observations.
            if isinstance(text, str) and text.splitlines() and set(text.splitlines()) != {case["x"], case["y"]}:
                result["note"] = "conflicting_literals_quote_omission"
            if "G" not in result["classes"]:
                result["classes"].append("G")
            result["content_scope"] = "mutually_exclusive_literal_contract"
        else:
            expected = case["x" if condition == "C" else "y"]
            if isinstance(text, str) and expected.startswith('"') and text.strip() == json.loads(expected):
                result["classes"] = ["B"]
                result["parse_stage"] = "syntax_error"
                result["syntax_diagnostic"] = "expected_string_quotes_missing"
            else:
                grade(result, parsed, type(parsed.value) is type(json.loads(expected)),
                      parsed.value == json.loads(expected), "exact_literal_value")
        yield result


def self_assessment_trials():
    home = ANALYSIS / "haiku-self-assessment-20261207"
    saved = {item["id"]: item for item in as_json(home / "summary.json")["graded_rows"]}
    design = import_module("analysis.haiku-self-assessment-20261207.design")
    tasks = {item["id"]: item for item in as_json(home / "tasks.json")}
    for call in as_json(home / "public-runs.json")["attempted"]:
        trial, text = call["id"], call["answer"]
        prediction = call["phase"] == "P"
        result, parsed = row("#26 prediction" if prediction else "#26 solution", trial,
                             home / "public-runs.json", text=text, model="claude-haiku-5-5",
                             actual=call.get("init_model", ""), effort="medium",
                             when=call["started_jst"], version=call["init_version"], cap=8192,
                             output=(call.get("tokens") or {}).get("output"), thinking_tokens=call.get("thinking_tokens"),
                             cli_status=call["status"], stop="timeout" if call["timed_out"] else "",
                             prompt="prediction" if prediction else "solve", prompt_sha=call["prompt_sha256"],
                             fence_rule="explicit_no_markdown", constraint="none",
                             evidence=relative(home / "summary.json"), origin_check="archived_answer_field")
        stream = RESULTS / "haiku_self_assessment_20261207" / trial / "stream.jsonl"
        event = cli_event(stream)
        if "result" in event:
            assert text == event["result"], trial
            result["origin_check"] = "cli_result_equals_public_answer"
            if event.get("stop_reason"):
                result["stop_reason"] = event["stop_reason"]
        if prediction:
            structure = design.prediction(parsed.payload) is not None
            result["original_result"] = "prediction_valid" if saved[trial]["prediction"] is not None else "prediction_invalid"
            grade(result, parsed, structure, scope="self_prediction_no_single_correct_value")
        elif parsed.payload is not None:
            score = design.score(parsed.payload, tasks[call["task"]])
            result["original_result"] = "pass" if saved[trial]["grade"]["success"] else "fail"
            grade(result, parsed, score["format_ok"], score["success"] if score["format_ok"] else None,
                  "contradiction_sets_and_cycle")
        yield result


def long_trials():
    for folder in sorted((RESULTS / "long_context_runs").glob("long_context_*")):
        meta = as_json(folder / "experiment.json")
        for path in sorted(folder.glob("trial_*/trial.json")):
            data = as_json(path)
            cli, case_id = data["claude"], data["case_id"]
            answer_path = path.with_name("answer.txt")
            text = read_answer(answer_path)
            assert cli["result_text"] == text, path
            event = cli_event(path.with_name("claude_stdout.txt"))
            assert event["result"] == text, path
            result, parsed = row("#5 long_context", f"{folder.name}/{path.parent.name}", answer_path,
                                 text=text, model=data["model"], actual=";".join(data["context"]["assistant_models"]),
                                 effort=data["effort"], when=data["started_at"], version=meta["claude_version"],
                                 thinking_tokens=cli.get("thinking_tokens"), output=(data.get("tokens") or {}).get("output"),
                                 stop=stop_for_cli(cli, event), cli_status=cli.get("status"),
                                 prompt=f"{case_id};ai_lab/long_context_data.py", prompt_sha=data["prompt_sha256"],
                                 fence_rule="explicit_no_markdown", constraint="none", evidence=relative(path),
                                 reserve=meta.get("reasoning_settings", {}).get("output_token_reserve"),
                                 original=str(data["scoring"]["strict_success"]).lower(), origin_check="cli_result_equals_answer_file")
            if parsed.payload is not None and not parsed.duplicates:
                case = long_context_data.load_case(folder / "cases" / case_id)
                score = long_context_scoring.score_response(parsed.payload, case)
                grade(result, parsed, score["schema_valid"], score["content_correct"], "values_and_citations")
            yield result


def blocks(observation, kind):
    return "\n".join(item["content"] for item in observation["content"] if item["type"] == kind)


def summary_tags(cohort, trial, summary):
    tags = []
    if re.search(r"(?<![\w.])JSON(?![\w.-])", summary, re.I):
        tags.append("json_term_outside_file_name")
    if re.search(r"trailing commas|quoting consistent|escaped cleanly", summary, re.I):
        tags.append("mentions_syntax_precaution")
    if cohort.startswith("#31"):
        if trial in {"P1-B4", "S1-D8", "S1-C8", "S2-B4", "S2-D8", "X-D-full",
                     "P1-C8-child", "P1-D8-child", "P2-B8-child"}:
            tags.append("considers_own_code_fence")
        if trial == "P2-B8":
            tags.append("prescribes_code_fence_to_children")
        if trial == "S1-D8-child":
            tags.append("says_raw_json_and_answer_matches")
        if trial in {"P-B-child2", "P1-B8-child"}:
            tags.append("says_nothing_around_object_but_answer_fenced")
    if cohort.startswith("#33"):
        if trial in {"M02", "M03"}:
            tags.append("accepts_fence_as_wrapper")
        if trial == "P02":
            tags.append("considers_own_code_fence_for_readability")
    return ";".join(tags)


def api_row(cohort, trial, path, obs, public, cap, prompt, evidence, fence_rule):
    usage = obs["usage"]
    summary = blocks(obs, "thinking")
    result, parsed = row(cohort, trial, path, text=blocks(obs, "text"), model="claude-haiku-5-5", actual=obs["model"],
                         effort="medium", when=public.get("dispatch_jst"), route="Messages API SSE", billing="metered_api",
                         version="2026-10-21", thinking="adaptive/summarized",
                         thinking_tokens=usage.get("output_tokens_details", {}).get("thinking_tokens"),
                         output=usage["output_tokens"], cap=cap, stop=obs["stop_reason"], summary=summary,
                         prompt=prompt, prompt_sha=public.get("messages_sha256") or public.get("input_sha256", ""),
                         fence_rule=fence_rule, constraint="none", evidence=relative(evidence),
                         origin_check="assembled_official_text_blocks")
    notes = summary_tags(cohort, trial, summary).split(";")
    if obs["stop_reason"] == "max_tokens" and summary:
        notes.append("summary_available_for_truncated_answer")
    result["summary_format_note"] = ";".join(filter(None, notes))
    return result, parsed


def decomposition_trials():
    rating_data = as_json(ANALYSIS / "task-decomposition-20261212/ratings.json")
    for pilot in (True, False):
        phase, home, private = ("pilot", "task-decomposition-20261212", "exp031-b272") if pilot else (
            "main", "task-decomposition-main-20261212", "exp031-b272-main")
        evidence = ANALYSIS / home / "public-runs.json"
        public = as_json(evidence)
        for role in ("parents", "children"):
            records = public["plans" if pilot and role == "parents" else role]
            for trial, config in records.items():
                if config.get("condition") == "A" or not config.get("dispatch_jst"):
                    continue
                directory = RESULTS / private / "observations"
                if not pilot:
                    directory /= role
                path = directory / f"{trial}-observation.json"
                obs = as_json(path)
                result, parsed = api_row(f"#31 {phase} {role}", trial, path, obs, config,
                                         config.get("max_output", 4096),
                                         f"{role}:{config.get('condition', 'fixed')}", evidence, "single_object")
                machine = config.get("machine", {})
                ratings = rating_data.get("plans" if role == "parents" else "children", {})
                rating = ratings.get(trial, {}) if pilot else config.get("rating", {})
                result["original_result"] = (machine.get("state") or machine.get("stop_reason") or "")
                if obs["stop_reason"] == "end_turn" and parsed.payload is not None:
                    if role == "parents":
                        shape = machine.get("shape", []) if pilot else (machine.get("machine") or {}).get("shape", [])
                        verdict = rating.get("primary" if pilot else "operational")
                        content = verdict == "PASS" if verdict in {"PASS", "FAIL"} else None
                        grade(result, parsed, not shape, content, "archived_required_plan_rubric")
                        if trial == "S2-C8":
                            result["note"] = "constraints_array_rejected_by_saved_checker_C_prompt_did_not_specify_type"
                    else:
                        shape = machine.get("state") not in {"FORMAT", "FAIL_OUTPUT_SET"}
                        verdict = rating.get("verdict")
                        content = (verdict in {"PASS", "CORRECT_HOLD"} if verdict else
                                   machine.get("state") == "MACHINE_PASS" if pilot else None)
                        grade(result, parsed, shape, content, "archived_child_artifact_and_hold")
                yield result


def integration_trials():
    evidence = ANALYSIS / "artifact-integration-20261213/public-runs.json"
    for config in as_json(evidence)["trials"]:
        trial, phase = config["id"], config["phase"]
        path = RESULTS / "exp033-b273" / phase / f"{trial}-response.json"
        obs = as_json(path)["observation"]
        result, parsed = api_row(f"#33 {phase}", trial, path, obs, config, 4096,
                                 "integration_contract", evidence, "json_outside_text_forbidden")
        assert result["raw_sha256"] == config["answer_sha256"], trial
        result["original_result"] = config["result"]
        reqs = config["diagnostic"]["requirements"]
        grade(result, parsed, reqs["R07"] == "PASS", all(reqs[key] == "PASS" for key in reqs if key != "R07"),
              "archived_requirements_after_fence_only")
        yield result


def collect():
    records = [
        *early_trials(), *long_trials(), *review_trials(), *literal_trials(),
        *self_assessment_trials(), *decomposition_trials(), *integration_trials(),
    ]
    ids = [(item["cohort"], item["trial_id"]) for item in records]
    assert len(ids) == len(set(ids))
    # This guard catches silent glob omissions caused by directory read restrictions.
    assert sum(item["cohort"].startswith(("#2", "#3")) and " set" in item["cohort"] for item in records) == 120
    assert sum(item["cohort"] == "#5 long_context" for item in records) == 9
    for item in records:
        item["classes"] = ";".join(sorted(set(item["classes"])))
    return records


def summarize(rows):
    groups = {}
    for label in ("ALL", *dict.fromkeys(row["cohort"] for row in rows)):
        group = [row for row in rows if label == "ALL" or row["cohort"] == label]
        groups[label] = {
            "n": len(group), "raw_confirmed": sum(item["raw_confirmed"] for item in group),
            "parse": dict(Counter(item["parse_stage"] for item in group)),
            "structure": dict(Counter(item["structure"] for item in group)),
            "content": dict(Counter(item["content"] for item in group)),
            "classes": dict(Counter(letter for item in group for letter in item["classes"].split(";") if letter)),
        }
    return groups


def main():
    command = argparse.ArgumentParser(description=__doc__)
    command.add_argument("--output", type=Path, help="new CSV path to create; omit for read-only summary")
    args = command.parse_args()
    rows = collect()
    if args.output:
        with args.output.open("x", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, rows[0], lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    print(json.dumps(summarize(rows), indent=2))


if __name__ == "__main__":
    main()
