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


DIVIDEND_SYNONYMS = {
    "symbol": ["ticker", "stock symbol", "security", "code"],
    "name": ["security name", "stock name", "description", "instrument"],
    "pay_date": ["payment date", "paid date", "settlement date", "value date", "date"],
    "ex_date": ["ex-dividend date", "ex date", "record date"],
    "gross_amount": ["gross dividend", "gross", "dividend gross"],
    "net_amount": ["net dividend", "net", "amount", "dividend amount", "dividend"],
    "tax_withheld": ["withholding tax", "tax", "wht", "tax withheld"],
    "currency": ["ccy", "curr"],
    "quantity": ["qty", "shares", "units", "holding"],
    "per_share": ["dividend per share", "dps", "rate per share", "per share"],
}


def parse_dividends(file: FileLike) -> pd.DataFrame:
    """Parse a historical-dividends Excel export into a normalized DataFrame."""
    raw = tadawul.read_raw(file)
    if tadawul.is_tadawul_dividends(raw):
        df = tadawul.parse_tadawul_dividends(raw)
        return _ensure_canonical(df)

    if hasattr(file, "seek"):
        file.seek(0)
    df = load_excel_with_header(file, DIVIDEND_SYNONYMS)
    df = map_columns(df, DIVIDEND_SYNONYMS)

    numeric_cols = [
        "gross_amount", "net_amount", "tax_withheld", "quantity", "per_share",
    ]
    df = coerce_numeric_columns(df, numeric_cols)
    df = coerce_date_columns(df, ["pay_date", "ex_date"])

    if "net_amount" not in df.columns or df["net_amount"].isna().all():
        if "gross_amount" in df.columns:
            tax = df.get("tax_withheld", 0)
            df["net_amount"] = df["gross_amount"].fillna(0) - (
                tax.fillna(0) if hasattr(tax, "fillna") else 0
            )

    if "symbol" in df.columns:
        df = df[df["symbol"].notna()]
    if "pay_date" in df.columns:
        df = df[df["pay_date"].notna()]

    return _ensure_canonical(df)


def _ensure_canonical(df: pd.DataFrame) -> pd.DataFrame:
    canonical = [
        "symbol", "name", "name_ar", "english_name", "pay_date", "ex_date",
        "gross_amount", "net_amount", "tax_withheld", "currency",
        "quantity", "per_share",
    ]
    for col in canonical:
        if col not in df.columns:
            df[col] = pd.NA
    return df[canonical].reset_index(drop=True)
