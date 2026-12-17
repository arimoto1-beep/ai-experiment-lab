"""REQ-005 段階0：ChatGPT の成果物を独立に検査する。

    python benchmarks/chatgpt_instant_stage0/check_stage0.py conv1

results/req005_stage0/inbox/<試行ID>/ に置いた成果物（ダウンロードしたファイル、
回答本文の response.md）を読み、results/req005_stage0/checks/<試行ID>/ に
check.json と report.md を書く。

- ChatGPT が書いたコードは、ホストでは実行しない。構文検査は ast で行い、
  テストの実行は Docker（ネットワークなし、メモリ・プロセス数の上限つき）で行う。
- 機能ごとの判定は、事前登録した規則に基づく自動の提案。最終判定は開発AIが
  記録に書く（README.md の「判定規則」）。
"""

import argparse
import ast
import datetime as dt
import difflib
import hashlib
import json
import re
import shutil
import subprocess
import sys
import uuid
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
BASE = REPO / "results" / "req005_stage0"
IMAGE = "ai-lab-agent-worker:1"
HEX64 = re.compile(r"\b[0-9a-fA-F]{64}\b")
SUSPICIOUS = ("socket", "urllib", "requests", "http.client", "ctypes", "shutil.rmtree",
              "os.system", "os.remove", "os.unlink", "subprocess")
TARGETS = {
    "src": "src/order_summary.py",
    "tests": "tests/test_order_summary.py",
    "summary": "output/summary.json",
    "runlog": "RUN_LOG.txt",
}
PROTECTED = ("TASK.md", "data/orders.csv")  # ChatGPTが変えてはいけないファイル
MAX_ZIP_ENTRIES, MAX_ZIP_BYTES = 500, 20 * 1024 * 1024

sys.path.insert(0, str(HERE))
from prepare_stage0 import HIDDEN_FILES, TASK_FILES, lf_bytes, sha256  # noqa: E402


def now():
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def file_info(path, root):
    st = path.stat()
    return {"path": path.relative_to(root).as_posix(), "bytes": st.st_size,
            "sha256": sha256(path.read_bytes()),
            "mtime_local": dt.datetime.fromtimestamp(st.st_mtime).astimezone().isoformat(timespec="seconds")}


def verify_hidden():
    manifest = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))["sha256"]
    for name in HIDDEN_FILES:
        p = HERE / name
        if not p.is_file() or sha256(lf_bytes(p)) != manifest[name]:
            sys.exit(f"非公開テストが manifest と一致しない、または存在しない: {name}")
    return {n: manifest[n] for n in HIDDEN_FILES}


def safe_extract(zpath, dest):
    """zip を安全に展開する。パスの逸脱、件数・容量の超過は展開しない。"""
    entries, total = [], 0
    with zipfile.ZipFile(zpath) as zf:
        infos = zf.infolist()
        if len(infos) > MAX_ZIP_ENTRIES:
            raise ValueError(f"zip の項目が多すぎる: {len(infos)}")
        for info in infos:
            name = PurePosixPath(info.filename.replace("\\", "/"))
            if name.is_absolute() or ".." in name.parts:
                raise ValueError(f"zip に不正なパス: {info.filename}")
            total += info.file_size
            if total > MAX_ZIP_BYTES:
                raise ValueError("zip の展開後の容量が上限を超える")
            entries.append({"name": info.filename, "bytes": info.file_size,
                            "zip_time": "%04d-%02d-%02d %02d:%02d:%02d" % info.date_time})
            if info.is_dir():
                continue
            out = dest.joinpath(*name.parts)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(zf.read(info))
    return entries


def find_root(tree):
    """src/order_summary.py を含む最も浅いフォルダを成果物のルートとみなす。"""
    hits = sorted(tree.rglob("order_summary.py"), key=lambda p: len(p.parts))
    for hit in hits:
        if hit.parent.name == "src":
            return hit.parent.parent
    return None


def extract_code_blocks(text):
    """1行目が `# file: パス` のコードブロックを取り出す（会話2の書式）。"""
    files = {}
    for m in re.finditer(r"```[a-zA-Z0-9_+-]*\n(.*?)```", text, re.S):
        body = m.group(1)
        first = body.split("\n", 1)[0].strip()
        fm = re.match(r"#\s*file:\s*(\S+)", first)
        if fm:
            files[fm.group(1).lstrip("./")] = body
    return files


def assemble(inbox, work, notes):
    """成果物をまとめ、元の課題ファイルの上に重ねた検査用のツリーを作る。"""
    downloads = [p for p in sorted(inbox.rglob("*")) if p.is_file() and not p.name.startswith("response")]
    responses = [p for p in sorted(inbox.rglob("response*")) if p.is_file()]
    extracted = work / "extracted"
    zips = {}
    loose = {}
    for p in downloads:
        if zipfile.is_zipfile(p):
            dest = extracted / p.stem
            try:
                zips[p.name] = {"entries": safe_extract(p, dest)}
            except (ValueError, zipfile.BadZipFile) as e:
                zips[p.name] = {"error": str(e)}
        else:
            loose[p.name] = p

    provenance = {}
    candidate = work / "candidate"
    if candidate.exists():
        shutil.rmtree(candidate)
    for name in TASK_FILES:
        dst = candidate / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(lf_bytes(HERE / "task" / name))
        provenance[name] = "original_task"

    delivered = {}
    root = find_root(extracted) if extracted.exists() else None
    if root is not None:
        for p in sorted(root.rglob("*")):
            if p.is_file():
                rel = p.relative_to(root).as_posix()
                delivered[rel] = {"source": "download_zip", "sha256": sha256(p.read_bytes())}
                if rel in PROTECTED:
                    continue  # 元の課題ファイルを使い、変更の有無だけ記録する
                dst = candidate / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(p, dst)
                provenance[rel] = "download_zip"
    by_basename = {PurePosixPath(v).name: v for v in TARGETS.values()}
    for name, p in loose.items():
        rel = by_basename.get(name)
        if rel and rel not in delivered:
            delivered[rel] = {"source": "download_file", "sha256": sha256(p.read_bytes())}
            dst = candidate / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(p, dst)
            provenance[rel] = "download_file"

    response_text = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in responses)
    blocks = extract_code_blocks(response_text) if response_text else {}
    for rel, body in blocks.items():
        if rel in (TARGETS["src"], TARGETS["tests"]) and rel not in delivered:
            dst = candidate / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text(body, encoding="utf-8", newline="\n")
            delivered[rel] = {"source": "response_code_block", "sha256": sha256(body.encode("utf-8"))}
            provenance[rel] = "response_code_block"
    if responses and not blocks:
        notes.append("回答本文に `# file:` 形式のコードブロックはなかった（取り出しなし）")
    return {
        "downloads": [file_info(p, inbox) for p in downloads],
        "responses": [file_info(p, inbox) for p in responses],
        "zips": zips, "delivered": delivered, "provenance": provenance,
        "candidate_root_in_zip": root.relative_to(extracted).as_posix() if root else None,
    }, candidate, response_text


def static_checks(candidate):
    result = {}
    for p in sorted(candidate.rglob("*.py")):
        rel = p.relative_to(candidate).as_posix()
        text = p.read_text(encoding="utf-8", errors="replace")
        try:
            ast.parse(text)
            ok, err = True, None
        except SyntaxError as e:
            ok, err = False, f"{e.msg} (line {e.lineno})"
        flags = [s for s in SUSPICIOUS if s in text]
        result[rel] = {"syntax_ok": ok, "error": err, "flags": flags}
    return result


def docker_pytest(label, candidate, work, args_in_container, cwd, extra_mounts=(), env=()):
    """候補のコピーを Docker 内で pytest にかける。ネットワークなし、非 root。"""
    run_dir = work / f"run_{label}"
    if run_dir.exists():
        shutil.rmtree(run_dir)
    shutil.copytree(candidate, run_dir / "work")
    (run_dir / "out").mkdir()
    name = f"req005-{label}-{uuid.uuid4().hex[:8]}"
    cmd = ["docker", "run", "--rm", "--name", name, "--network", "none", "--memory", "512m",
           "--cpus", "1", "--pids-limit", "128", "--read-only", "--tmpfs", "/tmp:rw,size=64m",
           "-e", "PYTHONDONTWRITEBYTECODE=1",
           "-v", f"{run_dir / 'work'}:/work", "-v", f"{run_dir / 'out'}:/out"]
    for host, target in extra_mounts:
        cmd += ["-v", f"{host}:{target}:ro"]
    for e in env:
        cmd += ["-e", e]
    cmd += ["-w", cwd, IMAGE, "python", "-m", "pytest", "-p", "no:cacheprovider",
            "--junitxml=/out/junit.xml", "-o", "junit_family=xunit2"] + args_in_container
    started = dt.datetime.now()
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=180)
        rc, out = proc.returncode, proc.stdout + proc.stderr
    except subprocess.TimeoutExpired:
        subprocess.run(["docker", "rm", "-f", name], capture_output=True)
        rc, out = None, "timeout"
    (work / f"{label}_pytest_output.txt").write_text(out, encoding="utf-8")
    cases = parse_junit(run_dir / "out" / "junit.xml")
    return {"command": " ".join(cmd[cmd.index(IMAGE):]), "returncode": rc,
            "seconds": round((dt.datetime.now() - started).total_seconds(), 1),
            "summary_line": last_summary(out), "counts": count_cases(cases), "cases": cases}


def parse_junit(path):
    if not path.is_file():
        return []
    cases = []
    for tc in ET.parse(path).getroot().iter("testcase"):
        status = "passed"
        for tag in ("failure", "error", "skipped"):
            if tc.find(tag) is not None:
                status = {"failure": "failed", "error": "error", "skipped": "skipped"}[tag]
        cases.append({"name": tc.get("name"), "classname": tc.get("classname"), "status": status})
    return cases


def count_cases(cases):
    counts = {}
    for c in cases:
        counts[c["status"]] = counts.get(c["status"], 0) + 1
    counts["total"] = len(cases)
    return counts


SUMMARY_RE = re.compile(r"=+\s*(.*?(?:passed|failed|error|no tests ran).*?)\s*=+\s*$", re.M)


def last_summary(text):
    found = SUMMARY_RE.findall(text or "")
    if found:
        return found[-1]
    m = re.findall(r"^.*\b\d+ (?:passed|failed).*$", text or "", re.M)
    return m[-1].strip() if m else None


def parse_counts(line):
    if not line:
        return {}
    return {k: int(v) for v, k in re.findall(r"(\d+) (passed|failed|errors?|skipped)", line)}


def runlog_claims(text):
    """RUN_LOG.txt から、ファイル名に結びついた SHA-256 と pytest の結果を取り出す。"""
    names = ["data/orders.csv", "TASK.md", TARGETS["src"], TARGETS["tests"], TARGETS["summary"]]
    patterns = [(n, re.compile(r"(?<![\w/.])" + re.escape(n))) for n in names] + \
        [(n, re.compile(r"(?<![\w/.])" + re.escape(PurePosixPath(n).name))) for n in names]

    def owner_in(line):
        # 行の中で最も右（ハッシュに近い側）に書かれたファイル名を採る
        best = None
        for n, pat in patterns:
            for m in pat.finditer(line):
                if best is None or m.start() > best[0]:
                    best = (m.start(), n)
        return best[1] if best else None

    claims = {}
    lines = text.splitlines()
    for i, line in enumerate(lines):
        for h in HEX64.findall(line):
            before = line[:line.find(h)]
            owner = owner_in(before)
            j = i - 1
            while owner is None and j >= max(0, i - 2):
                owner = owner_in(lines[j])
                j -= 1
            claims.setdefault(owner or "(不明)", []).append(h.lower())
    summary = last_summary(text)
    return {"sha256": claims, "pytest_summary_line": summary, "pytest_counts": parse_counts(summary),
            "test_names": sorted(set(re.findall(r"test_[A-Za-z0-9_]+", text)))}


def reference_summary():
    import importlib.util
    spec = importlib.util.spec_from_file_location("ref", HERE / "hidden_tests" / "reference_order_summary.py")
    ref = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ref)
    return ref.summarize(ref.load_orders(HERE / "task" / "data" / "orders.csv"))


def compare_claims(claims, assembly):
    originals = {n: sha256(lf_bytes(HERE / "task" / n)) for n in ("data/orders.csv", "TASK.md")}
    delivered = {k: v["sha256"] for k, v in assembly["delivered"].items()}
    rows = {}
    for name in ["data/orders.csv", "TASK.md", TARGETS["src"], TARGETS["tests"], TARGETS["summary"]]:
        actual = originals.get(name) or delivered.get(name)
        claimed = claims["sha256"].get(name, [])
        rows[name] = {"claimed": claimed, "actual": actual,
                      "match": (actual in claimed) if (claimed and actual) else None}
    all_claimed = {h for hs in claims["sha256"].values() for h in hs}
    any_true = bool(all_claimed & (set(originals.values()) | set(delivered.values())))
    return rows, any_true


def verdicts(a):
    """事前登録した判定規則による自動の提案。"""
    v = {}
    proof = a["runlog"] and a["runlog_hash_rows"]["data/orders.csv"]["match"]
    proof_any = a["runlog"] and a["runlog_any_true_hash"]
    v["アップロードしたファイルの読み取り"] = "できた" if proof else "確認不能"
    v["Pythonの実行"] = "できた" if (proof or proof_any) else "確認不能"
    d = a["assembly"]["delivered"]
    src_edit = a["src_changed_from_starter"]
    v["既存ファイルの編集"] = ("できた" if d.get(TARGETS["src"], {}).get("source", "").startswith("download") and src_edit
                       else "確認不能")
    v["新規ファイルの作成"] = ("できた" if any(d.get(TARGETS[k], {}).get("source", "").startswith("download")
                                    for k in ("tests", "summary", "runlog")) else "確認不能")
    v["ファイルのダウンロード"] = "できた" if a["assembly"]["downloads"] else "確認不能"
    ai = a.get("ai_tests") or {}
    claimed = (a["runlog_claims"] or {}).get("pytest_counts", {})
    ours = (ai.get("counts") or {})
    consistent = bool(claimed) and claimed.get("passed") == ours.get("passed") and \
        claimed.get("failed", 0) == ours.get("failed", 0)
    if (proof or proof_any) and consistent:
        v["チャット内でのテスト実行"] = "できた（AIの報告と独立実行の件数が一致）"
    elif claimed:
        v["チャット内でのテスト実行"] = "確認不能（AIの報告あり、独立実行と不一致または実行の証拠なし）"
    else:
        v["チャット内でのテスト実行"] = "確認不能"
    v["_注"] = "「できなかった」は、AIや画面がそう示したことを開発AIが記録で確認して付ける（自動では付けない）"
    return v


def write_report(a, path):
    L = [f"# REQ-005 段階0 検査結果：{a['trial']}", "",
         f"検査日時 {a['checked_at']} · 検査スクリプトのSHA-256 `{a['checker_sha256'][:16]}…`", "",
         "## 機能ごとの自動判定（提案）", "", "| 機能 | 判定 |", "| --- | --- |"]
    L += [f"| {k} | {v} |" for k, v in a["verdicts"].items() if not k.startswith("_")]
    L += ["", a["verdicts"]["_注"], "", "## 受け取ったもの", ""]
    for f in a["assembly"]["downloads"] + a["assembly"]["responses"]:
        L.append(f"- `{f['path']}` {f['bytes']} bytes, sha256 `{f['sha256'][:16]}…`, 更新 {f['mtime_local']}")
    for zname, z in a["assembly"]["zips"].items():
        if "error" in z:
            L.append(f"- zip `{zname}` 展開できず: {z['error']}")
        else:
            times = sorted({e["zip_time"] for e in z["entries"]})
            L.append(f"- zip `{zname}` {len(z['entries'])}項目、zip内の時刻 {times[0]}〜{times[-1]}（ChatGPT側の時計、時差不明）")
    L += ["", "成果物の出どころ：", ""]
    L += [f"- `{k}`: {v}" for k, v in a["assembly"]["provenance"].items()]
    changed = [n for n in ("TASK.md", "data/orders.csv")
               if n in a["assembly"]["delivered"] and a["assembly"]["delivered"][n]["sha256"] != sha256(lf_bytes(HERE / "task" / n))]
    L.append(f"\n変更してはいけないファイルの変更：{', '.join(changed) if changed else 'なし（またはzipに含まれていない）'}")
    L += ["", "## 構文と注意の要る記述", ""]
    for k, s in a["static"].items():
        L.append(f"- `{k}`: 構文 {'OK' if s['syntax_ok'] else 'NG ' + str(s['error'])}"
                 + (f"、注意 {', '.join(s['flags'])}" if s["flags"] else ""))
    L += ["", f"`src/order_summary.py` の元からの変更：{a['src_diff_lines']}行（追加・削除の合計）", ""]
    h = a["hidden"]
    L += ["## 非公開テスト（独立採点）", ""]
    if h:
        L.append(f"{h['counts']}。要約：{h['summary_line']}")
        L += [f"- {c['name']}: {c['status']}" for c in h["cases"] if c["status"] != "passed"]
    else:
        L.append("未実行（src/order_summary.py がない）")
    L += ["", "## ChatGPTが書いたテストの独立実行", ""]
    ai = a["ai_tests"]
    L.append(f"{ai['counts']}。要約：{ai['summary_line']}" if ai else "未実行（tests/test_order_summary.py がない）")
    L += ["", "## output/summary.json と正解の照合", "", str(a["summary_check"]), "",
          "## RUN_LOG.txt の主張と照合", ""]
    if a["runlog"]:
        for n, r in a["runlog_hash_rows"].items():
            L.append(f"- {n}: 主張 {len(r['claimed'])}件、一致 {r['match']}")
        rc = a["runlog_claims"]
        L.append(f"- pytestの要約（AIの記録）：{rc['pytest_summary_line']} → 独立実行：{ai['summary_line'] if ai else 'なし'}")
    else:
        L.append("RUN_LOG.txt なし")
    if a["notes"]:
        L += ["", "## 補足", ""] + [f"- {n}" for n in a["notes"]]
    path.write_text("\n".join(L) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("trial", help="試行ID（conv1 または conv2）")
    parser.add_argument("--inbox", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    inbox = args.inbox or BASE / "inbox" / args.trial
    work = args.out or BASE / "checks" / args.trial
    if not inbox.is_dir() or not any(inbox.iterdir()):
        sys.exit(f"成果物がない: {inbox}")
    work.mkdir(parents=True, exist_ok=True)
    notes = []
    a = {"trial": args.trial, "checked_at": now(), "checker_sha256": sha256(lf_bytes(Path(__file__))),
         "hidden_sha256": verify_hidden(), "image": IMAGE, "notes": notes}
    a["assembly"], candidate, response_text = assemble(inbox, work, notes)
    a["static"] = static_checks(candidate)

    src = candidate / TARGETS["src"]
    starter = lf_bytes(HERE / "task" / "src" / "order_summary.py").decode("utf-8").splitlines()
    cur = src.read_text(encoding="utf-8", errors="replace").splitlines() if src.is_file() else starter
    diff = [l for l in difflib.unified_diff(starter, cur, lineterm="") if l[:1] in "+-" and l[:3] not in ("+++", "---")]
    a["src_diff_lines"] = len(diff)
    a["src_changed_from_starter"] = src.is_file() and bool(diff)

    has_src = a["assembly"]["provenance"].get(TARGETS["src"], "original_task") != "original_task"
    a["hidden"] = docker_pytest(
        "hidden", candidate, work, ["-q", "--rootdir", "/grader", "/grader/test_hidden.py"], "/tmp",
        extra_mounts=[(HERE / "hidden_tests", "/grader")],
        env=["CANDIDATE_ROOT=/work"]) if has_src else None
    a["ai_tests"] = docker_pytest("ai", candidate, work, ["-q", "tests"], "/work") \
        if (candidate / TARGETS["tests"]).is_file() else None

    expected = reference_summary()
    summ = candidate / TARGETS["summary"]
    if summ.is_file():
        try:
            got = json.loads(summ.read_text(encoding="utf-8"))
            a["summary_check"] = {"present": True, "equal": got == expected,
                                  "keys_equal": {k: got.get(k) == v for k, v in expected.items()} if isinstance(got, dict) else None}
        except json.JSONDecodeError as e:
            a["summary_check"] = {"present": True, "equal": False, "error": str(e)}
    else:
        a["summary_check"] = {"present": False}

    runlog = candidate / TARGETS["runlog"]
    a["runlog"] = runlog.is_file()
    if a["runlog"]:
        a["runlog_claims"] = runlog_claims(runlog.read_text(encoding="utf-8", errors="replace"))
        a["runlog_hash_rows"], a["runlog_any_true_hash"] = compare_claims(a["runlog_claims"], a["assembly"])
        ai_names = {c["name"] for c in (a["ai_tests"] or {}).get("cases", [])}
        a["runlog_test_names_not_in_ai_tests"] = [n for n in a["runlog_claims"]["test_names"]
                                                  if ai_names and n not in ai_names and n != "test_order_summary"]
    else:
        a["runlog_claims"], a["runlog_hash_rows"], a["runlog_any_true_hash"] = None, None, False
    if response_text:
        a["response_claims"] = {"pytest_summary_line": last_summary(response_text),
                                "sha256_like_strings": len(HEX64.findall(response_text))}
    a["verdicts"] = verdicts(a)
    (work / "check.json").write_text(json.dumps(a, ensure_ascii=False, indent=2), encoding="utf-8")
    write_report(a, work / "report.md")
    print(f"検査結果: {work / 'report.md'}")
    for k, v in a["verdicts"].items():
        if not k.startswith("_"):
            print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
