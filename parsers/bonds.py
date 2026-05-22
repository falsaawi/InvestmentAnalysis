from __future__ import annotations

import pandas as pd

from parsers.common import (
    FileLike,
    coerce_date_columns,
    coerce_numeric_columns,
    load_excel_with_header,
    map_columns,
)
from parsers import tadawul


BOND_SYNONYMS = {
    "symbol": ["ticker", "bond symbol", "security", "code", "cusip"],
    "name": ["security name", "bond name", "description", "instrument"],
    "isin": ["isin code", "isin number"],
    "issuer": ["issuer name", "obligor"],
    "quantity": ["qty", "face value", "par value", "nominal", "units", "holding"],
    "coupon_rate": ["coupon", "coupon %", "interest rate", "rate"],
    "maturity_date": ["maturity", "redemption date", "expiry", "expiration"],
    "market_price": ["price", "current price", "last price", "clean price"],
    "market_value": ["mv", "value", "current value", "position value", "total value"],
    "cost_basis": ["total cost", "book value", "cost", "invested"],
    "currency": ["ccy", "curr"],
    "rating": ["credit rating", "s&p rating", "moodys rating", "rating agency"],
}


def parse_bonds(file: FileLike) -> pd.DataFrame:
    """Parse a bond-holdings Excel export into a normalized DataFrame."""
    raw = tadawul.read_raw(file)
    if tadawul.is_tadawul_bonds(raw):
        df = tadawul.parse_tadawul_bonds(raw)
        return _ensure_canonical(df)

    if hasattr(file, "seek"):
        file.seek(0)
    df = load_excel_with_header(file, BOND_SYNONYMS)
    df = map_columns(df, BOND_SYNONYMS)

    numeric_cols = [
        "quantity", "coupon_rate", "market_price", "market_value", "cost_basis",
    ]
    df = coerce_numeric_columns(df, numeric_cols)
    df = coerce_date_columns(df, ["maturity_date"])

    if "symbol" not in df.columns and "name" in df.columns:
        df["symbol"] = df["name"]
    if "symbol" in df.columns:
        df = df[df["symbol"].notna()]

    if "market_value" not in df.columns or df["market_value"].isna().all():
        if {"quantity", "market_price"}.issubset(df.columns):
            df["market_value"] = df["quantity"] * df["market_price"] / 100.0

    return _ensure_canonical(df)


def _ensure_canonical(df: pd.DataFrame) -> pd.DataFrame:
    canonical = [
        "symbol", "name", "name_ar", "english_name", "isin", "issuer",
        "quantity", "coupon_rate", "maturity_date", "market_price",
        "market_value", "cost_basis", "currency", "rating",
    ]
    for col in canonical:
        if col not in df.columns:
            df[col] = pd.NA
    return df[canonical].reset_index(drop=True)
