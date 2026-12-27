import pytest

from logistics_forecasting.domain.config import ForecastConfig


@pytest.mark.parametrize(
    "overrides",
    [
        {"horizon": 0},
        {"seasonal_lag": 0},
        {"cv_splits": 0},
        {"outlier_mode": "ignore"},
    ],
)
def test_forecast_config_rejects_invalid_settings(overrides) -> None:
    with pytest.raises(ValueError):
        ForecastConfig(**overrides)


def test_forecast_config_accepts_valid_settings() -> None:
    config = ForecastConfig(horizon=2, seasonal_lag=3, cv_splits=1, outlier_mode="keep")

    assert config.horizon == 2
    assert config.seasonal_lag == 3
