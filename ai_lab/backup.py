"""Git 管理外の研究データ（results/ の生データ、非公開テストなど）のバックアップ。

    python -X utf8 -m ai_lab.backup create --dest F:\\ai-experiment-lab-backup
    python -X utf8 -m ai_lab.backup verify <ZIP>
    python -X utf8 -m ai_lab.backup restore-test <ZIP> --into <空のフォルダー> [--compare-source]

- 保存先に「日付-時刻」の名前で ZIP、ファイル単位の SHA-256 一覧（.manifest.json）、ZIP 自体の SHA-256（.zip.sha256）を作る。
- 対象は Git が管理していないファイルの全部。除外するのは下の規則に当たるものだけで、除外した場所と理由は一覧に残す。
- 読めない場所、作業中に変わったファイル、照合の不一致が一つでもあれば失敗（終了コード 1）とし、正式な名前の ZIP を作らない。
- 既存の世代を上書き・削除する処理はない。復元先には、リポジトリの外の空のフォルダーしか使えない。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from itertools import islice
from pathlib import Path

FORMAT = "ai-experiment-lab-backup/1"
MANIFEST_NAME = "BACKUP-MANIFEST.json"
THREADS, CHUNK = 16, 512

CACHE_DIRS = {"__pycache__", ".pytest_cache", ".ruff_cache", ".mypy_cache", "node_modules"}
CACHE_SUFFIXES = {".pyc", ".pyo"}
# 再生成できるもの。内容を確かめたうえで、場所を名指しして除外する（名前の型では除外しない）。
REGENERABLE = {
    "results/exp024_test_deps": "pip で入れ直せるテスト用の依存パッケージ",
    "results/exp023-pytest": "pytest の一時フォルダー",
    "results/exp024_pytest_run": "pytest の一時フォルダー",
    "results/exp024_pytest_verified": "pytest の一時フォルダー",
    "results/pytest-exp026-20261208": "pytest の一時フォルダー",
    "results/pytest-exp028-e704678759be4368b3bc9053895607d0": "pytest の一時フォルダー",
}
# 権限不足で中身を確認できていない、pytest の一時フォルダーとみられる場所（2027-01-02 時点）。
UNREADABLE = {
    "results/commit-validation-20261014-22c07b9f793e427bb2919bf45e673033",
    "results/inventory-full-validation",
    "results/inventory-validation",
    "results/pytest-agentic-dev",
    "results/pytest-agentic-full",
    "results/pytest_exp020_20261201",
}
CREDENTIAL_NAMES = re.compile(
    r"^(\.env(\..+)?|\.netrc|\.npmrc|\.pypirc|\.credentials\.json|credentials(\.json)?|\.claude\.json|auth\.json|id_(rsa|ed25519|ecdsa)|.+\.(pem|key|pfx|p12))$",
    re.IGNORECASE)
# 応答に含まれる推論の署名（数百文字以上の英数字の列）の途中に偶然当たらないよう、前後の区切りと大文字小文字を見る。
CREDENTIAL_CONTENT = re.compile(
    rb"(?<![A-Za-z0-9+/=_-])(?:sk-ant-[A-Za-z0-9_-]{20,}|sk-(?:proj|svcacct|admin)-[A-Za-z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9]{36}"
    rb"|github_pat_[A-Za-z0-9_]{30,}|AIza[0-9A-Za-z_-]{35}|AKIA[0-9A-Z]{16})(?![A-Za-z0-9+/=_-])"
    rb"|-----BEGIN [A-Z ]*PRIVATE KEY-----"
    rb"|(?i:\"(?:access_?token|refresh_?token|client_secret)\"\s*:\s*\"[^\"]{16,}\")")


class BackupError(Exception):
    """バックアップ・照合・復元テストの失敗。"""


def long_path(path: Path | str) -> str:
    """Windows の 260 文字制限を受けない形の絶対パス。"""
    full = os.path.abspath(path)
    return "\\\\?\\" + full if os.name == "nt" and not full.startswith("\\\\") else full


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    with open(long_path(path), "rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def git(root: Path, *args: str) -> str:
    done = subprocess.run(["git", "-c", "core.quotepath=off", *args], cwd=root, capture_output=True)
    if done.returncode:
        raise BackupError(f"git {args[0]} に失敗: {done.stderr.decode('utf-8', 'replace').strip()}")
    return done.stdout.decode("utf-8")


def untracked_paths(root: Path) -> list[str]:
    """Git が管理していない場所（無視対象を含む）。フォルダー全体が管理外なら、そのフォルダー1件で返る。"""
    entries = git(root, "status", "--ignored", "--porcelain=v1", "-z", "--no-renames").split("\0")
    return sorted(entry[3:].rstrip("/") for entry in entries if entry[:2] in ("!!", "??"))


def excluded_dir(root: Path, rel: str, known_unreadable: set[str]) -> str | None:
    name = rel.rsplit("/", 1)[-1]
    if name in CACHE_DIRS:
        return "キャッシュ"
    if rel in REGENERABLE:
        return REGENERABLE[rel]
    if rel in known_unreadable:
        return "権限不足で読めない既知のフォルダー（中身は未確認）"
    if rel == ".claude/worktrees":
        return "Git の worktree（中身は Git 管理）"
    if os.path.isfile(long_path(root / rel / "pyvenv.cfg")):
        return "Python の仮想環境"
    return None


def collect(root: Path, known_unreadable: set[str] = UNREADABLE):
    """(ファイル, 空フォルダー, 除外, 読めない場所) を返す。"""
    files: list[str] = []
    empty: list[str] = []
    excluded: list[dict] = []
    errors: list[str] = []

    def add_file(rel: str) -> None:
        name = rel.rsplit("/", 1)[-1]
        if os.path.splitext(name)[1].lower() in CACHE_SUFFIXES:
            return
        if CREDENTIAL_NAMES.match(name):
            excluded.append({"path": rel, "reason": "認証情報とみられるファイル名"})
        else:
            files.append(rel)

    def walk(rel: str) -> None:
        reason = excluded_dir(root, rel, known_unreadable)
        if reason:
            excluded.append({"path": rel + "/", "reason": reason})
            return
        try:
            with os.scandir(long_path(root / rel)) as listing:
                entries = sorted(listing, key=lambda entry: entry.name)
        except OSError as error:
            errors.append(f"{rel}: {error.strerror or error}")
            return
        if not entries:
            empty.append(rel)
        for entry in entries:
            child = f"{rel}/{entry.name}"
            if entry.is_symlink() or entry.is_junction():
                errors.append(f"{child}: リンクは保存できない")
            elif entry.is_dir():
                walk(child)
            else:
                add_file(child)

    for top in untracked_paths(root):
        walk(top) if os.path.isdir(long_path(root / top)) else add_file(top)
    return files, empty, excluded, errors


def read_source(root: Path, rel: str) -> tuple[str, bytes | None, os.stat_result | None, str | None]:
    path = long_path(root / rel)
    try:
        before = os.stat(path)
        with open(path, "rb") as handle:
            data = handle.read()
        after = os.stat(path)
    except OSError as error:
        return rel, None, None, f"{rel}: {error.strerror or error}"
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns) or len(data) != after.st_size:
        return rel, None, None, f"{rel}: 読み取り中に変わった"
    return rel, data, after, None


def in_chunks(items, size):
    iterator = iter(items)
    while chunk := list(islice(iterator, size)):
        yield chunk


def zip_time(mtime: float) -> tuple:
    moment = datetime.fromtimestamp(mtime)
    return max(moment.timetuple()[:6], (1980, 1, 1, 0, 0, 0))


def verify_zip(path: Path, manifest: dict | None = None) -> dict:
    """ZIP を読み直し、全ファイルを一覧の SHA-256 と照合する。一覧を返す。"""
    try:
        with zipfile.ZipFile(path) as archive:
            inside = json.loads(archive.read(MANIFEST_NAME))
            if inside.get("format") != FORMAT:
                raise BackupError("一覧の形式が違う")
            if manifest is not None and manifest != inside:
                raise BackupError("ZIP の中の一覧と外の一覧が違う")
            expected = {item["path"]: item for item in inside["files"]}
            names = [name for name in archive.namelist() if not name.endswith("/") and name != MANIFEST_NAME]
            if len(names) != len(set(names)) or set(names) != set(expected):
                raise BackupError("ZIP のファイル名と一覧が一致しない")
            for name in names:
                data = archive.read(name)
                if len(data) != expected[name]["size"] or sha256(data) != expected[name]["sha256"]:
                    raise BackupError(f"内容が一覧と違う: {name}")
    except (OSError, zipfile.BadZipFile, KeyError, ValueError, EOFError) as error:
        raise BackupError(f"ZIP を読めない: {error}") from error
    except Exception as error:  # zlib.error など、壊れた圧縮データ
        if isinstance(error, BackupError):
            raise
        raise BackupError(f"ZIP を展開できない: {type(error).__name__}: {error}") from error
    return inside


def sidecars(archive: Path) -> tuple[Path, Path]:
    return archive.with_suffix(".manifest.json"), archive.with_suffix(".zip.sha256")


def verify(archive: Path) -> dict:
    """保存済みの1世代を、ZIP 自体のハッシュ、外の一覧、中の全ファイルの順に照合する。"""
    manifest_path, hash_path = sidecars(archive)
    try:
        recorded = hash_path.read_text(encoding="utf-8").split()[0]
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        actual = sha256_file(archive)
    except (OSError, IndexError, ValueError) as error:
        raise BackupError(f"ハッシュまたは一覧を読めない: {error}") from error
    if actual != recorded:
        raise BackupError("ZIP 自体の SHA-256 が記録と違う")
    return verify_zip(archive, manifest)


def create(root: Path, dest: Path, known_unreadable: set[str] = UNREADABLE) -> tuple[Path, dict]:
    root, dest = root.resolve(), dest.resolve()
    if dest == root or root in dest.parents:
        raise BackupError("保存先はリポジトリの外にする")
    started = datetime.now().astimezone()
    files, empty, excluded, errors = collect(root, known_unreadable)
    if errors:
        raise BackupError("読めない場所がある:\n  " + "\n  ".join(errors))
    if not files:
        raise BackupError("保存するファイルがない")
    dest.mkdir(parents=True, exist_ok=True)
    final = dest / f"ai-experiment-lab-{started:%Y%m%d-%H%M%S}.zip"
    partial = final.with_name(final.stem + ".partial")
    if final.exists() or partial.exists():
        raise BackupError(f"同名のファイルがある: {final.name}")

    records: list[dict] = []
    stats: dict[str, tuple[int, int]] = {}
    try:
        with zipfile.ZipFile(partial, "x", zipfile.ZIP_DEFLATED, compresslevel=6) as archive, ThreadPoolExecutor(THREADS) as pool:
            for chunk in in_chunks(files, CHUNK):
                for rel, data, stat, error in pool.map(lambda item: read_source(root, item), chunk):
                    if error:
                        raise BackupError(error)
                    if CREDENTIAL_CONTENT.search(data):
                        excluded.append({"path": rel, "reason": "認証情報とみられる文字列を含む"})
                        continue
                    info = zipfile.ZipInfo(rel, zip_time(stat.st_mtime))
                    info.compress_type = zipfile.ZIP_DEFLATED
                    archive.writestr(info, data)
                    stats[rel] = (stat.st_size, stat.st_mtime_ns)
                    records.append({"path": rel, "size": len(data), "sha256": sha256(data),
                                    "mtime": datetime.fromtimestamp(stat.st_mtime).astimezone().isoformat(timespec="seconds")})
            for rel in empty:
                archive.writestr(zipfile.ZipInfo(rel + "/"), b"")
            manifest = {
                "format": FORMAT, "created": started.isoformat(timespec="seconds"),
                "git_head": git(root, "rev-parse", "HEAD").strip(),
                "file_count": len(records), "total_bytes": sum(item["size"] for item in records),
                "files": records, "empty_directories": empty, "excluded": excluded,
            }
            archive.writestr(MANIFEST_NAME, json.dumps(manifest, ensure_ascii=False, indent=1), zipfile.ZIP_DEFLATED)

        verify_zip(partial, manifest)
        # 作業中に元のデータが増減・変化していないこと
        again, _, _, errors = collect(root, known_unreadable)
        skipped = {item["path"] for item in excluded}
        changed = sorted(set(again).symmetric_difference(files))
        for rel in set(again) & set(files) - skipped:
            stat = os.stat(long_path(root / rel))
            if stats[rel] != (stat.st_size, stat.st_mtime_ns):
                changed.append(rel)
        if errors or changed:
            raise BackupError("作業中に元のデータが変わった: " + ", ".join((errors + changed)[:10]))
        digest = sha256_file(partial)
        partial.rename(final)
        manifest_path, hash_path = sidecars(final)
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
        hash_path.write_text(f"{digest}  {final.name}\n", encoding="utf-8")
        verify(final)
    except BaseException as error:
        if final.exists():  # 改名後の書き込み・照合で失敗した場合も、正式な世代に見せない
            final.rename(partial)
        if isinstance(error, (OSError, zipfile.LargeZipFile)):
            raise BackupError(f"書き込みに失敗: {error}（途中のファイル: {partial}）") from error
        raise
    return final, manifest


def restore_test(archive: Path, into: Path, root: Path, compare_source: bool) -> dict:
    """空のフォルダーへ復元し、書き出したファイルを読み直して一覧と照合する。元のデータには書き込まない。"""
    into, root = into.resolve(), root.resolve()
    if into == root or root in into.parents or into in root.parents:
        raise BackupError("復元先はリポジトリの外にする")
    if into.exists() and any(into.iterdir()):
        raise BackupError(f"復元先が空でない: {into}")
    manifest = verify(archive)
    targets = [item["path"] for item in manifest["files"]] + manifest["empty_directories"]
    for rel in targets:
        if rel.startswith(("/", "\\")) or ":" in rel or ".." in rel.replace("\\", "/").split("/"):
            raise BackupError(f"復元先の外を指すパスがある: {rel}")
    try:
        into.mkdir(parents=True, exist_ok=True)
        for folder in sorted({os.path.dirname(item["path"]) for item in manifest["files"]} | set(manifest["empty_directories"])):
            os.makedirs(long_path(into / folder), exist_ok=True)
        with zipfile.ZipFile(archive) as source:
            for item in manifest["files"]:
                with open(long_path(into / item["path"]), "xb") as handle:
                    handle.write(source.read(item["path"]))

        def check(item: dict) -> str | None:
            if sha256_file(into / item["path"]) != item["sha256"]:
                return f"復元後の内容が違う: {item['path']}"
            if compare_source and sha256_file(root / item["path"]) != item["sha256"]:
                return f"元のデータと違う: {item['path']}"
            return None

        with ThreadPoolExecutor(THREADS) as pool:
            problems = [problem for problem in pool.map(check, manifest["files"]) if problem]
    except OSError as error:
        raise BackupError(f"復元に失敗: {error}") from error
    if problems:
        raise BackupError("\n  ".join([f"不一致 {len(problems)} 件", *problems[:10]]))
    return manifest


def summary(manifest: dict) -> str:
    return f"{manifest['file_count']:,} 件、{manifest['total_bytes']:,} バイト"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m ai_lab.backup", description="Git 管理外の研究データのバックアップ")
    parser.add_argument("--root", type=Path, help="対象のフォルダー（既定: 主フォルダー。worktree で動かした場合も同じ）")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("create", help="新しい世代を作り、読み直して照合する").add_argument("--dest", type=Path, required=True)
    commands.add_parser("verify", help="保存済みの世代を照合する").add_argument("archive", type=Path)
    restore = commands.add_parser("restore-test", help="空のフォルダーへ復元して照合する")
    restore.add_argument("archive", type=Path)
    restore.add_argument("--into", type=Path, required=True)
    restore.add_argument("--compare-source", action="store_true", help="現在の元データとも照合する")
    args = parser.parse_args(argv)
    try:
        here = Path(__file__).resolve().parent
        args.root = args.root or Path(git(here, "rev-parse", "--path-format=absolute", "--git-common-dir").strip()).parent
        if args.command == "create":
            archive, manifest = create(args.root, args.dest)
            print(f"成功: {archive}（{archive.stat().st_size:,} バイト）\n保存: {summary(manifest)}\n除外: {len(manifest['excluded'])} か所")
            for item in manifest["excluded"]:
                if not item["path"].endswith("__pycache__/"):
                    print(f"  {item['path']} — {item['reason']}")
        elif args.command == "verify":
            print(f"照合に合格: {summary(verify(args.archive))}")
        else:
            manifest = restore_test(args.archive, args.into, args.root, args.compare_source)
            print(f"復元テストに合格: {summary(manifest)}" + ("（元のデータとも一致）" if args.compare_source else ""))
    except BackupError as error:
        print(f"失敗: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
