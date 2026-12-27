from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from statsmodels.tsa.holtwinters import Holt
from xgboost import XGBRegressor

from logistics_forecasting.domain.config import ForecastConfig
from logistics_forecasting.domain.features import build_feature_frame

CATEGORICAL_FEATURES = ["Filial", "Tipo_Carga"]

NUMERIC_FEATURES = [
    "month",
    "quarter",
    "week_of_year",
    "week_of_month",
    "week_sin",
    "week_cos",
    "is_holiday_week",
    "holiday_count",
    "business_seasonality_score",
    "lag_1",
    "lag_2",
    "lag_3",
    "lag_4",
    "rolling_mean_4",
    "rolling_mean_8",
    "rolling_std_4",
]

FEATURES = CATEGORICAL_FEATURES + NUMERIC_FEATURES


def make_xgb_pipeline(random_state: int) -> Pipeline:
    preprocessor = ColumnTransformer(
        transformers=[
            (
                "cat",
                OneHotEncoder(handle_unknown="ignore", sparse_output=False),
                CATEGORICAL_FEATURES,
            ),
            ("num", "passthrough", NUMERIC_FEATURES),
        ],
        remainder="drop",
    )

    model = XGBRegressor(
        n_estimators=350,
        max_depth=3,
        learning_rate=0.035,
        subsample=0.9,
        colsample_bytree=0.9,
        reg_alpha=0.05,
        reg_lambda=1.0,
        objective="reg:squarederror",
        random_state=random_state,
        n_jobs=4,
    )
    return Pipeline([("preprocess", preprocessor), ("model", model)])


def moving_average_prediction(history: pd.Series, lag: int) -> float:
    if len(history) < lag:
        return float(history.mean())

    return float(history.iloc[-lag:].mean())


def recursive_xgb_forecast(
    history: pd.DataFrame,
    holidays: pd.DataFrame,
    config: ForecastConfig,
) -> pd.DataFrame:
    working = history.copy().sort_values(["Inicio_Semana", "Filial", "Tipo_Carga"])
    feature_history = build_feature_frame(working, holidays).dropna(subset=FEATURES + ["Volume"])

    model = make_xgb_pipeline(config.random_state)
    model.fit(feature_history[FEATURES], feature_history["Volume"])

    future_dates = pd.date_range(
        working["Inicio_Semana"].max() + pd.Timedelta(weeks=1),
        periods=config.horizon,
        freq="W-MON",
    )
    combos = (
        working[["Filial", "Tipo_Carga"]].drop_duplicates().sort_values(["Filial", "Tipo_Carga"])
    )

    output_rows = []

    for date in future_dates:
        new_rows = []
        for _, combo in combos.iterrows():
            new_rows.append(
                {
                    "Inicio_Semana": date,
                    "Filial": combo["Filial"],
                    "Tipo_Carga": combo["Tipo_Carga"],
                    "Volume": np.nan,
                    "was_missing": 0,
                    "was_outlier_treated": 0,
                }
            )

        candidate = pd.concat([working, pd.DataFrame(new_rows)], ignore_index=True)
        candidate_features = build_feature_frame(candidate, holidays)
        current = candidate_features[candidate_features["Inicio_Semana"].eq(date)].copy()

        if current[FEATURES].isna().any().any():
            missing_cols = current[FEATURES].columns[current[FEATURES].isna().any()].tolist()
            raise ValueError(f"Features nulas no forecast recursivo: {missing_cols}")

        preds = np.maximum(0.0, model.predict(current[FEATURES]))
        current["Prediction_XGBoost"] = preds

        for _, row in current.iterrows():
            mask = (
                candidate["Inicio_Semana"].eq(date)
                & candidate["Filial"].eq(row["Filial"])
                & candidate["Tipo_Carga"].eq(row["Tipo_Carga"])
            )
            candidate.loc[mask, "Volume"] = float(row["Prediction_XGBoost"])
            output_rows.append(
                {
                    "Inicio_Semana": date,
                    "Filial": row["Filial"],
                    "Tipo_Carga": row["Tipo_Carga"],
                    "Forecast_XGBoost": float(row["Prediction_XGBoost"]),
                }
            )

        working = candidate

    return pd.DataFrame(output_rows)


def future_benchmark_forecasts(
    history: pd.DataFrame,
    config: ForecastConfig,
) -> pd.DataFrame:
    """Generate recursive multi-step forecasts for the benchmark models."""
    rows = []
    future_dates = pd.date_range(
        history["Inicio_Semana"].max() + pd.Timedelta(weeks=1),
        periods=config.horizon,
        freq="W-MON",
    )

    for (filial, tipo), grp in history.groupby(["Filial", "Tipo_Carga"]):
        hist = grp.sort_values("Inicio_Semana")["Volume"].astype(float).tolist()
        values = np.asarray(hist, dtype=float)
        holt_fc = _holt_forecast(values, config.horizon)

        naive_hist = list(hist)
        lag_hist = list(hist)
        moving_histories = {window: list(hist) for window in (4, 8, 12)}
        for step, date in enumerate(future_dates):
            naive_pred = max(0.0, float(naive_hist[-1]))
            lag_pred = max(
                0.0,
                float(lag_hist[-config.seasonal_lag])
                if len(lag_hist) >= config.seasonal_lag
                else float(lag_hist[-1]),
            )
            moving_predictions = {
                window: max(0.0, moving_average_prediction(pd.Series(moving_history), window))
                for window, moving_history in moving_histories.items()
            }
            rows.append(
                {
                    "Inicio_Semana": date,
                    "Filial": filial,
                    "Tipo_Carga": tipo,
                    "Forecast_Naive_Last": naive_pred,
                    f"Forecast_Naive_Lag{config.seasonal_lag}": lag_pred,
                    **{
                        f"Forecast_Moving_Average_{window}": prediction
                        for window, prediction in moving_predictions.items()
                    },
                    "Forecast_Holt": float(holt_fc[step]),
                }
            )
            naive_hist.append(naive_pred)
            lag_hist.append(lag_pred)
            for window, prediction in moving_predictions.items():
                moving_histories[window].append(prediction)

    return pd.DataFrame(rows)


def _holt_forecast(values: np.ndarray, horizon: int) -> np.ndarray:
    """Forecast with Holt, warning and falling back to the latest value on fit errors."""
    if values.size == 0:
        raise ValueError("Holt precisa de pelo menos uma observação histórica.")
    if values.size < 3:
        return np.repeat(max(0.0, float(values[-1])), horizon)

    try:
        fitted = Holt(values, initialization_method="estimated", damped_trend=True).fit(
            optimized=True
        )
        return np.maximum(0.0, np.asarray(fitted.forecast(horizon), dtype=float))
    except (ValueError, RuntimeError, FloatingPointError, np.linalg.LinAlgError) as exc:
        warnings.warn(
            f"Holt falhou ({type(exc).__name__}: {exc}); usando o último volume observado.",
            RuntimeWarning,
            stacklevel=2,
        )
        return np.repeat(max(0.0, float(values[-1])), horizon)
