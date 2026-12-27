from __future__ import annotations

from typing import Dict

import numpy as np
import pandas as pd

from logistics_forecasting.domain.config import OUTLIER_WEEK


def data_quality_report(volumes: pd.DataFrame) -> Dict[str, object]:
    required = {"Inicio_Semana", "Filial", "Tipo_Carga", "Volume"}
    missing = required - set(volumes.columns)
    if missing:
        raise ValueError(f"Colunas ausentes para relatório de qualidade: {sorted(missing)}")
    if volumes.empty:
        raise ValueError("Não há registros para gerar o relatório de qualidade.")

    expected_weeks = pd.date_range(
        volumes["Inicio_Semana"].min(),
        volumes["Inicio_Semana"].max(),
        freq="W-MON",
    )
    observed = pd.DatetimeIndex(sorted(volumes["Inicio_Semana"].dropna().unique()))
    missing_weeks = expected_weeks.difference(observed)

    # Nem toda filial precisa processar todo tipo de carga. O contrato de séries
    # válidas é formado pelos pares observados, em vez do produto cartesiano.
    expected_combinations = len(volumes[["Filial", "Tipo_Carga"]].drop_duplicates())
    combos_per_week = (
        volumes[["Inicio_Semana", "Filial", "Tipo_Carga"]]
        .drop_duplicates()
        .groupby("Inicio_Semana")
        .size()
    )

    return {
        "rows": int(len(volumes)),
        "null_cells": int(volumes.isna().sum().sum()),
        "duplicate_rows": int(volumes.duplicated().sum()),
        "negative_or_zero_volume": int((volumes["Volume"] <= 0).sum()),
        "start_week": str(volumes["Inicio_Semana"].min().date()),
        "end_week": str(volumes["Inicio_Semana"].max().date()),
        "observed_weeks": int(len(observed)),
        "expected_weeks": int(len(expected_weeks)),
        "missing_weeks": [str(x.date()) for x in missing_weeks],
        "expected_rows_per_week": int(expected_combinations),
        "weeks_with_incomplete_grid": [
            str(x.date()) for x in combos_per_week[combos_per_week != expected_combinations].index
        ],
        "known_outlier_week": str(OUTLIER_WEEK.date()),
        "known_outlier_total": float(
            volumes.loc[volumes["Inicio_Semana"] == OUTLIER_WEEK, "Volume"].sum()
        ),
    }


def complete_weekly_grid(volumes: pd.DataFrame) -> pd.DataFrame:
    required = {"Inicio_Semana", "Filial", "Tipo_Carga", "Volume"}
    missing = required - set(volumes.columns)
    if missing:
        raise ValueError(f"Colunas ausentes para completar a grade semanal: {sorted(missing)}")
    if volumes.empty:
        raise ValueError("Não há registros para completar a grade semanal.")

    weeks = pd.date_range(
        volumes["Inicio_Semana"].min(),
        volumes["Inicio_Semana"].max(),
        freq="W-MON",
    )
    combinations = (
        volumes[["Filial", "Tipo_Carga"]]
        .drop_duplicates()
        .sort_values(["Filial", "Tipo_Carga"])
        .reset_index(drop=True)
    )
    idx = pd.MultiIndex.from_arrays(
        [
            np.repeat(weeks.to_numpy(), len(combinations)),
            np.tile(combinations["Filial"].to_numpy(), len(weeks)),
            np.tile(combinations["Tipo_Carga"].to_numpy(), len(weeks)),
        ],
        names=["Inicio_Semana", "Filial", "Tipo_Carga"],
    )
    grid = (
        volumes.set_index(["Inicio_Semana", "Filial", "Tipo_Carga"])[["Volume"]]
        .reindex(idx)
        .reset_index()
    )
    grid["was_missing"] = grid["Volume"].isna().astype(int)
    return grid


def treat_series_quality(grid: pd.DataFrame, outlier_mode: str) -> pd.DataFrame:
    if outlier_mode not in {"keep", "interpolate"}:
        raise ValueError("outlier_mode deve ser 'keep' ou 'interpolate'.")

    df = grid.sort_values(["Filial", "Tipo_Carga", "Inicio_Semana"]).copy()
    df["was_outlier_treated"] = 0

    if outlier_mode == "interpolate":
        outlier_mask = df["Inicio_Semana"].eq(OUTLIER_WEEK)
        df.loc[outlier_mask, "Volume"] = np.nan
        df.loc[outlier_mask, "was_outlier_treated"] = 1

    # Interpolacao somente dentro de cada serie. both_direction cobre bordas caso existam.
    df["Volume"] = df.groupby(["Filial", "Tipo_Carga"])["Volume"].transform(
        lambda s: s.interpolate(method="linear", limit_direction="both")
    )

    if df["Volume"].isna().any():
        raise ValueError("Ainda existem volumes nulos apos tratamento de qualidade.")
    return df
