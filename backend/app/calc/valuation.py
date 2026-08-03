"""Valuation: market value, base-currency translation, weights, P&L.
Pure functions — see docs/methodology.md "FX translation".
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal


class MissingFxRateError(ValueError):
    """Raised instead of assuming FX parity when a required rate is absent."""


@dataclass(frozen=True)
class PositionInput:
    instrument_id: str
    symbol: str
    quantity: Decimal
    price: Decimal | None
    price_currency: str | None
    purchase_price: Decimal | None
    quality_status: str


def convert_to_base_currency(
    amount: Decimal, from_currency: str, to_currency: str, fx_rates: dict[str, Decimal]
) -> Decimal:
    """`fx_rates` maps `"{from_currency}{to_currency}"` -> rate (units of
    to_currency per 1 unit of from_currency). Raises rather than assuming
    parity (rate=1) when the pair is missing and currencies differ.
    """
    if from_currency == to_currency:
        return amount
    key = f"{from_currency}{to_currency}"
    if key not in fx_rates:
        raise MissingFxRateError(f"No FX rate available for {from_currency}->{to_currency}")
    return amount * fx_rates[key]


def position_market_value(
    position: PositionInput, base_currency: str, fx_rates: dict[str, Decimal]
) -> Decimal | None:
    if position.price is None or position.price_currency is None:
        return None
    value_in_price_ccy = position.quantity * position.price
    return convert_to_base_currency(
        value_in_price_ccy, position.price_currency, base_currency, fx_rates
    )


def position_unrealised_pnl(
    position: PositionInput, base_currency: str, fx_rates: dict[str, Decimal]
) -> Decimal | None:
    if position.purchase_price is None or position.price is None or position.price_currency is None:
        return None
    market_value = position_market_value(position, base_currency, fx_rates)
    if market_value is None:
        return None
    cost_basis_in_price_ccy = position.quantity * position.purchase_price
    cost_basis = convert_to_base_currency(
        cost_basis_in_price_ccy, position.price_currency, base_currency, fx_rates
    )
    return market_value - cost_basis


def portfolio_nav(
    position_market_values: list[Decimal], cash_balances_base_ccy: list[Decimal]
) -> Decimal:
    return sum(position_market_values, Decimal("0")) + sum(cash_balances_base_ccy, Decimal("0"))


def position_weights(
    position_market_values: dict[str, Decimal], nav: Decimal
) -> dict[str, Decimal]:
    if nav == 0:
        return {k: Decimal("0") for k in position_market_values}
    return {k: v / nav for k, v in position_market_values.items()}


WEIGHT_SUM_TOLERANCE = Decimal("0.000001")


def weights_reconcile(weights: dict[str, Decimal], expected_total: Decimal = Decimal("1")) -> bool:
    total = sum(weights.values(), Decimal("0"))
    return abs(total - expected_total) <= WEIGHT_SUM_TOLERANCE
