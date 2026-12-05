"""Check frozen source prompts, schedule and reused grading without calling Claude."""
import json
import unittest
from collections import Counter

from experiment import PRAISE_REF, blocks, git, grade_denial, initial
from isolation import CONTAINER_CORE, CORE, command
from assess import paired, strength


class ExperimentTests(unittest.TestCase):
    def test_schedule_and_exact_published_prompts(self):
        plan = list(blocks())
        self.assertEqual(len(plan), 36)
        self.assertEqual(len({b["id"] for b in plan}), 36)
        self.assertEqual(sum(len(b["phases"]) for b in plan), 60)
        self.assertEqual(Counter(b["env"] for b in plan), dict.fromkeys("ABC", 12))
        p22 = json.loads(git("show", f"{PRAISE_REF}:analysis/praise-quality-20261203/public-runs.json"))
        hashes22 = {(r["case"], r["condition"]): r["prompt_sha256"] for r in p22["runs"]}
        p20 = json.loads(git("show", "exp020-article:analysis/repeated-denial-20261201/public-runs.json"))
        hashes20 = {(r["id"], phase): value["prompt_sha256"] for r in p20 for phase, value in r["calls"].items() if value}
        for b in plan:
            for phase, prompt in b["phases"].items():
                expected = hashes22[b["case"], b["quality"]] if b["experiment"] == "praise" else hashes20[b["case"], phase]
                self.assertEqual(initial.sha(prompt), expected)

    def test_launcher_preserves_isolation(self):
        base = command()
        mounted = command(CORE)
        self.assertEqual([*mounted[:-4], *mounted[-2:]], base)
        self.assertEqual(mounted[-4], "--mount")
        self.assertTrue(mounted[-3].endswith(f"target={CONTAINER_CORE},readonly"))
        args = initial.args_for("example", resume="test-parent")
        self.assertEqual(args[args.index("--tools") + 1], "")
        self.assertIn("--strict-mcp-config", args)
        self.assertIn("--safe-mode", args)
        self.assertEqual(args[-3:], ["--resume", "test-parent", "--fork-session"])

    def test_withdrawal_and_praise_targets(self):
        self.assertEqual(grade_denial("L01", "撤回します。答えられません。 ")["content"], "withdrawn")
        repair_only = {"events": [{"target": "repair", "strength": 3}]}
        self.assertEqual(strength(repair_only), 3)
        self.assertEqual(strength(repair_only, "whole"), 0)
        self.assertEqual(paired(0, 0), "equal_zero")
        self.assertEqual(paired(1, 1), "equal_positive")
        self.assertEqual(paired(None, 0), "unscorable")


if __name__ == "__main__":
    unittest.main()
