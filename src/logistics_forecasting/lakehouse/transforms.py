"""Pure Spark DataFrame transformations used by the Lakeflow pipeline."""

from pyspark.sql import DataFrame
from pyspark.sql import functions as F


def normalize_shipment_events(raw_events: DataFrame) -> DataFrame:
    """Cast and normalize raw shipment fields without reading or writing data."""
    return raw_events.select(
        F.to_date("week_start").alias("week_start"),
        F.trim(F.col("branch")).alias("branch"),
        F.trim(F.col("cargo_type")).alias("cargo_type"),
        F.col("volume").cast("double").alias("volume"),
        F.to_timestamp("updated_at").alias("updated_at"),
        "source_file",
        "ingested_at",
    )


def aggregate_weekly_branch_volume(current_events: DataFrame) -> DataFrame:
    """Aggregate the current shipment snapshot at week and branch grain."""
    return current_events.groupBy("week_start", "branch").agg(
        F.sum("volume").alias("weekly_volume")
    )
