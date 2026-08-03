from decimal import Decimal

import pytest

from app.calc.valuation import (
    MissingFxRateError,
    PositionInput,
    convert_to_base_currency,
    portfolio_nav,
    position_market_value,
    position_unrealised_pnl,
    position_weights,
    weights_reconcile,
)


def test_convert_to_base_currency_same_currency_is_noop():
    assert convert_to_base_currency(Decimal("100"), "USD", "USD", {}) == Decimal("100")


def test_convert_to_base_currency_applies_rate():
    result = convert_to_base_currency(Decimal("100"), "EUR", "USD", {"EURUSD": Decimal("1.10")})
    assert result == Decimal("110.00")


def test_convert_to_base_currency_missing_rate_raises_not_assumes_parity():
    with pytest.raises(MissingFxRateError):
        convert_to_base_currency(Decimal("100"), "EUR", "USD", {})


def test_position_market_value_none_when_price_missing():
    pos = PositionInput("id1", "AAPL", Decimal("10"), None, None, None, "stale")
    assert position_market_value(pos, "USD", {}) is None


def test_position_market_value_same_currency():
    pos = PositionInput(
        "id1", "AAPL", Decimal("10"), Decimal("150"), "USD", Decimal("100"), "valid"
    )
    assert position_market_value(pos, "USD", {}) == Decimal("1500")


def test_position_market_value_cross_currency():
    pos = PositionInput("id1", "SAP", Decimal("10"), Decimal("100"), "EUR", Decimal("90"), "valid")
    value = position_market_value(pos, "USD", {"EURUSD": Decimal("1.10")})
    assert value == Decimal("1100.00")


def test_position_unrealised_pnl_known_case():
    pos = PositionInput(
        "id1", "AAPL", Decimal("10"), Decimal("150"), "USD", Decimal("100"), "valid"
    )
    pnl = position_unrealised_pnl(pos, "USD", {})
    assert pnl == Decimal("500")  # (150-100)*10


def test_portfolio_nav_sums_positions_and_cash():
    nav = portfolio_nav([Decimal("1000"), Decimal("2000")], [Decimal("500")])
    assert nav == Decimal("3500")


def test_position_weights_sum_to_one():
    values = {"A": Decimal("600"), "B": Decimal("400")}
    weights = position_weights(values, Decimal("1000"))
    assert weights["A"] == Decimal("0.6")
    assert weights["B"] == Decimal("0.4")
    assert weights_reconcile(weights)


def test_position_weights_zero_nav_returns_zero_not_divide_error():
    values = {"A": Decimal("0")}
    weights = position_weights(values, Decimal("0"))
    assert weights["A"] == Decimal("0")
