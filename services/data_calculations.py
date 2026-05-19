# -*- coding: utf-8 -*-
"""
Pure calculation helpers used by DataService.
"""
from datetime import datetime
from typing import Any, Dict, Mapping, Optional
import re

import pandas as pd

from config import DEFAULT_SECT_WEIGHTS, get_raw_data_value


def calculate_score(
    raw_data: Dict[str, Any],
    sect: str,
    sect_weights: Mapping[str, Mapping[str, float]],
    flag_carry_time_rate: float,
) -> float:
    """Calculate a member score from raw match data."""
    score = 0.0
    weights = sect_weights.get(sect, DEFAULT_SECT_WEIGHTS.get(sect, {}))

    score += get_raw_data_value(raw_data, "p_damage", 0) * weights.get("p_damage", 1.0)
    score += get_raw_data_value(raw_data, "healing", 0) * weights.get("healing", 1.0)
    score += get_raw_data_value(raw_data, "b_damage", 0) * weights.get("b_damage", 1.0)
    score += get_raw_data_value(raw_data, "flag_carry_time", 0) * flag_carry_time_rate
    score += get_raw_data_value(raw_data, "kills", 0) * weights.get("kills", 1.0)
    score += get_raw_data_value(raw_data, "assists", 0) * weights.get("assists", 1.0)
    return score


def parse_number(value: Any) -> float:
    """Parse a numeric value that may contain commas or spaces."""
    if pd.isna(value):
        return 0.0
    try:
        return float(str(value).replace(",", "").replace(" ", ""))
    except (ValueError, TypeError):
        return 0.0


def parse_flag_time(value: Any) -> float:
    """Parse flag carry time, supporting values like '1分30秒'."""
    if pd.isna(value):
        return 0.0

    try:
        return float(value)
    except (ValueError, TypeError):
        pass

    text = str(value).strip()
    match = re.search(r"(\d+)\s*分\s*(\d+)\s*秒", text)
    if match:
        return int(match.group(1)) * 60 + int(match.group(2))

    match_min = re.search(r"(\d+)\s*分", text)
    if match_min:
        return int(match_min.group(1)) * 60

    match_sec = re.search(r"(\d+)\s*秒", text)
    if match_sec:
        return int(match_sec.group(1))

    return 0.0


def parse_match_date(match_name: str, now: Optional[datetime] = None) -> Optional[str]:
    """
    Parse date from match name and return YYYY-MM-DD.

    Supported examples:
    - "2025.12.26_对手_胜" -> "2025-12-26"
    - "2026-01-30_对手_胜" -> "2026-01-30"
    - "12.26_对手_胜" -> inferred year
    """
    parts = match_name.split("_")
    if not parts:
        return None

    date_parts = parts[0].replace("-", ".").split(".")
    current = now or datetime.now()

    try:
        if len(date_parts) == 3:
            year, month, day = int(date_parts[0]), int(date_parts[1]), int(date_parts[2])
        elif len(date_parts) == 2:
            month, day = int(date_parts[0]), int(date_parts[1])
            if month > current.month + 1:
                year = current.year - 1
            else:
                year = current.year
        else:
            return None

        return f"{year:04d}-{month:02d}-{day:02d}"
    except (ValueError, IndexError):
        return None


def parse_join_date(join_time: str) -> Optional[str]:
    """Parse a join date string and return YYYY-MM-DD."""
    if not join_time:
        return None

    normalized = join_time.replace("/", "-").replace(".", "-")
    parts = normalized.split("-")

    try:
        if len(parts) >= 3:
            year = int(parts[0])
            month = int(parts[1])
            day = int(parts[2])

            if not (1 <= month <= 12 and 1 <= day <= 31):
                return None

            return f"{year:04d}-{month:02d}-{day:02d}"
    except (ValueError, IndexError):
        pass

    return None

