from __future__ import annotations

import json
from typing import Dict

import pandas as pd

from logistics_forecasting.domain.config import CAPACITY_SENSITIVITY_PCT


def print_summary(
    quality: Dict[str, object],
    metrics: pd.DataFrame,
    capacity: pd.DataFrame,
    capacity_sensitivity: pd.DataFrame,
) -> None:
    print("\n=== DATA QUALITY ===")
    print(json.dumps(quality, ensure_ascii=False, indent=2))

    print("\n=== TIME-SERIES CV METRICS ===")
    display = metrics.copy()
    display["WAPE"] = display["WAPE"].map(lambda x: f"{x:.2f}%" if pd.notna(x) else "NA")
    print(display.to_string(index=False))

    print("\n=== CAPACITY ASSUMPTIONS ===")
    print("Base: mediana historica de produtividade; ultimo HC mensal mantido em todas as semanas.")
    print(f"Sensibilidade: +/-{CAPACITY_SENSITIVITY_PCT:.0%} em produtividade e HC (3x3 cenarios).")
    sensitivity_summary = capacity_sensitivity.groupby("Cenario", as_index=False).agg(
        Semanas_em_Risco=("Capacity_Risk_Cenario", lambda values: int((values == "RISK").sum())),
        Deficit_Maximo=("Deficit_Pessoas_Cenario", "max"),
    )
    print(sensitivity_summary.to_string(index=False))

    print("\n=== CAPACITY RISKS (BASE) ===")
    risks = capacity[capacity["Capacity_Risk"] == "RISK"]
    if risks.empty:
        print("Nenhum deficit de HC identificado com a produtividade de referencia utilizada.")
    else:
        cols = [
            "Inicio_Semana",
            "Filial",
            "Volume_Previsto_Filial",
            "HC_Atual_Referencia",
            "HC_Necessario",
            "Deficit_Pessoas",
        ]
        print(risks[cols].to_string(index=False))
