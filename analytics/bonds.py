from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

import pandas as pd


MATURITY_BUCKETS = [
    ("<1y", 0, 365),
    ("1-3y", 365, 365 * 3),
    ("3-5y", 365 * 3, 365 * 5),
    ("5-10y", 365 * 5, 365 * 10),
    ("10y+", 365 * 10, 10**6),
]


@dataclass
class BondSummary:
    total_market_value: float = 0.0
    total_cost_basis: float = 0.0
    n_positions: int = 0
    weighted_avg_coupon: float = 0.0
    annual_coupon_income: float = 0.0
    maturity_ladder: pd.DataFrame = field(default_factory=pd.DataFrame)
    by_issuer: pd.DataFrame = field(default_factory=pd.DataFrame)
    by_rating: pd.DataFrame = field(default_factory=pd.DataFrame)


def summarize_bonds(bonds: pd.DataFrame, as_of: date | None = None) -> BondSummary:
    s = BondSummary()
    if bonds is None or bonds.empty:
        return s

    df = bonds.copy()
    df["market_value"] = pd.to_numeric(df["market_value"], errors="coerce").fillna(0)
    df["cost_basis"] = pd.to_numeric(df["cost_basis"], errors="coerce").fillna(0)
    df["quantity"] = pd.to_numeric(df["quantity"], errors="coerce").fillna(0)
    df["coupon_rate"] = pd.to_numeric(df["coupon_rate"], errors="coerce").fillna(0)
    df["maturity_date"] = pd.to_datetime(df["maturity_date"], errors="coerce")

    s.total_market_value = float(df["market_value"].sum())
    s.total_cost_basis = float(df["cost_basis"].sum())
    s.n_positions = int(df["symbol"].notna().sum())

    if s.total_market_value:
        s.weighted_avg_coupon = float(
            (df["coupon_rate"] * df["market_value"]).sum() / s.total_market_value
        )

    s.annual_coupon_income = float((df["quantity"] * df["coupon_rate"] / 100).sum())

    as_of_ts = pd.Timestamp(as_of) if as_of else pd.Timestamp.today()
    df["_days_to_maturity"] = (df["maturity_date"] - as_of_ts).dt.days

    rows = []
    for label, lo, hi in MATURITY_BUCKETS:
        mask = (df["_days_to_maturity"] >= lo) & (df["_days_to_maturity"] < hi)
        rows.append(
            {
                "bucket": label,
                "market_value": float(df.loc[mask, "market_value"].sum()),
                "n_positions": int(mask.sum()),
            }
        )
    ladder = pd.DataFrame(rows)
    total = ladder["market_value"].sum()
    ladder["weight_pct"] = (ladder["market_value"] / total * 100) if total else 0
    s.maturity_ladder = ladder

    if "issuer" in df.columns and df["issuer"].notna().any():
        s.by_issuer = (
            df.assign(issuer=df["issuer"].fillna("Unknown"))
            .groupby("issuer")["market_value"]
            .sum()
            .reset_index()
            .sort_values("market_value", ascending=False)
        )
    if "rating" in df.columns and df["rating"].notna().any():
        s.by_rating = (
            df.assign(rating=df["rating"].fillna("NR"))
            .groupby("rating")["market_value"]
            .sum()
            .reset_index()
            .sort_values("market_value", ascending=False)
        )
    return s
