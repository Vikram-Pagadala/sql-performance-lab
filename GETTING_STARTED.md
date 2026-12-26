# SQL Performance Lab: first-time guide

[Project overview](README.md) · [Contributing](CONTRIBUTING.md)

## What this lab includes

A small reproducible data warehouse indexing experiment. Python creates a SQLite database in memory using seeded, generated retail sales; it runs the same grouped analytical query before and after a date index, verifies complete results match, and reports actual query plans and timings.

| Learning topic | What to inspect |
| --- | --- |
| Star schema | Retail facts joined to product and store dimensions |
| Filtering | Half-open calendar intervals and parameterized predicates |
| Indexing | SQLite B-tree on the date column |
| Query plans | Compare `SCAN` and `SEARCH ... USING INDEX` |
| Benchmarking | Multiple runs, medians, correctness checks, and selectivity |

## 1. Open the project

Requires Python 3.10+ and Git (or download a ZIP from GitHub). No dependencies, services, credentials or external datasets.

```sh
git clone https://github.com/Vikram-Pagadala/sql-performance-lab.git
cd sql-performance-lab
python --version
python lab.py --help
```

Use `python3` instead on systems where that is the Python 3 command. Run examples from the repository root.

## 2. Run a small, selective query

```sh
python lab.py --rows 10000 --seed 7 --repeats 3
```

The generated data spans 2024–2025. The default filter is `[2025-05-01, 2025-05-08)` (start inclusive, end exclusive). In a verification run using Python 3.12 and SQLite 3.55, the result matched 81 of 10,000 facts, and reported `results unchanged: yes`. The plan included:

- Before indexing: `SCAN f`
- After indexing: `SEARCH f USING INDEX ix_fact_sales_date (sale_date>? AND sale_date<?)`

The output reports a query median in milliseconds for each run and a separate one-time index build duration in milliseconds. Your timings and exact plan details may differ depending on machine, Python/SQLite version and query optimizer. A faster result is not guaranteed.

## 3. Change selectivity and test a wide range

```sh
python lab.py --rows 10000 --seed 7 --repeats 3 --start 2024-01-01 --end 2026-01-01
```

The full date interval matches all 10,000 facts. In the reference verification, the narrow filter benefited from the index, while the wide-range test was slower after indexing. Look at your own medians and plan choices. The index can cost additional lookups and is not universally beneficial. Never compare two different datasets, queries, or row counts as if they were the same benchmark.

## 4. Save a machine-readable result

```sh
python lab.py --rows 10000 --seed 7 --repeats 3 --json
```

This emits JSON with the row count, matched facts, date bounds, SQLite version, repetitions, seed, plans, query timings, separate `index_build_ms`, complete grouped results and a `results_identical` flag. Redirect output to a new file in a scratch folder if you want to compare experiments.

## 5. Explore the source

- [sql/schema.sql](sql/schema.sql) defines fact and dimension tables.
- [sql/date_range.sql](sql/date_range.sql) joins dimensions and groups totals using date parameters. Revenue uses integer cents.
- [sql/index.sql](sql/index.sql) creates the date index under study.
- [lab.py](lab.py) generates sample sales; `explain` captures plans; `measure` times full result materialization; `benchmark` checks result equality.

## 6. Practice and verify

```sh
python -m unittest discover -s tests -v
```

Try `--rows 200000 --repeats 5`, a one-day filter, or a future date range with no matches. Compare the result count and plan each time. Edit the SQL files only in a personal branch; propose a compound-index comparison or an alternative aggregate with a correctness test.

The experiment measures local warm-query execution separately from index build; neither measurement includes data preparation. Index build measures one execution of the index SQL after reading the file, not a query median. The experiment does not isolate cache/order effects. This is SQLite, not Fabric Warehouse or SQL Server. Use the benchmark to learn how to interpret plans and selectivity, not to promise speed in another engine.
