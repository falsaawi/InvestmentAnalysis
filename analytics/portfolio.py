from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

import pandas as pd


@dataclass
class PortfolioSummary:
    total_market_value: float = 0.0
    total_cost_basis: float = 0.0
    unrealized_pnl: float = 0.0
    unrealized_pnl_pct: float = 0.0
    has_cost_basis: bool = False
    n_positions: int = 0
    top_positions: List[Dict] = field(default_factory=list)
    weights: pd.DataFrame = field(default_factory=pd.DataFrame)
    by_sector: pd.DataFrame = field(default_factory=pd.DataFrame)
    by_country: pd.DataFrame = field(default_factory=pd.DataFrame)
    by_currency: pd.DataFrame = field(default_factory=pd.DataFrame)
    hhi: float = 0.0


def _sum(series: pd.Series) -> float:
    return float(pd.to_numeric(series, errors="coerce").fillna(0).sum())


def _group_sum(df: pd.DataFrame, by: str, value_col: str) -> pd.DataFrame:
    if df.empty or by not in df.columns or df[by].isna().all():
        return pd.DataFrame(columns=[by, value_col, "weight_pct"])
    g = (
        df.assign(**{by: df[by].fillna("Unknown")})
        .groupby(by, dropna=False)[value_col]
        .sum()
        .reset_index()
        .sort_values(value_col, ascending=False)
    )
    total = g[value_col].sum()
    g["weight_pct"] = (g[value_col] / total * 100) if total else 0
    return g


def herfindahl(weights: pd.Series) -> float:
    """HHI on weights expressed as fractions (0..1). Returns 0..1."""
    w = pd.to_numeric(weights, errors="coerce").dropna()
    if w.empty:
        return 0.0
    total = w.sum()
    if total <= 0:
        return 0.0
    fracs = w / total
    return float((fracs ** 2).sum())


def summarize_equities(equities: pd.DataFrame, top_n: int = 10) -> PortfolioSummary:
    s = PortfolioSummary()
    if equities is None or equities.empty:
        return s

    df = equities.copy()
    df["market_value"] = pd.to_numeric(df["market_value"], errors="coerce")
    df["cost_basis"] = pd.to_numeric(df["cost_basis"], errors="coerce")

    s.total_market_value = _sum(df["market_value"])
    s.has_cost_basis = bool(df["cost_basis"].notna().any())
    s.total_cost_basis = _sum(df["cost_basis"]) if s.has_cost_basis else 0.0
    if s.has_cost_basis and s.total_cost_basis:
        s.unrealized_pnl = s.total_market_value - s.total_cost_basis
        s.unrealized_pnl_pct = s.unrealized_pnl / s.total_cost_basis * 100
    else:
        s.unrealized_pnl = 0.0
        s.unrealized_pnl_pct = 0.0
    s.n_positions = int(df["symbol"].notna().sum())

    if s.total_market_value:
        weights = df[["symbol", "name", "market_value"]].copy()
        weights["weight_pct"] = weights["market_value"] / s.total_market_value * 100
        weights = weights.sort_values("market_value", ascending=False)
        s.weights = weights.reset_index(drop=True)
        s.top_positions = weights.head(top_n).to_dict(orient="records")
        s.hhi = herfindahl(weights["market_value"])

    s.by_sector = _group_sum(df, "sector", "market_value")
    s.by_country = _group_sum(df, "country", "market_value")
    s.by_currency = _group_sum(df, "currency", "market_value")
    return s


def asset_class_mix(
    equities: pd.DataFrame, bonds: Optional[pd.DataFrame]
) -> pd.DataFrame:
    rows = []
    eq_mv = _sum(equities["market_value"]) if equities is not None and not equities.empty else 0.0
    bo_mv = _sum(bonds["market_value"]) if bonds is not None and not bonds.empty else 0.0
    total = eq_mv + bo_mv
    if total <= 0:
        return pd.DataFrame(columns=["asset_class", "market_value", "weight_pct"])
    rows.append({"asset_class": "Equities", "market_value": eq_mv, "weight_pct": eq_mv / total * 100})
    rows.append({"asset_class": "Bonds", "market_value": bo_mv, "weight_pct": bo_mv / total * 100})
    return pd.DataFrame(rows)
