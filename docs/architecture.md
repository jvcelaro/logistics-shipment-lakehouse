# Application architecture

## Scope

The primary portfolio slice is a Databricks Lakehouse pipeline: file events move through Bronze, Silver, and Gold Delta tables under Unity Catalog, with AUTO CDC maintaining the Silver current snapshot. A separate local pandas/scikit-learn application remains as a companion forecast case; it is not part of the primary slice and does not read Lakehouse tables.

The Lakehouse source and Bundle configuration have not been validated or executed in a Databricks workspace. Treat this as an implementation awaiting workspace validation, not a production deployment. The local application remains a small batch process, not distributed Spark code.

## Primary portfolio flow

```mermaid
flowchart LR
    FILES[CSV in Unity Catalog Volume] --> AUTO[Auto Loader]
    AUTO --> BRONZE[Bronze raw events]
    BRONZE --> SILVER[Silver typed events + expectations]
    BRONZE --> QUARANTINE[Quarantine invalid events + reasons]
    SILVER --> CDC[AUTO CDC SCD Type 1]
    CDC --> CURRENT[Silver current snapshot]
    CURRENT --> GOLD[Gold weekly branch volume]
    JOB[Lakeflow Job] --> PIPE[Lakeflow Spark Declarative Pipeline]
    PIPE --> AUTO
```

The source fixture splits the initial events and a later correction into separate physical CSV files. Processing them in separate pipeline updates demonstrates the current snapshot changing according to `updated_at`; uploading both files before the first update only tests ordering within that update. Bronze retains the raw events, while the quarantine materialized view exposes invalid records and reason codes. The Gold table contains aggregated shipment volume only. The local forecast, capacity outputs, and Power BI report are not downstream consumers of this table.

See [the Databricks implementation note](databricks_implementation.md) for the source contract, Bundle targets, workspace prerequisites, and validation boundary.

## Companion local forecast flow

```mermaid
flowchart TD
    CLI[CLI] --> APP[Pipeline controller]
    APP --> DATA[Workbook loading and source validation]
    DATA --> QUALITY[Weekly grid and quality treatment]
    DATA --> FEATURES[Calendar and business features]
    QUALITY --> FEATURES
    FEATURES --> MODELS[Benchmark and XGBoost forecasts]
    MODELS --> EVAL[Walk-forward evaluation]
    MODELS --> CAP[Capacity planning]
    DATA --> CAP
    EVAL --> REPORT[CSV, JSON, XLSX reporting]
    CAP --> REPORT
    APP --> REPORT
```

This is a separate single-process batch application that accepts a workbook and output directory. It operates at two grains:

- demand forecast: `Inicio_Semana × Filial × Tipo_Carga`;
- capacity plan: `Inicio_Semana × Filial`.

Headcount is excluded from demand features. It is used with historical productivity after forecasts are generated.

## Module responsibilities

| Module | Responsibility |
| --- | --- |
| `domain/config.py` | Hold run configuration, validate its values, and name workbook sheets |
| `domain/text.py` | Normalize accents and labels |
| `domain/quality.py` | Describe data completeness, rebuild the weekly series grid, and apply the selected outlier treatment |
| `domain/features.py` | Add calendar, holiday, business-seasonality, lag, and rolling features |
| `domain/metrics.py` | Calculate MAE, MAPE, RMSE, and WAPE |
| `domain/capacity.py` | Calculate branch productivity, required headcount, gaps, and sensitivity scenarios |
| `forecasting/models.py` | Fit the XGBoost pipeline and produce recursive forecasts and benchmark predictions |
| `forecasting/evaluation.py` | Run walk-forward cross-validation without using holdout values to build predictions |
| `infrastructure/workbook.py` | Load the workbook, check its source contract, normalize labels, and reshape headcount |
| `infrastructure/outputs.py` | Persist CSV, JSON, and Excel artifacts |
| `application/pipeline.py` | Coordinate the application use case and return a `ForecastRun` result |
| `interfaces/cli.py` | Parse command-line arguments and invoke the application pipeline |
| `interfaces/console.py` | Present the run summary |
| `lakehouse/transforms.py` | Define pure Spark DataFrame transformations for typing/normalization and Gold aggregation |
| `lakehouse/pipeline.py` | Declare Auto Loader Bronze, Silver expectations, AUTO CDC current state, and Gold materialized view |

The root `forecast_capacity.py` is kept as a compatibility CLI shim. New application code should call `logistics_forecasting.application.pipeline.run_forecast` or use the `logistics-forecast` installed command. The CLI delays loading model libraries until after argument parsing so `--help` remains lightweight.

## Design principles used

- **Single responsibility:** modules group functions by one stable reason to change, such as workbook contract or capacity assumptions.
- **GRASP Controller:** `pipeline.run_forecast` coordinates the application flow and delegates calculations and I/O to cohesive modules. The CLI does not own business calculations.
- **Low coupling:** modules exchange DataFrames and the immutable run configuration; model functions do not parse CLI arguments or write files.
- **High cohesion:** pure calculations stay separate from workbook input and artifact persistence.
- **Simple polymorphism:** benchmark algorithms have different semantics and are compared through a shared output schema. A Strategy hierarchy is not introduced while the final model is fixed by the case; add an explicit model interface only if runtime model selection becomes a requirement.

## Configuration and dependencies

Runtime and development dependencies are declared in `pyproject.toml`, with exact resolved packages in `uv.lock`. `requirements.txt` delegates runtime dependency resolution to the project metadata for pip users. `data/sample_data.xlsx` is allowlisted for the local companion application, but its publication rights remain unconfirmed; `input/` and generated `outputs/` stay local.

## Output contract

The reporting module retains filenames consumed by the Power BI project:

- `forecast_filial_tipo.csv`
- `capacity_planning.csv`
- `historical_productivity.csv`
- `capacity_sensitivity.csv`
- `cv_metrics.csv` and `cv_predictions.csv`
- `data_quality_report.json` and `capacity_assumptions.json`
- `Forecast_Results.xlsx`

Keep these names stable unless the Power BI queries and documentation are updated together.
