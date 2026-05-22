from datetime import date, timedelta

import pandas as pd

from advisor.rules import evaluate
from analytics.bonds import summarize_bonds
from analytics.income import summarize_income
from analytics.portfolio import asset_class_mix, summarize_equities
from analytics.risk import compute_risk


def _eq_df():
    return pd.DataFrame(
        [
            {"symbol": "AAPL", "name": "Apple", "quantity": 100, "avg_cost": 120,
             "market_price": 180, "market_value": 18000, "cost_basis": 12000,
             "currency": "USD", "sector": "Technology", "country": "US",
             "unrealized_pnl": 6000, "unrealized_pnl_pct": 50},
            {"symbol": "MSFT", "name": "Microsoft", "quantity": 50, "avg_cost": 200,
             "market_price": 320, "market_value": 16000, "cost_basis": 10000,
             "currency": "USD", "sector": "Technology", "country": "US",
             "unrealized_pnl": 6000, "unrealized_pnl_pct": 60},
            {"symbol": "JNJ", "name": "J&J", "quantity": 30, "avg_cost": 150,
             "market_price": 160, "market_value": 4800, "cost_basis": 4500,
             "currency": "USD", "sector": "Healthcare", "country": "US",
             "unrealized_pnl": 300, "unrealized_pnl_pct": 6.67},
        ]
    )


def test_summarize_equities():
    s = summarize_equities(_eq_df())
    assert s.total_market_value == 18000 + 16000 + 4800
    assert s.n_positions == 3
    assert s.weights.iloc[0]["symbol"] == "AAPL"
    assert 0 < s.hhi < 1


def test_summarize_bonds():
    today = pd.Timestamp.today()
    bonds = pd.DataFrame(
        [
            {"symbol": "B1", "name": "B1", "issuer": "US Treasury", "quantity": 10000,
             "coupon_rate": 2.5, "maturity_date": today + pd.Timedelta(days=400),
             "market_price": 99, "market_value": 9900, "cost_basis": 10000,
             "currency": "USD", "rating": "AAA"},
            {"symbol": "B2", "name": "B2", "issuer": "Apple Inc", "quantity": 5000,
             "coupon_rate": 4.0, "maturity_date": today + pd.Timedelta(days=2000),
             "market_price": 101, "market_value": 5050, "cost_basis": 5000,
             "currency": "USD", "rating": "AA"},
        ]
    )
    s = summarize_bonds(bonds)
    assert s.total_market_value == 9900 + 5050
    assert s.n_positions == 2
    assert s.annual_coupon_income == (10000 * 2.5 / 100) + (5000 * 4.0 / 100)
    assert not s.maturity_ladder.empty


def test_summarize_income_growth_and_yield():
    today = date.today()
    rows = []
    for i in range(4):
        rows.append({"symbol": "AAPL", "pay_date": today - timedelta(days=30 * (i + 1)),
                     "net_amount": 25.0, "currency": "USD"})
    for i in range(4):
        rows.append({"symbol": "AAPL", "pay_date": today - timedelta(days=400 + 30 * i),
                     "net_amount": 20.0, "currency": "USD"})
    dv = pd.DataFrame(rows)
    s = summarize_income(dv, current_symbols={"AAPL"}, current_market_value=10000, current_cost_basis=8000)
    assert s.ttm == 100.0
    assert s.prior_12m == 80.0
    assert s.growth_pct == 25.0
    assert s.dividend_yield_pct == 1.0
    assert s.yield_on_cost_pct == 1.25


def test_asset_class_mix():
    eq = _eq_df()
    bd = pd.DataFrame([{"symbol": "B1", "market_value": 10000}])
    mix = asset_class_mix(eq, bd)
    assert set(mix["asset_class"]) == {"Equities", "Bonds"}
    assert abs(mix["weight_pct"].sum() - 100) < 1e-6


def test_compute_risk_flags_concentration():
    eq = _eq_df()
    r = compute_risk(eq, pd.DataFrame())
    assert r.single_name_max_symbol == "AAPL"
    assert r.sector_max_name == "Technology"
    assert r.currency_max_name == "USD"


def test_rules_flag_high_concentration():
    eq = pd.DataFrame(
        [
            {"symbol": "AAPL", "name": "Apple", "market_value": 80000, "cost_basis": 50000,
             "currency": "USD", "sector": "Tech", "country": "US"},
            {"symbol": "MSFT", "name": "MS",    "market_value": 20000, "cost_basis": 15000,
             "currency": "USD", "sector": "Tech", "country": "US"},
        ]
    )
    portfolio = summarize_equities(eq)
    bonds_s = summarize_bonds(pd.DataFrame())
    income = summarize_income(pd.DataFrame())
    risk = compute_risk(eq, pd.DataFrame())
    findings = evaluate(portfolio, income, bonds_s, risk)
    assert any(f.severity == "high" and "Concentration" in f.area for f in findings)
