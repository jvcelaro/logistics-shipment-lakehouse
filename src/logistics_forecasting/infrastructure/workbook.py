from __future__ import annotations

from pathlib import Path
from typing import Dict, Iterable, List, Tuple

import numpy as np
import pandas as pd

from logistics_forecasting.domain.config import CALENDAR_SHEET, HC_SHEET, VOLUME_SHEET
from logistics_forecasting.domain.text import normalize_label


def require_columns(frame: pd.DataFrame, required: Iterable[str], source_name: str) -> None:
    missing = sorted(set(required) - set(frame.columns))
    if missing:
        raise ValueError(
            f"Fonte '{source_name}' sem colunas obrigatorias: {missing}. "
            f"Colunas encontradas: {list(frame.columns)}. Verifique o layout da planilha."
        )


def validate_volume_data(volumes: pd.DataFrame) -> None:
    """Fail fast on invalid keys, dates, or demand values before training."""
    require_columns(
        volumes,
        ["Inicio_Semana", "Filial", "Tipo_Carga", "Volume"],
        VOLUME_SHEET,
    )
    if volumes.empty:
        raise ValueError(f"A aba '{VOLUME_SHEET}' nao possui registros de volume.")

    bad_dates = volumes["Inicio_Semana"].isna()
    if bad_dates.any():
        raise ValueError(
            f"'{VOLUME_SHEET}': {int(bad_dates.sum())} data(s) vazia(s) ou invalida(s) "
            "em Inicio_Semana. Corrija as datas no arquivo de entrada."
        )
    non_mondays = volumes["Inicio_Semana"].dt.dayofweek.ne(0)
    if non_mondays.any():
        examples = (
            volumes.loc[non_mondays, "Inicio_Semana"].dt.strftime("%Y-%m-%d").head(5).tolist()
        )
        raise ValueError(
            f"'{VOLUME_SHEET}': Inicio_Semana deve ser segunda-feira (W-MON); "
            f"{int(non_mondays.sum())} data(s) fora do calendario semanal. Exemplos: {examples}."
        )

    missing_keys = volumes[["Filial", "Tipo_Carga"]].isna().any(axis=1)
    if missing_keys.any():
        raise ValueError(
            f"'{VOLUME_SHEET}': {int(missing_keys.sum())} registro(s) sem Filial ou Tipo_Carga. "
            "Preencha as chaves antes de executar o forecast."
        )
    empty_keys = volumes["Filial"].eq("") | volumes["Tipo_Carga"].eq("")
    if empty_keys.any():
        raise ValueError(
            f"'{VOLUME_SHEET}': {int(empty_keys.sum())} registro(s) com Filial ou Tipo_Carga vazio."
        )

    duplicates = volumes.duplicated(subset=["Inicio_Semana", "Filial", "Tipo_Carga"], keep=False)
    if duplicates.any():
        examples = (
            volumes.loc[duplicates, ["Inicio_Semana", "Filial", "Tipo_Carga"]]
            .head(5)
            .to_dict("records")
        )
        raise ValueError(
            f"'{VOLUME_SHEET}': chave duplicada Inicio_Semana × Filial × Tipo_Carga "
            f"em {int(duplicates.sum())} linha(s). Exemplos: {examples}. "
            "Remova duplicidades ou agregue os volumes por chave antes do treinamento."
        )

    invalid_volume = volumes["Volume"].isna() | ~np.isfinite(volumes["Volume"])
    if invalid_volume.any():
        raise ValueError(
            f"'{VOLUME_SHEET}': {int(invalid_volume.sum())} volume(s) vazio(s), nao numerico(s) "
            "ou nao finito(s). Informe valores numericos finitos."
        )
    negative_volume = volumes["Volume"].lt(0)
    if negative_volume.any():
        examples = (
            volumes.loc[negative_volume, ["Inicio_Semana", "Filial", "Tipo_Carga", "Volume"]]
            .head(5)
            .to_dict("records")
        )
        raise ValueError(
            f"'{VOLUME_SHEET}': {int(negative_volume.sum())} volume(s) negativo(s). "
            f"Exemplos: {examples}. Corrija os valores; volume zero e permitido."
        )


def load_workbook_data(path: Path) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    try:
        volumes = pd.read_excel(path, sheet_name=VOLUME_SHEET, engine="openpyxl")
        hc = pd.read_excel(path, sheet_name=HC_SHEET, engine="openpyxl")
        calendar = pd.read_excel(path, sheet_name=CALENDAR_SHEET, engine="openpyxl")
    except ValueError as exc:
        raise ValueError(
            f"Nao foi possivel ler uma das abas obrigatorias ({VOLUME_SHEET}, {HC_SHEET}, "
            f"{CALENDAR_SHEET}) em '{path}'. Confirme os nomes das abas e o formato XLSX. "
            f"Detalhe: {exc}"
        ) from exc

    require_columns(volumes, ["Inicio_Semana", "Filial", "Tipo_Carga", "Volume"], VOLUME_SHEET)
    require_columns(hc, ["Filial"], HC_SHEET)
    if len(calendar.columns) < 2:
        raise ValueError(
            f"Fonte '{CALENDAR_SHEET}' precisa ter pelo menos duas colunas: data e descricao."
        )

    raw_dates = volumes["Inicio_Semana"]
    volumes["Inicio_Semana"] = pd.to_datetime(raw_dates, errors="coerce")
    volumes["Filial"] = volumes["Filial"].map(normalize_label)
    volumes["Tipo_Carga"] = volumes["Tipo_Carga"].map(normalize_label)
    volumes["Volume"] = pd.to_numeric(volumes["Volume"], errors="coerce")
    hc["Filial"] = hc["Filial"].map(normalize_label)
    validate_volume_data(volumes)

    if hc.empty or hc["Filial"].isna().any() or hc["Filial"].eq("").any():
        raise ValueError(f"'{HC_SHEET}': informe uma filial valida em cada linha.")
    if hc["Filial"].duplicated().any():
        repeated = hc.loc[hc["Filial"].duplicated(keep=False), "Filial"].unique().tolist()
        raise ValueError(
            f"'{HC_SHEET}': filiais duplicadas {repeated}. Mantenha uma linha por filial."
        )
    month_names = {
        "JANEIRO",
        "FEVEREIRO",
        "MARCO",
        "ABRIL",
        "MAIO",
        "JUNHO",
        "JULHO",
        "AGOSTO",
        "SETEMBRO",
        "OUTUBRO",
        "NOVEMBRO",
        "DEZEMBRO",
    }
    month_columns = [
        col
        for col in hc.columns
        if len(str(col).split("_")) >= 3
        and normalize_label(str(col).split("_")[-2]) in month_names
        and str(col).split("_")[-1].isdigit()
    ]
    if not month_columns:
        raise ValueError(
            f"'{HC_SHEET}': nenhuma coluna mensal reconhecida. Use nomes como "
            "Pessoas_Janeiro_2026 e inclua headcount por mês."
        )
    hc[month_columns] = hc[month_columns].apply(pd.to_numeric, errors="coerce")
    invalid_hc = (
        hc[month_columns].isna() | ~np.isfinite(hc[month_columns]) | hc[month_columns].le(0)
    )
    if invalid_hc.any().any():
        bad_count = int(invalid_hc.sum().sum())
        examples = (
            hc.loc[invalid_hc.any(axis=1), ["Filial"] + month_columns].head(3).to_dict("records")
        )
        raise ValueError(
            f"'{HC_SHEET}': {bad_count} valor(es) de headcount vazio(s), nao numerico(s), "
            f"nao finito(s) ou menor(es)/igual(is) a zero. Exemplos: {examples}. "
            "Corrija os valores mensais antes do planejamento de capacidade."
        )

    calendar_dates = calendar.iloc[:, 0]
    calendar_labels = calendar.iloc[:, 1]
    populated_events = calendar_labels.notna() & calendar_labels.astype(str).str.strip().ne("")
    parsed_calendar_dates = pd.to_datetime(calendar_dates, errors="coerce")
    invalid_calendar = populated_events & parsed_calendar_dates.isna()
    if invalid_calendar.any():
        examples = calendar.loc[invalid_calendar].iloc[:5, :2].to_dict("records")
        raise ValueError(
            f"'{CALENDAR_SHEET}': {int(invalid_calendar.sum())} feriado(s) com data invalida. "
            f"Exemplos: {examples}. Corrija a data ou remova o evento incompleto."
        )
    return volumes, hc, calendar


def normalize_hc(hc_wide: pd.DataFrame) -> pd.DataFrame:
    month_map = {
        "JANEIRO": 1,
        "FEVEREIRO": 2,
        "MARCO": 3,
        "ABRIL": 4,
        "MAIO": 5,
        "JUNHO": 6,
        "JULHO": 7,
        "AGOSTO": 8,
        "SETEMBRO": 9,
        "OUTUBRO": 10,
        "NOVEMBRO": 11,
        "DEZEMBRO": 12,
    }

    rows: List[Dict[str, object]] = []
    for _, row in hc_wide.iterrows():
        filial = row["Filial"]
        for col in hc_wide.columns:
            if col == "Filial":
                continue
            normalized = normalize_label(col)
            # Ex.: PESSOAS_MARCO_2026
            parts = normalized.split("_")
            if len(parts) < 3:
                continue
            month_name = parts[-2]
            year = int(parts[-1])
            if month_name not in month_map:
                continue
            rows.append(
                {
                    "Filial": filial,
                    "Month": pd.Timestamp(year=year, month=month_map[month_name], day=1),
                    "Headcount": float(row[col]),
                }
            )

    long = pd.DataFrame(rows)
    if long.empty:
        raise ValueError("Nao foi possivel normalizar a aba de headcount.")
    return long.sort_values(["Filial", "Month"]).reset_index(drop=True)


def extract_holidays(calendar: pd.DataFrame) -> pd.DataFrame:
    date_col = calendar.columns[0]
    holiday_col = calendar.columns[1]
    holidays = calendar[[date_col, holiday_col]].copy()
    holidays.columns = ["Data", "Feriado"]
    holidays["Data"] = pd.to_datetime(holidays["Data"], errors="coerce")
    holidays = holidays.dropna(subset=["Data", "Feriado"]).copy()
    holidays["Feriado"] = holidays["Feriado"].astype(str).str.strip()
    return holidays.reset_index(drop=True)
