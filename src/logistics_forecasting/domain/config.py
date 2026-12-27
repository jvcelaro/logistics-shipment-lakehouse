from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

VOLUME_SHEET = "VOLUMES SEMANA"


HC_SHEET = "HC_PESSOAS_MENSAL"


CALENDAR_SHEET = "Feriados_Sazonalidade"


OUTLIER_WEEK = pd.Timestamp("2026-06-01")


FORECAST_MODEL = "XGBoost"


CAPACITY_SENSITIVITY_PCT = 0.10


@dataclass(frozen=True)
class ForecastConfig:
    horizon: int = 13
    seasonal_lag: int = 4
    cv_splits: int = 8
    outlier_mode: str = "interpolate"
    random_state: int = 42

    def __post_init__(self) -> None:
        if self.horizon < 1:
            raise ValueError("horizon deve ser maior que zero.")
        if self.seasonal_lag < 1:
            raise ValueError("seasonal_lag deve ser maior que zero.")
        if self.cv_splits < 1:
            raise ValueError("cv_splits deve ser maior que zero.")
        if self.outlier_mode not in {"keep", "interpolate"}:
            raise ValueError("outlier_mode deve ser 'keep' ou 'interpolate'.")
