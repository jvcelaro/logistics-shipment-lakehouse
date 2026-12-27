from __future__ import annotations

from typing import Tuple

import numpy as np
import pandas as pd

from logistics_forecasting.domain.config import CAPACITY_SENSITIVITY_PCT


def weekly_productivity(history: pd.DataFrame, hc_long: pd.DataFrame) -> pd.DataFrame:
    branch_week = (
        history.groupby(["Inicio_Semana", "Filial"], as_index=False)["Volume"]
        .sum()
        .rename(columns={"Volume": "Volume_Semanal_Filial"})
    )
    branch_week["Month"] = branch_week["Inicio_Semana"].dt.to_period("M").dt.to_timestamp()
    merged = branch_week.merge(hc_long, on=["Filial", "Month"], how="left")
    merged["Produtividade"] = merged["Volume_Semanal_Filial"] / merged["Headcount"]
    return merged


def capacity_planning(
    xgb_forecast: pd.DataFrame,
    history: pd.DataFrame,
    hc_long: pd.DataFrame,
    sensitivity_pct: float = CAPACITY_SENSITIVITY_PCT,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Build a fixed-reference baseline and +/- sensitivity scenarios.

    Baseline uses the median historical weekly productivity and the latest
    observed monthly headcount for every forecast week. Sensitivity varies each
    assumption independently and jointly by the configured percentage.
    """
    if not 0 < sensitivity_pct < 1:
        raise ValueError("sensitivity_pct deve estar entre 0 e 1.")
    required_forecast = {"Inicio_Semana", "Filial", "Forecast_XGBoost"}
    missing_forecast = required_forecast - set(xgb_forecast.columns)
    if missing_forecast:
        raise ValueError(f"Colunas ausentes na previsão de capacidade: {sorted(missing_forecast)}")
    required_history = {"Inicio_Semana", "Filial", "Tipo_Carga", "Volume"}
    missing_history = required_history - set(history.columns)
    if missing_history:
        raise ValueError(f"Colunas ausentes no histórico de capacidade: {sorted(missing_history)}")
    required_headcount = {"Filial", "Month", "Headcount"}
    missing_headcount = required_headcount - set(hc_long.columns)
    if missing_headcount:
        raise ValueError(f"Colunas ausentes no headcount: {sorted(missing_headcount)}")
    if xgb_forecast.empty or history.empty or hc_long.empty:
        raise ValueError("Previsão, histórico e headcount precisam ter registros.")
    forecast_volume = pd.to_numeric(xgb_forecast["Forecast_XGBoost"], errors="coerce")
    if not np.isfinite(forecast_volume).all() or forecast_volume.lt(0).any():
        raise ValueError("Volumes previstos precisam ser finitos e não negativos.")

    productivity = weekly_productivity(history, hc_long)
    reference = (
        productivity.dropna(subset=["Produtividade"])
        .groupby("Filial", as_index=False)["Produtividade"]
        .median()
        .rename(columns={"Produtividade": "Produtividade_Referencia"})
    )
    latest_hc = (
        hc_long.sort_values("Month")
        .groupby("Filial", as_index=False)
        .tail(1)[["Filial", "Month", "Headcount"]]
        .rename(columns={"Month": "Mes_HC_Referencia", "Headcount": "HC_Atual_Referencia"})
    )
    branch_forecast = (
        xgb_forecast.groupby(["Inicio_Semana", "Filial"], as_index=False)["Forecast_XGBoost"]
        .sum()
        .rename(columns={"Forecast_XGBoost": "Volume_Previsto_Filial"})
    )
    baseline = branch_forecast.merge(reference, on="Filial", how="left").merge(
        latest_hc, on="Filial", how="left"
    )
    invalid_reference = (
        baseline["Produtividade_Referencia"].isna()
        | ~np.isfinite(baseline["Produtividade_Referencia"])
        | baseline["Produtividade_Referencia"].le(0)
        | baseline["HC_Atual_Referencia"].isna()
        | ~np.isfinite(baseline["HC_Atual_Referencia"])
        | baseline["HC_Atual_Referencia"].le(0)
    )
    if invalid_reference.any():
        branches = baseline.loc[invalid_reference, "Filial"].unique().tolist()
        raise ValueError(
            "Não há produtividade histórica positiva e headcount válido para as filiais: "
            f"{branches}"
        )
    baseline["HC_Necessario"] = np.ceil(
        baseline["Volume_Previsto_Filial"] / baseline["Produtividade_Referencia"]
    ).astype("Int64")
    baseline["Gap_HC"] = baseline["HC_Atual_Referencia"] - baseline["HC_Necessario"]
    baseline["Deficit_Pessoas"] = (-baseline["Gap_HC"]).clip(lower=0).astype("Int64")
    baseline["Capacity_Risk"] = np.where(baseline["Deficit_Pessoas"] > 0, "RISK", "OK")

    scenarios = []
    for productivity_delta in (-sensitivity_pct, 0.0, sensitivity_pct):
        for hc_delta in (-sensitivity_pct, 0.0, sensitivity_pct):
            scenario = baseline[
                [
                    "Inicio_Semana",
                    "Filial",
                    "Volume_Previsto_Filial",
                    "Produtividade_Referencia",
                    "Mes_HC_Referencia",
                    "HC_Atual_Referencia",
                ]
            ].copy()
            scenario["Variacao_Produtividade_Pct"] = productivity_delta
            scenario["Variacao_HC_Pct"] = hc_delta
            scenario["Produtividade_Cenario"] = scenario["Produtividade_Referencia"] * (
                1 + productivity_delta
            )
            adjusted_hc = scenario["HC_Atual_Referencia"] * (1 + hc_delta)
            scenario["HC_Disponivel_Cenario"] = np.where(
                hc_delta < 0,
                np.floor(adjusted_hc),
                np.ceil(adjusted_hc),
            ).astype(int)
            scenario["HC_Necessario_Cenario"] = np.ceil(
                scenario["Volume_Previsto_Filial"] / scenario["Produtividade_Cenario"]
            ).astype(int)
            scenario["Gap_HC_Cenario"] = (
                scenario["HC_Disponivel_Cenario"] - scenario["HC_Necessario_Cenario"]
            )
            scenario["Deficit_Pessoas_Cenario"] = (-scenario["Gap_HC_Cenario"]).clip(lower=0)
            scenario["Capacity_Risk_Cenario"] = np.where(
                scenario["Deficit_Pessoas_Cenario"] > 0, "RISK", "OK"
            )
            scenario["Cenario"] = f"Produtividade {productivity_delta:+.0%} / HC {hc_delta:+.0%}"
            scenarios.append(scenario)

    sensitivity = pd.concat(scenarios, ignore_index=True)
    return baseline, productivity, sensitivity
