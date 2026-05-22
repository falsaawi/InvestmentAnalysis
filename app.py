"""Investment Analysis Streamlit app.

Run with: streamlit run app.py
"""
from __future__ import annotations

import io
import traceback

import pandas as pd
import streamlit as st

from advisor import llm as advisor_llm
from advisor.rules import evaluate, findings_to_dicts
from analytics.bonds import summarize_bonds
from analytics.income import summarize_income
from analytics.portfolio import asset_class_mix, summarize_equities
from analytics.risk import compute_risk
from parsers import parse_bonds, parse_dividends, parse_equities
from report import render
from report.pdf_export import build_pdf


st.set_page_config(page_title="Investment Analysis", layout="wide")
st.title("Investment Analysis")
st.caption(
    "Upload your three broker Excel files. All processing happens in this session — "
    "files are not stored on disk unless you enable AI advisor (which sends a summary to Claude)."
)


def _safe_parse(name, parser, file):
    try:
        return parser(file), None
    except Exception as exc:
        return None, f"{name}: {exc}\n\n{traceback.format_exc()}"


with st.sidebar:
    st.header("Upload files")
    eq_file = st.file_uploader("Equities (InvSecuritiesDetailsEquities.xlsx)", type=["xlsx", "xls"])
    bd_file = st.file_uploader("Bonds (InvSecuritiesDetailsBonds.xlsx)", type=["xlsx", "xls"])
    dv_file = st.file_uploader("Dividends (InvestorDividends.xlsx)", type=["xlsx", "xls"])
    st.divider()
    st.subheader("AI advisor")
    if advisor_llm.is_available():
        st.success("ANTHROPIC_API_KEY detected.")
    else:
        st.info("Set ANTHROPIC_API_KEY in your env or .streamlit/secrets.toml to enable AI narrative.")
    use_llm = st.checkbox("Generate AI narrative", value=False, disabled=not advisor_llm.is_available())


if not any([eq_file, bd_file, dv_file]):
    st.info("Upload at least one file from the sidebar to begin.")
    st.stop()


eq_df, eq_err = _safe_parse("Equities", parse_equities, eq_file) if eq_file else (pd.DataFrame(), None)
bd_df, bd_err = _safe_parse("Bonds", parse_bonds, bd_file) if bd_file else (pd.DataFrame(), None)
dv_df, dv_err = _safe_parse("Dividends", parse_dividends, dv_file) if dv_file else (pd.DataFrame(), None)

for err in (eq_err, bd_err, dv_err):
    if err:
        st.error(err)


portfolio = summarize_equities(eq_df if eq_df is not None else pd.DataFrame())
bonds_sum = summarize_bonds(bd_df if bd_df is not None else pd.DataFrame())
if eq_df is not None and not eq_df.empty:
    current_symbols = set(eq_df["symbol"].dropna().astype(str).tolist())
    if "name_ar" in eq_df.columns:
        current_symbols |= set(eq_df["name_ar"].dropna().astype(str).tolist())
else:
    current_symbols = set()
income = summarize_income(
    dv_df if dv_df is not None else pd.DataFrame(),
    current_symbols=current_symbols,
    current_market_value=portfolio.total_market_value,
    current_cost_basis=portfolio.total_cost_basis,
)
risk = compute_risk(
    eq_df if eq_df is not None else pd.DataFrame(),
    bd_df if bd_df is not None else pd.DataFrame(),
)
findings = evaluate(portfolio, income, bonds_sum, risk)


tab_overview, tab_eq, tab_bd, tab_dv, tab_adv, tab_export = st.tabs(
    ["Overview", "Equities", "Bonds", "Dividends", "Advisor", "Export"]
)

with tab_overview:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Equity market value", f"{portfolio.total_market_value:,.0f}")
    if portfolio.has_cost_basis:
        c2.metric(
            "Unrealized P&L",
            f"{portfolio.unrealized_pnl:,.0f}",
            f"{portfolio.unrealized_pnl_pct:.2f}%",
        )
    else:
        c2.metric("Unrealized P&L", "n/a", "cost basis not in file")
    c3.metric("Bond market value", f"{bonds_sum.total_market_value:,.0f}")
    c4.metric("TTM dividends", f"{income.ttm:,.0f}", f"{income.dividend_yield_pct:.2f}% yield")

    st.subheader("Asset allocation")
    mix = asset_class_mix(eq_df, bd_df)
    col1, col2 = st.columns(2)
    with col1:
        st.plotly_chart(
            render.allocation_pie(mix, "asset_class", "market_value", "Equities vs Bonds"),
            use_container_width=True,
        )
    with col2:
        st.plotly_chart(
            render.top_holdings_bar(portfolio.weights, top_n=10),
            use_container_width=True,
        )

with tab_eq:
    if eq_df is None or eq_df.empty:
        st.info("Upload the equities file to see this tab.")
    else:
        st.subheader("Holdings")
        display_cols = [
            c for c in [
                "symbol", "name", "quantity", "market_price", "market_value",
                "currency", "sector", "country",
            ] if c in eq_df.columns
        ]
        st.dataframe(eq_df[display_cols], use_container_width=True)
        c1, c2 = st.columns(2)
        with c1:
            st.plotly_chart(
                render.allocation_pie(portfolio.by_sector, "sector", "market_value", "By sector"),
                use_container_width=True,
            )
        with c2:
            st.plotly_chart(
                render.allocation_pie(portfolio.by_country, "country", "market_value", "By country"),
                use_container_width=True,
            )
        st.plotly_chart(
            render.allocation_pie(portfolio.by_currency, "currency", "market_value", "By currency"),
            use_container_width=True,
        )

with tab_bd:
    if bd_df is None or bd_df.empty:
        st.info("Upload the bonds file to see this tab.")
    else:
        st.subheader("Holdings")
        display_cols = [
            c for c in [
                "symbol", "name", "issuer", "quantity", "coupon_rate",
                "maturity_date", "market_value", "currency", "rating",
            ] if c in bd_df.columns
        ]
        st.dataframe(bd_df[display_cols], use_container_width=True)
        c1, c2, c3 = st.columns(3)
        c1.metric("Annual coupon income", f"{bonds_sum.annual_coupon_income:,.0f}")
        c2.metric("Weighted-avg coupon", f"{bonds_sum.weighted_avg_coupon:.2f}%")
        c3.metric("# Positions", bonds_sum.n_positions)
        st.plotly_chart(render.maturity_ladder(bonds_sum.maturity_ladder), use_container_width=True)
        if not bonds_sum.by_issuer.empty:
            st.subheader("By issuer")
            st.dataframe(bonds_sum.by_issuer, use_container_width=True)

with tab_dv:
    if dv_df is None or dv_df.empty:
        st.info("Upload the dividends file to see this tab.")
    else:
        c1, c2, c3 = st.columns(3)
        c1.metric("TTM income", f"{income.ttm:,.0f}", f"{income.growth_pct:.1f}% YoY")
        c2.metric("Yield on cost", f"{income.yield_on_cost_pct:.2f}%")
        c3.metric("Lifetime", f"{income.total_lifetime:,.0f}")
        st.plotly_chart(render.dividend_by_year(income.by_year), use_container_width=True)
        st.plotly_chart(render.dividend_by_month(income.by_month), use_container_width=True)
        st.subheader("By symbol (top 25)")
        st.dataframe(income.by_symbol.head(25), use_container_width=True)
        if current_symbols:
            st.subheader("Current vs sold holdings (TTM)")
            st.write(
                pd.DataFrame(
                    [
                        {"source": "Current holdings", "amount": income.current_holdings_ttm},
                        {"source": "Sold / former holdings", "amount": income.sold_holdings_ttm},
                    ]
                )
            )

with tab_adv:
    st.subheader("Rule-based findings")
    for f in findings:
        with st.expander(f"[{f.severity.upper()}] {f.area}: {f.title}", expanded=f.severity == "high"):
            st.write(f.message)
            st.markdown(f"**Action:** {f.suggested_action}")

    narrative = None
    if use_llm:
        with st.spinner("Asking Claude for narrative advice…"):
            summary_payload = {
                "portfolio": {
                    "total_market_value": portfolio.total_market_value,
                    "total_cost_basis": portfolio.total_cost_basis,
                    "unrealized_pnl": portfolio.unrealized_pnl,
                    "unrealized_pnl_pct": portfolio.unrealized_pnl_pct,
                    "n_positions": portfolio.n_positions,
                    "hhi": portfolio.hhi,
                    "top_positions": portfolio.top_positions,
                    "by_sector": portfolio.by_sector.to_dict(orient="records"),
                    "by_currency": portfolio.by_currency.to_dict(orient="records"),
                },
                "income": {
                    "ttm": income.ttm,
                    "prior_12m": income.prior_12m,
                    "growth_pct": income.growth_pct,
                    "dividend_yield_pct": income.dividend_yield_pct,
                    "yield_on_cost_pct": income.yield_on_cost_pct,
                    "current_holdings_ttm": income.current_holdings_ttm,
                    "sold_holdings_ttm": income.sold_holdings_ttm,
                },
                "bonds": {
                    "total_market_value": bonds_sum.total_market_value,
                    "weighted_avg_coupon": bonds_sum.weighted_avg_coupon,
                    "annual_coupon_income": bonds_sum.annual_coupon_income,
                    "ladder": bonds_sum.maturity_ladder.to_dict(orient="records"),
                },
                "risk": {
                    "single_name_max_symbol": risk.single_name_max_symbol,
                    "single_name_max_pct": risk.single_name_max_pct,
                    "sector_max_name": risk.sector_max_name,
                    "sector_max_pct": risk.sector_max_pct,
                    "currency_max_name": risk.currency_max_name,
                    "currency_max_pct": risk.currency_max_pct,
                    "equity_vs_bond_pct": risk.equity_vs_bond_pct,
                },
                "findings": findings_to_dicts(findings),
            }
            try:
                narrative = advisor_llm.generate_narrative(summary_payload)
            except Exception as exc:
                st.error(f"LLM call failed: {exc}")

        if narrative:
            st.subheader("AI advisor narrative")
            st.markdown(narrative)

with tab_export:
    st.write("Download a PDF report of the analysis.")
    pdf_bytes = build_pdf(portfolio, income, bonds_sum, risk, findings, llm_narrative=None)
    st.download_button(
        "Download report.pdf",
        data=pdf_bytes,
        file_name="investment_report.pdf",
        mime="application/pdf",
    )
