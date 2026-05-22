from datetime import date
from typing import Optional

from pydantic import BaseModel, Field


class Equity(BaseModel):
    symbol: str
    name: Optional[str] = None
    isin: Optional[str] = None
    quantity: float
    avg_cost: Optional[float] = None
    market_price: Optional[float] = None
    market_value: Optional[float] = None
    cost_basis: Optional[float] = None
    currency: Optional[str] = None
    sector: Optional[str] = None
    country: Optional[str] = None
    unrealized_pnl: Optional[float] = None
    unrealized_pnl_pct: Optional[float] = None


class Bond(BaseModel):
    symbol: str
    name: Optional[str] = None
    isin: Optional[str] = None
    issuer: Optional[str] = None
    quantity: float = Field(description="Face value or units held")
    coupon_rate: Optional[float] = None
    maturity_date: Optional[date] = None
    market_price: Optional[float] = None
    market_value: Optional[float] = None
    cost_basis: Optional[float] = None
    currency: Optional[str] = None
    rating: Optional[str] = None


class DividendEvent(BaseModel):
    symbol: str
    name: Optional[str] = None
    pay_date: date
    ex_date: Optional[date] = None
    gross_amount: Optional[float] = None
    net_amount: float
    tax_withheld: Optional[float] = None
    currency: Optional[str] = None
    quantity: Optional[float] = None
    per_share: Optional[float] = None
