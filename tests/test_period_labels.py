"""Regression test for duplicate reporting-period labels during CSV import."""
import csv
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

PARSER = Path(__file__).resolve().parents[1] / "parser.py"


class PeriodLabelsTest(unittest.TestCase):
    def test_rebuild_preserves_returns_and_normalizes_periods(self):
        fixtures = [
            ("1 Jan, 2025 to 30 Apr, 2025", "1 Jan. 2025 to 30 Apr. 2025"),
            ("1 Jan. 2025 to 30 Apr. 2025", "1 Jan. 2025 to 30 Apr. 2025"),
            ("1 May, 2025 to 31 Aug, 2025", "1 May. 2025 to 31 Aug. 2025"),
            ("1 May. 2025 to 31 Aug. 2025", "1 May. 2025 to 31 Aug. 2025"),
            ("1 Sep, 2025 to 31 Dec, 2025", "1 Sep. 2025 to 31 Dec. 2025"),
            ("1 Sep. 2025 to 31 Dec. 2025", "1 Sep. 2025 to 31 Dec. 2025"),
            ("1 Sep, 2025 to 31 Dec. 2025", "1 Sep. 2025 to 31 Dec. 2025"),
            ("1 Sep, 2015 to 31 Dec, 2015", "1 Sep. 2015 to 31 Dec. 2015"),
        ]
        for label in (
            "unexpected label",
            "1 Jan, 2025 to 30 Apr, 2024",
            "1 Jan, 2025 to 31 Dec, 2025",
            "1 May, 2025 to 30 Aug, 2025",
            "false",
            "",
        ):
            fixtures.append((label, label))

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "data").mkdir()
            expected = {}
            with (root / "data" / "fixture.csv").open(
                "w", newline="", encoding="utf-8"
            ) as stream:
                writer = csv.writer(stream)
                writer.writerow(["Id", "Url", "Lobbyist Name", "Date Published", "Period"])
                for i, (label, canonical) in enumerate(fixtures):
                    url = f"https://example.invalid/{i}"
                    writer.writerow([i, url, "Fixture Lobbyist", "01/01/2026 08:00", label])
                    expected[url] = canonical

            result = subprocess.run(
                [sys.executable, str(PARSER)], cwd=root,
                capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

            with sqlite3.connect(root / "lobbying.db") as db:
                actual = db.execute("SELECT url, period FROM lobbying_records").fetchall()
                self.assertEqual(len(actual), len(fixtures))
                self.assertEqual(dict(actual), expected)
                count = db.execute(
                    "SELECT COUNT(*) FROM lobbying_records WHERE period = ? AND period_year = ?",
                    ("1 Sep. 2025 to 31 Dec. 2025", 2025),
                ).fetchone()[0]
                self.assertEqual(count, 3)
                self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertTrue((root / "data" / "derived" / "explore_insights.json").is_file())


if __name__ == "__main__":
    unittest.main()
