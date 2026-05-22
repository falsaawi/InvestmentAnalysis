# Investment Analysis

A Streamlit app that ingests three broker Excel reports and produces a portfolio
dashboard, financial analysis, and rule-based recommendations — with an optional
AI advisor narrative powered by Claude.

## Inputs

Upload these three Excel files from your broker:

| File                                  | Contents                                                |
|---------------------------------------|---------------------------------------------------------|
| `InvSecuritiesDetailsEquities.xlsx`   | Current stock portfolio (holdings, prices, P&L)         |
| `InvSecuritiesDetailsBonds.xlsx`      | Current bond holdings (face value, coupon, maturity)    |
| `InvestorDividends.xlsx`              | Historical dividends across current and sold positions  |

The parsers auto-detect the header row and map common column-name synonyms
(Symbol/Ticker, Quantity/Shares, Price/Last Price, etc.) to a canonical schema.

## Features

- **Portfolio Overview** — KPIs, asset allocation, top holdings
- **Equities** — holdings table; sector / country / currency breakdowns
- **Bonds** — maturity ladder, coupon income, issuer/rating mix
- **Dividends** — TTM / YoY income, monthly trend, current-vs-sold split, yield, yield-on-cost
- **Advisor** — rule-based findings (concentration, sector tilt, FX risk, allocation, income trends); optional Claude-generated narrative
- **Export** — one-click PDF report

## Quickstart

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Optional — enable the AI advisor narrative:

```bash
export ANTHROPIC_API_KEY=sk-ant-...
streamlit run app.py
```

Or store the key in `.streamlit/secrets.toml`:

```toml
ANTHROPIC_API_KEY = "sk-ant-..."
```

## Tests

```bash
pytest tests/
```

## Privacy

Files are parsed in memory only; nothing is written to disk by default. When
the AI advisor is enabled, only a compact JSON summary of metrics (no
file contents) is sent to the Claude API.

## Disclaimer

This tool produces automated analysis, not personalized investment advice.
Consult a licensed financial advisor before making investment decisions.
