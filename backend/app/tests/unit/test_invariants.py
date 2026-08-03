"""Property-based tests for mathematical invariants that must hold for ANY
valid input, not just hand-picked examples (task 21: numerical correctness
requirements)."""

from decimal import Decimal

import numpy as np
import pandas as pd
from hypothesis import given
from hypothesis import strategies as st

from app.calc.risk import risk_contributions
from app.calc.valuation import position_weights, weights_reconcile


@given(
    values=st.lists(
        st.decimals(min_value=0, max_value=1_000_000, places=2, allow_nan=False),
        min_size=1,
        max_size=10,
    )
)
def test_position_weights_always_reconcile_to_one_or_zero_nav(values):
    keyed = {f"asset_{i}": v for i, v in enumerate(values)}
    nav = sum(keyed.values(), Decimal("0"))
    weights = position_weights(keyed, nav)
    if nav == 0:
        assert all(w == Decimal("0") for w in weights.values())
    else:
        assert weights_reconcile(weights)


@given(
    a_var=st.floats(min_value=0.001, max_value=1.0),
    b_var=st.floats(min_value=0.001, max_value=1.0),
    corr=st.floats(min_value=-0.9, max_value=0.9),
    w=st.floats(min_value=0.0, max_value=1.0),
)
def test_risk_contributions_always_reconcile_to_total_volatility(a_var, b_var, corr, w):
    cov_ab = corr * np.sqrt(a_var) * np.sqrt(b_var)
    cov = pd.DataFrame({"A": [a_var, cov_ab], "B": [cov_ab, b_var]}, index=["A", "B"])
    weights = pd.Series({"A": w, "B": 1 - w})
    contrib = risk_contributions(weights, cov)
    sigma_p = float(np.sqrt(weights.to_numpy() @ cov.to_numpy() @ weights.to_numpy()))
    total_contribution = float(contrib["component_contribution_to_risk"].sum())
    if sigma_p == 0:
        assert abs(total_contribution) < 1e-9
    else:
        assert abs(total_contribution - sigma_p) / abs(sigma_p) < 1e-6
