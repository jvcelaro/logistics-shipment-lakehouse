from __future__ import annotations

from typing import Tuple

import numpy as np
import pandas as pd

from logistics_forecasting.domain.text import normalize_label


def business_seasonality_score(tipo_carga: str, month: int) -> int:
    """Regras derivadas explicitamente da aba Feriados_Sazonalidade."""
    tipo = normalize_label(tipo_carga)

    if tipo == "BRINQUEDOS":
        if month == 10:
            return 1
        if month in (11, 12):
            return 2

    if tipo == "MEDICAMENTO":
        if month == 10:
            return 1
        if month in (11, 12):
            return 1

    if tipo == "AUTOMOBILISTICO":
        if month == 10:
            return -1
        if month == 12:
            return 1

    return 0


def holiday_features_for_week(week_start: pd.Timestamp, holidays: pd.DataFrame) -> Tuple[int, int]:
    week_end = week_start + pd.Timedelta(days=6)
    count = int(holidays["Data"].between(week_start, week_end, inclusive="both").sum())
    return int(count > 0), count


def add_calendar_features(df: pd.DataFrame, holidays: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    iso = out["Inicio_Semana"].dt.isocalendar()
    out["month"] = out["Inicio_Semana"].dt.month.astype(int)
    out["quarter"] = out["Inicio_Semana"].dt.quarter.astype(int)
    out["week_of_year"] = iso.week.astype(int)
    out["week_of_month"] = ((out["Inicio_Semana"].dt.day - 1) // 7 + 1).astype(int)
    out["week_sin"] = np.sin(2 * np.pi * out["week_of_year"] / 52.0)
    out["week_cos"] = np.cos(2 * np.pi * out["week_of_year"] / 52.0)

    holiday_pairs = out["Inicio_Semana"].map(
        lambda d: holiday_features_for_week(pd.Timestamp(d), holidays)
    )
    out["is_holiday_week"] = holiday_pairs.map(lambda x: x[0]).astype(int)
    out["holiday_count"] = holiday_pairs.map(lambda x: x[1]).astype(int)
    out["business_seasonality_score"] = [
        business_seasonality_score(t, m)
        for t, m in zip(out["Tipo_Carga"], out["month"], strict=True)
    ]
    return out


def add_lag_features(df: pd.DataFrame) -> pd.DataFrame:
    out = df.sort_values(["Filial", "Tipo_Carga", "Inicio_Semana"]).copy()
    group = out.groupby(["Filial", "Tipo_Carga"])["Volume"]

    for lag in (1, 2, 3, 4):
        out[f"lag_{lag}"] = group.shift(lag)

    groups = out.groupby(["Filial", "Tipo_Carga"])["Volume"]
    out["rolling_mean_4"] = groups.transform(lambda s: s.shift(1).rolling(4, min_periods=2).mean())
    out["rolling_mean_8"] = groups.transform(lambda s: s.shift(1).rolling(8, min_periods=2).mean())
    out["rolling_mean_12"] = groups.transform(
        lambda s: s.shift(1).rolling(12, min_periods=2).mean()
    )
    out["rolling_std_4"] = groups.transform(lambda s: s.shift(1).rolling(4, min_periods=2).std())

    return out


def build_feature_frame(df: pd.DataFrame, holidays: pd.DataFrame) -> pd.DataFrame:
    out = add_calendar_features(df, holidays)
    out = add_lag_features(out)
    return out
