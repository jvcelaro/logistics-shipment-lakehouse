# Databricks Lakehouse implementation

## Scope

This repository's primary Databricks portfolio slice demonstrates shipment event
ingestion and curation through Bronze, Silver, and Gold. Lakeflow Spark
Declarative Pipelines owns the Delta transformations, AUTO CDC maintains the
current snapshot, and a Lakeflow Job triggers the pipeline. This slice ends at
weekly branch volume in Gold. The existing pandas/scikit-learn forecast and
capacity application is a separate companion case; it does not consume Gold.

The code and Bundle configuration are reviewable locally, but have not been
validated or executed in a Databricks workspace. Do not describe this slice as
platform-tested until `databricks bundle validate` and a non-production run have
both succeeded.

## Data flow

```mermaid
flowchart LR
    FILES[CSV files in Unity Catalog Volume] --> AUTO[Auto Loader]
    AUTO --> BRONZE[Bronze: raw events + file metadata]
    BRONZE --> SILVER_EVENTS[Silver: typed events + expectations]
    BRONZE --> QUARANTINE[Quarantine: raw invalid events + reasons]
    SILVER_EVENTS --> CDC[AUTO CDC SCD Type 1 by updated_at]
    CDC --> SILVER_CURRENT[Silver: current weekly snapshot]
    SILVER_CURRENT --> GOLD[Gold: weekly volume by branch]
    JOB[Lakeflow Job] --> PIPELINE[Lakeflow Spark Declarative Pipeline]
    PIPELINE --> AUTO
```

The snapshot business key is `(week_start, branch, cargo_type)`. `updated_at` is
the sequence field, so late arrivals and corrections update the current Silver
row when their timestamp is newer. The source contract requires `updated_at` to
be monotonically comparable within a business key; tied timestamps with
different payloads need a source-provided sequence number before production use.

Bronze keeps incoming fields as strings and attaches `source_file` and
`ingested_at`. Silver casts types and applies named expectations. Invalid records
remain visible in Bronze and are also exposed in the
`quarantine_shipment_events` materialized view with the raw fields, source
metadata, and pipe-separated reason codes. `expect_or_drop` records Silver
quality metrics and keeps invalid rows out of CDC. Gold aggregates the current
snapshot to `(week_start, branch)`.

## Ingestion decision

The source workbook is a small, static Excel case file. Auto Loader does not read
XLSX directly, and running a file-arrival stream against one static workbook
would not demonstrate a useful incremental source. This extension instead uses a
small synthetic CSV landing example. In a real deployment, export or deliver
shipment events as CSV, JSON, or Parquet files to the configured Unity Catalog
Volume; Auto Loader discovers new files incrementally and the CDC flow handles
late corrections. If the actual source remains a one-time workbook, use a
controlled batch ingestion instead of Auto Loader.

`shipment_events_001.csv` contains the original event for `BR01/PARCEL`, a
second normal event, and a negative-volume event for quarantine. The correction
for the original business key is in the separate physical file
`shipment_events_002_correction.csv` and has a later `updated_at`. Uploading and
processing these files in separate pipeline updates demonstrates the correction
arriving after the original snapshot. Uploading both files before the first
update only tests ordering within one update and does not prove a later arrival.

## Unity Catalog setup

The Bundle manages the target data schema, a restricted monitoring schema, and
the managed landing volume. It requires explicit variables for each target and
grants the run-as service principal only the privileges used by the pipeline.
See [governance and observability](governance_observability.md) for required
catalog privileges, service principal setup, deployment commands, and the
separate upload-principal grant. Existing schemas/volumes must be adopted or
renamed before deploying; do not run the Bundle against them blindly.
Before uploading either CSV, complete the `dev` Bundle validation and deployment
in the next section so the managed volume and schemas exist. Then return here
and process the two files in separate job updates.

For the incremental-arrival demonstration, upload only the first file, run the
job, and verify the current snapshot before uploading the correction:

```powershell
databricks fs cp data/databricks_sample/landing/shipment_events_001.csv `
  dbfs:/Volumes/main/logistics_forecasting_dev/landing/shipment_events/shipment_events_001.csv
databricks bundle run -t dev logistics_lakehouse_job --var="catalog=main,schema=logistics_forecasting_dev,monitoring_schema=logistics_monitoring_dev,pipeline_run_as_principal=<SERVICE_PRINCIPAL_APPLICATION_ID>,failure_notification_email=<EMAIL>"
```

After the first run, the current snapshot for `2026-08-03 / BR01 / PARCEL` has
volume `100`. The invalid `BR02/FREIGHT` event remains in Bronze and appears in
the quarantine view. Query it with:

```sql
SELECT week_start, branch, cargo_type, volume, quarantine_reason, source_file
FROM main.logistics_forecasting_dev.quarantine_shipment_events;
```

Then upload the correction as a new physical file and trigger another job run.
The Auto Loader checkpoint must remain in place between these two updates:

```powershell
databricks fs cp data/databricks_sample/landing/shipment_events_002_correction.csv `
  dbfs:/Volumes/main/logistics_forecasting_dev/landing/shipment_events/shipment_events_002_correction.csv
databricks bundle run -t dev logistics_lakehouse_job --var="catalog=main,schema=logistics_forecasting_dev,monitoring_schema=logistics_monitoring_dev,pipeline_run_as_principal=<SERVICE_PRINCIPAL_APPLICATION_ID>,failure_notification_email=<EMAIL>"
```

After the second run, the same current snapshot key should have volume `108`
and `updated_at = 2026-08-06T11:30:00`. If both files are uploaded before the
first run, the source events may be processed in the same update; that does not
demonstrate an arrival in a later update.

The Bundle declares the pipeline grants on the landing volume and target
schema. The `USE CATALOG` prerequisite for the run-as principal and grants for
the upload identity are documented in
[governance and observability](governance_observability.md).

## Bundle and execution

Install the Databricks CLI and authenticate with a named CLI profile or the
workspace's supported identity flow. Credentials are intentionally not stored in
this repository. Every Bundle command requires explicit values for `catalog`,
`schema`, `monitoring_schema`, `pipeline_run_as_principal`, and
`failure_notification_email`; see [governance and observability](governance_observability.md)
for the complete commands. Do not run these commands without replacing the
placeholders with approved values:

```powershell
databricks bundle validate -t dev --var="catalog=main,schema=logistics_forecasting_dev,monitoring_schema=logistics_monitoring_dev,pipeline_run_as_principal=<SERVICE_PRINCIPAL_APPLICATION_ID>,failure_notification_email=<EMAIL>"
databricks bundle deploy -t dev --var="catalog=main,schema=logistics_forecasting_dev,monitoring_schema=logistics_monitoring_dev,pipeline_run_as_principal=<SERVICE_PRINCIPAL_APPLICATION_ID>,failure_notification_email=<EMAIL>"
databricks bundle run -t dev logistics_lakehouse_job --var="catalog=main,schema=logistics_forecasting_dev,monitoring_schema=logistics_monitoring_dev,pipeline_run_as_principal=<SERVICE_PRINCIPAL_APPLICATION_ID>,failure_notification_email=<EMAIL>"
```

The `prod` target uses a separate schema and landing path, but selecting the
target alone does not select or isolate a workspace. Use a separately configured
CLI profile that points to the intended production workspace:

```powershell
databricks bundle validate -t prod --profile prod --var="catalog=main,schema=logistics_forecasting_prod,monitoring_schema=logistics_monitoring_prod,pipeline_run_as_principal=<PROD_SERVICE_PRINCIPAL_APPLICATION_ID>,failure_notification_email=<PROD_EMAIL>"
databricks bundle deploy -t prod --profile prod --var="catalog=main,schema=logistics_forecasting_prod,monitoring_schema=logistics_monitoring_prod,pipeline_run_as_principal=<PROD_SERVICE_PRINCIPAL_APPLICATION_ID>,failure_notification_email=<PROD_EMAIL>"
databricks bundle run -t prod logistics_lakehouse_job --profile prod --var="catalog=main,schema=logistics_forecasting_prod,monitoring_schema=logistics_monitoring_prod,pipeline_run_as_principal=<PROD_SERVICE_PRINCIPAL_APPLICATION_ID>,failure_notification_email=<PROD_EMAIL>"
```

The `prod` CLI profile must be configured separately and must point to the
intended production host. Confirm that host before deploying. Production should
use a service principal, approved catalog names, and a reviewed CI/CD promotion
process. Do not deploy to a workspace without confirming the target and expected
compute charges.

The pipeline library path `../src/logistics_forecasting/lakehouse/pipeline.py`
is relative to `resources/logistics_pipeline.yml` and resolves to the source file
under the repository's `src/` directory. The `bundle.sourcePath` configuration
adds the deployed `src/` directory to the pipeline Python import path so the
thin wrapper can import `logistics_forecasting.lakehouse.transforms`.

Lakeflow pipelines on serverless compute require a Unity Catalog-enabled
workspace with serverless pipelines enabled and the appropriate pipeline
edition. Deployment and execution incur workspace usage charges. The code and
bundle can be reviewed without deploying them.

## Local boundaries and validation

The local package does not import `logistics_forecasting.lakehouse.pipeline`.
The `pyspark.pipelines` API is supplied by the Databricks Lakeflow runtime and is
not included in the local project dependencies. `python -m compileall` can check
Python syntax but cannot validate the Lakeflow API or execute the pipeline.
Validate the bundle with the Databricks CLI, then validate and run it in a
non-production workspace before describing it as platform-tested.

The cast/normalization and Gold aggregation live in
`logistics_forecasting.lakehouse.transforms`. They accept and return Spark
DataFrames without accessing a session, filesystem, or catalog, so they can be
tested separately in an environment with a compatible PySpark runtime. The
`@dp.*` functions in `pipeline.py` only declare pipeline sources, expectations,
and CDC wiring.

## Limitations and next steps

- The example has one CSV file and tiny data; it demonstrates semantics, not
  throughput or cost performance.
- Quarantine is a materialized view over Bronze for this demonstration. Define
  retention, access, remediation, and replay policies before production use.
- Schema evolution is configured to add columns. A production contract should
  decide when to accept an additive change, rescue it, or fail the update.
- Add a supported source sequence for tied corrections, event-level audit
  identifiers, and explicit delete events if the upstream system emits them.
- Add automated tests for transformations and CDC semantics using a Spark test
  environment before expanding the pipeline.
- Publish forecasts, model metrics, and capacity scenarios as separate Gold
  datasets only after choosing a validated champion model and defining their
  refresh cadence.
