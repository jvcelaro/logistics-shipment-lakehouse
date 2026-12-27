import pandas as pd
import pytest

from logistics_forecasting.domain.capacity import capacity_planning


def capacity_inputs(volume: float = 10.0):
    history = pd.DataFrame(
        {
            "Inicio_Semana": [pd.Timestamp("2026-01-05")],
            "Filial": ["A"],
            "Tipo_Carga": ["X"],
            "Volume": [volume],
        }
    )
    forecast = pd.DataFrame(
        {
            "Inicio_Semana": [pd.Timestamp("2026-01-12")],
            "Filial": ["A"],
            "Forecast_XGBoost": [20.0],
        }
    )
    headcount = pd.DataFrame(
        {
            "Filial": ["A"],
            "Month": [pd.Timestamp("2026-01-01")],
            "Headcount": [2.0],
        }
    )
    return forecast, history, headcount


def test_capacity_planning_computes_baseline_and_nine_scenarios() -> None:
    forecast, history, headcount = capacity_inputs()

    baseline, productivity, sensitivity = capacity_planning(forecast, history, headcount)

    assert productivity.iloc[0]["Produtividade"] == 5.0
    assert baseline.iloc[0]["HC_Necessario"] == 4
    assert len(sensitivity) == 9


def test_capacity_planning_rejects_zero_productivity_instead_of_dividing_by_zero() -> None:
    forecast, history, headcount = capacity_inputs(volume=0.0)

    with pytest.raises(ValueError, match="produtividade histórica positiva"):
        capacity_planning(forecast, history, headcount)
