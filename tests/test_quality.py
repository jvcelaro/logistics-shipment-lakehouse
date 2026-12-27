import pandas as pd
import pytest

from logistics_forecasting.domain.quality import complete_weekly_grid, data_quality_report


def sparse_series_fixture() -> pd.DataFrame:
    return pd.DataFrame(
        [
            ("2026-01-05", "A", "X", 10.0),
            ("2026-01-05", "B", "Y", 20.0),
            ("2026-01-12", "B", "Y", 22.0),
            ("2026-01-19", "A", "X", 12.0),
        ],
        columns=["Inicio_Semana", "Filial", "Tipo_Carga", "Volume"],
    ).assign(Inicio_Semana=lambda frame: pd.to_datetime(frame["Inicio_Semana"]))


def test_complete_weekly_grid_uses_observed_series_pairs_only() -> None:
    grid = complete_weekly_grid(sparse_series_fixture())

    assert len(grid) == 6
    assert set(zip(grid["Filial"], grid["Tipo_Carga"], strict=True)) == {("A", "X"), ("B", "Y")}
    missing = grid.loc[grid["was_missing"].eq(1)]
    assert set(missing["Inicio_Semana"].dt.strftime("%Y-%m-%d")) == {"2026-01-12", "2026-01-19"}


def test_quality_report_counts_distinct_valid_series_per_week() -> None:
    report = data_quality_report(sparse_series_fixture())

    assert report["expected_rows_per_week"] == 2
    assert report["weeks_with_incomplete_grid"] == ["2026-01-12", "2026-01-19"]


@pytest.mark.parametrize("function", [complete_weekly_grid, data_quality_report])
def test_quality_functions_reject_empty_input(function) -> None:
    with pytest.raises(ValueError, match="Não há registros"):
        function(pd.DataFrame(columns=["Inicio_Semana", "Filial", "Tipo_Carga", "Volume"]))
