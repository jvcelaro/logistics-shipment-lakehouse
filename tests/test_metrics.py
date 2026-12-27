import numpy as np
import pandas as pd
import pytest

from logistics_forecasting.domain.metrics import mape, metrics_frame, wape


def test_mape_excludes_zero_actuals_and_wape_uses_total_volume() -> None:
    assert mape([100, 0], [90, 3]) == pytest.approx(10.0)
    assert wape([100, 0], [90, 3]) == pytest.approx(13.0)


def test_percentage_metrics_return_nan_for_zero_denominator() -> None:
    assert np.isnan(mape([0, 0], [1, 2]))
    assert np.isnan(wape([0, 0], [1, 2]))


@pytest.mark.parametrize("metric", [mape, wape])
def test_percentage_metrics_reject_misaligned_or_non_finite_inputs(metric) -> None:
    with pytest.raises(ValueError, match="vetores unidimensionais alinhados"):
        metric([1], [1, 2])
    with pytest.raises(ValueError, match="devem ser finitos"):
        metric([1, np.nan], [1, 2])


def test_metrics_frame_rejects_empty_input() -> None:
    with pytest.raises(ValueError, match="Não há previsões"):
        metrics_frame(pd.DataFrame(columns=["Model", "Actual", "Prediction"]))
