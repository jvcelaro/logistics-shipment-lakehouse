from __future__ import annotations

from typing import Dict, List

import pandas as pd
from sklearn.model_selection import TimeSeriesSplit

from logistics_forecasting.domain.config import ForecastConfig
from logistics_forecasting.domain.quality import complete_weekly_grid, treat_series_quality
from logistics_forecasting.forecasting.models import (
    future_benchmark_forecasts,
    recursive_xgb_forecast,
)


def temporal_cv_predictions(
    volumes: pd.DataFrame,
    holidays: pd.DataFrame,
    config: ForecastConfig,
) -> pd.DataFrame:
    """Walk-forward backtest with recursive forecasts over the configured horizon.

    Each fold rebuilds and treats only the data available before its origin. The
    holdout is forecast recursively; actuals are joined only after predictions
    have been generated, so holdout values cannot enter features or imputation.
    """
    all_dates = pd.date_range(
        volumes["Inicio_Semana"].min(),
        volumes["Inicio_Semana"].max(),
        freq="W-MON",
    )
    min_train_weeks = 12
    max_splits = min(
        config.cv_splits,
        (len(all_dates) - min_train_weeks) // config.horizon,
    )
    if config.horizon < 1 or max_splits < 1:
        raise ValueError("Historico insuficiente para backtest temporal no horizonte configurado.")

    splitter = TimeSeriesSplit(n_splits=max_splits, test_size=config.horizon)
    rows: List[Dict[str, object]] = []

    for fold, (train_idx, test_idx) in enumerate(splitter.split(all_dates), start=1):
        train_end = all_dates[train_idx[-1]]
        test_dates = all_dates[test_idx]
        train_volumes = volumes.loc[volumes["Inicio_Semana"] <= train_end].copy()
        if train_volumes.empty:
            continue

        # Recreate missing weeks and treat anomalies using this fold's history only.
        train_grid = complete_weekly_grid(train_volumes)
        train_history = treat_series_quality(train_grid, config.outlier_mode)
        fold_config = ForecastConfig(
            horizon=len(test_dates),
            seasonal_lag=config.seasonal_lag,
            cv_splits=config.cv_splits,
            outlier_mode=config.outlier_mode,
            random_state=config.random_state + fold,
        )

        xgb_forecast = recursive_xgb_forecast(train_history, holidays, fold_config)
        benchmark_forecast = future_benchmark_forecasts(train_history, fold_config)
        forecast = xgb_forecast.merge(
            benchmark_forecast,
            on=["Inicio_Semana", "Filial", "Tipo_Carga"],
            how="inner",
        )
        actuals = volumes.loc[volumes["Inicio_Semana"].isin(test_dates)].copy()
        scored = actuals.merge(
            forecast,
            on=["Inicio_Semana", "Filial", "Tipo_Carga"],
            how="inner",
        )

        prediction_columns = {
            "Naive_Last": "Forecast_Naive_Last",
            f"Naive_Lag{config.seasonal_lag}": f"Forecast_Naive_Lag{config.seasonal_lag}",
            "Moving Average 4": "Forecast_Moving_Average_4",
            "Moving Average 8": "Forecast_Moving_Average_8",
            "Moving Average 12": "Forecast_Moving_Average_12",
            "Holt": "Forecast_Holt",
            "XGBoost": "Forecast_XGBoost",
        }
        for _, observation in scored.iterrows():
            for model_name, prediction_column in prediction_columns.items():
                rows.append(
                    {
                        "Fold": fold,
                        "Inicio_Semana": observation["Inicio_Semana"],
                        "Filial": observation["Filial"],
                        "Tipo_Carga": observation["Tipo_Carga"],
                        "Actual": float(observation["Volume"]),
                        "Prediction": max(0.0, float(observation[prediction_column])),
                        "Model": model_name,
                    }
                )

    if not rows:
        raise ValueError("Backtest nao gerou previsoes avaliaveis no horizonte configurado.")
    return pd.DataFrame(rows)
