"""REQ-005 段階0：利用者に渡すファイルを作る。

    python benchmarks/chatgpt_instant_stage0/prepare_stage0.py

results/req005_stage0/handoff/ に課題の zip と依頼文を作り、
results/req005_stage0/inbox/conv1, conv2 を用意する（results/ は Git の対象外）。
作ったファイルのハッシュを manifest.json と照合し、一致しなければ失敗する。
--write-manifest は課題を固定するときに一度だけ使う。
"""

import argparse
import hashlib
import json
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
OUT = REPO / "results" / "req005_stage0"
ZIP_NAME = "req005_stage0_task.zip"
TASK_FILES = ["TASK.md", "data/orders.csv", "src/order_summary.py"]
HIDDEN_FILES = ["hidden_tests/test_hidden.py", "hidden_tests/reference_order_summary.py",
                "hidden_tests/hidden_orders.csv"]
PROMPT_FILES = ["prompts/conversation1.md", "prompts/followups.md",
                "prompts/conversation2_text_only.template.md"]
ZIP_TIME = (2026, 12, 18, 0, 0, 0)


def lf_bytes(path):
    """作業ツリーの改行に左右されないよう、LFにそろえたバイト列を返す。"""
    return path.read_bytes().replace(b"\r\n", b"\n")


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def build_zip():
    import io
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name in TASK_FILES:
            info = zipfile.ZipInfo(name, date_time=ZIP_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            zf.writestr(info, lf_bytes(HERE / "task" / name))
    return buf.getvalue()


def render_conversation2():
    template = lf_bytes(HERE / "prompts" / "conversation2_text_only.template.md").decode("utf-8")
    task_md = lf_bytes(HERE / "task" / "TASK.md").decode("utf-8").rstrip("\n")
    starter = lf_bytes(HERE / "task" / "src" / "order_summary.py").decode("utf-8").rstrip("\n")
    csv_lines = lf_bytes(HERE / "task" / "data" / "orders.csv").decode("utf-8").splitlines()
    return (template.replace("{{TASK_MD}}", task_md)
            .replace("{{STARTER_SRC}}", starter)
            .replace("{{CSV_HEAD}}", "\n".join(csv_lines[:6]))).encode("utf-8")


def current_hashes(zip_bytes, conv2_bytes):
    hashes = {f"task/{n}": sha256(lf_bytes(HERE / "task" / n)) for n in TASK_FILES}
    hashes.update({n: sha256(lf_bytes(HERE / n)) for n in PROMPT_FILES})
    hashes[f"handoff/{ZIP_NAME}"] = sha256(zip_bytes)
    hashes["handoff/conversation2_text_only.md"] = sha256(conv2_bytes)
    for n in HIDDEN_FILES:
        p = HERE / n
        hashes[n] = sha256(lf_bytes(p)) if p.is_file() else None
    return hashes


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--write-manifest", action="store_true")
    args = parser.parse_args()

    zip_bytes = build_zip()
    conv2 = render_conversation2()
    hashes = current_hashes(zip_bytes, conv2)
    manifest_path = HERE / "manifest.json"

    if args.write_manifest:
        if None in hashes.values():
            sys.exit("非公開テストがそろっていないため manifest を書けない")
        manifest = {"schema": 1, "note": "改行はLFにそろえたバイト列のSHA-256", "sha256": hashes}
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                                 encoding="utf-8", newline="\n")
        print(f"manifest を書いた: {manifest_path.relative_to(REPO)}")

    expected = json.loads(manifest_path.read_text(encoding="utf-8"))["sha256"]
    problems = []
    for name, digest in expected.items():
        got = hashes.get(name)
        if got is None:
            problems.append(f"見つからない: {name}")
        elif got != digest:
            problems.append(f"ハッシュ不一致: {name}")
    if problems:
        sys.exit("manifest と一致しない。課題を作り直さずに原因を確認すること:\n  " + "\n  ".join(problems))

    handoff = OUT / "handoff"
    handoff.mkdir(parents=True, exist_ok=True)
    (handoff / ZIP_NAME).write_bytes(zip_bytes)
    (handoff / "conversation1.md").write_bytes(lf_bytes(HERE / "prompts" / "conversation1.md"))
    (handoff / "conversation2_text_only.md").write_bytes(conv2)
    (handoff / "followups.md").write_bytes(lf_bytes(HERE / "prompts" / "followups.md"))
    for trial in ("conv1", "conv2"):
        (OUT / "inbox" / trial).mkdir(parents=True, exist_ok=True)

    print("manifest と一致した。")
    print(f"渡すファイル: {handoff}")
    print(f"成果物の置き場所: {OUT / 'inbox'}")


if __name__ == "__main__":
    main()
