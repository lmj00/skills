import json
import os
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/diagnose-stalled-tasks"
SCRIPT = SKILL / "scripts/diagnose.py"
replay = runpy.run_path(str(SCRIPT))["replay"]


def row(at, completed=8, **fields):
    return dict(task="job", at=at, completed=completed, **fields)


def call(n, action="build", version="v1", result="error", **fields):
    return row(n, attempt=n, action=action, input=version, result=result, **fields)


def check(*rows, repeats=3):
    return replay(map(json.dumps, rows), repeats)[0]


def cli(text, *args):
    return subprocess.run(
        [sys.executable, "-B", str(SCRIPT), "-", *args],
        input=text,
        capture_output=True,
        text=True,
        timeout=10,
    )


class TestTaskDiagnosis(unittest.TestCase):
    def test_published_replay(self):
        replay_script = ROOT / "tests/diagnose-stalled-tasks/replay.py"
        results = runpy.run_path(str(replay_script))["compare"]()
        for name, events in {
            "steady": [],
            "stuck": [[50, "stalled"], [60, "recovered"]],
            "restart": [[50, "stalled"], [60, "recovered"]],
            "missing": [[10, "missing"], [60, "recovered"]],
            "long": [[50, "stalled"], [60, "recovered"]],
            "steps": [],
            "retry": [[15, "loop"], [35, "recovered"]],
            "cycle": [[30, "loop"], [35, "recovered"]],
        }.items():
            with self.subTest(name=name):
                self.assertEqual(results[name]["diagnosis"], events)
                baseline = (
                    [[50, "stale"], [55, "recovered"]] if name == "restart" else []
                )
                self.assertEqual(results[name]["heartbeat"], baseline)

    def test_example_and_multiple_jobs(self):
        text = (SKILL / "examples/tasks.jsonl").read_text(encoding="utf-8")
        run = cli(text, "--json")
        self.assertEqual(run.returncode, 1)
        jobs = {r["task"]: r for r in json.loads(run.stdout)}
        self.assertEqual(jobs["planner"]["issues"], ["loop"])
        self.assertEqual(jobs["training"]["status"], "progress")
        self.assertEqual(jobs["sync"]["status"], "waiting")
        self.assertEqual(jobs["worker"]["events"][-1]["event"], "recovered")

        self.assertIsNone(jobs["planner"]["high_water"])
        self.assertEqual(jobs["export"]["step"], 87)
        self.assertEqual(jobs["ci"]["events"][-1]["event"], "recovered")

    def test_no_counter_is_not_a_missing_result(self):
        start = dict(task="export", at=0, max_idle_s=60)
        self.assertEqual(check(start, dict(task="export", at=90))["status"], "unknown")
        self.assertEqual(
            check(start, dict(task="export", at=90, completed=None))["issues"],
            ["missing"],
        )
        series = [start, dict(task="export", at=90, step=47)]
        self.assertEqual(check(*series)["idle_s"], 0)
        series.append(dict(task="export", at=151, step=47))
        self.assertEqual(check(*series)["issues"], ["stalled"])
        series.append(dict(task="export", at=160, step=50))
        self.assertEqual(check(*series)["status"], "unconfirmed")

    def test_single_output_requires_explicit_verification(self):
        steps = [
            dict(task="ci", at=0, state="failed"),
            dict(task="ci", at=20, state="restarting", until=50),
            dict(task="ci", at=35, state="running"),
        ]
        self.assertEqual(check(*steps)["status"], "unconfirmed")
        result = check(*steps, dict(task="ci", at=40, state="done"))
        self.assertEqual(result["status"], "done")
        self.assertEqual(result["events"][-1]["event"], "recovered")
        self.assertIsNone(result["high_water"])

    def test_omitting_the_counter_cannot_bypass_a_numbered_incident(self):
        for baseline in (row(0, state="failed"), row(0, None)):
            result = check(baseline, dict(task="job", at=1, state="done"))
            self.assertEqual(result["status"], "unconfirmed")
            self.assertNotIn(
                "recovered", [event["event"] for event in result["events"]]
            )

    def test_portable_input_and_output(self):
        # Simulate a redirected Windows console, preserving the same UTF-8 byte stream.
        rows = [
            dict(
                task="ci",
                at=i,
                attempt=i,
                action="run → test",
                input="v1 → v2",
                result="failed ✗",
            )
            for i in range(3)
        ]
        raw = (
            "\r\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\r\n"
        ).encode("utf-8-sig")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "task log № 1.jsonl"
            path.write_bytes(raw)
            for arg in ("-", str(path)):
                with self.subTest(source=arg):
                    args = [sys.executable, "-B", str(SCRIPT), arg]
                    env = dict(os.environ, PYTHONIOENCODING="ascii")
                    result = subprocess.run(
                        args + ["--json"],
                        cwd=folder,
                        env=env,
                        input=raw,
                        capture_output=True,
                        timeout=10,
                    )
                    self.assertEqual(result.returncode, 1, result.stderr)
                    self.assertEqual(json.loads(result.stdout)[0]["issues"], ["loop"])
                    plain = subprocess.run(
                        args,
                        cwd=folder,
                        env=env,
                        input=raw,
                        capture_output=True,
                        timeout=10,
                    )
                    self.assertEqual(plain.returncode, 1, plain.stderr)
                    self.assertIn("possible retry loop", plain.stdout.decode("ascii"))
            self.assertEqual(path.read_bytes(), raw)
            self.assertEqual(list(Path(folder).iterdir()), [path])

    def test_actual_attempts_only(self):
        self.assertFalse(check(*([call(1)] * 10))["issues"])
        self.assertFalse(check(call(1), call(2), call(4))["issues"])
        result = check(call(1), call(2), row(3), call(3), call(4))
        self.assertEqual(
            result["loop"], dict(period=1, repeats=3, first_attempt=2, last_attempt=4)
        )
        self.assertEqual(len(result["events"]), 1)

    def test_alternating_pattern_and_threshold(self):
        calls = [call(n, "test" if n % 2 else "plan") for n in range(1, 7)]
        self.assertNotIn("loop", check(*calls[:-1]))
        self.assertEqual(check(*calls)["loop"]["period"], 2)
        self.assertEqual(check(*calls[:4], repeats=2)["loop"]["last_attempt"], 4)

    def test_changed_evidence_breaks_a_loop(self):
        for change in (
            call(3, version="v2"),
            call(3, result="new"),
            call(3, completed=9),
            call(3, step=1),
        ):
            with self.subTest(change=change):
                self.assertFalse(check(call(1, step=0), call(2), change)["issues"])

    def test_recovery_requires_new_high_water(self):
        rows = [row(0), row(1, 6), row(2, 8, step=0), row(3, 8, step=15)]
        self.assertEqual(check(*rows)["status"], "unconfirmed")
        result = check(*rows, row(4, 9, state="done"))
        self.assertEqual(result["status"], "done")
        self.assertEqual(
            [e["event"] for e in result["events"]], ["rollback", "recovered"]
        )

    def test_missing_and_failed_are_not_progress(self):
        self.assertEqual(check(row(0, None))["issues"], ["missing"])
        self.assertEqual(check(row(0), row(1, 9, state="failed"))["issues"], ["failed"])
        self.assertEqual(
            check(row(0, state="failed"), row(1, state="done"))["status"], "unconfirmed"
        )

    def test_stalled_boundary_and_normal_long_job(self):
        self.assertEqual(check(row(0, max_idle_s=45), row(45))["status"], "observing")
        self.assertEqual(check(row(0, max_idle_s=45), row(46))["issues"], ["stalled"])
        self.assertEqual(check(row(0, max_idle_s=75), row(60))["status"], "observing")
        self.assertEqual(check(row(0), row(999999))["status"], "unknown")

    def test_replaying_old_steps_is_not_progress(self):
        result = check(row(0, step=42, max_idle_s=10), row(5, step=1), row(11, step=42))
        self.assertEqual(result["issues"], ["stalled"])

    def test_wait_is_bounded_and_does_not_erase_active_time(self):
        rows = [row(0, max_idle_s=10), row(8, state="waiting", until=40)]
        self.assertEqual(check(*rows, row(40))["idle_s"], 8)
        self.assertEqual(check(*rows, row(43))["issues"], ["stalled"])
        self.assertEqual(
            check(*rows, row(41, state="waiting", until=100))["issues"], ["overdue"]
        )

    def test_wait_unknown_until_evidence_arrives(self):
        first = row(0, state="restarting")
        self.assertEqual(check(first)["status"], "unknown")
        self.assertEqual(check(first, row(1, state="restarting", until=8))["until"], 8)

    def test_real_calls_during_wait(self):
        rows = [call(n, state="waiting", until=10) for n in range(3)]
        self.assertEqual(check(*rows)["issues"], ["loop"])

    def test_rejects_inconsistent_input(self):
        for rows in (
            [row(2), row(1)],
            [call(4), call(3)],
            [call(1), call(1, version="v2")],
            [row(0, True)],
            [row(0, attempt=1)],
            [row(0, until=4)],
            [row(0, max_idle_s=0)],
            [row(0, max_idle_s=5), row(1, max_idle_s=6)],
        ):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                check(*rows)

    def test_cli_exit_codes_and_private_values(self):
        self.assertEqual(cli(json.dumps(row(0, state="done"))).returncode, 0)
        self.assertEqual(cli(json.dumps(row(0))).returncode, 3)
        self.assertEqual(cli("", "--repeats", "1").returncode, 2)
        text = "\n".join(json.dumps(call(n, result="private-text")) for n in range(2))
        run = cli(text, "--repeats", "2")
        self.assertEqual(run.returncode, 1)
        self.assertNotIn("private-text", run.stdout + run.stderr)
        for bad in ('{"private-text":3}', '{"at":1,"at":2}', "private-text"):
            run = cli(text + "\n" + bad)
            self.assertEqual(run.returncode, 2)
            self.assertIn("line 3", run.stderr)
            self.assertNotIn("private-text", run.stdout + run.stderr)


if __name__ == "__main__":
    unittest.main()
