"""CSV and JSON export helpers for individual and comparative reports."""

from __future__ import annotations

import csv
import io
import json
from typing import Any


def rows_to_csv(rows: list[dict[str, Any]]) -> str:
    """Serialize dictionaries as a UTF-8-ready CSV string with stable columns."""

    if not rows:
        return ""
    columns: list[str] = []
    for row in rows:
        for key in row:
            if key not in columns:
                columns.append(key)
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=columns, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


def key_value_csv(values: dict[str, Any]) -> str:
    """Serialize a summary as field/value rows while retaining missing values."""

    return rows_to_csv([{"Field": key, "Value": value} for key, value in values.items()])


def json_export(data: dict[str, Any]) -> str:
    """Serialize structured report data with explicit nulls and readable format."""

    return json.dumps(data, indent=2, ensure_ascii=True, default=str)
