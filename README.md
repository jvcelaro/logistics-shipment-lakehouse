# Logistics Shipment Lakehouse

Portfolio project for a weekly shipment-volume data product. Its primary slice demonstrates incremental file ingestion, governed Delta tables, correction handling, data quality, and a Gold aggregate for downstream analytics.

## Databricks vertical slice

```text
CSV events in a Unity Catalog Volume
  -> Auto Loader
  -> Bronze raw events and source metadata
  -> Silver typed events with quality expectations
  -> AUTO CDC SCD Type 1 current snapshot by week, branch, cargo type
  -> Gold weekly volume by branch
```

The implementation is in `src/logistics_forecasting/lakehouse/`, and its Lakeflow Job, pipeline, and `dev`/`prod` Bundle targets are defined in `resources/` and `databricks.yml`. The fixture separates the initial events from a later correction into two CSV files. The implementation guide describes running the job after each upload, so the example can demonstrate a correction arriving in a later pipeline update; uploading both files before the first update only demonstrates ordering by `updated_at`.

The code and deployment configuration are reviewable locally, but this project has **not** been validated or run in a Databricks workspace. Local checks do not establish Lakeflow runtime compatibility. Validate and run it in a non-production workspace before presenting it as platform-tested. The pipeline details, Unity Catalog setup, permissions, deployment commands, and limitations are in [the Databricks implementation guide](docs/databricks_implementation.md).

## Local companion application

The repository also retains a separate pandas/scikit-learn forecast and capacity-planning case. It does not read the Lakehouse Gold table, and its forecasts are not part of the Databricks vertical slice. Its local workflow and modeling decisions are documented separately in [the case study](docs/logistics_forecasting_case_study.md) and [forecasting model rationale](docs/forecasting_models.md).

To run the local application, use Python 3.11–3.14 and `uv`:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip uv
uv sync --locked --extra dev
.\scripts\run_forecast.ps1
```

The initializer uses `data/sample_data.xlsx` and writes reports to `outputs/`. Override its paths and settings with parameters:

```powershell
.\scripts\run_forecast.ps1 -InputPath "data/sample_data.xlsx" -OutputDir "outputs" -Horizon 13 -SeasonalLag 4 -CvSplits 8 -OutlierMode interpolate
```

## Databricks setup and run

The Lakeflow slice requires a Unity Catalog-enabled Databricks workspace, the Databricks CLI, access to the documented schemas and volumes, and serverless pipeline support. First configure the variables and deploy the Bundle using [the implementation guide](docs/databricks_implementation.md); deployment creates the schemas and landing volume. Then upload `data/databricks_sample/landing/shipment_events_001.csv` and run the job from the guide. The following commands are only valid after the five required bundle variables are configured in the CLI environment or supplied with `--var`:

```powershell
databricks bundle validate -t dev --var="catalog=<CATALOG>,schema=<DEV_SCHEMA>,monitoring_schema=<MONITORING_SCHEMA>,pipeline_run_as_principal=<SERVICE_PRINCIPAL_APPLICATION_ID>,failure_notification_email=<EMAIL>"
databricks bundle deploy -t dev --var="catalog=<CATALOG>,schema=<DEV_SCHEMA>,monitoring_schema=<MONITORING_SCHEMA>,pipeline_run_as_principal=<SERVICE_PRINCIPAL_APPLICATION_ID>,failure_notification_email=<EMAIL>"
databricks bundle run -t dev logistics_lakehouse_job --var="catalog=<CATALOG>,schema=<DEV_SCHEMA>,monitoring_schema=<MONITORING_SCHEMA>,pipeline_run_as_principal=<SERVICE_PRINCIPAL_APPLICATION_ID>,failure_notification_email=<EMAIL>"
```

The `prod` target does not select or isolate a workspace by itself. Configure and verify a separate CLI profile before any production-target command. Deployment may incur workspace charges.

## Structure

```text
databricks.yml                      Bundle targets and deployment variables
resources/                          Lakeflow Job and pipeline resources
src/logistics_forecasting/lakehouse/
  pipeline.py                       Bronze, Silver, AUTO CDC, and Gold declarations
  transforms.py                     Spark DataFrame transformations
data/databricks_sample/             Small CSV fixture for the Lakehouse example
.github/workflows/ci.yml            Local Python quality checks
tests/                              Unit tests for the local forecasting application
src/logistics_forecasting/          Separate local forecasting and capacity app
docs/                               Architecture, Databricks, forecast, and Power BI notes
```

See [the architecture note](docs/architecture.md) for the two boundaries and [Power BI handoff](docs/power_bi_documentation.md) for the supplementary report.

## Validation status

- Local Python: Ruff, 20 unit tests, lockfile consistency, and Python compilation pass. A run of the local forecast was also completed against the demonstration workbook.
- Databricks: Bundle validation and workspace execution have not been performed. The local test suite does not exercise Lakeflow APIs or CDC behavior.
- Performance: the CSV fixture is tiny and supports no throughput or cost claims. The optional [workspace benchmark](docs/performance_benchmark.md) generates 5 million synthetic rows by default, assigns them to 105–106 Monday-start weeks across 100 branches, and aggregates to at most 10,600 week/branch groups. It has not been run in a Databricks workspace, so no performance result is claimed.

## Publication safety

`data/sample_data.xlsx` remains allowlisted for the local companion app, but its origin and redistribution rights are unconfirmed. Confirm both before publishing it. The `.gitignore` excludes other local workbooks, `input/`, generated `outputs/`, and all Power BI `.pbi/` state. Confirm provenance and rights for the Power BI images, theme, and bundled assets before distributing them. Do not add employer, customer, candidate, or operational data.

Original source code and documentation are licensed under the MIT License in [LICENSE](LICENSE). The sample workbook and Power BI assets may have separate terms.
