# Lakehouse performance evidence

## Purpose

The checked-in shipment fixture is tiny. It demonstrates ingestion and CDC
semantics, not performance. This harness creates deterministic synthetic Delta
input at a configurable scale and records the Spark plan, execution times, and
Delta table metadata for the Gold aggregation. It does not apply an optimization
or assert that one layout is faster.

Run the harness only in a non-production Unity Catalog schema with permission to
create tables. It leaves two uniquely named Delta tables so the evidence can be
reviewed; table names are printed in the report. Drop them after exporting the
evidence. Larger scales can consume compute and storage.

## Run in a Databricks Python context

From a Databricks notebook or Python task attached to a non-production workspace,
make the repository root (including `benchmarks/`) available through a Git
folder or workspace files. The current pipeline Bundle syncs the Lakeflow source
under `src/`; it does not include this benchmark harness automatically.

```python
from benchmarks.benchmark_gold_aggregation import run_benchmark

report = run_benchmark(
    spark,
    catalog="main",
    schema="logistics_forecasting_dev",
    row_count=5_000_000,
    partitions=128,
    repetitions=4,
    anchor_date="2026-12-01",
)
```

Start with a smaller row count to verify permissions and compute behavior. Use
the same input scale and query for comparisons. Do not compare a cold run with a
warm/cached run without labeling the cache state.

## Evidence to retain

The generated dates are anchored to a fixed date by default, and the harness
prints:

- Spark version, input/output row counts, requested partition count, and UTC run time;
- formatted physical plans for the Gold aggregation and filtered Gold query;
- Delta `DESCRIBE DETAIL` fields including file count, bytes, partition columns,
  and clustering columns when available;
- the latest Delta history operation and operation metrics;
- write timing and repeated filtered-query timing values plus their median.

The harness does not clear or disable Spark/platform caches between repetitions.
Its timing report labels this behavior, and sequential measurements may warm
caches. Treat the timings as observations from one ordered run, not as
independent cold-cache measurements.

This measures the Delta Gold aggregation path only. It does not measure Auto
Loader discovery, pipeline orchestration, forecast generation, or end-to-end job
latency.

The synthetic input cycles across 730 calendar dates and assigns every date to
the Monday at the start of its week. Depending on the weekday of `anchor_date`,
the date range spans 105 or 106 weekly buckets. With 100 branch identifiers,
the Gold grain has at most 10,600 week/branch groups; the exact observed group
count is included as `gold_rows` in the report. A default 5,000,000-row run is
therefore a roughly five-million-row input aggregated to at most 10,600 rows,
not 730 daily buckets per branch.

Also capture the corresponding job run and Spark UI/Query Profile when available.
Record workspace type, serverless/runtime version, compute size, concurrent load,
data scale, cold/warm cache state, and the exact query. Query Profile can show
operator metrics such as rows processed, time, memory, IO, and file pruning; do
not infer a generic speedup from a single run.

## Optional layout experiments

Only after a baseline exists, test a specific layout or query change on an
independent copy of the same input. Record the exact change, `EXPLAIN FORMATTED`
plan, Delta detail/history, and repeated measurements for both variants under
the same runtime and compute conditions. Keep the result as an experiment, not a
general claim. Do not add partitioning, liquid clustering, Z-ordering, caching,
or `OPTIMIZE` solely because they are available; choose them from observed
workload characteristics and the current Databricks guidance.

No benchmark has been run in a Databricks workspace for this repository, so no
performance result or speedup is currently claimed.
