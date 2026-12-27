"""Application orchestration for weekly demand forecasting and capacity planning."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from logistics_forecasting.domain.capacity import capacity_planning
from logistics_forecasting.domain.config import FORECAST_MODEL, ForecastConfig
from logistics_forecasting.domain.metrics import metrics_frame
from logistics_forecasting.domain.quality import (
    complete_weekly_grid,
    data_quality_report,
    treat_series_quality,
)
from logistics_forecasting.forecasting.evaluation import temporal_cv_predictions
from logistics_forecasting.forecasting.models import (
    future_benchmark_forecasts,
    recursive_xgb_forecast,
)
from logistics_forecasting.infrastructure.outputs import save_outputs
from logistics_forecasting.infrastructure.workbook import (
    extract_holidays,
    load_workbook_data,
    normalize_hc,
)


@dataclass(frozen=True)
class ForecastRun:
    """Outputs and summary metrics produced by one pipeline run."""

    quality: dict[str, object]
    cv_predictions: pd.DataFrame
    cv_metrics: pd.DataFrame
    forecast_detail: pd.DataFrame
    capacity: pd.DataFrame
    productivity: pd.DataFrame
    capacity_sensitivity: pd.DataFrame
    final_model_mape: float
    best_mape_model: str
    best_mape: float
    output_dir: Path


def run_forecast(
    input_path: Path,
    output_dir: Path,
    config: ForecastConfig,
) -> ForecastRun:
    """Load sources, build forecasts and capacity outputs, and persist artifacts."""
    source_path = input_path.expanduser().resolve()
    destination = output_dir.expanduser().resolve()
    if not source_path.is_file():
        raise FileNotFoundError(f"Arquivo nao encontrado: {source_path}")

    volumes, hc_wide, calendar_raw = load_workbook_data(source_path)
    quality = data_quality_report(volumes)
    holidays = extract_holidays(calendar_raw)
    hc_long = normalize_hc(hc_wide)

    grid = complete_weekly_grid(volumes)
    clean_history = treat_series_quality(grid, config.outlier_mode)
    cv_predictions = temporal_cv_predictions(volumes, holidays, config)
    cv_metrics = metrics_frame(cv_predictions)

    final_model_metrics = cv_metrics.loc[cv_metrics["Model"].eq(FORECAST_MODEL)]
    if final_model_metrics.empty:
        raise ValueError(f"Modelo fixo {FORECAST_MODEL!r} nao encontrado nas metricas de CV.")

    final_model_mape = float(final_model_metrics.iloc[0]["MAPE"])
    best_mape_row = cv_metrics.sort_values("MAPE").iloc[0]

    xgb_future = recursive_xgb_forecast(clean_history, holidays, config)
    benchmark_future = future_benchmark_forecasts(clean_history, config).drop(
        columns=[
            "Forecast_Moving_Average_4",
            "Forecast_Moving_Average_8",
            "Forecast_Moving_Average_12",
        ]
    )
    forecast_detail = xgb_future.merge(
        benchmark_future,
        on=["Inicio_Semana", "Filial", "Tipo_Carga"],
        how="left",
    )
    capacity, productivity, capacity_sensitivity = capacity_planning(
        xgb_future,
        clean_history,
        hc_long,
    )

    save_outputs(
        destination,
        quality,
        cv_predictions,
        cv_metrics,
        forecast_detail,
        capacity,
        productivity,
        capacity_sensitivity,
    )

    return ForecastRun(
        quality=quality,
        cv_predictions=cv_predictions,
        cv_metrics=cv_metrics,
        forecast_detail=forecast_detail,
        capacity=capacity,
        productivity=productivity,
        capacity_sensitivity=capacity_sensitivity,
        final_model_mape=final_model_mape,
        best_mape_model=str(best_mape_row["Model"]),
        best_mape=float(best_mape_row["MAPE"]),
        output_dir=destination,
    )
