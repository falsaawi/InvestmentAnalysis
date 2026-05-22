from __future__ import annotations

import pandas as pd

from parsers.common import (
    FileLike,
    coerce_numeric_columns,
    load_excel_with_header,
    map_columns,
)
from parsers import tadawul


EQUITY_SYNONYMS = {
    "symbol": ["ticker", "stock symbol", "security", "security code", "code"],
    "name": ["security name", "stock name", "description", "instrument"],
    "isin": ["isin code", "isin number"],
    "quantity": ["qty", "shares", "units", "holding", "holdings", "position"],
    "avg_cost": ["average cost", "avg price", "average price", "cost price", "purchase price"],
    "market_price": ["price", "current price", "last price", "close price", "market rate"],
    "market_value": ["mv", "value", "current value", "position value", "total value"],
    "cost_basis": ["total cost", "book value", "cost", "acquisition cost", "invested"],
    "currency": ["ccy", "curr"],
    "sector": ["industry", "gics sector"],
    "country": ["region", "country of risk"],
    "unrealized_pnl": ["unrealized p&l", "unrealized pnl", "unrealised pnl", "p&l", "gain/loss", "profit/loss"],
    "unrealized_pnl_pct": ["unrealized p&l %", "p&l %", "gain/loss %", "return %", "return"],
}


def parse_equities(file: FileLike) -> pd.DataFrame:
    """Parse an equity-holdings Excel export into a normalized DataFrame.

    Returns DataFrame with canonical columns from `parsers.schema.Equity`.
    Missing columns are filled with NaN.
    """
    raw = tadawul.read_raw(file)
    if tadawul.is_tadawul_equities(raw):
        df = tadawul.parse_tadawul_equities(raw)
        return _ensure_canonical(df)

    if hasattr(file, "seek"):
        file.seek(0)
    df = load_excel_with_header(file, EQUITY_SYNONYMS)
    df = map_columns(df, EQUITY_SYNONYMS)

    numeric_cols = [
        "quantity",
        "avg_cost",
        "market_price",
        "market_value",
        "cost_basis",
        "unrealized_pnl",
        "unrealized_pnl_pct",
    ]
    df = coerce_numeric_columns(df, numeric_cols)

    if "symbol" not in df.columns and "name" in df.columns:
        df["symbol"] = df["name"]
    if "symbol" in df.columns:
        df = df[df["symbol"].notna()]

    if "market_value" not in df.columns or df["market_value"].isna().all():
        if {"quantity", "market_price"}.issubset(df.columns):
            df["market_value"] = df["quantity"] * df["market_price"]

    if "cost_basis" not in df.columns or df["cost_basis"].isna().all():
        if {"quantity", "avg_cost"}.issubset(df.columns):
            df["cost_basis"] = df["quantity"] * df["avg_cost"]

    if "unrealized_pnl" not in df.columns or df["unrealized_pnl"].isna().all():
        if {"market_value", "cost_basis"}.issubset(df.columns):
            df["unrealized_pnl"] = df["market_value"] - df["cost_basis"]

    if "unrealized_pnl_pct" not in df.columns or df["unrealized_pnl_pct"].isna().all():
        if {"unrealized_pnl", "cost_basis"}.issubset(df.columns):
            df["unrealized_pnl_pct"] = (
                df["unrealized_pnl"] / df["cost_basis"].replace(0, pd.NA) * 100
            )

    return _ensure_canonical(df)


def _ensure_canonical(df: pd.DataFrame) -> pd.DataFrame:
    canonical = [
        "symbol", "name", "name_ar", "english_name", "isin",
        "quantity", "avg_cost", "market_price", "market_value", "cost_basis",
        "currency", "sector", "sector_ar", "country",
        "unrealized_pnl", "unrealized_pnl_pct",
    ]
    for col in canonical:
        if col not in df.columns:
            df[col] = pd.NA
    return df[canonical].reset_index(drop=True)
