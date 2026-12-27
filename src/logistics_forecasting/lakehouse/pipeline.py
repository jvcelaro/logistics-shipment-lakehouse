"""Lakeflow Spark Declarative Pipelines for shipment-volume events.

This module is evaluated by Lakeflow pipelines. The local forecasting application
does not import it, because ``pyspark.pipelines`` is provided by Databricks.
"""

# The Lakeflow runtime injects the active Spark session into dataset functions.
# ruff: noqa: F821

from pyspark import pipelines as dp
from pyspark.sql import functions as F

from logistics_forecasting.lakehouse.transforms import (
    aggregate_weekly_branch_volume,
    normalize_shipment_events,
)


@dp.table(
    name="bronze_shipment_events",
    comment="Raw shipment-volume events ingested from landing files with source metadata.",
)
def bronze_shipment_events():
    """Incrementally ingest CSV files and preserve the original fields as strings."""
    source_path = spark.conf.get("source_path")

    return (
        spark.readStream.format("cloudFiles")
        .option("cloudFiles.format", "csv")
        .option("cloudFiles.schemaEvolutionMode", "addNewColumns")
        .option("header", "true")
        .load(source_path)
        .select(
            "*",
            F.col("_metadata.file_path").alias("source_file"),
            F.current_timestamp().alias("ingested_at"),
        )
    )


@dp.table(
    name="silver_shipment_events",
    comment="Typed and quality-checked shipment events, before current-state CDC.",
)
@dp.expect_or_drop(
    "valid_business_key",
    "week_start IS NOT NULL AND branch IS NOT NULL AND branch <> '' "
    "AND cargo_type IS NOT NULL AND cargo_type <> ''",
)
@dp.expect_or_drop("valid_update_timestamp", "updated_at IS NOT NULL")
@dp.expect_or_drop("non_negative_volume", "volume IS NOT NULL AND volume >= 0")
def silver_shipment_events():
    """Cast raw fields and drop invalid events while retaining them in Bronze."""
    raw = spark.readStream.table("bronze_shipment_events")
    return normalize_shipment_events(raw)


@dp.materialized_view(
    name="quarantine_shipment_events",
    comment=(
        "Invalid raw shipment events retained with source metadata and a reason for investigation."
    ),
)
def quarantine_shipment_events():
    """Retain invalid Bronze records with raw payload and one or more reason codes."""
    raw = spark.read.table("bronze_shipment_events")
    invalid_reasons = F.concat_ws(
        "|",
        F.when(F.to_date("week_start").isNull(), F.lit("invalid_week_start")),
        F.when(
            F.col("branch").isNull() | (F.trim(F.col("branch")) == ""),
            F.lit("missing_branch"),
        ),
        F.when(
            F.col("cargo_type").isNull() | (F.trim(F.col("cargo_type")) == ""),
            F.lit("missing_cargo_type"),
        ),
        F.when(F.to_timestamp("updated_at").isNull(), F.lit("invalid_updated_at")),
        F.when(F.col("volume").cast("double").isNull(), F.lit("invalid_volume")),
        F.when(F.col("volume").cast("double") < 0, F.lit("negative_volume")),
    )

    return raw.withColumn("quarantine_reason", invalid_reasons).where(
        F.col("quarantine_reason") != ""
    )


dp.create_streaming_table(
    name="silver_shipment_current",
    comment=(
        "Current shipment snapshot at week_start, branch, cargo_type grain; "
        "the highest updated_at wins."
    ),
    expect_all_or_fail={
        "valid_current_volume": "volume IS NOT NULL AND volume >= 0",
        "valid_current_key": (
            "week_start IS NOT NULL AND branch IS NOT NULL AND branch <> '' "
            "AND cargo_type IS NOT NULL AND cargo_type <> ''"
        ),
    },
)

dp.create_auto_cdc_flow(
    target="silver_shipment_current",
    source="silver_shipment_events",
    keys=["week_start", "branch", "cargo_type"],
    sequence_by=F.col("updated_at"),
    stored_as_scd_type=1,
)


@dp.materialized_view(
    name="gold_weekly_branch_volume",
    comment="Weekly branch-level volume aggregated from the current Silver snapshot.",
)
def gold_weekly_branch_volume():
    """Publish the business-facing volume grain used by capacity planning."""
    current = spark.read.table("silver_shipment_current")
    return aggregate_weekly_branch_volume(current)
