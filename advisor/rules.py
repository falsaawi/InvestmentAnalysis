from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import List

from analytics.bonds import BondSummary
from analytics.income import IncomeSummary
from analytics.portfolio import PortfolioSummary
from analytics.risk import RiskMetrics


SEVERITY_HIGH = "high"
SEVERITY_MEDIUM = "medium"
SEVERITY_LOW = "low"
SEVERITY_INFO = "info"


@dataclass
class Finding:
    severity: str
    area: str
    title: str
    message: str
    suggested_action: str


def evaluate(
    portfolio: PortfolioSummary,
    income: IncomeSummary,
    bonds: BondSummary,
    risk: RiskMetrics,
) -> List[Finding]:
    findings: List[Finding] = []

    if risk.single_name_max_pct >= 20:
        findings.append(Finding(
            SEVERITY_HIGH, "Concentration",
            f"Single-name concentration: {risk.single_name_max_symbol} = {risk.single_name_max_pct:.1f}%",
            f"{risk.single_name_max_symbol} represents over 20% of your equity portfolio. A single adverse event in this stock would materially damage your wealth.",
            "Consider trimming this position to ≤10% of equity allocation and redeploying into uncorrelated names or a broad-market ETF.",
        ))
    elif risk.single_name_max_pct >= 10:
        findings.append(Finding(
            SEVERITY_MEDIUM, "Concentration",
            f"Elevated single-name weight: {risk.single_name_max_symbol} = {risk.single_name_max_pct:.1f}%",
            "Above-average concentration in a single equity position.",
            "Monitor closely; trim on strength toward a <10% target weight.",
        ))

    over = [p for p in risk.over_concentrated_positions if p["weight_pct"] >= 10]
    if len(over) >= 3:
        findings.append(Finding(
            SEVERITY_MEDIUM, "Concentration",
            f"{len(over)} positions each exceed 10% of equity",
            "Portfolio is concentrated across a small number of names.",
            "Aim for at least 15–20 holdings or supplement with a diversified ETF.",
        ))

    if risk.hhi >= 0.20:
        findings.append(Finding(
            SEVERITY_MEDIUM, "Concentration",
            f"High Herfindahl index ({risk.hhi:.2f})",
            "Statistical concentration measure indicates the portfolio behaves like fewer than ~5 equally-weighted positions.",
            "Add positions or rebalance toward equal-weight to reduce idiosyncratic risk.",
        ))

    if risk.sector_max_pct >= 40 and risk.sector_max_name:
        findings.append(Finding(
            SEVERITY_MEDIUM, "Sector",
            f"Sector concentration: {risk.sector_max_name} = {risk.sector_max_pct:.1f}%",
            "Heavy tilt to one sector amplifies cyclical risk.",
            f"Cap any single sector at ~30%. Diversify away from {risk.sector_max_name} into under-represented sectors.",
        ))

    if risk.currency_max_pct >= 70 and risk.currency_max_name and risk.currency_max_name != "Unknown":
        findings.append(Finding(
            SEVERITY_LOW, "FX",
            f"FX concentration: {risk.currency_max_pct:.1f}% in {risk.currency_max_name}",
            "Most assets denominated in one currency.",
            "If your liabilities/spending are in a different currency, consider hedging or diversifying.",
        ))

    eq_pct = risk.equity_vs_bond_pct.get("Equities", 0)
    bo_pct = risk.equity_vs_bond_pct.get("Bonds", 0)
    if eq_pct and bo_pct == 0:
        findings.append(Finding(
            SEVERITY_LOW, "Asset Allocation",
            "No fixed-income allocation",
            "Portfolio is 100% equity. Drawdowns can exceed 40% in equity-only portfolios during recessions.",
            "Consider 10–30% in bonds for ballast, sized to your risk tolerance and horizon.",
        ))
    elif eq_pct >= 95:
        findings.append(Finding(
            SEVERITY_INFO, "Asset Allocation",
            f"Aggressive allocation: {eq_pct:.0f}% equity / {bo_pct:.0f}% bonds",
            "Suitable for long horizons and high risk tolerance.",
            "Reassess if your time horizon shortens or risk tolerance falls.",
        ))

    if income.ttm and portfolio.total_market_value:
        if income.dividend_yield_pct >= 5:
            findings.append(Finding(
                SEVERITY_INFO, "Income",
                f"Dividend yield: {income.dividend_yield_pct:.2f}%",
                "Above-average current yield. Confirm sustainability (payout ratio, free cash flow).",
                "Review the top dividend payers for payout-ratio risk and dividend coverage.",
            ))
        if income.growth_pct and income.growth_pct < -10:
            findings.append(Finding(
                SEVERITY_MEDIUM, "Income",
                f"Dividend income down {abs(income.growth_pct):.1f}% YoY",
                "Dividend cash flow has fallen materially versus the prior 12 months.",
                "Identify cuts or sold positions driving the drop; assess whether to replace lost income.",
            ))

    if bonds.n_positions > 0 and not bonds.maturity_ladder.empty:
        small_buckets = bonds.maturity_ladder[bonds.maturity_ladder["weight_pct"] < 5]
        if len(small_buckets) >= 2:
            gaps = ", ".join(small_buckets["bucket"].tolist())
            findings.append(Finding(
                SEVERITY_LOW, "Bonds",
                f"Gaps in maturity ladder: {gaps}",
                "Uneven distribution across maturity buckets concentrates reinvestment risk.",
                "Add bonds in the under-represented buckets to smooth reinvestment cash flows.",
            ))

    if portfolio.has_cost_basis and portfolio.unrealized_pnl_pct and portfolio.unrealized_pnl_pct < -10:
        findings.append(Finding(
            SEVERITY_INFO, "Performance",
            f"Equity portfolio down {abs(portfolio.unrealized_pnl_pct):.1f}% on cost",
            "Unrealized loss versus cost basis.",
            "Review losers individually: if thesis still intact, hold or add; if broken, consider tax-loss harvesting.",
        ))

    if not findings:
        findings.append(Finding(
            SEVERITY_INFO, "Overall",
            "No material rule-based flags",
            "Concentration, allocation, and income metrics fall within typical ranges.",
            "Continue monitoring; revisit after each broker statement.",
        ))

    return findings


def findings_to_dicts(findings: List[Finding]) -> List[dict]:
    return [asdict(f) for f in findings]
