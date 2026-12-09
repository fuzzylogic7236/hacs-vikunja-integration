"""Shared helpers for the Vikunja integration."""
from __future__ import annotations

from datetime import datetime

# Vikunja returns this value when a date field is not set
ZERO_DATE_PREFIX = "0001-01-01"


def parse_vikunja_date(value: str | None) -> datetime | None:
    """Parse a Vikunja date string, treating unset (zero) dates as None."""
    if not value or value.startswith(ZERO_DATE_PREFIX):
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None
