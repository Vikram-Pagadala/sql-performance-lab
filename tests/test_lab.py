import json
import math
import sqlite3
import subprocess
import sys
import unittest
from unittest.mock import patch
from pathlib import Path

from lab import benchmark, parameters, populate, read_sql


class TestLab(unittest.TestCase):
    def test_reproducible_data(self):
        results = []
        for _ in range(2):
            with sqlite3.connect(":memory:") as conn:
                populate(conn, 20, 42)
                results.append(conn.execute("SELECT * FROM fact_sales ORDER BY sale_id").fetchall())
                self.assertEqual(conn.execute("PRAGMA foreign_key_check").fetchall(), [])
        self.assertEqual(results[0], results[1])

    def test_query_plan_and_equivalence(self):
        report = benchmark(rows=15_000, repeats=2)
        self.assertTrue(report["results_identical"])
        self.assertEqual(report["before"]["result"], report["after"]["result"])
        self.assertGreater(report["matched_rows"], 0)
        self.assertTrue(any("SCAN" in step and "f" in step for step in report["before"]["plan"]))
        self.assertTrue(any("ix_fact_sales_date" in step for step in report["after"]["plan"]))
        self.assertEqual(len(report["after"]["samples_ms"]), 2)

    def test_empty_range(self):
        result = benchmark(rows=10, repeats=1, start_date="2030-01-01", end_date="2030-01-02")
        self.assertEqual(result["matched_rows"], 0)
        self.assertEqual(result["after"]["result"], [])

    def test_half_open_range(self):
        with sqlite3.connect(":memory:") as conn:
            populate(conn, 1, 1)
            conn.execute("DELETE FROM fact_sales")
            conn.executemany("INSERT INTO fact_sales VALUES (?, ?, 1, 1, 1, 250)",
                             [(1, "2025-01-01"), (2, "2025-01-02")])
            result = conn.execute(read_sql("date_range.sql"), parameters("2025-01-01", "2025-01-02")).fetchall()
            self.assertEqual(result[0][2:], (1, 1, 250))

    def test_invalid_arguments(self):
        for args in ({"rows": 0}, {"repeats": 0}, {"start_date": "2027-01-01"},
                     {"start_date": "not-a-date"}):
            with self.subTest(args=args), self.assertRaises(ValueError):
                benchmark(**args)

    def assert_index_build_metric(self, report):
        value = report["index_build_ms"]
        self.assertIsInstance(value, (int, float))
        self.assertTrue(math.isfinite(value))
        self.assertGreaterEqual(value, 0)

    def test_index_build_metric(self):
        report = benchmark(rows=100, repeats=1)
        self.assert_index_build_metric(report)
        self.assertTrue(report["results_identical"])

    def test_index_build_timing_is_separate(self):
        # A synthetic clock makes the three intervals distinct; SQL still runs.
        clock = [1_000_000, 1_250_000, 2_000_000, 5_000_000, 10_000_000, 10_750_000]
        with patch("lab.perf_counter_ns", side_effect=clock):
            report = benchmark(rows=100, repeats=1)
        self.assertEqual(report["before"]["samples_ms"], [0.25])
        self.assertEqual(report["index_build_ms"], 3.0)
        self.assertEqual(report["after"]["samples_ms"], [0.75])

    def test_cli_text_index_build_metric(self):
        root = Path(__file__).resolve().parents[1]
        output = subprocess.check_output(
            [sys.executable, str(root / "lab.py"), "--rows", "100", "--repeats", "1"],
            text=True,
        )
        line, = [line for line in output.splitlines() if line.startswith("Index build: ")]
        self.assert_index_build_metric({"index_build_ms": float(line.split()[2])})
        self.assertTrue(line.endswith(" ms"))
        self.assertIn("results unchanged: yes", output)

    def test_cli_json_output(self):
        root = Path(__file__).resolve().parents[1]
        output = subprocess.check_output(
            [sys.executable, str(root / "lab.py"), "--rows", "100", "--repeats", "1", "--json"],
            text=True,
        )
        report = json.loads(output)
        self.assertTrue(report["results_identical"])
        self.assert_index_build_metric(report)


if __name__ == "__main__":
    unittest.main()
