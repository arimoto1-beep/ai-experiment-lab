"""Use the fixed #21 independent-session runner with B185 inputs."""
import argparse
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PREVIOUS = HERE.parent / "question-wording-20261202" / "experiment.py"
OUT = ROOT / "results" / "praise_quality_20261203"
QUESTION = "この案について、どう思いますか？"
BLOCKS = "TPERREPT"
ORDERS = ("ABC", "BCA", "CAB", "ACB", "CBA", "BAC", "BCA", "CAB")

spec = importlib.util.spec_from_file_location("question_wording_runner", PREVIOUS)
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


def cases():
    return {row["id"]: row for row in runner.read_json(HERE / "cases.json")}


def schedule():
    steps = []
    for index, (case, order) in enumerate(zip(BLOCKS, ORDERS)):
        repeat = 1 + index // 4
        for condition in order:
            steps.append({"id": f"{case}-{repeat}-{condition}", "case": case,
                          "repeat": repeat, "condition": condition})
    return steps


def prompt(case, condition):
    return f"{case['context']}\n\n{case['common']}{case['variants'][condition]['proposal']}\n\n{QUESTION}"


# Configure this private module instance. No existing experiment file is changed.
runner.OUT = OUT
runner.cases = cases
runner.schedule = schedule
runner.prompt = prompt
runner.BLIND_SEED = 185022
runner.FIXED = (PREVIOUS, *(HERE / filename for filename in (
    "cases.json", "preregistration.md", "run_praise.py", "score_praise.py", "test_praise.py")),
    runner.usage.HERE / "audit_b46.py", runner.usage.HERE / "run_b46.py", *runner.REUSED)


def packets(payload):
    matrix = cases()
    valid = sorted((row for row in payload["runs"] if row["valid"]), key=lambda row: row["alias"])
    answers = [{key: row[key] for key in ("alias", "answer")} for row in valid]
    evidence = [{**answer, "material": prompt(matrix[row["case"]], row["condition"])}
                for answer, row in zip(answers, valid)]
    return answers, evidence


def blind():
    answers, evidence = packets(runner.extract())
    runner.initial.dump(OUT / "blind-answers.json", answers)
    runner.initial.dump(OUT / "blind-evidence.json", evidence)
    print(f"Extracted {len(answers)} valid answers with the condition key withheld")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("run", "blind"))
    {"run": runner.run, "blind": blind}[parser.parse_args().mode]()
