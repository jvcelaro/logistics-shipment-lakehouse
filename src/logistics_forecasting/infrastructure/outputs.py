from __future__ import annotations

import json
from pathlib import Path
from typing import Dict

import pandas as pd

from logistics_forecasting.domain.config import CAPACITY_SENSITIVITY_PCT


def save_outputs(
    output_dir: Path,
    quality: Dict[str, object],
    cv_predictions: pd.DataFrame,
    cv_metrics: pd.DataFrame,
    forecast_detail: pd.DataFrame,
    capacity: pd.DataFrame,
    productivity: pd.DataFrame,
    capacity_sensitivity: pd.DataFrame,
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)

    (output_dir / "data_quality_report.json").write_text(
        json.dumps(quality, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    cv_predictions.to_csv(output_dir / "cv_predictions.csv", index=False)
    cv_metrics.to_csv(output_dir / "cv_metrics.csv", index=False)
    forecast_detail.to_csv(output_dir / "forecast_filial_tipo.csv", index=False)
    capacity.to_csv(output_dir / "capacity_planning.csv", index=False)
    productivity.to_csv(output_dir / "historical_productivity.csv", index=False)
    capacity_sensitivity.to_csv(output_dir / "capacity_sensitivity.csv", index=False)
    capacity_assumptions = {
        "baseline": {
            "productivity_reference": "median of historical weekly volume per headcount, by branch",
            "headcount_reference": "latest observed monthly headcount, by branch",
            "headcount_projection": (
                "latest observed headcount held constant across all forecast weeks"
            ),
            "required_headcount": "ceiling of forecast volume divided by reference productivity",
        },
        "sensitivity": {
            "range_percent": CAPACITY_SENSITIVITY_PCT,
            "dimensions": ["productivity", "available_headcount"],
            "scenarios": "all 3x3 combinations of -10%, baseline, and +10%",
            "headcount_rounding": "floor for a reduction; ceiling for an increase",
        },
    }
    (output_dir / "capacity_assumptions.json").write_text(
        json.dumps(capacity_assumptions, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # Workbook de resultados para facilitar apresentacao do case.
    with pd.ExcelWriter(output_dir / "Forecast_Results.xlsx", engine="openpyxl") as writer:
        cv_metrics.to_excel(writer, sheet_name="Model_Metrics", index=False)
        cv_predictions.to_excel(writer, sheet_name="CV_Predictions", index=False)
        forecast_detail.to_excel(writer, sheet_name="Forecast_Detail", index=False)
        capacity.to_excel(writer, sheet_name="Capacity_Planning", index=False)
        productivity.to_excel(writer, sheet_name="Historical_Productivity", index=False)
        capacity_sensitivity.to_excel(writer, sheet_name="Capacity_Sensitivity", index=False)
