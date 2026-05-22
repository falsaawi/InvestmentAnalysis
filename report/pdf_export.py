from __future__ import annotations

from io import BytesIO
from typing import List

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from advisor.rules import Finding
from analytics.bonds import BondSummary
from analytics.income import IncomeSummary
from analytics.portfolio import PortfolioSummary
from analytics.risk import RiskMetrics


def _kv_table(rows: List[List[str]]) -> Table:
    t = Table(rows, colWidths=[6 * cm, 8 * cm])
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    return t


def build_pdf(
    portfolio: PortfolioSummary,
    income: IncomeSummary,
    bonds: BondSummary,
    risk: RiskMetrics,
    findings: List[Finding],
    llm_narrative: str | None = None,
) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, title="Investment Analysis Report")
    styles = getSampleStyleSheet()
    story = []

    story.append(Paragraph("Investment Analysis Report", styles["Title"]))
    story.append(Spacer(1, 0.4 * cm))

    story.append(Paragraph("Portfolio Overview", styles["Heading2"]))
    pnl_str = (
        f"{portfolio.unrealized_pnl:,.2f} ({portfolio.unrealized_pnl_pct:.2f}%)"
        if portfolio.has_cost_basis
        else "n/a (cost basis not in source file)"
    )
    cost_str = (
        f"{portfolio.total_cost_basis:,.2f}" if portfolio.has_cost_basis else "n/a"
    )
    story.append(
        _kv_table(
            [
                ["Total market value (equities)", f"{portfolio.total_market_value:,.2f}"],
                ["Total cost basis", cost_str],
                ["Unrealized P&L", pnl_str],
                ["Number of positions", str(portfolio.n_positions)],
                ["Concentration (HHI)", f"{portfolio.hhi:.3f}"],
            ]
        )
    )
    story.append(Spacer(1, 0.4 * cm))

    story.append(Paragraph("Income", styles["Heading2"]))
    story.append(
        _kv_table(
            [
                ["Trailing 12M dividends", f"{income.ttm:,.2f}"],
                ["Prior 12M dividends", f"{income.prior_12m:,.2f}"],
                ["YoY growth", f"{income.growth_pct:.2f}%"],
                ["Dividend yield", f"{income.dividend_yield_pct:.2f}%"],
                ["Yield on cost", f"{income.yield_on_cost_pct:.2f}%"],
                ["Lifetime dividends", f"{income.total_lifetime:,.2f}"],
            ]
        )
    )
    story.append(Spacer(1, 0.4 * cm))

    if bonds.n_positions:
        story.append(Paragraph("Bonds", styles["Heading2"]))
        story.append(
            _kv_table(
                [
                    ["Total market value", f"{bonds.total_market_value:,.2f}"],
                    ["Positions", str(bonds.n_positions)],
                    ["Weighted-avg coupon", f"{bonds.weighted_avg_coupon:.2f}%"],
                    ["Annual coupon income", f"{bonds.annual_coupon_income:,.2f}"],
                ]
            )
        )
        story.append(Spacer(1, 0.4 * cm))

    story.append(Paragraph("Risk", styles["Heading2"]))
    story.append(
        _kv_table(
            [
                ["Largest position", f"{risk.single_name_max_symbol} ({risk.single_name_max_pct:.1f}%)"],
                ["Largest sector", f"{risk.sector_max_name} ({risk.sector_max_pct:.1f}%)"],
                ["Largest currency", f"{risk.currency_max_name} ({risk.currency_max_pct:.1f}%)"],
                ["Equity / Bond mix", f"{risk.equity_vs_bond_pct.get('Equities', 0):.0f}% / {risk.equity_vs_bond_pct.get('Bonds', 0):.0f}%"],
            ]
        )
    )
    story.append(Spacer(1, 0.4 * cm))

    story.append(Paragraph("Findings & Recommendations", styles["Heading2"]))
    for f in findings:
        story.append(
            Paragraph(
                f"<b>[{f.severity.upper()}] {f.area}: {f.title}</b>",
                styles["BodyText"],
            )
        )
        story.append(Paragraph(f.message, styles["BodyText"]))
        story.append(Paragraph(f"<i>Action:</i> {f.suggested_action}", styles["BodyText"]))
        story.append(Spacer(1, 0.2 * cm))

    if llm_narrative:
        story.append(Spacer(1, 0.4 * cm))
        story.append(Paragraph("Advisor Narrative (AI-generated)", styles["Heading2"]))
        for line in llm_narrative.split("\n"):
            if line.strip():
                story.append(Paragraph(line, styles["BodyText"]))

    doc.build(story)
    return buf.getvalue()
