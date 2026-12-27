"""Validate the small CSV contract used by the Databricks Lakehouse example."""

from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path

LANDING = Path(__file__).parents[1] / "data" / "databricks_sample" / "landing"
INITIAL_FILE = LANDING / "shipment_events_001.csv"
CORRECTION_FILE = LANDING / "shipment_events_002_correction.csv"
EXPECTED_COLUMNS = {"week_start", "branch", "cargo_type", "volume", "updated_at"}


def read_events(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as source:
        rows = list(csv.DictReader(source))

    assert set(rows[0]) == EXPECTED_COLUMNS
    return rows


def event_key(event: dict[str, str]) -> tuple[str, str, str]:
    return event["week_start"], event["branch"], event["cargo_type"]


def test_late_correction_is_a_later_file_with_newer_sequence() -> None:
    initial_events = read_events(INITIAL_FILE)
    correction_events = read_events(CORRECTION_FILE)

    original = next(
        event
        for event in initial_events
        if event_key(event)
        == (
            "2026-08-03",
            "BR01",
            "PARCEL",
        )
    )
    correction = next(
        event for event in correction_events if event_key(event) == event_key(original)
    )

    assert float(original["volume"]) == 100
    assert float(correction["volume"]) == 108
    assert datetime.fromisoformat(correction["updated_at"]) > datetime.fromisoformat(
        original["updated_at"]
    )


def test_initial_file_contains_a_negative_volume_for_quarantine() -> None:
    invalid_events = [event for event in read_events(INITIAL_FILE) if float(event["volume"]) < 0]

    assert len(invalid_events) == 1
    assert event_key(invalid_events[0]) == ("2026-08-03", "BR02", "FREIGHT")
