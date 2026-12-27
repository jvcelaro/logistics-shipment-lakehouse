from __future__ import annotations

import unicodedata

import pandas as pd


def strip_accents(text: str) -> str:
    text = str(text)
    return "".join(
        char for char in unicodedata.normalize("NFKD", text) if not unicodedata.combining(char)
    )


def normalize_label(value: object) -> str:
    if pd.isna(value):
        return ""
    return strip_accents(str(value)).strip().upper()
