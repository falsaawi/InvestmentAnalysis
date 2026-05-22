"""Tests for the Tadawul (Saudi broker) position-based parsers."""
from __future__ import annotations

import pandas as pd

from parsers import tadawul


def _empty(rows: int, cols: int = 40) -> pd.DataFrame:
    return pd.DataFrame([[None] * cols for _ in range(rows)])


def test_tadawul_equities_extracts_positions():
    raw = _empty(20)
    # Mimic the broker layout: header at row 15, data on rows 17, 24
    raw.iat[15, 2] = "القيمة السوقية"
    raw.iat[15, 10] = "نسبة الملكية"
    raw.iat[15, 11] = "سعر الإغلاق"
    raw.iat[15, 14] = "عدد الأسهم"
    raw.iat[15, 16] = "اسم الشركة"
    raw.iat[15, 19] = "رمز الشركة"
    raw.iat[15, 21] = "اسم القطاع"

    raw.iat[17, 4] = "640,359.00"
    raw.iat[17, 11] = "66.60"
    raw.iat[17, 14] = "9,615"
    raw.iat[17, 16] = "الراجحي"
    raw.iat[17, 19] = "1120"
    raw.iat[17, 21] = "البنوك"

    assert tadawul.is_tadawul_equities(raw)
    df = tadawul.parse_tadawul_equities(raw)
    assert len(df) == 1
    row = df.iloc[0]
    assert row["symbol"] == "1120"
    assert row["name_ar"] == "الراجحي"
    assert row["english_name"] == "Al Rajhi Bank"
    assert row["name"] == "Al Rajhi Bank"  # display prefers English
    assert row["sector_ar"] == "البنوك"
    assert row["sector"] == "Banks"
    assert row["quantity"] == 9615
    assert row["market_price"] == 66.6
    assert row["market_value"] == 640359.0
    assert row["currency"] == "SAR"


def test_tadawul_bonds_extracts_maturity_from_name():
    raw = _empty(20)
    raw.iat[15, 7] = "القيمة الاسمية"
    raw.iat[15, 13] = "الوحدات الحالية"
    raw.iat[15, 15] = "اسم الإصدار"
    raw.iat[15, 18] = "رمز الإصدار"

    raw.iat[17, 7] = "25,000.00"
    raw.iat[17, 13] = "25,000"
    raw.iat[17, 15] = "صكوك سينومي سنترز 2031/11"
    raw.iat[17, 18] = "5023"

    assert tadawul.is_tadawul_bonds(raw)
    df = tadawul.parse_tadawul_bonds(raw)
    assert len(df) == 1
    row = df.iloc[0]
    assert row["symbol"] == "5023"
    assert row["name_ar"] == "صكوك سينومي سنترز 2031/11"
    assert "Cenomi Centers" in row["english_name"]
    assert row["quantity"] == 25000
    assert row["market_value"] == 25000.0
    assert row["maturity_date"].year == 2031
    assert row["maturity_date"].month == 11


def test_tadawul_dividends_extracts_dividend_events():
    raw = _empty(50)
    raw.iat[12, 2] = "القيمة الإجمالية"
    raw.iat[12, 12] = "قيمة الربح للسهم"
    raw.iat[12, 17] = "تاريخ التوزيع"
    raw.iat[12, 32] = "نوع الاستحقاق"
    raw.iat[12, 37] = "شركة"

    raw.iat[13, 2] = "21,218.45"
    raw.iat[13, 12] = "0.55"
    raw.iat[13, 14] = "38,579"
    raw.iat[13, 17] = "20/05/2026"
    raw.iat[13, 20] = "30/04/2026"
    raw.iat[13, 32] = "أرباح"
    raw.iat[13, 37] = "اس تي سي"

    # A non-dividend type row should be ignored
    raw.iat[20, 32] = "البنك"
    raw.iat[20, 2] = "999.00"

    assert tadawul.is_tadawul_dividends(raw)
    df = tadawul.parse_tadawul_dividends(raw)
    assert len(df) == 1
    row = df.iloc[0]
    # 'اس تي سي' is in the translation map, so symbol becomes the ticker code.
    assert row["symbol"] == "7010"
    assert row["name_ar"] == "اس تي سي"
    assert row["english_name"] == "STC (Saudi Telecom)"
    assert row["gross_amount"] == 21218.45
    assert row["net_amount"] == 21218.45
    assert row["per_share"] == 0.55
    assert row["quantity"] == 38579
    assert row["pay_date"].year == 2026 and row["pay_date"].month == 5 and row["pay_date"].day == 20
    assert row["ex_date"].year == 2026 and row["ex_date"].month == 4 and row["ex_date"].day == 30
    assert row["currency"] == "SAR"


def test_format_detection_negatives():
    # An empty/non-Arabic file shouldn't be detected as Tadawul.
    raw = _empty(20)
    raw.iat[0, 0] = "Symbol"
    raw.iat[0, 1] = "Quantity"
    assert not tadawul.is_tadawul_equities(raw)
    assert not tadawul.is_tadawul_bonds(raw)
    assert not tadawul.is_tadawul_dividends(raw)
