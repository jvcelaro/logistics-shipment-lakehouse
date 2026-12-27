"""Command-line interface for the logistics forecasting pipeline."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from pathlib import Path

from logistics_forecasting.domain.config import FORECAST_MODEL, ForecastConfig
from logistics_forecasting.interfaces.console import print_summary


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Logistics Forecast + Capacity Planning")
    parser.add_argument("--input", required=True, type=Path, help="Caminho do XLSX do case")
    parser.add_argument("--output-dir", type=Path, default=Path("outputs"))
    parser.add_argument("--horizon", type=int, default=13, help="Horizonte futuro em semanas")
    parser.add_argument(
        "--seasonal-lag",
        type=int,
        default=4,
        help="Lag do baseline configuravel (default: 4 semanas)",
    )
    parser.add_argument(
        "--cv-splits",
        type=int,
        default=8,
        help="Numero de folds temporais finais",
    )
    parser.add_argument(
        "--outlier-mode",
        choices=["keep", "interpolate"],
        default="interpolate",
        help="Tratamento da semana anomala de 01/06/2026",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> None:
    args = parse_args(argv)
    from logistics_forecasting.application.pipeline import run_forecast

    config = ForecastConfig(
        horizon=args.horizon,
        seasonal_lag=args.seasonal_lag,
        cv_splits=args.cv_splits,
        outlier_mode=args.outlier_mode,
    )
    result = run_forecast(args.input, args.output_dir, config)

    print(
        f"Modelo final fixo: {FORECAST_MODEL} | "
        f"MAPE CV: {result.final_model_mape:.2f}% | "
        f"menor MAPE no benchmark: {result.best_mape_model} ({result.best_mape:.2f}%)"
    )
    print_summary(
        result.quality,
        result.cv_metrics,
        result.capacity,
        result.capacity_sensitivity,
    )
    print(f"\nArquivos salvos em: {result.output_dir}")
