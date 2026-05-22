"""Optional Claude API narrative layer.

Only used when ANTHROPIC_API_KEY is set. Uses prompt caching on the system
prompt so repeated runs are cheap.
"""
from __future__ import annotations

import json
import os
from typing import Optional


SYSTEM_PROMPT = """You are a careful, evidence-based personal financial advisor specializing in Saudi (Tadawul) and global equity portfolios. You will be given a JSON summary of an individual investor's portfolio: equity holdings, sukuk/bond holdings, dividend history, computed metrics, and rule-based findings. All amounts are in Saudi Riyal (SAR) unless stated otherwise.

Your job:
1. Produce a 1-paragraph executive summary in plain language. Lead with the portfolio's two or three most important characteristics (size, concentration, income trajectory).
2. List 4–7 concrete, prioritized recommendations. Each must reference a specific metric or holding from the data (e.g. "STC at 22% weight"). Order by severity/impact.
3. Note Tadawul-specific considerations where relevant: single-market/single-currency exposure (SAR), sector concentrations typical of the Saudi market (banks, petrochemicals, telecom), zakat implications on equity holdings, and the fact that sukuk usually pay profit rather than fixed coupons.
4. Flag data quality concerns (e.g. missing cost basis, unmapped names).
5. Be honest about uncertainty. Do NOT invent prices, ratings, or classifications that aren't in the data. Do NOT recommend specific buy/sell trades on individual securities — recommend allocation/risk adjustments only.
6. Avoid generic platitudes. Every sentence should be specific to this portfolio.

Format: markdown. Use these section headers exactly:
## Executive Summary
## Recommendations
## Tadawul / Market Context
## Data Quality Notes
## Caveats

End with this disclaimer verbatim: "This is automated analysis, not personalized investment advice. Consult a licensed financial advisor before acting."
"""


def is_available(api_key: Optional[str] = None) -> bool:
    return bool(api_key or os.environ.get("ANTHROPIC_API_KEY"))


def generate_narrative(
    summary: dict,
    model: str = "claude-opus-4-7",
    max_tokens: int = 2500,
    api_key: Optional[str] = None,
) -> Optional[str]:
    """Send the metrics summary to Claude and return markdown narrative.

    Returns None if the API key is missing or the SDK is unavailable.
    Raises whatever the anthropic SDK raises on API errors so the caller
    can surface a useful message.
    """
    key = api_key or os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        return None
    try:
        from anthropic import Anthropic
    except ImportError:
        return None

    client = Anthropic(api_key=key)
    user_message = (
        "Here is the portfolio summary as JSON. Analyze it and respond per the system instructions.\n\n"
        f"```json\n{json.dumps(summary, default=str, indent=2)}\n```"
    )

    resp = client.messages.create(
        model=model,
        max_tokens=max_tokens,
        system=[
            {
                "type": "text",
                "text": SYSTEM_PROMPT,
                "cache_control": {"type": "ephemeral"},
            }
        ],
        messages=[{"role": "user", "content": user_message}],
    )

    parts = []
    for block in resp.content:
        if getattr(block, "type", None) == "text":
            parts.append(block.text)
    return "\n".join(parts).strip()


def build_summary_payload(
    portfolio, income, bonds_sum, risk, findings, top_n: int = 15
) -> dict:
    """Build a compact JSON-serialisable summary for the LLM.

    Drops raw DataFrames, keeps the highest-signal metrics and a list of
    top holdings with English names where available.
    """
    def _records(df, cols, head=None):
        if df is None or len(df) == 0:
            return []
        df2 = df[[c for c in cols if c in df.columns]]
        if head:
            df2 = df2.head(head)
        return df2.to_dict(orient="records")

    return {
        "currency": "SAR (Saudi Riyal)",
        "market": "Tadawul (Saudi)",
        "portfolio": {
            "total_market_value_sar": round(portfolio.total_market_value, 2),
            "has_cost_basis": portfolio.has_cost_basis,
            "unrealized_pnl_sar": round(portfolio.unrealized_pnl, 2) if portfolio.has_cost_basis else None,
            "unrealized_pnl_pct": round(portfolio.unrealized_pnl_pct, 2) if portfolio.has_cost_basis else None,
            "n_positions": portfolio.n_positions,
            "hhi": round(portfolio.hhi, 4),
            "top_positions": _records(
                portfolio.weights,
                ["symbol", "name", "market_value", "weight_pct"],
                head=top_n,
            ),
            "by_sector": _records(portfolio.by_sector, ["sector", "market_value", "weight_pct"]),
            "by_currency": _records(portfolio.by_currency, ["currency", "market_value", "weight_pct"]),
            "by_country": _records(portfolio.by_country, ["country", "market_value", "weight_pct"]),
        },
        "income": {
            "ttm_sar": round(income.ttm, 2),
            "prior_12m_sar": round(income.prior_12m, 2),
            "growth_yoy_pct": round(income.growth_pct, 2),
            "dividend_yield_pct": round(income.dividend_yield_pct, 2),
            "yield_on_cost_pct": round(income.yield_on_cost_pct, 2),
            "lifetime_sar": round(income.total_lifetime, 2),
            "current_holdings_ttm_sar": round(income.current_holdings_ttm, 2),
            "sold_holdings_ttm_sar": round(income.sold_holdings_ttm, 2),
            "by_year": _records(income.by_year, ["year", "amount"]),
            "top_payers": _records(income.by_symbol, ["symbol", "amount"], head=top_n),
        },
        "bonds": {
            "total_market_value_sar": round(bonds_sum.total_market_value, 2),
            "n_positions": bonds_sum.n_positions,
            "weighted_avg_coupon_pct": round(bonds_sum.weighted_avg_coupon, 2),
            "annual_coupon_income_sar": round(bonds_sum.annual_coupon_income, 2),
            "maturity_ladder": _records(
                bonds_sum.maturity_ladder,
                ["bucket", "market_value", "n_positions", "weight_pct"],
            ),
        },
        "risk": {
            "single_name_max_symbol": risk.single_name_max_symbol,
            "single_name_max_pct": round(risk.single_name_max_pct, 2),
            "over_concentrated_positions": risk.over_concentrated_positions[:10],
            "sector_max_name": risk.sector_max_name,
            "sector_max_pct": round(risk.sector_max_pct, 2),
            "currency_max_name": risk.currency_max_name,
            "currency_max_pct": round(risk.currency_max_pct, 2),
            "country_max_name": risk.country_max_name,
            "country_max_pct": round(risk.country_max_pct, 2),
            "equity_vs_bond_pct": {k: round(v, 2) for k, v in risk.equity_vs_bond_pct.items()},
        },
        "rule_findings": [
            {
                "severity": f.severity,
                "area": f.area,
                "title": f.title,
                "message": f.message,
                "suggested_action": f.suggested_action,
            }
            for f in findings
        ],
    }
