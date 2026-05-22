from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Optional

import pandas as pd


@dataclass
class IncomeSummary:
    total_lifetime: float = 0.0
    ttm: float = 0.0
    prior_12m: float = 0.0
    growth_pct: float = 0.0
    dividend_yield_pct: float = 0.0
    yield_on_cost_pct: float = 0.0
    by_year: pd.DataFrame = field(default_factory=pd.DataFrame)
    by_symbol: pd.DataFrame = field(default_factory=pd.DataFrame)
    by_month: pd.DataFrame = field(default_factory=pd.DataFrame)
    current_holdings_ttm: float = 0.0
    sold_holdings_ttm: float = 0.0


def _amount_col(df: pd.DataFrame) -> str:
    if "net_amount" in df.columns and df["net_amount"].notna().any():
        return "net_amount"
    return "gross_amount"


def summarize_income(
    dividends: pd.DataFrame,
    current_symbols: Optional[set] = None,
    current_market_value: float = 0.0,
    current_cost_basis: float = 0.0,
    as_of: Optional[date] = None,
) -> IncomeSummary:
    s = IncomeSummary()
    if dividends is None or dividends.empty:
        return s

    df = dividends.copy()
    amt = _amount_col(df)
    df[amt] = pd.to_numeric(df[amt], errors="coerce").fillna(0)
    df["pay_date"] = pd.to_datetime(df["pay_date"], errors="coerce")
    df = df.dropna(subset=["pay_date"])
    if df.empty:
        return s

    as_of_ts = pd.Timestamp(as_of) if as_of else df["pay_date"].max()
    ttm_start = as_of_ts - pd.Timedelta(days=365)
    prior_start = as_of_ts - pd.Timedelta(days=730)

    s.total_lifetime = float(df[amt].sum())
    s.ttm = float(df.loc[df["pay_date"] > ttm_start, amt].sum())
    s.prior_12m = float(
        df.loc[(df["pay_date"] > prior_start) & (df["pay_date"] <= ttm_start), amt].sum()
    )
    if s.prior_12m:
        s.growth_pct = (s.ttm - s.prior_12m) / s.prior_12m * 100

    if current_market_value:
        s.dividend_yield_pct = s.ttm / current_market_value * 100
    if current_cost_basis:
        s.yield_on_cost_pct = s.ttm / current_cost_basis * 100

    s.by_year = (
        df.assign(year=df["pay_date"].dt.year)
        .groupby("year")[amt]
        .sum()
        .reset_index()
        .rename(columns={amt: "amount"})
        .sort_values("year")
    )
    s.by_month = (
        df.assign(month=df["pay_date"].dt.to_period("M").dt.to_timestamp())
        .groupby("month")[amt]
        .sum()
        .reset_index()
        .rename(columns={amt: "amount"})
        .sort_values("month")
    )
    s.by_symbol = (
        df.groupby("symbol")[amt]
        .sum()
        .reset_index()
        .rename(columns={amt: "amount"})
        .sort_values("amount", ascending=False)
    )

    if current_symbols is not None:
        cur_mask = df["symbol"].isin(current_symbols) & (df["pay_date"] > ttm_start)
        sold_mask = ~df["symbol"].isin(current_symbols) & (df["pay_date"] > ttm_start)
        s.current_holdings_ttm = float(df.loc[cur_mask, amt].sum())
        s.sold_holdings_ttm = float(df.loc[sold_mask, amt].sum())

    return s
