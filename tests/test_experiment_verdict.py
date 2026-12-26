"""Check the installed script through its public process and JSON interfaces."""

import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

SKILL = Path(__file__).resolve().parents[1] / "skills" / "experiment-verdict"
SCRIPT = SKILL / "scripts" / "verdict.py"
HEADER = "group,run,variant,value\n"


def case(group, run, base, candidate, naive):
    return (
        f"{group},{run},baseline,{base}\n"
        f"{group},{run},candidate,{candidate}\n"
        f"{group},{run},naive,{naive}\n"
    )


class VerdictTest(unittest.TestCase):
    def cli(self, data, expected, code, direction="lower", minimum="0", human=False):
        path = "-" if isinstance(data, str) else str(data)
        with TemporaryDirectory() as directory:
            p = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(SCRIPT),
                    path,
                    "--expected",
                    str(expected),
                    "--direction",
                    direction,
                    "--min-gain",
                    minimum,
                    *([] if human else ["--json"]),
                ],
                input=data if path == "-" else None,
                encoding="utf-8",
                cwd=directory,
                capture_output=True,
                timeout=10,
            )
            self.assertEqual(list(Path(directory).iterdir()), [])
        self.assertEqual(p.returncode, code, p.stderr or p.stdout)
        if code == 2:
            self.assertEqual(p.stdout, "")
            self.assertNotIn("Traceback", p.stderr)
            return
        self.assertEqual(p.stderr, "")
        return p.stdout if human else json.loads(p.stdout)

    def test_all_six_wins_over_previous_can_lose_to_simple_rule(self):
        path = SKILL / "examples/forecast.csv"
        r = self.cli(path, 6, 1)
        self.assertEqual(r["reason"], "missed_naive")
        baseline, naive = [r["comparisons"][k] for k in ("baseline", "naive")]
        self.assertEqual((baseline["wins"], naive["losses"]), (6, 6))
        self.assertEqual(baseline["gain_pct"], 25)
        self.assertAlmostEqual(naive["gain_pct"], -400 / 23)
        lines = path.read_text().splitlines()
        self.assertEqual(r, self.cli(HEADER + "\n".join(reversed(lines[1:])), 6, 1))

    def test_export_hides_two_regressions(self):
        path = SKILL / "examples/latency.csv"
        r = self.cli(path, 3, 3)
        self.assertEqual(r["reason"], "group_sensitive")
        row = r["comparisons"]["baseline"]
        self.assertGreater(row["gain_pct"], 43)
        self.assertEqual(
            row["omission_flips"], [dict(group="export", gain=-10, remaining_pairs=2)]
        )
        self.assertEqual(row["gain_range"], [-15, 210])
        self.assertEqual(r["comparisons"]["naive"]["omission_flips"], [])
        self.assertIn("export", self.cli(path, 3, 3, human=True))

    def test_group_weighting_can_flip_even_when_all_omissions_pass(self):
        # Two large groups can hide two poorly performing smaller ones.
        rows = [case(g, i, 30, 20, 32) for g in ("A", "B") for i in range(5)]
        rows += [case(g, 1, 10, 21, 32) for g in ("C", "D")]
        r = self.cli(HEADER + "".join(rows), 12, 3)
        row = r["comparisons"]["baseline"]
        self.assertEqual(row["omission_flips"], [])
        self.assertTrue(row["weighting_flip"])
        self.assertEqual(row["equal_group_gain"], -0.5)

    def test_withhold_all_repetitions_of_one_group_at_once(self):
        rows = (
            case("A", 1, 20, 10, 30)
            + case("A", 2, 20, 10, 30)
            + case("B", 1, 9, 10, 30)
        )
        row = self.cli(HEADER + rows, 3, 3)["comparisons"]["baseline"]
        self.assertEqual(
            row["omission_flips"], [dict(group="A", remaining_pairs=1, gain=-1)]
        )

    def test_exact_limit_and_higher_is_better(self):
        rows = HEADER + case("x", 1, 0.8, 0.9, 0.7) + case("y", 1, 0.8, 0.9, 0.6)
        r = self.cli(rows, 2, 0, "higher", "0.1")
        self.assertEqual(r["verdict"], "ADOPT")
        self.assertEqual(r["comparisons"]["baseline"]["gain_range"], [0.1, 0.1])
        self.assertEqual(
            self.cli(rows, 2, 1, "higher", "0.11")["reason"], "missed_baseline"
        )

    def test_one_shared_dataset_cannot_pass_on_many_seeds_alone(self):
        rows = HEADER + "".join(case("x", n, -3, -4, 0) for n in range(4))
        r = self.cli(rows, 4, 3)
        self.assertEqual(r["reason"], "only_one_group")
        self.assertIsNone(r["comparisons"]["naive"]["gain_pct"])
        self.assertIsNone(r["comparisons"]["baseline"]["gain_pct"])

    def test_ties_do_not_count_as_improvement(self):
        rows = HEADER + case("x", 1, 1, 1, 1) + case("y", 1, 1, 1, 1)
        r = self.cli(rows, 2, 1)
        self.assertEqual(r["reason"], "missed_baseline_and_naive")
        self.assertEqual(r["comparisons"]["baseline"]["ties"], 2)

    def test_failed_and_incomplete_observations_never_drop_out_silently(self):
        rows = (
            HEADER
            + case("ok", 1, 4, 2, 3)
            + case("bad", 1, 4, "failed", "")
            + "other,1,naive,5\n"
        )
        r = self.cli(rows, 3, 3)
        self.assertEqual(r["complete"], 1)
        self.assertNotIn("comparisons", r)
        self.assertEqual(
            [item["problem"] for item in r["issues"]],
            ["failed", "failed", "missing", "missing"],
        )

    def test_shifted_ids_and_missing_whole_cases(self):
        rows = HEADER + case("a", 1, 8, 6, 7) + case("b", 2, 8, 6, 7)
        for planned in (1, 3):
            self.assertEqual(self.cli(rows, planned, 3)["observed"], 2)
        changed = rows.replace("a,1,candidate", "a,2,candidate")
        r = self.cli(changed, 2, 3)
        self.assertEqual((r["observed"], r["complete"]), (3, 1))

    def test_invalid_data_and_duplicate_retries(self):
        base = case("a", 1, 3, 2, 5)
        for bad in (
            "a,1,candidate,9",
            "b,1,baseline,NaN",
            "b,1,naive,Inf",
            "b,1,candidate,2,3",
            "b,1,typo,6",
            "b,1,naive,2_0",
            "b,1,baseline,1e999999",
            "b,,baseline,1",
            "b,1,candidate",
            'b,1,baseline,"1',
        ):
            with self.subTest(bad=bad):
                self.cli(HEADER + base + bad, 1, 2)
        self.cli("group,run,variant,value,value\n", 1, 2)
        self.cli(HEADER + base, 0, 2)
        self.cli(HEADER + base, 1, 2, minimum="-0.1")

    def test_positive_average_but_fails_minimum_after_removing_one_group(self):
        data = HEADER + case("week1", 1, 8, 2, 9) + case("week2", 1, 6, 5, 8)
        row = self.cli(data, 2, 3, minimum="2")["comparisons"]["baseline"]
        self.assertTrue(row["passes"])
        self.assertEqual(row["omission_flips"][0]["group"], "week1")
