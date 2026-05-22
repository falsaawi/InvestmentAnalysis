"""Shared helpers for broker-export Excel parsers.

Broker reports often have a few title/metadata rows above the real header.
These helpers locate the header row, normalize column names, and map them
to canonical names via a synonym dictionary.
"""
from __future__ import annotations

import re
from io import BytesIO
from typing import Any, Dict, List, Optional, Union

import pandas as pd


FileLike = Union[str, bytes, BytesIO, Any]


def _normalize(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(s).strip().lower())


def find_header_row(
    raw: pd.DataFrame,
    synonyms: Dict[str, List[str]],
    max_scan: int = 25,
    min_matches: int = 2,
) -> int:
    """Pick the row with the most synonym matches.

    For each row in the first `max_scan` rows, count how many canonical
    columns from `synonyms` can be matched. Pick the row with the highest
    count (must be ≥ `min_matches`); fall back to 0 otherwise.
    """
    rows_to_scan = min(max_scan, len(raw))
    best_row, best_score = 0, 0
    for i in range(rows_to_scan):
        cells_norm = {_normalize(str(c)) for c in raw.iloc[i].tolist() if pd.notna(c)}
        if not cells_norm:
            continue
        score = 0
        for canonical, alts in synonyms.items():
            for alt in [canonical, *alts]:
                if _normalize(alt) in cells_norm:
                    score += 1
                    break
        if score > best_score:
            best_score, best_row = score, i
    return best_row if best_score >= min_matches else 0


def load_excel_with_header(
    file: FileLike,
    synonyms: Dict[str, List[str]],
    sheet_name: Optional[Union[str, int]] = 0,
) -> pd.DataFrame:
    """Read Excel and auto-detect the header row using the synonym map."""
    raw = pd.read_excel(file, sheet_name=sheet_name, header=None, engine="openpyxl")
    header_row = find_header_row(raw, synonyms)
    if hasattr(file, "seek"):
        file.seek(0)
    df = pd.read_excel(
        file, sheet_name=sheet_name, header=header_row, engine="openpyxl"
    )
    df.columns = [str(c).strip() for c in df.columns]
    df = df.dropna(how="all")
    df = df.loc[:, ~df.columns.str.startswith("Unnamed")]
    return df.reset_index(drop=True)


def map_columns(df: pd.DataFrame, synonyms: Dict[str, List[str]]) -> pd.DataFrame:
    """Rename columns to canonical names using a synonym map.

    synonyms = {canonical: [synonym1, synonym2, ...]}
    Matching is case- and punctuation-insensitive.
    """
    lookup = {_normalize(c): c for c in df.columns}
    rename: Dict[str, str] = {}
    for canonical, alts in synonyms.items():
        for alt in [canonical, *alts]:
            key = _normalize(alt)
            if key in lookup and lookup[key] not in rename:
                rename[lookup[key]] = canonical
                break
    return df.rename(columns=rename)


_NUMBER_RE = re.compile(r"[^\d\-\.,]")


def to_number(value: Any) -> Optional[float]:
    """Best-effort numeric coercion: strip currency symbols, thousands sep."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip()
    if not s or s.lower() in {"nan", "none", "-", "n/a"}:
        return None
    s = _NUMBER_RE.sub("", s)
    if s.count(",") and s.count("."):
        s = s.replace(",", "")
    elif s.count(",") and not s.count("."):
        if len(s.split(",")[-1]) == 2:
            s = s.replace(",", ".")
        else:
            s = s.replace(",", "")
    try:
        return float(s)
    except ValueError:
        return None


def to_date(value: Any):
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    try:
        return pd.to_datetime(value, errors="coerce", dayfirst=False).date()
    except Exception:
        return None


def coerce_numeric_columns(df: pd.DataFrame, cols: List[str]) -> pd.DataFrame:
    for c in cols:
        if c in df.columns:
            df[c] = df[c].map(to_number)
    return df


def coerce_date_columns(df: pd.DataFrame, cols: List[str]) -> pd.DataFrame:
    for c in cols:
        if c in df.columns:
            df[c] = df[c].map(to_date)
    return df
