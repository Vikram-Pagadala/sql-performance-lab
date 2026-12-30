# SQL Performance Lab

**Run your own SQL indexing experiment, instead of trusting a performance claim.**

A dependency-free Python and SQLite lab for a common data warehouse access pattern: filtering a large retail fact table by date, joining dimensions and aggregating revenue. It compares real query plans and timings before and after adding a date index, and verifies the query returns identical results.

## Run locally

Requires Python 3.10+; no services, credentials or external datasets.

```bash
git clone https://github.com/Vikram-Pagadala/sql-performance-lab.git
cd sql-performance-lab
python lab.py
python lab.py --rows 1000000 --repeats 7 --start 2025-05-01 --end 2025-05-08
python lab.py --rows 50000 --json
python -m unittest discover -s tests -v
```

The default experiment uses 200,000 synthetic sales, seed 7 and a seven-day filter. Generation is deterministic; timings depend on your own computer. JSON includes result rows, individual samples, median times, query plans, the SQLite version and the separate `index_build_ms` metric.

## Compare indexes for one store

```bash
python lab.py --store-id 2 --rows 50000 --repeats 3
python lab.py --store-id 2 --rows 50000 --repeats 3 --json
```

This optional experiment binds a store ID and the same half-open date range
in `sql/store_range.sql`. Stores 1–8 have synthetic sales; try 99 for an empty
result. Without `--store-id` the original date-only experiment runs.

Each trial starts with a fresh copy of one unindexed database. Compare the
`no_index`, `date_only` and `store_date` plans under `trials` in JSON. The last
trial builds only `(store_id, sale_date)` so the equality column comes before
the range column. Building the index is timed separately (`null` without an
index); copying the data is not timed. Each trial warms up the query, records
samples and a median, and must return the same ordered groups and totals.
The trials still run in sequence. Plans and timings vary; no speedup is assumed.

## Data model and experiment

```mermaid
flowchart LR
  A[Deterministic synthetic data] --> F[fact_sales]
  P[dim_product] --> F
  S[dim_store] --> F
  F --> B[Baseline date-range query]
  F --> I[Create B-tree date index]
  I --> C[Same query after indexing]
  B --> V[Compare results, plans and median timings]
  C --> V
```

- Fact grain: one sale row, with day, product, store, units and revenue in integer cents.
- Dimensions: product category and store region.
- Query: a half-open interval (`sale_date >= start AND sale_date < end`) with grouped totals.
- Experiment: query the same in-memory data with no date index; create `ix_fact_sales_date`; execute again.
- Verification: compare all grouped rows, including count, units and revenue. The program fails if the results differ.

### What to study

1. Inspect the plan's scan/search operators. A narrow date range can use an index search in SQLite.
2. Compare a one-day filter against two years. Index lookups have costs, and a low-selectivity predicate can be less beneficial.
3. Increase the row count or repeat count. Do not infer a speed guarantee from one measurement.
4. Try altering the query or index in the SQL files; check correctness and compare on your own setup.

Query timings are warm-query wall-clock measurements including result materialization, excluding data setup and index creation. The separate index build time measures executing `sql/index.sql` once, not reading the file or populating the tables; it is not a query median. The baseline and indexed queries run in sequence on the same connection. They are not isolated trials: cache and ordering effects are possible. This is not a production benchmark, and a read benefit must be balanced against index storage and write overhead.

## Engine-specific scope

This experiment runs on SQLite, not Microsoft Fabric. SQL Server row-store tables may similarly use a nonclustered B-tree index and range seeks. Fabric Warehouse is a distributed analytics engine with different physical storage and optimization behavior; discuss partition pruning, data skipping and query shape in the appropriate engine rather than assuming this SQLite index can be created there.

## Repository tour

| Path | Purpose |
| --- | --- |
| `lab.py` | CLI, deterministic generator, plan capture and correctness checks |
| `sql/schema.sql` | Retail star schema |
| `sql/date_range.sql` | Parameterized analytical query |
| `sql/index.sql` | Index under test |
| `tests/test_lab.py` | Regression tests and CLI smoke test |

Contributions are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) and [LICENSE](LICENSE). All data is generated; there is no employer or customer data.
