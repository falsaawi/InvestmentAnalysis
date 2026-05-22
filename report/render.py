from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


def allocation_pie(df: pd.DataFrame, names_col: str, values_col: str, title: str) -> go.Figure:
    if df is None or df.empty:
        return go.Figure().update_layout(title=f"{title} (no data)")
    fig = px.pie(df, names=names_col, values=values_col, title=title, hole=0.35)
    fig.update_traces(textposition="inside", textinfo="percent+label")
    return fig


def top_holdings_bar(df: pd.DataFrame, top_n: int = 10) -> go.Figure:
    if df is None or df.empty:
        return go.Figure().update_layout(title="Top holdings (no data)")
    top = df.head(top_n).copy()
    label = top["symbol"].fillna(top.get("name", "")).astype(str)
    fig = px.bar(
        top,
        x=label,
        y="weight_pct",
        title=f"Top {top_n} positions by weight (%)",
        labels={"x": "Symbol", "weight_pct": "Weight %"},
    )
    return fig


def dividend_by_year(by_year: pd.DataFrame) -> go.Figure:
    if by_year is None or by_year.empty:
        return go.Figure().update_layout(title="Dividends by year (no data)")
    fig = px.bar(by_year, x="year", y="amount", title="Dividend income by year")
    return fig


def dividend_by_month(by_month: pd.DataFrame) -> go.Figure:
    if by_month is None or by_month.empty:
        return go.Figure().update_layout(title="Dividends by month (no data)")
    fig = px.area(by_month, x="month", y="amount", title="Dividend income over time")
    return fig


def maturity_ladder(ladder: pd.DataFrame) -> go.Figure:
    if ladder is None or ladder.empty:
        return go.Figure().update_layout(title="Maturity ladder (no data)")
    fig = px.bar(
        ladder,
        x="bucket",
        y="market_value",
        title="Bond maturity ladder",
        labels={"market_value": "Market value"},
    )
    return fig
