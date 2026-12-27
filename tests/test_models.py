import numpy as np
import pandas as pd
import pytest

from logistics_forecasting.domain.config import ForecastConfig
from logistics_forecasting.forecasting import models


def test_moving_average_forecast_recurses_with_prior_predictions() -> None:
    history = pd.DataFrame(
        {
            "Inicio_Semana": pd.date_range("2026-01-05", periods=4, freq="W-MON"),
            "Filial": ["A"] * 4,
            "Tipo_Carga": ["X"] * 4,
            "Volume": [1.0, 2.0, 3.0, 4.0],
        }
    )

    predictions = models.future_benchmark_forecasts(
        history,
        ForecastConfig(horizon=2, seasonal_lag=2),
    )

    assert predictions["Forecast_Moving_Average_4"].tolist() == pytest.approx([2.5, 2.875])


def test_holt_fallback_warns_and_returns_last_observation(monkeypatch) -> None:
    class FailedFit:
        def __init__(self, *args, **kwargs):
            pass

        def fit(self, **kwargs):
            raise ValueError("synthetic fit failure")

    monkeypatch.setattr(models, "Holt", FailedFit)
    with pytest.warns(RuntimeWarning, match="usando o último volume observado"):
        forecast = models._holt_forecast(np.array([3.0, 4.0, 5.0]), 2)

    assert forecast.tolist() == [5.0, 5.0]


@pytest.mark.parametrize("values", [np.array([]), np.array([-2.0])])
def test_holt_handles_empty_and_non_positive_history(values) -> None:
    if values.size == 0:
        with pytest.raises(ValueError, match="pelo menos uma observação"):
            models._holt_forecast(values, 2)
    else:
        assert models._holt_forecast(values, 2).tolist() == [0.0, 0.0]
