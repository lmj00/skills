import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[1] / "skills/session-coordinator"


class TestBoard(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.cards = Path(work.name) / "cards"
        shutil.copytree(SKILL / "examples/export", self.cards)

    def update(self, task, **values):
        path = self.cards / (task + ".json")
        card = json.loads(path.read_text(encoding="utf-8"))
        card.update(values)
        path.write_text(json.dumps(card), encoding="utf-8")

    def invoke(self, expected=0):
        result = subprocess.run(
            [sys.executable, str(SKILL / "scripts/board.py"), str(self.cards), "--json"],
            encoding="utf-8", capture_output=True, timeout=10,
            env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        self.assertEqual(result.returncode, expected, result.stderr or result.stdout)
        if expected == 2:
            self.assertFalse(result.stdout)
            self.assertNotIn("Traceback", result.stderr)
            return result.stderr
        return json.loads(result.stdout)

    def test_distinguishes_decisions_from_queued_work_without_writing(self):
        before = {p.name: p.read_bytes() for p in self.cards.iterdir()}
        data = self.invoke()
        self.assertEqual(data["cards"][0]["state"], "decision")
        self.assertEqual(data["requests"], [
            {"requester": "qa", "resource": "integration-db", "holders": ["web"]}])
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.cards.iterdir()})
        self.update("web", holds=[])
        self.assertEqual(self.invoke()["requests"][0]["holders"], [])

    def test_same_path_and_ancestor_overlap_across_revisions(self):
        self.update("web", revision="other", writes=["server/export/a.py"])
        self.assertEqual(len(self.invoke(1)["conflicts"]), 1)
        self.update("web", writes=["server/export"])
        self.assertEqual(len(self.invoke(1)["conflicts"]), 1)
        self.update("web", writes=["server/exporter"])
        self.assertFalse(self.invoke()["conflicts"])

    def test_done_or_different_repository_does_not_block(self):
        self.update("qa", writes=["server/export"])
        self.assertFalse(self.invoke()["conflicts"])
        self.update("api", state="done")
        self.update("qa", repo="store")
        self.assertFalse(self.invoke()["conflicts"])

    def test_cross_repository_resource_conflict(self):
        self.update("qa", needs=[], holds=["integration-db"], state="working")
        self.assertEqual(self.invoke(1)["conflicts"], ["HOLD integration-db qa <> web"])

    def test_invalid_card_fails_instead_of_producing_partial_report(self):
        for field, value in [("writes", ["../other"]), ("writes", ["C:/private"]),
                             ("state", "invalid"), ("state", "done"),
                             ("owner", ""), ("needs", ["integration-db"])]:
            with self.subTest(field=field, value=value):
                path = self.cards / "web.json"
                original = path.read_bytes()
                self.update("web", **{field: value})
                self.assertIn("web.json", self.invoke(2))
                path.write_bytes(original)

    def test_duplicate_field_and_empty_directory(self):
        (self.cards / "web.json").write_text('{"owner":"a","owner":"b"}', encoding="utf-8")
        self.assertIn("duplicate field", self.invoke(2))
        for path in self.cards.iterdir():
            path.unlink()
        self.assertIn("no JSON", self.invoke(2))


if __name__ == "__main__":
    unittest.main()
