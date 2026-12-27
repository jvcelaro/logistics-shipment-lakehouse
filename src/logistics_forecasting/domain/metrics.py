from __future__ import annotations

import math

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error


def wape(y_true, y_pred) -> float:
    y_true, y_pred = _aligned_values(y_true, y_pred)

    denominator = np.abs(y_true).sum()

    if denominator == 0:
        return np.nan

    return float(np.abs(y_true - y_pred).sum() / denominator) * 100


def mape(y_true, y_pred) -> float:
    y_true, y_pred = _aligned_values(y_true, y_pred)

    mask = y_true != 0

    if not np.any(mask):
        return np.nan

    return float(np.mean(np.abs((y_true[mask] - y_pred[mask]) / y_true[mask])) * 100)


def metrics_frame(predictions: pd.DataFrame) -> pd.DataFrame:
    required = {"Model", "Actual", "Prediction"}
    missing = required - set(predictions.columns)
    if missing:
        raise ValueError(f"Colunas ausentes para calcular métricas: {sorted(missing)}")
    if predictions.empty:
        raise ValueError("Não há previsões para calcular métricas.")

    rows = []
    for model, grp in predictions.groupby("Model"):
        rows.append(
            {
                "Model": model,
                "MAE": mean_absolute_error(grp["Actual"], grp["Prediction"]),
                "MAPE": mape(grp["Actual"], grp["Prediction"]),
                "RMSE": math.sqrt(mean_squared_error(grp["Actual"], grp["Prediction"])),
                "WAPE": wape(grp["Actual"], grp["Prediction"]),
                "N": len(grp),
            }
        )
    result = pd.DataFrame(rows).sort_values(["WAPE", "MAE"]).reset_index(drop=True)
    return result


def _aligned_values(y_true, y_pred) -> tuple[np.ndarray, np.ndarray]:
    actual = np.asarray(y_true, dtype=float)
    predicted = np.asarray(y_pred, dtype=float)
    if actual.ndim != 1 or predicted.ndim != 1 or actual.shape != predicted.shape:
        raise ValueError("Valores reais e previstos devem ser vetores unidimensionais alinhados.")
    if not np.isfinite(actual).all() or not np.isfinite(predicted).all():
        raise ValueError("Valores reais e previstos devem ser finitos.")
    return actual, predicted
