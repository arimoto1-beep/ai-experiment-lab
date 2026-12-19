"""Run pytest on given files inside the existing sandbox image (no network, read-only code, limits).

Every suite runs in its own container. The code directory is mounted read-only so that code under
test cannot alter test files; only /out (the junit report) and /tmp are writable. Model-written code
is never imported on the host.
"""

from pathlib import Path
import shutil
import subprocess
import uuid
import xml.etree.ElementTree as ET

IMAGE = "ai-lab-agent-worker:1"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SCRATCH = ROOT / "results" / "req008-b347" / "sandbox"
TIMEOUT_SECONDS = 60


def run_pytest(files, args=(), junit=True, timeout=TIMEOUT_SECONDS):
    """files: {relative name: text}. Returns returncode, output, cases [(name, status)], counts."""
    job = SCRATCH / uuid.uuid4().hex[:12]
    work, out = job / "work", job / "out"
    work.mkdir(parents=True)
    out.mkdir()
    try:
        for name, text in files.items():
            (work / name).write_bytes(text.replace("\r\n", "\n").encode("utf-8"))
        name = f"b347-{job.name}"
        cmd = ["docker", "run", "--rm", "--name", name, "--network", "none", "--memory", "256m",
               "--cpus", "1", "--pids-limit", "64", "--read-only", "--tmpfs", "/tmp:rw,size=16m",
               "-e", "PYTHONDONTWRITEBYTECODE=1", "-e", "COLUMNS=80",
               "-v", f"{work}:/work:ro", "-v", f"{out}:/out", "-w", "/work", IMAGE,
               "python", "-m", "pytest", "-q", "-p", "no:cacheprovider"]
        if junit:
            cmd += ["--junitxml=/out/junit.xml", "-o", "junit_family=xunit2"]
        cmd += list(args)
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                                  errors="replace", timeout=timeout)
            rc, output = proc.returncode, proc.stdout + proc.stderr
        except subprocess.TimeoutExpired:
            subprocess.run(["docker", "rm", "-f", name], capture_output=True)
            rc, output = None, "timeout"
        cases = parse_junit(out / "junit.xml") if junit else []
        return {"returncode": rc, "output": output, "cases": cases, "counts": count(cases)}
    finally:
        shutil.rmtree(job, ignore_errors=True)


def parse_junit(path):
    if not path.is_file():
        return []
    cases = []
    for case in ET.parse(path).getroot().iter("testcase"):
        status = "passed"
        for tag in ("failure", "error", "skipped"):
            if case.find(tag) is not None:
                status = {"failure": "failed", "error": "error", "skipped": "skipped"}[tag]
                break
        cases.append((case.get("name"), status))
    return cases


def count(cases):
    totals = {"passed": 0, "failed": 0, "error": 0, "skipped": 0}
    for _, status in cases:
        totals[status] += 1
    totals["total"] = len(cases)
    return totals
