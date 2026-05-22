from __future__ import annotations

from dataclasses import dataclass, field
from typing import List

import pandas as pd


@dataclass
class RiskMetrics:
    single_name_max_pct: float = 0.0
    single_name_max_symbol: str = ""
    over_concentrated_positions: List[dict] = field(default_factory=list)
    sector_max_pct: float = 0.0
    sector_max_name: str = ""
    currency_max_pct: float = 0.0
    currency_max_name: str = ""
    country_max_pct: float = 0.0
    country_max_name: str = ""
    equity_vs_bond_pct: dict = field(default_factory=dict)
    hhi: float = 0.0


def _max_share(df: pd.DataFrame, by: str, value: str) -> tuple[str, float]:
    if df is None or df.empty or by not in df.columns:
        return "", 0.0
    g = df.assign(**{by: df[by].fillna("Unknown")}).groupby(by)[value].sum()
    total = g.sum()
    if total <= 0:
        return "", 0.0
    pct = (g / total * 100).sort_values(ascending=False)
    return str(pct.index[0]), float(pct.iloc[0])


def compute_risk(
    equities: pd.DataFrame,
    bonds: pd.DataFrame,
    concentration_threshold_pct: float = 10.0,
) -> RiskMetrics:
    r = RiskMetrics()
    if equities is None or equities.empty:
        return r

    df = equities.copy()
    df["market_value"] = pd.to_numeric(df["market_value"], errors="coerce").fillna(0)
    total_eq = float(df["market_value"].sum())
    total_bo = float(
        pd.to_numeric(bonds["market_value"], errors="coerce").fillna(0).sum()
    ) if bonds is not None and not bonds.empty else 0.0

    if total_eq > 0:
        df = df.assign(weight_pct=df["market_value"] / total_eq * 100)
        top = df.sort_values("weight_pct", ascending=False).head(1)
        if not top.empty:
            r.single_name_max_symbol = str(top.iloc[0]["symbol"])
            r.single_name_max_pct = float(top.iloc[0]["weight_pct"])
        r.over_concentrated_positions = (
            df[df["weight_pct"] >= concentration_threshold_pct]
            [["symbol", "name", "market_value", "weight_pct"]]
            .sort_values("weight_pct", ascending=False)
            .to_dict(orient="records")
        )
        fracs = df["market_value"] / total_eq
        r.hhi = float((fracs ** 2).sum())

        r.sector_max_name, r.sector_max_pct = _max_share(df, "sector", "market_value")
        r.currency_max_name, r.currency_max_pct = _max_share(df, "currency", "market_value")
        r.country_max_name, r.country_max_pct = _max_share(df, "country", "market_value")

    total = total_eq + total_bo
    if total > 0:
        r.equity_vs_bond_pct = {
            "Equities": total_eq / total * 100,
            "Bonds": total_bo / total * 100,
        }
    return r
