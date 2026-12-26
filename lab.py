"""Repeatable date-range indexing experiment against a synthetic retail star schema."""
from __future__ import annotations

import argparse
import json
import random
import sqlite3
import statistics
from datetime import date, timedelta
from pathlib import Path
from time import perf_counter_ns

SQL_DIR = Path(__file__).resolve().parent / "sql"


def read_sql(name: str) -> str:
    return (SQL_DIR / name).read_text(encoding="utf-8")


def parameters(start_date: str, end_date: str) -> dict[str, str]:
    start, end = date.fromisoformat(start_date), date.fromisoformat(end_date)
    if start >= end:
        raise ValueError("start must be before end (exclusive)")
    return {"start_date": start.isoformat(), "end_date": end.isoformat()}


def populate(conn: sqlite3.Connection, rows: int, seed: int) -> None:
    """Create a fresh schema and load reproducible pseudo-random sales."""
    if rows < 1:
        raise ValueError("rows must be positive")
    conn.executescript(read_sql("schema.sql"))
    conn.executemany("INSERT INTO dim_product VALUES (?, ?)",
                     [(n, ("Home", "Office", "Sports")[n % 3]) for n in range(1, 31)])
    conn.executemany("INSERT INTO dim_store VALUES (?, ?)",
                     [(n, ("North", "South", "East", "West")[n % 4]) for n in range(1, 9)])
    rng = random.Random(seed)
    first = date(2024, 1, 1)
    days = [(first + timedelta(days=i)).isoformat() for i in range(731)]

    def generate():
        for i in range(1, rows + 1):
            qty = rng.randint(1, 8)
            yield (i, rng.choice(days), rng.randint(1, 30), rng.randint(1, 8),
                   qty, qty * rng.randint(100, 5000))

    with conn:
        conn.executemany("INSERT INTO fact_sales VALUES (?, ?, ?, ?, ?, ?)", generate())


def explain(conn: sqlite3.Connection, sql: str, params: dict[str, str]) -> list[str]:
    return [str(row[3]) for row in conn.execute("EXPLAIN QUERY PLAN " + sql, params)]


def measure(conn: sqlite3.Connection, sql: str, params: dict[str, str],
            repeats: int) -> dict:
    """Exclude setup, use a warm-up and measure complete result materialization."""
    if repeats < 1:
        raise ValueError("repeats must be positive")
    expected = conn.execute(sql, params).fetchall()
    timings = []
    for _ in range(repeats):
        begin = perf_counter_ns()
        result = conn.execute(sql, params).fetchall()
        timings.append((perf_counter_ns() - begin) / 1_000_000)
        if result != expected:
            raise RuntimeError("query changed results across repetitions")
    return {"plan": explain(conn, sql, params),
            "samples_ms": [round(n, 6) for n in timings],
            "median_ms": round(statistics.median(timings), 6),
            "result": expected}


def benchmark(rows: int = 200_000, seed: int = 7, repeats: int = 5,
              start_date: str = "2025-05-01", end_date: str = "2025-05-08") -> dict:
    params = parameters(start_date, end_date)
    if repeats < 1:
        raise ValueError("repeats must be positive")
    conn = sqlite3.connect(":memory:")
    try:
        populate(conn, rows, seed)
        sql = read_sql("date_range.sql")
        before = measure(conn, sql, params, repeats)
        index_sql = read_sql("index.sql")
        index_start = perf_counter_ns()
        conn.executescript(index_sql)
        index_build_ms = (perf_counter_ns() - index_start) / 1_000_000
        # Both runs intentionally share the same dataset, query, and connection.
        after = measure(conn, sql, params, repeats)
        if before["result"] != after["result"]:
            raise RuntimeError("index changed query results")
        matched_rows = sum(row[2] for row in before["result"])
        return {"sqlite_version": sqlite3.sqlite_version, "rows": rows, "seed": seed,
                **params, "matched_rows": matched_rows, "repeats": repeats,
                "index_build_ms": round(index_build_ms, 6),
                "before": before, "after": after, "results_identical": True}
    finally:
        conn.close()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rows", type=int, default=200_000)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--start", default="2025-05-01", help="inclusive ISO date")
    parser.add_argument("--end", default="2025-05-08", help="exclusive ISO date")
    parser.add_argument("--json", action="store_true", help="emit machine-readable report")
    args = parser.parse_args(argv)
    try:
        report = benchmark(args.rows, args.seed, args.repeats, args.start, args.end)
    except ValueError as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(report, indent=2))
        return 0
    print(f"SQLite {report['sqlite_version']} | {args.rows:,} facts | seed {args.seed}")
    print(f"Date range: [{report['start_date']}, {report['end_date']})")
    print(f"Matched: {report['matched_rows']:,} facts | results unchanged: yes")
    print(f"Index build: {report['index_build_ms']:.4f} ms")
    for label in ("before", "after"):
        section = report[label]
        print(f"\n{label.upper()} INDEX: median {section['median_ms']:.4f} ms "
              f"over {args.repeats} timed executions")
        for plan in section["plan"]:
            print("  " + plan)
    print("\nMeasurements are local and not a guarantee of improvement.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
