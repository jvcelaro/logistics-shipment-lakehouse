"""Run a reproducible Spark/Delta benchmark in a non-production workspace.

This module only creates uniquely named benchmark tables and reports evidence.
It does not optimize tables or claim a speedup. Run it with a SparkSession on
Databricks after reviewing the target catalog, schema, and scale.
"""

from __future__ import annotations

import json
import re
import statistics
import time
import uuid
from datetime import datetime, timezone
from typing import Any

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F

IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def quote_identifier(value: str) -> str:
    """Validate one SQL identifier and quote it for generated table names."""
    if not IDENTIFIER.fullmatch(value):
        raise ValueError(f"Invalid Unity Catalog identifier: {value!r}")
    return f"`{value}`"


def make_synthetic_events(
    spark: SparkSession,
    row_count: int,
    partitions: int,
    anchor_date: str,
) -> DataFrame:
    """Create deterministic weekly shipment events without collecting rows locally."""
    if row_count < 1:
        raise ValueError("row_count must be greater than zero")
    if partitions < 1:
        raise ValueError("partitions must be greater than zero")

    event_ids = spark.range(0, row_count, numPartitions=partitions)
    return event_ids.select(
        F.col("id").alias("event_id"),
        F.to_date(
            F.date_trunc(
                "week",
                F.date_sub(
                    F.lit(anchor_date).cast("date"),
                    F.pmod(F.col("id"), F.lit(730)).cast("int"),
                ).cast("timestamp"),
            )
        ).alias("week_start"),
        F.concat(F.lit("BR-"), F.format_string("%03d", F.pmod(F.col("id"), F.lit(100)))).alias(
            "branch"
        ),
        F.concat(F.lit("CARGO-"), F.format_string("%02d", F.pmod(F.col("id"), F.lit(8)))).alias(
            "cargo_type"
        ),
        (F.pmod(F.col("id") * F.lit(31), F.lit(8000)) + F.lit(1)).cast("double").alias("volume"),
    )


def aggregate_weekly_branch_volume(events: DataFrame) -> DataFrame:
    """Return the Gold aggregate at week and branch grain."""
    return events.groupBy("week_start", "branch").agg(
        F.sum("volume").alias("weekly_volume"),
        F.count(F.lit(1)).alias("event_count"),
    )


def run_benchmark(
    spark: SparkSession,
    catalog: str,
    schema: str,
    row_count: int = 5_000_000,
    partitions: int = 128,
    repetitions: int = 4,
    anchor_date: str = "2026-12-01",
) -> dict[str, Any]:
    """Write synthetic Delta input, explain/measure Gold aggregation, and report metadata."""
    if repetitions < 2:
        raise ValueError("Use at least two repetitions to report repeatable query timings")

    catalog_id = quote_identifier(catalog)
    schema_id = quote_identifier(schema)
    namespace = f"{catalog_id}.{schema_id}"
    run_id = uuid.uuid4().hex[:10]
    source_name = f"benchmark_events_{run_id}"
    gold_name = f"benchmark_gold_{run_id}"
    source_table = f"{namespace}.{quote_identifier(source_name)}"
    gold_table = f"{namespace}.{quote_identifier(gold_name)}"

    events = make_synthetic_events(spark, row_count, partitions, anchor_date)
    events.write.format("delta").mode("errorifexists").saveAsTable(source_table)

    source = spark.read.table(source_table)
    gold_aggregate = aggregate_weekly_branch_volume(source)
    print("=== Gold aggregation physical plan (formatted) ===")
    gold_aggregate.explain(mode="formatted")

    write_started = time.perf_counter()
    gold_aggregate.write.format("delta").mode("errorifexists").saveAsTable(gold_table)
    write_seconds = time.perf_counter() - write_started

    query = (
        spark.read.table(gold_table)
        .where(F.col("branch") == "BR-042")
        .groupBy("week_start")
        .agg(F.sum("weekly_volume").alias("weekly_volume"))
    )
    print("=== Filtered Gold query physical plan (formatted) ===")
    query.explain(mode="formatted")

    timings: list[float] = []
    result_count = 0
    for _ in range(repetitions):
        started = time.perf_counter()
        result_count = query.count()
        timings.append(time.perf_counter() - started)

    source_count = source.count()
    gold_count = spark.read.table(gold_table).count()
    detail = spark.sql(f"DESCRIBE DETAIL {gold_table}").first().asDict(recursive=True)
    history = spark.sql(f"DESCRIBE HISTORY {gold_table} LIMIT 1").first().asDict(recursive=True)

    report = {
        "run_id": run_id,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "spark_version": spark.version,
        "spark_default_parallelism": spark.sparkContext.defaultParallelism,
        "anchor_date": anchor_date,
        "runtime_context": {
            key: spark.conf.get(key, None)
            for key in (
                "spark.databricks.clusterUsageTags.clusterId",
                "spark.databricks.clusterUsageTags.clusterName",
                "spark.databricks.clusterUsageTags.clusterWorkers",
                "spark.databricks.clusterUsageTags.clusterNodeType",
                "spark.databricks.clusterUsageTags.sparkVersion",
            )
        },
        "requested_input_rows": row_count,
        "observed_input_rows": source_count,
        "gold_rows": gold_count,
        "filtered_result_rows": result_count,
        "partitions_requested": partitions,
        "timing_seconds": {
            "gold_delta_write": write_seconds,
            "filtered_query_repetitions": timings,
            "filtered_query_median": statistics.median(timings),
        },
        "timing_method": {
            "query_repetitions": repetitions,
            "cache_control": "not explicitly cleared or disabled",
            "interpretation": (
                "Sequential repetitions may warm Spark or platform caches; do not treat the "
                "median as a cold-cache measurement."
            ),
        },
        "gold_delta_detail": {
            key: detail.get(key)
            for key in (
                "format",
                "numFiles",
                "sizeInBytes",
                "partitionColumns",
                "clusteringColumns",
            )
            if key in detail
        },
        "gold_delta_latest_history": {
            "timestamp": history.get("timestamp"),
            "operation": history.get("operation"),
            "operationMetrics": history.get("operationMetrics"),
        },
        "tables_to_review_and_drop_when_done": [source_table, gold_table],
        "limitations": [
            "One run does not establish a speedup or a general performance claim.",
            (
                "Spark cache state, serverless sizing, runtime version, and concurrent "
                "load affect timings."
            ),
            "Use Query Profile/Spark UI for operator-level execution evidence.",
        ],
    }
    print(json.dumps(report, indent=2, default=str))
    return report
