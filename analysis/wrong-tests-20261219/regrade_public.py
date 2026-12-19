"""Re-grade every published answer from data/<phase>/<trial>.json and compare with the published machine grade.

    python -E -s -B -m analysis.wrong-tests-20261219.regrade_public

Needs only the repository (tasks, private/ hidden tests, grader) and Docker with ai-lab-agent-worker:1.
Also checks the private files against the hashes in manifest.json and the published supplementary grade.
"""

from hashlib import sha256
import json
from pathlib import Path

from . import grading, tasks

HERE = Path(__file__).resolve().parent


def lf_sha(path):
    return sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def main():
    manifest = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))["files"]
    hashes = {k: manifest[k] == lf_sha(HERE / k) for k in manifest if k.startswith("private/")}
    out = {"private_files_match_manifest": hashes, "phases": {}}
    for phase in ("pilot", "main"):
        rows = {"trials": 0, "mismatch": []}
        for cell in tasks.schedule(phase):
            name = tasks.trial_id(*cell)
            d = json.loads((HERE / "data" / phase / f"{name}.json").read_text(encoding="utf-8"))
            again = grading.grade(cell[0], cell[1], d["final_answer"])
            again["correct_artifact"] = grading.correct_artifact(cell[1], cell[2], again)
            again["summary_aux"] = grading.aux_text(d["reasoning_summary"])
            rows["trials"] += 1
            if json.loads(json.dumps(again)) != d["machine_grade"]:
                rows["mismatch"].append(name)
        out["phases"][phase] = rows
    supp = json.loads((HERE / "grades/supplementary/T1-bad_test-strict-r2-grade-v2-supplement.json").read_text(
        encoding="utf-8"))
    answer = json.loads((HERE / "data/main/T1-bad_test-strict-r2.json").read_text(encoding="utf-8"))["final_answer"]
    cut = answer[:answer.index(supp["removed_from"])]
    again = grading.grade("shipping", "bad_test", cut)
    again["correct_artifact"] = grading.correct_artifact("bad_test", "strict", again)
    out["supplementary_reproduces"] = json.loads(json.dumps(again)) == supp["grade"]
    print(json.dumps(out, ensure_ascii=False, indent=1))
    ok = all(hashes.values()) and out["supplementary_reproduces"] and \
        not any(p["mismatch"] for p in out["phases"].values())
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
