import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1] / "skills" / "trace-decision-loss"


def invoke(text, *args):
    return subprocess.run(
        [sys.executable, "-B", str(ROOT / "scripts/trace.py"), "-", "--json", *args],
        input=text,
        text=True,
        capture_output=True,
    )


class DecisionLossTests(unittest.TestCase):
    def check_trace(self, data, status=0, *args):
        proc = invoke(data, *args)
        self.assertEqual(proc.returncode, status, proc.stderr)
        out = json.loads(proc.stdout)
        n = out["observed"]
        for stage in out["stages"]:
            self.assertEqual(stage["reached"], n)
            self.assertEqual(n, stage["passed"] + stage["unknown"] + stage["blocked"])
            n = stage["passed"]
        self.assertEqual(n, out["completed"])
        self.assertEqual(out["observed"], n + out["blocked"] + out["unknown"])
        return out

    def test_same_success_count_different_diagnoses(self):
        def example(name, code):
            data = (ROOT / f"examples/{name}.csv").read_text()
            return self.check_trace(data, code, "--expected", "10")

        left = example("recommendations", 0)
        right = example("tool-calls", 3)
        self.assertEqual((left["completed"], right["completed"]), (1, 1))
        self.assertEqual(left["largest_observed_stops"], ["eligible"])
        self.assertEqual(right["largest_observed_stops"], ["succeeded"])
        self.assertEqual(right["unknown"], 2)
        self.assertEqual(right["stages"][-1]["blocked_rate_known"], 0.8)

    def test_unknown_and_missing_are_separate_from_failures(self):
        d = self.check_trace(
            "id,allowed,sent,ack\nprivate,pass,unknown,-\n", 3, "--expected", "3"
        )
        self.assertEqual((d["missing"], d["unknown"], d["blocked"]), (2, 1, 0))
        self.assertIsNone(d["stages"][1]["blocked_rate_known"])
        self.assertIsNone(d["stages"][2]["blocked_rate_known"])
        self.assertNotIn("private", json.dumps(d))

    def test_unreached_and_all_success(self):
        x = self.check_trace("id,a,b\nx,fail,-\n")
        self.assertEqual(x["completed"], 0)
        self.assertIsNone(x["stages"][1]["blocked_rate_known"])
        x = self.check_trace('\ufeffid,first,last\r\n"a,b",pass,pass\r\n')
        self.assertFalse(x["largest_observed_stops"])
        self.assertIsNone(x["missing"])

    def test_ties_and_rate_are_different_questions(self):
        x = self.check_trace("id,a,b\nx,fail,-\ny,pass,fail\n")
        self.assertEqual(x["largest_observed_stops"], ["a", "b"])
        self.assertEqual([s["blocked_rate_known"] for s in x["stages"]], [0.5, 1.0])

    def test_reject_contradictions_duplicates_and_bad_schema(self):
        bad = [
            "id,a,a\nx,pass,pass",
            "id,id,b\nx,pass,pass",
            "id,a\nx,pass",
            "id,a,b\n",
            "id,a,b\nx,fail,pass",
            "id,a,b\nx,unknown,fail",
            "id,a,b\nx,-,-",
            "id,a,b\nx,pass,",
            "id,a,b\nx,pass",
            "id,a,b\n,pass,pass",
            "id,a,b\nprivate,pass,fail\n private ,fail,-",
            "id,a,b\nx,pass,pass,pass",
            "id,a,b\nx,yes,no",
        ]
        for value in bad:
            with self.subTest(value=value):
                p = invoke(value)
                self.assertEqual(p.returncode, 2)
                self.assertNotIn("private", p.stderr)
        for n in ("0", "1"):
            self.assertEqual(
                invoke("id,a,b\nx,pass,pass\ny,pass,fail", "--expected", n).returncode,
                2,
            )

    def test_input_file_and_plain_text(self):
        p = subprocess.run(
            [
                sys.executable,
                "-B",
                "scripts/trace.py",
                "examples/recommendations.csv",
                "--expected",
                "10",
            ],
            cwd=ROOT,
            text=True,
            capture_output=True,
        )
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("eligible  reached 10  passed 4  blocked 6", p.stdout)
        self.assertNotIn("a10", p.stdout)

    def test_raw_examples_match_normalized_results(self):
        cases = [
            (
                "recommendations",
                0,
                10,
                "examples/recommendations.json --id item_id --stage eligible=policy.visible --stage shortlisted=rank:kept:dropped --stage displayed=rendered",
            ),
            (
                "tool-calls",
                3,
                42,
                "examples/executor.log examples/agent.jsonl --id turn --event event --start requested --stage available=available:disabled --stage selected=selected:skipped --stage started=started:rejected --stage succeeded=done:failed",
            ),
        ]
        for name, code, count, args in cases:
            with self.subTest(name=name):
                proc = subprocess.run(
                    [
                        sys.executable,
                        "-B",
                        "scripts/trace.py",
                        *args.split(),
                        "--expected",
                        "10",
                        "--json",
                    ],
                    cwd=ROOT,
                    text=True,
                    capture_output=True,
                )
                self.assertEqual(proc.returncode, code, proc.stderr)
                actual = json.loads(proc.stdout)
                self.assertEqual(actual.pop("source"), dict(unmatched=0, records=count))
                self.assertEqual(
                    actual,
                    self.check_trace(
                        (ROOT / f"examples/{name}.csv").read_text(),
                        code,
                        "--expected",
                        "10",
                    ),
                )

    def test_raw_nested_arrays_and_missing_evidence(self):
        data = {
            "page": {
                "items": [
                    {"op": {"id": 0}, "ok": True, "result": "sent"},
                    {"op": {"id": 1}, "ok": False},
                    {"op": {"id": 2}, "ok": True, "result": None},
                    {"op": {"id": 3}},
                ]
            }
        }
        out = self.check_trace(
            json.dumps(data, indent=2),
            3,
            "--records",
            "page.items",
            "--id",
            "op.id",
            "--stage",
            "ok",
            "--stage",
            "delivery=result:sent:error",
            "--expected",
            "5",
        )
        self.assertEqual(
            [out[k] for k in ("completed", "blocked", "unknown", "missing")],
            [1, 1, 2, 1],
        )
        self.assertEqual([s["unknown"] for s in out["stages"]], [1, 1])

    def test_logfmt_without_export(self):
        out = self.check_trace(
            'INFO req="private one" allowed=1 status=sent\nINFO req=two allowed=0\n',
            0,
            "--id",
            "req",
            "--stage",
            "allowed",
            "--stage",
            "delivered=status:sent:error",
        )
        self.assertEqual((out["completed"], out["blocked"]), (1, 1))
        self.assertNotIn("private", json.dumps(out))

    def test_interleaved_event_logs(self):
        args = "--event e --start begin --stage enabled=open:closed --stage done=ok:error".split()
        data = "id=a e=ok\nid=b e=begin\nid=a e=open\nid=a e=begin\ne=debug\nid=c e=begin\nid=c e=closed"
        out = self.check_trace(data, 3, *args)
        self.assertEqual(out["source"], {"records": 7, "unmatched": 1})
        self.assertEqual((out["completed"], out["blocked"], out["unknown"]), (1, 1, 1))
        self.assertEqual(out["stages"][0]["unknown"], 1)
        for labels in (
            "open",
            "begin begin",
            "begin open closed",
            "begin closed ok",
            "begin ok",
            "begin open ok ok",
        ):
            with self.subTest(labels=labels):
                proc = invoke(
                    "".join(f"id=private e={label}\n" for label in labels.split()),
                    *args,
                )
                self.assertEqual(proc.returncode, 2)
                self.assertNotIn("private", proc.stderr)
                self.assertEqual(proc.stdout, "")

    def test_reject_ambiguous_or_invalid_raw_inputs(self):
        examples = [
            '{"id":"private","a":true,"a":false}',
            '{"id":"private","a":false,"b":false}',
            '{"id":"private","a":true,"b":"unrecognized"}',
            '{"id":"private","a":true}\n{"id":"private","a":true}',
            '{"id":"private","a":true}\nnot-json',
            '{"id":"private","a":true',
            "id=private a=true a=false",
            "id=private a=2",
            "a=true b=true",
            "[]",
        ]
        for data in examples:
            with self.subTest(data=data):
                proc = invoke(data, "--stage", "a", "--stage", "b")
                self.assertEqual(proc.returncode, 2)
                self.assertNotIn("private", proc.stderr)
                self.assertEqual(proc.stdout, "")

    def test_no_guessing_invalid_mappings(self):
        for args in (
            "--id job",
            "--stage a",
            "--stage a --stage a",
            "--stage a=yes:x:x --stage b",
            "--event event --stage a --stage b",
            "--event e --start go --stage a=go:stop --stage b=ok:err",
        ):
            self.assertEqual(
                invoke('{"id":"x","a":true,"b":true}', *args.split()).returncode, 2
            )

    def test_readonly_sqlite(self):
        import sqlite3
        import tempfile
        from contextlib import closing

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "events #1.db"
            with closing(sqlite3.connect(path)) as db:
                db.execute(
                    "CREATE TABLE jobs (req INTEGER PRIMARY KEY, allowed INTEGER, result TEXT)"
                )
                db.executemany(
                    "INSERT INTO jobs VALUES(?,?,?)",
                    [(1, 1, "sent"), (2, 0, None), (3, 1, "lost")],
                )
                db.commit()
            before = path.read_bytes()

            def run(file, table):
                return subprocess.run(
                    [
                        sys.executable,
                        "-B",
                        "scripts/trace.py",
                        str(file),
                        "--table",
                        table,
                        "--id",
                        "req",
                        "--stage",
                        "allowed",
                        "--stage",
                        "delivered=result:sent:lost",
                        "--json",
                    ],
                    cwd=ROOT,
                    text=True,
                    capture_output=True,
                )

            proc = run(path, "jobs")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            out = json.loads(proc.stdout)
            self.assertEqual((out["completed"], out["blocked"]), (1, 2))
            self.assertEqual(run(path, 'jobs" WHERE 0 --').returncode, 2)
            self.assertEqual(before, path.read_bytes())
            missing = path.with_name("missing.db")
            self.assertEqual(run(missing, "jobs").returncode, 2)
            self.assertFalse(missing.exists())
