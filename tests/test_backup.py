import json
import subprocess
import zipfile

import pytest

from ai_lab import backup


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    files = {
        ".gitignore": "results/\nhidden_tests/\n__pycache__/\n",
        "README.md": "tracked",
        "results/exp1/日本語 run.json": '{"answer": 1}',
        "results/exp1/__pycache__/x.pyc": "cache",
        "results/env/pyvenv.cfg": "home = x",
        "results/env/lib.py": "x",
        "benchmarks/hidden_tests/test_a.py": "assert True",
        "notes-untracked.md": "not ignored, not committed",
    }
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    (root / "results/exp1/empty").mkdir()
    for args in (["init", "-q"], ["add", ".gitignore", "README.md"],
                 ["-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "x"]):
        subprocess.run(["git", *args], cwd=root, check=True)
    return root


SAVED = {"results/exp1/日本語 run.json", "benchmarks/hidden_tests/test_a.py", "notes-untracked.md"}


def generations(dest):
    return sorted(dest.glob("*.zip")) if dest.exists() else []


def test_backup_and_restore_hold_everything_git_does_not(repo, tmp_path):
    archive, manifest = backup.create(repo, tmp_path / "out")
    assert {item["path"] for item in manifest["files"]} == SAVED
    assert manifest["empty_directories"] == ["results/exp1/empty"]
    assert {item["path"] for item in manifest["excluded"]} == {"results/env/", "results/exp1/__pycache__/"}
    assert backup.verify(archive) == manifest
    backup.restore_test(archive, tmp_path / "restored", repo, compare_source=True)
    for name in SAVED:
        assert (tmp_path / "restored" / name).read_bytes() == (repo / name).read_bytes()
    assert (tmp_path / "restored/results/exp1/empty").is_dir()


def test_credentials_are_left_out_by_name_and_by_content(repo, tmp_path):
    (repo / "results/.credentials.json").write_text("{}")
    (repo / "results/log.txt").write_text("key sk-ant-" + "a" * 40)
    archive, manifest = backup.create(repo, tmp_path / "out")
    assert {"results/.credentials.json", "results/log.txt"} <= {item["path"] for item in manifest["excluded"]}
    with zipfile.ZipFile(archive) as opened:
        assert not {"results/.credentials.json", "results/log.txt"} & set(opened.namelist())


def test_a_reasoning_signature_is_not_mistaken_for_a_credential(repo, tmp_path):
    for index, inside in enumerate(("AIza" + "b" * 35, "akia" + "c" * 16, "AKIA" + "C" * 16)):
        (repo / f"results/signed{index}.json").write_text('{"signature": "' + "Q" * 300 + inside + "Q" * 300 + '"}')
    _, manifest = backup.create(repo, tmp_path / "out")
    assert {f"results/signed{index}.json" for index in range(3)} <= {item["path"] for item in manifest["files"]}


def test_unreadable_folder_fails_unless_it_is_a_known_one(repo, tmp_path, monkeypatch):
    real = backup.os.scandir

    def scandir(path):
        if str(path).endswith("exp1"):
            raise PermissionError(13, "denied")
        return real(path)

    monkeypatch.setattr(backup.os, "scandir", scandir)
    with pytest.raises(backup.BackupError, match="results/exp1"):
        backup.create(repo, tmp_path / "out")
    assert generations(tmp_path / "out") == []
    _, manifest = backup.create(repo, tmp_path / "out", known_unreadable={"results/exp1"})
    assert any(item["path"] == "results/exp1/" for item in manifest["excluded"])


def test_data_changing_during_the_backup_is_a_failure(repo, tmp_path, monkeypatch, capsys):
    real = backup.verify_zip

    def verify_then_change(*args):
        result = real(*args)
        (repo / "results/late.json").write_text("{}")
        return result

    monkeypatch.setattr(backup, "verify_zip", verify_then_change)
    assert backup.main(["--root", str(repo), "create", "--dest", str(tmp_path / "out")]) == 1
    assert "results/late.json" in capsys.readouterr().err
    assert generations(tmp_path / "out") == []


def test_failure_after_the_rename_does_not_leave_a_finished_looking_zip(repo, tmp_path, monkeypatch):
    def broken(archive):
        raise backup.BackupError("x")

    monkeypatch.setattr(backup, "verify", broken)
    with pytest.raises(backup.BackupError):
        backup.create(repo, tmp_path / "out")
    assert generations(tmp_path / "out") == []


@pytest.mark.parametrize("damage", ["zip", "manifest"])
def test_damage_is_detected(repo, tmp_path, damage, capsys):
    archive, manifest = backup.create(repo, tmp_path / "out")
    manifest_path, hash_path = backup.sidecars(archive)
    if damage == "zip":
        data = bytearray(archive.read_bytes())
        data[60] ^= 0xFF
        archive.write_bytes(data)
        with pytest.raises(backup.BackupError):  # ZIP 自体のハッシュに頼らず、中身の照合でも分かる
            backup.verify_zip(archive)
    else:
        manifest["files"][0]["sha256"] = "0" * 64
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    assert backup.main(["verify", str(archive)]) == 1
    assert "失敗" in capsys.readouterr().err


def test_restore_never_writes_into_the_repository_or_a_used_folder(repo, tmp_path):
    archive, _ = backup.create(repo, tmp_path / "out")
    used = tmp_path / "used"
    used.mkdir()
    (used / "keep.txt").write_text("keep")
    for target in (repo, repo / "results/new", repo.parent, used):
        with pytest.raises(backup.BackupError):
            backup.restore_test(archive, target, repo, compare_source=False)
    assert [path.name for path in used.iterdir()] == ["keep.txt"]
    with pytest.raises(backup.BackupError):
        backup.create(repo, repo / "results/out")
