"""Compare real local Git histories against known changes and offline lists."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[1] / "skills/branch-overlap"
SCRIPT = SKILL / "scripts/overlap.py"


class OverlapCLI(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(
            GIT_CONFIG_NOSYSTEM="1",
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_TERMINAL_PROMPT="0",
            PYTHONIOENCODING="utf-8",
        )

    def check_cli(self, *args, code, data=None, cwd=None):
        proc = subprocess.run(
            [sys.executable, "-B", str(SCRIPT), *args, "--json"],
            cwd=cwd or self.root,
            input=data,
            env=self.env,
            capture_output=True,
            encoding="utf-8",
            timeout=15,
        )
        self.assertEqual(proc.returncode, code, proc.stderr or proc.stdout)
        if code == 2:
            self.assertEqual(proc.stdout, "")
            self.assertNotIn("Traceback", proc.stderr)
            return
        return json.loads(proc.stdout)


class Lists(OverlapCLI):
    def test_example_without_git(self):
        self.env["PATH"] = str(self.root)
        result = self.check_cli("--input", str(SKILL / "examples/changes.json"), code=1)
        self.assertEqual(result["source"], "lists")
        self.assertEqual(
            [list(p["shared"]) for p in result["pairs"]],
            [["contracts/export.json"], [], []],
        )

    def test_review_example_offline(self):
        self.env["PATH"] = str(self.root)
        report = self.check_cli(
            "--input",
            str(SKILL / "examples/after.json"),
            "--previous",
            str(SKILL / "examples/before.json"),
            code=1,
        )
        r = report["pairs"][0]["review"]
        self.assertEqual(r["changed"], {"contracts/export.json": ["api"]})
        self.assertEqual(r["same"], ["docs/export.md", "examples/users.csv"])

    def test_partial_evidence_and_changes_in_membership(self):
        baseline = self.root / "snapshot.json"
        baseline.write_text(
            json.dumps(
                {"base": "x", "branches": {"a": ["old", "same"], "b": ["same", "old"]}}
            )
        )
        now = {
            "base": "x",
            "branches": {"b": ["same", "added"], "a": ["added", "same"]},
        }

        def compare(code):
            return self.check_cli(
                "--previous",
                str(baseline),
                "--input",
                "-",
                data=json.dumps(now),
                code=code,
            )

        r = compare(1)["pairs"][0]["review"]
        self.assertEqual(r["new"], ["added"])
        self.assertEqual(r["dropped"], ["old"])
        self.assertEqual(r["recheck"], ["same"])
        self.assertEqual(r["same"], [])
        now["branches"]["c"] = []
        compare(2)
        baseline.write_text('{"source":"lists","pairs":[{}]}')
        compare(2)

    def test_base_change_invalidates_label_comparison(self):
        baseline = self.root / "snapshot.json"
        data = {
            "base": "v1",
            "branches": {"a": {"file": "same"}, "b": {"file": "same"}},
        }
        baseline.write_text(json.dumps(data))
        data["base"] = "v2"
        r = self.check_cli(
            "--previous", str(baseline), "--input", "-", data=json.dumps(data), code=1
        )["pairs"][0]
        self.assertEqual(r["review"]["recheck"], ["file"])
        self.assertEqual(r["previous_base"], "v1")

    def test_exact_path_and_case(self):
        branches = {"A": ["ui/map", "ui/map", "UI/View"], "B": ["api/map", "ui/View"]}
        result = self.check_cli(
            "--input", "-", code=0, data=json.dumps(dict(base="v1", branches=branches))
        )
        self.assertEqual(result["pairs"][0]["left_count"], 2)

    def test_bad_input_never_produces_a_clean_report(self):
        for data in [
            "{}",
            '{"base":"v1","branches":{"a":[],"a":[]}}',
            '{"base":"v1","branches":{"a":[],"b":["../config"]}}',
            '{"base":"","branches":{"a":[],"b":[]}}',
        ]:
            with self.subTest(data=data):
                self.check_cli("--input", "-", data=data, code=2)
        self.check_cli("--input", "-", "a", "b", code=2)
        self.check_cli("one", code=2)


@unittest.skipUnless(shutil.which("git"), "local Git required")
class History(OverlapCLI):
    def git(self, *args):
        return subprocess.run(
            ["git", *args],
            cwd=self.root,
            env=self.env,
            capture_output=True,
            check=True,
            timeout=10,
        ).stdout

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "-qm", message)
        return self.git("rev-parse", "HEAD").decode().strip()

    def setUp(self):
        super().setUp()
        self.git("init", "-q")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        (self.root / "shared.txt").write_text("original")
        self.base = self.commit("initial")
        self.git("checkout", "-qb", "topic-a")

    def test_identical_edits_invisible_to_tip_diff(self):
        for branch in ("topic-a", "topic-b"):
            if branch == "topic-b":
                self.git("checkout", "-qb", branch, self.base)
            (self.root / "shared.txt").write_text("same edit")
            self.commit(branch)
        self.assertEqual(self.git("diff", "--name-only", "topic-a", "topic-b"), b"")
        report = self.check_cli("topic-a", "topic-b", code=1)
        self.assertEqual(list(report["pairs"][0]["shared"]), ["shared.txt"])
        self.assertEqual(report["pairs"][0]["base"], self.base)

    def test_only_one_of_three_shared_files_changed_after_review(self):
        for branch in ("topic-a", "topic-b"):
            if branch == "topic-b":
                self.git("checkout", "-qb", branch, self.base)
            for name in ("docs.md", "api.json", "sample.csv"):
                (self.root / name).write_text(branch)
            self.commit(branch)
        baseline = self.root / ".git" / "baseline.json"
        first = self.check_cli("topic-a", "topic-b", code=1)
        baseline.write_text(json.dumps(first))
        (self.root / "api.json").write_text("new contract")
        self.commit("change contract only")

        def compare():
            report = self.check_cli(
                "topic-b", "topic-a", "--previous", str(baseline), code=1
            )
            self.assertEqual(
                report["pairs"][0]["shared"].keys(), first["pairs"][0]["shared"].keys()
            )
            return report["pairs"][0]["review"]

        self.assertEqual(compare()["changed"], {"api.json": ["topic-b"]})
        self.assertEqual(compare()["same"], ["docs.md", "sample.csv"])
        self.git("checkout", "-q", "topic-a")
        (self.root / "api.json").write_text("also changed")
        self.commit("second side")
        self.assertEqual(set(compare()["changed"]["api.json"]), {"topic-a", "topic-b"})

    def test_rename_delete_and_dirty_tree(self):
        new = "test file ✓.md"
        (self.root / "shared.txt").rename(self.root / new)
        self.commit("rename")
        self.git("checkout", "-qb", "topic-b", self.base)
        (self.root / "shared.txt").unlink()
        (self.root / new).write_text("independent")
        self.commit("delete and add")
        (self.root / "untracked").write_text("local")
        (self.root / new).write_text("staged")
        self.git("add", new)
        (self.root / new).write_text("local only")
        (self.root / "sub").mkdir()

        def snapshot():
            return (
                self.git("status", "--porcelain"),
                self.git("rev-parse", "HEAD"),
                self.git("diff", "--cached"),
                self.git("diff"),
            )

        before = snapshot()
        report = self.check_cli("topic-a", "topic-b", code=1, cwd=self.root / "sub")
        paths = ["shared.txt", new]
        offline = self.check_cli(
            "--input",
            "-",
            code=1,
            data=json.dumps(
                {"base": self.base, "branches": {"topic-a": paths, "topic-b": paths}}
            ),
        )
        self.assertEqual(
            list(report["pairs"][0]["shared"]), list(offline["pairs"][0]["shared"])
        )
        self.assertEqual(list(report["pairs"][0]["shared"]), paths)
        self.assertEqual(before, snapshot())

    def test_independent_paths_and_one_sided_change(self):
        (self.root / "only-a").write_text("a")
        tip = self.commit("add")
        self.git("checkout", "-qb", "topic-b", self.base)
        (self.root / "only-b").write_text("b")
        self.commit("add other")
        report = self.check_cli("topic-a", "topic-b", self.base, code=0)
        self.assertEqual(report["tips"]["topic-a"], tip)
        self.assertEqual(len(report["pairs"]), 3)
        self.assertEqual(report["pairs"][1]["right_count"], 0)

    def test_ambiguous_short_name(self):
        self.git("tag", "topic-a")
        self.check_cli("HEAD", "topic-a", code=2)
        self.check_cli("HEAD", "refs/heads/topic-a", code=0)

    def test_reverted_change_and_distinct_bases(self):
        (self.root / "shared.txt").write_text("edit")
        first = self.commit("edit")
        self.git("branch", "topic-b")
        (self.root / "shared.txt").write_text("original")
        self.commit("revert")
        self.git("checkout", "-qb", "topic-c", self.base)
        (self.root / "shared.txt").write_text("other")
        self.commit("other")
        pairs = self.check_cli("topic-a", "topic-b", "topic-c", code=1)["pairs"]
        self.assertEqual([p["base"] for p in pairs], [first, self.base, self.base])
        self.assertEqual([list(p["shared"]) for p in pairs], [[], [], ["shared.txt"]])

    def test_unavailable_and_ambiguous_base(self):
        self.check_cli("topic-a", "absent", code=2)
        tree = self.git("rev-parse", "HEAD^{tree}").decode().strip()

        def create(msg, *parents):
            args = [v for p in parents for v in ("-p", p)]
            return self.git("commit-tree", tree, "-m", msg, *args).decode().strip()

        self.check_cli("topic-a", create("orphan"), code=2)
        a, b = create("left", self.base), create("right", self.base)
        self.check_cli(create("ab", a, b), create("ba", b, a), code=2)


if __name__ == "__main__":
    unittest.main()
