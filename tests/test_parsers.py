from io import BytesIO

import pandas as pd

from parsers import parse_bonds, parse_dividends, parse_equities


def _excel(rows: list[list], header_prefix: int = 0) -> BytesIO:
    """Build an in-memory xlsx where `header_prefix` blank rows precede the table."""
    buf = BytesIO()
    df = pd.DataFrame(rows[1:], columns=rows[0])
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        if header_prefix:
            pad = pd.DataFrame([[None] * len(rows[0])] * header_prefix)
            pad.to_excel(writer, index=False, header=False, sheet_name="Sheet1")
            df.to_excel(writer, index=False, sheet_name="Sheet1", startrow=header_prefix)
        else:
            df.to_excel(writer, index=False, sheet_name="Sheet1")
    buf.seek(0)
    return buf


def test_parse_equities_basic():
    file = _excel(
        [
            ["Symbol", "Name", "Quantity", "Avg Price", "Market Price", "Currency", "Sector"],
            ["AAPL", "Apple Inc", 100, 120.0, 180.0, "USD", "Technology"],
            ["MSFT", "Microsoft Corp", 50, 200.0, 320.0, "USD", "Technology"],
            ["JNJ",  "Johnson & Johnson", 30, 150.0, 160.0, "USD", "Healthcare"],
        ]
    )
    df = parse_equities(file)
    assert len(df) == 3
    assert set(["symbol", "quantity", "market_value", "cost_basis", "unrealized_pnl"]).issubset(df.columns)
    aapl = df[df["symbol"] == "AAPL"].iloc[0]
    assert aapl["market_value"] == 100 * 180.0
    assert aapl["cost_basis"] == 100 * 120.0
    assert aapl["unrealized_pnl"] == 100 * 180.0 - 100 * 120.0


def test_parse_equities_with_header_offset():
    file = _excel(
        [
            ["Ticker", "Description", "Shares", "Cost Price", "Last Price", "CCY"],
            ["VOO", "Vanguard S&P 500", 10, 350.0, 420.0, "USD"],
        ],
        header_prefix=3,
    )
    df = parse_equities(file)
    assert len(df) == 1
    assert df.iloc[0]["symbol"] == "VOO"
    assert df.iloc[0]["market_value"] == 10 * 420.0


def test_parse_bonds_basic():
    file = _excel(
        [
            ["ISIN", "Name", "Face Value", "Coupon", "Maturity", "Price", "Currency"],
            ["US912828YV60", "US Treasury 2.5", 10000, 2.5, "2030-08-15", 98.5, "USD"],
            ["DE0001102309", "Bund 1.0",          5000,  1.0, "2027-06-01", 99.0, "EUR"],
        ]
    )
    df = parse_bonds(file)
    assert len(df) == 2
    assert df.iloc[0]["coupon_rate"] == 2.5
    assert df.iloc[0]["market_value"] == 10000 * 98.5 / 100.0


def test_parse_dividends_basic():
    file = _excel(
        [
            ["Symbol", "Pay Date", "Net Dividend", "Currency"],
            ["AAPL", "2024-02-15", 25.0, "USD"],
            ["AAPL", "2024-05-15", 26.0, "USD"],
            ["MSFT", "2024-03-10", 30.0, "USD"],
            ["KO",   "2023-11-01", 12.0, "USD"],
        ]
    )
    df = parse_dividends(file)
    assert len(df) == 4
    assert df["net_amount"].sum() == 25.0 + 26.0 + 30.0 + 12.0


def test_parse_dividends_with_gross_and_tax():
    file = _excel(
        [
            ["Ticker", "Date", "Gross", "Withholding Tax", "Currency"],
            ["AAPL", "2024-02-15", 30.0, 5.0, "USD"],
        ]
    )
    df = parse_dividends(file)
    assert df.iloc[0]["net_amount"] == 25.0
