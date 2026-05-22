"""Parsers for Saudi Tadawul broker reports (JasperReports Arabic XLS/XLSX).

These broker statements have a fixed column layout (with merged cells), Arabic
labels, DD/MM/YYYY dates, comma-separated thousands, and pages with repeated
headers/footers. We use position-based extraction rather than synonym mapping.

The three reports:
- InvSecuritiesDetailsEquities.xls   (current equity holdings)
- InvSecuritiesDetailsBonds.xls      (sukuk / bond holdings)
- InvestorDividends.xlsx             (dividend history)
"""
from __future__ import annotations

from typing import Optional, Union, Any
from io import BytesIO

import pandas as pd

from parsers.translations import (
    english_for_ar_name,
    english_for_ticker,
    english_sector,
)


FileLike = Union[str, bytes, BytesIO, Any]

# Recognisable Arabic markers used to detect the Tadawul format.
EQUITY_MARKER = "القيمة السوقية"     # "Market value"
BOND_MARKER = "القيمة الاسمية"       # "Face value"
DIV_TYPE_MARKER = "أرباح"            # "Dividends" (in entitlement-type column)
DIV_HEADER_MARKER = "قيمة الربح للسهم"  # "Dividend per share"


def read_raw(file: FileLike) -> pd.DataFrame:
    """Read the first sheet of an xls/xlsx with no header, auto-detecting engine."""
    name = getattr(file, "name", "")
    is_xls = isinstance(name, str) and name.lower().endswith(".xls")
    try:
        return pd.read_excel(
            file, sheet_name=0, header=None,
            engine="xlrd" if is_xls else "openpyxl",
        )
    except Exception:
        if hasattr(file, "seek"):
            file.seek(0)
        # Fallback: try the other engine
        return pd.read_excel(
            file, sheet_name=0, header=None,
            engine="openpyxl" if is_xls else "xlrd",
        )


def is_tadawul_equities(raw: pd.DataFrame) -> bool:
    return _contains(raw, EQUITY_MARKER, scan_rows=30) and _contains(
        raw, "رمز الشركة", scan_rows=30
    )


def is_tadawul_bonds(raw: pd.DataFrame) -> bool:
    return _contains(raw, BOND_MARKER, scan_rows=30) and _contains(
        raw, "رمز الإصدار", scan_rows=30
    )


def is_tadawul_dividends(raw: pd.DataFrame) -> bool:
    return _contains(raw, DIV_HEADER_MARKER, scan_rows=50)


def _contains(raw: pd.DataFrame, needle: str, scan_rows: int = 50) -> bool:
    rows = min(scan_rows, len(raw))
    for i in range(rows):
        for v in raw.iloc[i]:
            if isinstance(v, str) and needle in v:
                return True
    return False


def _to_number(value: Any) -> Optional[float]:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip().replace(",", "").replace("%", "")
    if not s or s in {"-", "n/a", "N/A"}:
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _to_date(value: Any):
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    if isinstance(value, pd.Timestamp):
        return value.date()
    try:
        return pd.to_datetime(value, dayfirst=True, errors="coerce").date()
    except Exception:
        return None


# --- Equities ---------------------------------------------------------------

# Column positions in the equities report (0-indexed).
EQ_COL_MARKET_VALUE = 4
EQ_COL_OWNERSHIP_PCT = 10
EQ_COL_MARKET_PRICE = 11
EQ_COL_QUANTITY = 14
EQ_COL_SHARES_ISSUED = 15
EQ_COL_NAME_AR = 16
EQ_COL_SYMBOL = 19
EQ_COL_SECTOR_AR = 21


def parse_tadawul_equities(raw: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for i in range(len(raw)):
        sym = raw.iat[i, EQ_COL_SYMBOL] if EQ_COL_SYMBOL < raw.shape[1] else None
        if pd.isna(sym):
            continue
        sym_s = str(sym).strip()
        if not sym_s or not sym_s.replace(".", "").isdigit():
            continue
        code = sym_s.zfill(4)
        name_ar = _safe_str(raw.iat[i, EQ_COL_NAME_AR])
        sector_ar = _safe_str(raw.iat[i, EQ_COL_SECTOR_AR])
        english = english_for_ticker(code)
        display = english or name_ar or code
        rows.append(
            {
                "symbol": code,
                "name": display,
                "name_ar": name_ar,
                "english_name": english,
                "isin": None,
                "quantity": _to_number(raw.iat[i, EQ_COL_QUANTITY]),
                "avg_cost": None,
                "market_price": _to_number(raw.iat[i, EQ_COL_MARKET_PRICE]),
                "market_value": _to_number(raw.iat[i, EQ_COL_MARKET_VALUE]),
                "cost_basis": None,
                "currency": "SAR",
                "sector": english_sector(sector_ar) or sector_ar,
                "sector_ar": sector_ar,
                "country": "Saudi Arabia",
                "unrealized_pnl": None,
                "unrealized_pnl_pct": None,
            }
        )
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df["market_value"] = df["market_value"].fillna(df["quantity"] * df["market_price"])
    return df.reset_index(drop=True)


def _safe_str(v):
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None
    return str(v).strip()


# --- Bonds ------------------------------------------------------------------

BD_COL_FACE_VALUE = 7
BD_COL_OWNERSHIP_PCT = 10
BD_COL_QUANTITY = 13
BD_COL_ISSUE_SIZE = 14
BD_COL_NAME_AR = 15
BD_COL_SYMBOL = 18
BD_COL_SECTOR_AR = 21


def parse_tadawul_bonds(raw: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for i in range(len(raw)):
        sym = raw.iat[i, BD_COL_SYMBOL] if BD_COL_SYMBOL < raw.shape[1] else None
        if pd.isna(sym):
            continue
        sym_s = str(sym).strip()
        if not sym_s or not sym_s.replace(".", "").isdigit():
            continue
        name_ar = _safe_str(raw.iat[i, BD_COL_NAME_AR])
        code = sym_s.zfill(4)
        english = _english_for_sukuk(name_ar)
        display = english or name_ar or code
        rows.append(
            {
                "symbol": code,
                "name": display,
                "name_ar": name_ar,
                "english_name": english,
                "isin": None,
                "issuer": display,
                "quantity": _to_number(raw.iat[i, BD_COL_QUANTITY]),
                "coupon_rate": None,
                "maturity_date": _extract_maturity_from_name(name_ar),
                "market_price": None,
                "market_value": _to_number(raw.iat[i, BD_COL_FACE_VALUE]),
                "cost_basis": None,
                "currency": "SAR",
                "rating": None,
            }
        )
    return pd.DataFrame(rows).reset_index(drop=True)


_SUKUK_KEYWORDS = {
    "صكوك": "Sukuk",
    "راية للتمويل": "Raya Finance",
    "بداية للتمويل": "Bidaya Finance",
    "سينومي سنترز": "Cenomi Centers",
    "السعودي الألماني الصحية": "Saudi German Health",
}


def _english_for_sukuk(name: Optional[str]) -> Optional[str]:
    if not name:
        return None
    parts = []
    used_keys = []
    for ar, en in _SUKUK_KEYWORDS.items():
        if ar in name:
            parts.append(en)
            used_keys.append(ar)
    if not parts:
        return None
    import re
    year_month = re.search(r"(20\d{2})/(1[0-2]|0?[1-9])(?!\d)", name)
    label = " — ".join(dict.fromkeys(parts))  # de-dup, preserve order
    if year_month:
        label += f" {year_month.group(1)}/{int(year_month.group(2)):02d}"
    return label


def _extract_maturity_from_name(name: Optional[str]):
    """Names sometimes embed maturity as YYYY/MM (e.g. 'صكوك ... 2031/11')."""
    if not name:
        return None
    import re
    m = re.search(r"(20\d{2})/(1[0-2]|0?[1-9])(?!\d)", name)
    if not m:
        return None
    year, month = int(m.group(1)), int(m.group(2))
    try:
        return pd.Timestamp(year=year, month=month, day=1).date()
    except Exception:
        return None


# --- Dividends --------------------------------------------------------------

DV_COL_TOTAL = 2
DV_COL_STATUS = 9
DV_COL_PER_SHARE = 12
DV_COL_QUANTITY = 14
DV_COL_PAY_DATE = 17
DV_COL_EX_DATE = 20
DV_COL_ANNOUNCE_DATE = 24
DV_COL_TYPE = 32
DV_COL_COMPANY_AR = 37


def parse_tadawul_dividends(raw: pd.DataFrame) -> pd.DataFrame:
    rows = []
    type_col = raw[DV_COL_TYPE] if DV_COL_TYPE < raw.shape[1] else pd.Series(dtype=object)
    mask = type_col.astype(str).str.strip() == DIV_TYPE_MARKER
    for i in raw.index[mask]:
        gross = _to_number(raw.iat[i, DV_COL_TOTAL])
        pay_date = _to_date(raw.iat[i, DV_COL_PAY_DATE])
        if pay_date is None:
            continue
        name_ar = _safe_str(raw.iat[i, DV_COL_COMPANY_AR])
        code, english = english_for_ar_name(name_ar)
        symbol = code or name_ar
        display = english or name_ar or code
        rows.append(
            {
                "symbol": symbol,
                "name": display,
                "name_ar": name_ar,
                "english_name": english,
                "pay_date": pay_date,
                "ex_date": _to_date(raw.iat[i, DV_COL_EX_DATE]),
                "gross_amount": gross,
                "net_amount": gross,
                "tax_withheld": None,
                "currency": "SAR",
                "quantity": _to_number(raw.iat[i, DV_COL_QUANTITY]),
                "per_share": _to_number(raw.iat[i, DV_COL_PER_SHARE]),
            }
        )
    return pd.DataFrame(rows).reset_index(drop=True)
