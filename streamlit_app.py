"""Portfolio Platform — Streamlit prototype.

A single-file, rapid-prototype companion to the full platform (FastAPI +
React + Postgres + Redis, see the rest of this repo). This version has NO
authentication and NO server-side persistence — state lives in the browser
session (use the Save/Load CSV buttons in the sidebar to keep a portfolio
across visits). It exists because Streamlit Community Cloud can only run
one Python script with no database, so it cannot host the real platform's
architecture; this reimplements the same calculation conventions
(docs/methodology.md) against live Yahoo Finance data for a quick,
shareable demo.

Purchase price AND purchase date genuinely drive the analysis here: each
position only enters the portfolio's value/return series from its own
purchase date onward, valued at cost until then — see
`build_cost_basis_series` below.

Not an execution management system, a regulated investment adviser, an
official books-and-records system, or a source of guaranteed real-time
exchange data.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import yfinance as yf

st.set_page_config(page_title="Portfolio Platform — Prototype", layout="wide")

PERIODS_PER_YEAR = 252
DEFAULT_VAR_CONFIDENCE = 0.95

# ---------------------------------------------------------------------------
# Palette — cream / dark-navy, in the spirit of institutional asset-manager
# materials (Bridgewater, Alken): restrained, high-contrast, no gimmicks.
# The base theme (background/sidebar/font) lives in .streamlit/config.toml;
# this CSS covers the widgets Streamlit's theme system doesn't reach.
# ---------------------------------------------------------------------------
NAVY = "#16244A"
NAVY_DARK = "#0F1A33"
CREAM = "#F4EEE0"
CREAM_DEEP = "#E7DEC8"
GOLD = "#B08D57"
INK = "#1B2333"
MUTED = "#6B6355"
MAROON = "#7A2E2E"

st.markdown(
    f"""
    <style>
    .stApp {{
        background-color: {CREAM};
    }}
    h1, h2, h3 {{
        color: {NAVY} !important;
        font-weight: 700 !important;
        letter-spacing: 0.01em;
    }}
    h1 {{
        border-bottom: 2px solid {NAVY};
        padding-bottom: 0.4rem;
    }}
    p, span, label, .stMarkdown {{
        color: {INK};
    }}
    [data-testid="stCaptionContainer"], .stCaption {{
        color: {MUTED} !important;
    }}
    [data-testid="stMetric"] {{
        background-color: {CREAM_DEEP};
        border: 1px solid {NAVY}22;
        border-left: 3px solid {NAVY};
        border-radius: 2px;
        padding: 0.75rem 1rem;
    }}
    [data-testid="stMetricLabel"] {{
        color: {MUTED} !important;
        font-size: 0.72rem !important;
        text-transform: uppercase;
        letter-spacing: 0.06em;
    }}
    [data-testid="stMetricValue"] {{
        color: {NAVY} !important;
        font-weight: 700 !important;
    }}
    section[data-testid="stSidebar"] {{
        background-color: {CREAM_DEEP};
        border-right: 1px solid {NAVY}33;
    }}
    section[data-testid="stSidebar"] h1,
    section[data-testid="stSidebar"] h2,
    section[data-testid="stSidebar"] h3 {{
        color: {NAVY} !important;
    }}
    .stButton>button, .stDownloadButton>button {{
        background-color: {NAVY};
        color: {CREAM};
        border: 1px solid {NAVY};
        border-radius: 2px;
    }}
    .stButton>button:hover, .stDownloadButton>button:hover {{
        background-color: {NAVY_DARK};
        border-color: {NAVY_DARK};
        color: {CREAM};
    }}
    [data-testid="stDataFrame"] {{
        border: 1px solid {NAVY}33;
    }}
    hr {{
        border-top: 1px solid {NAVY}44;
    }}
    [data-testid="stAlertContainer"] {{
        border-radius: 2px;
    }}
    </style>
    """,
    unsafe_allow_html=True,
)


def _hex_to_rgba(hex_color: str, alpha: float) -> str:
    """Plotly's color properties (gridcolor, fillcolor, ...) accept rgba()
    or 6-digit hex, but NOT an 8-digit hex-with-alpha string — unlike CSS,
    which does accept that and is why the stylesheet above uses it freely.
    """
    hex_color = hex_color.lstrip("#")
    r, g, b = (int(hex_color[i : i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{alpha})"


PLOTLY_LAYOUT_DEFAULTS = dict(
    plot_bgcolor=CREAM,
    paper_bgcolor=CREAM,
    font=dict(color=INK, family="Georgia, 'Times New Roman', serif"),
    xaxis=dict(gridcolor=_hex_to_rgba(NAVY, 0.10), linecolor=_hex_to_rgba(NAVY, 0.33)),
    yaxis=dict(gridcolor=_hex_to_rgba(NAVY, 0.10), linecolor=_hex_to_rgba(NAVY, 0.33)),
)


# ---------------------------------------------------------------------------
# Calculation helpers — mirror backend/app/calc/{returns,risk}.py conventions
# (sample std with ddof=1, sqrt(252) annualisation, historical VaR/CVaR).
# Kept self-contained here rather than imported from backend/ so this file
# has no dependency on the FastAPI service's heavier requirements
# (SQLAlchemy, Celery, CVXPY) and can deploy on Streamlit Cloud on its own.
# ---------------------------------------------------------------------------


def compute_simple_returns(prices: pd.Series) -> pd.Series:
    prices = prices.sort_index()
    prices = prices[~prices.index.duplicated(keep="last")]
    return prices.pct_change().dropna()


def annualise_return(period_return: float, periods_per_year: int = PERIODS_PER_YEAR) -> float:
    return (1.0 + period_return) ** periods_per_year - 1.0


def geometric_mean_return(returns: pd.Series) -> float:
    if len(returns) == 0:
        return 0.0
    growth = float(np.prod(1.0 + returns.to_numpy()))
    return growth ** (1.0 / len(returns)) - 1.0 if growth > 0 else float("nan")


def annualised_volatility(returns: pd.Series, periods_per_year: int = PERIODS_PER_YEAR) -> float:
    if len(returns) < 2:
        return float("nan")
    return float(returns.std(ddof=1) * np.sqrt(periods_per_year))


def max_drawdown_series(returns: pd.Series) -> pd.Series:
    wealth = (1.0 + returns).cumprod()
    running_max = wealth.cummax()
    return wealth / running_max - 1.0


def historical_var(returns: pd.Series, confidence: float = DEFAULT_VAR_CONFIDENCE) -> float:
    if len(returns) == 0:
        return float("nan")
    return float(-np.percentile(returns.to_numpy(), (1 - confidence) * 100))


def historical_cvar(returns: pd.Series, confidence: float = DEFAULT_VAR_CONFIDENCE) -> float:
    if len(returns) == 0:
        return float("nan")
    threshold = -historical_var(returns, confidence)
    tail = returns[returns <= threshold]
    return float(-tail.mean()) if len(tail) else float(-threshold)


def sharpe_ratio(ann_return: float, ann_rf: float, ann_vol: float) -> float:
    return (ann_return - ann_rf) / ann_vol if ann_vol not in (0, None) and not np.isnan(ann_vol) else float("nan")


def beta_and_alpha(asset_returns: pd.Series, bench_returns: pd.Series, periods_per_year: int = PERIODS_PER_YEAR):
    aligned = pd.concat([asset_returns, bench_returns], axis=1, join="inner").dropna()
    if len(aligned) < 2:
        return float("nan"), float("nan"), float("nan"), 0
    cov = float(aligned.iloc[:, 0].cov(aligned.iloc[:, 1]))
    var_b = float(aligned.iloc[:, 1].var(ddof=1))
    beta = cov / var_b if var_b else float("nan")
    active = aligned.iloc[:, 0] - aligned.iloc[:, 1]
    tracking_error = float(active.std(ddof=1) * np.sqrt(periods_per_year))
    port_ann = annualise_return(geometric_mean_return(aligned.iloc[:, 0]), periods_per_year)
    bench_ann = annualise_return(geometric_mean_return(aligned.iloc[:, 1]), periods_per_year)
    alpha = port_ann - beta * bench_ann if not np.isnan(beta) else float("nan")
    return beta, alpha, tracking_error, len(aligned)


def herfindahl_index(weights: pd.Series) -> float:
    return float(np.sum(np.square(weights.to_numpy())))


def build_cost_basis_series(
    positions_meta: list[dict], price_history_by_symbol: dict[str, pd.Series | None]
) -> pd.DataFrame | None:
    """Builds a date-indexed (invested_capital, market_value) series where
    each position only contributes from its OWN purchase date onward,
    valued at its OWN purchase price until then. This is what makes
    purchase price/date actually move the chart, instead of every position
    being treated as if held for the entire lookback window regardless of
    when (or at what price) it was actually bought.
    """
    valid_histories = [h for h in price_history_by_symbol.values() if h is not None and len(h) > 0]
    if not valid_histories:
        return None

    all_dates = sorted(set().union(*(set(h.index) for h in valid_histories)))
    idx = pd.DatetimeIndex(all_dates)
    invested = pd.Series(0.0, index=idx)
    market = pd.Series(0.0, index=idx)

    for pos in positions_meta:
        history = price_history_by_symbol.get(pos["symbol"])
        if history is None or history.empty or pos["purchase_price"] is None or pos["purchase_date"] is None:
            continue
        price_on_idx = history.reindex(idx).ffill()
        purchase_ts = pd.Timestamp(pos["purchase_date"])
        # `active_mask` alone isn't enough: if `purchase_date` predates this
        # symbol's actual trading history (e.g. bought "before" its IPO by
        # mistake), price_on_idx is NaN there and would silently poison the
        # whole portfolio's market_value via NaN propagation. Require an
        # actual price, not just a date past the purchase date.
        has_price = ~price_on_idx.isna().to_numpy()
        active_mask = (idx >= purchase_ts) & has_price
        invested = invested + np.where(active_mask, pos["quantity"] * pos["purchase_price"], 0.0)
        market = market + np.where(active_mask, pos["quantity"] * price_on_idx.fillna(0.0).to_numpy(), 0.0)

    series = pd.DataFrame({"invested_capital": invested, "market_value": market}, index=idx)
    series = series[series["invested_capital"] > 0]  # trim leading rows before any purchase date
    return series if not series.empty else None


def performance_returns_from_cost_basis(nav_series: pd.DataFrame) -> pd.Series:
    """Daily performance return, netting out new contributions (a position's
    purchase hitting the series) so a funding event isn't misread as a price
    move — the same problem time-weighted-return solves in the full
    platform's methodology (docs/methodology.md), simplified here to a
    single Modified-Dietz-style adjustment rather than full sub-period TWR
    linking.
    """
    contribution = nav_series["invested_capital"].diff()
    contribution.iloc[0] = nav_series["invested_capital"].iloc[0]
    market_prev = nav_series["market_value"].shift(1)
    returns = (nav_series["market_value"] - contribution) / market_prev - 1.0
    return returns.replace([np.inf, -np.inf], np.nan).dropna()


# ---------------------------------------------------------------------------
# Data access (cached; Yahoo Finance is delayed/unofficial — never claimed
# as real-time or institution-grade — see docs/data-providers.md upstream).
# ---------------------------------------------------------------------------


@st.cache_data(ttl=900, show_spinner=False)
def fetch_price_history(symbol: str, start: date, end: date) -> pd.Series | None:
    try:
        df = yf.Ticker(symbol).history(start=start.isoformat(), end=end.isoformat(), auto_adjust=False)
    except Exception:
        return None
    if df is None or df.empty or "Close" not in df.columns:
        return None
    series = df["Close"].copy()
    series.index = series.index.tz_localize(None)
    return series


@st.cache_data(ttl=900, show_spinner=False)
def fetch_latest_price(symbol: str) -> float | None:
    history = fetch_price_history(symbol, date.today() - timedelta(days=10), date.today() + timedelta(days=1))
    if history is None or history.empty:
        return None
    return float(history.iloc[-1])


# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------

st.title("Portfolio Platform — Prototype")
st.caption(
    "Rapid-prototype companion to the full FastAPI + React platform in this repository. "
    "No login, no server-side database — use Save/Load in the sidebar to keep a portfolio "
    "between visits. Analytical / decision-support only — not an execution system, a "
    "regulated adviser, or a source of guaranteed real-time data."
)

DEFAULT_POSITIONS_COLUMNS = ["symbol", "quantity", "purchase_price", "purchase_date"]

if "positions" not in st.session_state:
    _today = date.today()
    st.session_state.positions = pd.DataFrame(
        [
            {"symbol": "AAPL", "quantity": 10.0, "purchase_price": 150.0, "purchase_date": _today - timedelta(days=730)},
            {"symbol": "MSFT", "quantity": 8.0, "purchase_price": 300.0, "purchase_date": _today - timedelta(days=365)},
            {"symbol": "SPY", "quantity": 5.0, "purchase_price": 450.0, "purchase_date": _today - timedelta(days=1095)},
        ]
    )

with st.sidebar:
    st.header("Portfolio inputs")
    base_currency = st.selectbox("Base currency", ["USD", "EUR", "GBP", "JPY"], index=0)
    benchmark_symbol = st.text_input("Benchmark ticker", value="^GSPC")
    var_confidence = st.slider("VaR / CVaR confidence", min_value=0.90, max_value=0.99, value=0.95, step=0.01)
    risk_free_rate_pct = st.number_input("Risk-free rate (annual %, manual)", value=4.0, step=0.25)

    st.divider()
    st.subheader("Save / load portfolio")
    st.caption("No account, no database — this CSV is the only thing that persists between visits.")
    _csv_bytes = st.session_state.positions.to_csv(index=False).encode("utf-8")
    st.download_button(
        "Save portfolio (CSV)", data=_csv_bytes, file_name="portfolio.csv", mime="text/csv",
        use_container_width=True,
    )
    _uploaded = st.file_uploader("Load portfolio (CSV)", type="csv", label_visibility="visible")
    if _uploaded is not None:
        try:
            _loaded = pd.read_csv(_uploaded)
            _loaded["purchase_date"] = pd.to_datetime(_loaded["purchase_date"]).dt.date
            missing_cols = set(DEFAULT_POSITIONS_COLUMNS) - set(_loaded.columns)
            if missing_cols:
                st.error(f"CSV is missing column(s): {', '.join(sorted(missing_cols))}")
            else:
                st.session_state.positions = _loaded[DEFAULT_POSITIONS_COLUMNS]
                st.success(f"Loaded {len(_loaded)} position(s).")
        except Exception as exc:  # noqa: BLE001 - surfaced to the user, not fatal
            st.error(f"Could not read that CSV: {exc}")

    st.divider()
    st.subheader("Holdings")
    st.caption("Purchase price and date anchor the performance chart below — they aren't just labels.")
    st.session_state.positions = st.data_editor(
        st.session_state.positions,
        num_rows="dynamic",
        use_container_width=True,
        column_config={
            "symbol": st.column_config.TextColumn("Symbol", required=True),
            "quantity": st.column_config.NumberColumn("Quantity", min_value=0.0, step=1.0),
            "purchase_price": st.column_config.NumberColumn("Purchase price", min_value=0.0, step=1.0),
            "purchase_date": st.column_config.DateColumn(
                "Purchase date", default=date.today() - timedelta(days=180), max_value=date.today()
            ),
        },
    )

positions = st.session_state.positions.dropna(subset=["symbol"])
positions = positions[positions["symbol"].str.strip() != ""]

if positions.empty:
    st.info("Add at least one position in the sidebar to see analytics.")
    st.stop()

end_date = date.today()
risk_free_annual = risk_free_rate_pct / 100.0

# --- Valuation ---
rows: list[dict] = []
positions_meta: list[dict] = []
price_history_by_symbol: dict[str, pd.Series | None] = {}
warnings: list[str] = []

for _, pos in positions.iterrows():
    symbol = str(pos["symbol"]).strip().upper()
    quantity = float(pos["quantity"]) if pd.notna(pos["quantity"]) else 0.0
    purchase_price = float(pos["purchase_price"]) if pd.notna(pos["purchase_price"]) else None
    purchase_date = pos["purchase_date"] if pd.notna(pos["purchase_date"]) else None

    fetch_start = min(purchase_date, end_date - timedelta(days=365)) if purchase_date else end_date - timedelta(days=365)
    latest_price = fetch_latest_price(symbol)
    history = fetch_price_history(symbol, fetch_start, end_date)

    if latest_price is None:
        warnings.append(f"{symbol}: no price data returned — check the ticker symbol.")
        market_value = None
        unrealised_pnl = None
        return_since_purchase = None
    else:
        market_value = quantity * latest_price
        if purchase_price:
            unrealised_pnl = quantity * (latest_price - purchase_price)
            return_since_purchase = latest_price / purchase_price - 1.0
        else:
            unrealised_pnl = None
            return_since_purchase = None

    if history is not None and len(history) >= 2:
        price_history_by_symbol[symbol] = history
    else:
        warnings.append(f"{symbol}: insufficient price history available.")
        price_history_by_symbol[symbol] = history

    positions_meta.append(
        {
            "symbol": symbol,
            "quantity": quantity,
            "purchase_price": purchase_price,
            "purchase_date": purchase_date,
        }
    )
    rows.append(
        {
            "Symbol": symbol,
            "Quantity": quantity,
            "Purchase price": purchase_price,
            "Purchase date": purchase_date,
            "Latest price": latest_price,
            "Market value": market_value,
            "Unrealised P&L": unrealised_pnl,
            "Return since purchase": return_since_purchase,
        }
    )

holdings_df = pd.DataFrame(rows)
nav = holdings_df["Market value"].sum(skipna=True)
holdings_df["Weight"] = holdings_df["Market value"] / nav if nav else np.nan
cost_basis_total = sum(
    p["quantity"] * p["purchase_price"] for p in positions_meta if p["purchase_price"] is not None
)

st.subheader("Holdings & valuation")
if warnings:
    st.warning("\n".join(warnings))

display_df = holdings_df.copy()
display_df["Purchase date"] = display_df["Purchase date"].map(lambda v: v.isoformat() if v else "—")
display_df["Market value"] = display_df["Market value"].map(lambda v: f"{v:,.2f}" if pd.notna(v) else "—")
display_df["Unrealised P&L"] = display_df["Unrealised P&L"].map(lambda v: f"{v:,.2f}" if pd.notna(v) else "—")
display_df["Return since purchase"] = display_df["Return since purchase"].map(
    lambda v: f"{v * 100:,.2f}%" if pd.notna(v) else "—"
)
display_df["Weight"] = display_df["Weight"].map(lambda v: f"{v * 100:,.2f}%" if pd.notna(v) else "—")
display_df["Latest price"] = display_df["Latest price"].map(lambda v: f"{v:,.2f}" if pd.notna(v) else "—")
st.dataframe(display_df, use_container_width=True, hide_index=True)

vcol1, vcol2, vcol3 = st.columns(3)
vcol1.metric(f"NAV ({base_currency})", f"{nav:,.2f}" if nav else "—")
vcol2.metric("Total cost basis", f"{cost_basis_total:,.2f}" if cost_basis_total else "—")
if cost_basis_total:
    vcol3.metric(
        "Return since purchase (money-weighted)",
        f"{(nav - cost_basis_total) / cost_basis_total * 100:,.2f}%",
    )
else:
    vcol3.metric("Return since purchase (money-weighted)", "—")

# --- Cost-basis-anchored performance series: this is what makes purchase
# price and purchase date actually move the chart (see build_cost_basis_series
# docstring above), instead of the previous "current weights held constant
# over a generic lookback" approximation. ---
nav_series = build_cost_basis_series(positions_meta, price_history_by_symbol)
if nav_series is None or len(nav_series) < 2:
    st.warning("Not enough price history since your earliest purchase date to compute performance and risk metrics.")
    st.stop()

growth_of_capital = nav_series["market_value"] / nav_series["invested_capital"] - 1.0
portfolio_returns = performance_returns_from_cost_basis(nav_series)

low_sample = len(portfolio_returns) < 60

st.subheader("Performance since purchase")
if low_sample:
    st.warning(
        f"Only {len(portfolio_returns)} return observations since the earliest purchase date — "
        "treat these statistics as indicative only."
    )

geo_mean = geometric_mean_return(portfolio_returns)
ann_return = annualise_return(geo_mean)
ann_vol = annualised_volatility(portfolio_returns)

col1, col2, col3, col4 = st.columns(4)
col1.metric("Total return since purchase", f"{growth_of_capital.iloc[-1] * 100:,.2f}%")
col2.metric("Annualised return (geometric)", f"{ann_return * 100:,.2f}%")
col3.metric("Annualised volatility", f"{ann_vol * 100:,.2f}%")
col4.metric("Sharpe ratio", f"{sharpe_ratio(ann_return, risk_free_annual, ann_vol):,.2f}")

drawdown = max_drawdown_series(portfolio_returns)
col5, col6, col7, col8 = st.columns(4)
col5.metric("Max drawdown", f"{drawdown.min() * 100:,.2f}%")
col6.metric("Current drawdown", f"{drawdown.iloc[-1] * 100:,.2f}%")
col7.metric(f"Historical VaR ({var_confidence:.0%})", f"{historical_var(portfolio_returns, var_confidence) * 100:,.2f}%")
col8.metric(f"Historical CVaR ({var_confidence:.0%})", f"{historical_cvar(portfolio_returns, var_confidence) * 100:,.2f}%")

weight_vector = holdings_df.set_index("Symbol")["Weight"].dropna()
col9, col10 = st.columns(2)
if len(weight_vector):
    col9.metric("HHI concentration", f"{herfindahl_index(weight_vector):.3f}")
    col10.metric("Effective number of holdings", f"{1 / herfindahl_index(weight_vector):.1f}")

# --- Headline chart: growth of invested capital since purchase ---
gc_fig = go.Figure()
gc_fig.add_trace(
    go.Scatter(
        x=growth_of_capital.index, y=growth_of_capital, name="Portfolio (since purchase)", mode="lines",
        line=dict(color=NAVY, width=2.5),
    )
)

bench_history = fetch_price_history(benchmark_symbol, nav_series.index[0].date(), end_date)
if bench_history is not None and len(bench_history) >= 2:
    bench_rebased = bench_history.reindex(nav_series.index).ffill()
    bench_rebased = bench_rebased / bench_rebased.iloc[0] - 1.0
    gc_fig.add_trace(
        go.Scatter(
            x=bench_rebased.index, y=bench_rebased, name=f"{benchmark_symbol} (lump sum, same start date)",
            mode="lines", line=dict(color=GOLD, width=2, dash="dot"),
        )
    )
    bench_returns = compute_simple_returns(bench_history)
    beta, alpha, tracking_error, overlap_n = beta_and_alpha(portfolio_returns, bench_returns)
else:
    bench_returns = None
    beta = alpha = tracking_error = float("nan")

gc_fig.update_layout(
    **PLOTLY_LAYOUT_DEFAULTS,
    yaxis_tickformat=".0%",
    legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
    margin=dict(t=30, b=20, l=20, r=20),
    height=380,
)
st.markdown("**Growth of invested capital since purchase**")
st.plotly_chart(gc_fig, use_container_width=True)
st.caption(
    "Each position only enters this line from its own purchase date, valued at its own purchase "
    "price until then — adding a new position or changing its cost will visibly reshape the curve. "
    "The benchmark line assumes a lump sum invested on your earliest purchase date; it does not "
    "replicate your actual, staggered contribution schedule."
)

if bench_returns is not None:
    st.subheader(f"Benchmark comparison — {benchmark_symbol}")
    bcol1, bcol2, bcol3 = st.columns(3)
    bcol1.metric("Beta", f"{beta:.2f}" if not np.isnan(beta) else "—")
    bcol2.metric("Alpha (annualised)", f"{alpha * 100:,.2f}%" if not np.isnan(alpha) else "—")
    bcol3.metric("Tracking error", f"{tracking_error * 100:,.2f}%" if not np.isnan(tracking_error) else "—")
else:
    st.info(f"No benchmark data available for '{benchmark_symbol}'.")

# --- Drawdown chart (return-only series, contribution effects netted out) ---
dd_fig = go.Figure()
dd_fig.add_trace(
    go.Scatter(
        x=drawdown.index, y=drawdown, fill="tozeroy", name="Drawdown",
        line=dict(color=MAROON, width=1.5), fillcolor=_hex_to_rgba(MAROON, 0.20),
    )
)
dd_fig.update_layout(
    **PLOTLY_LAYOUT_DEFAULTS,
    title="Portfolio drawdown (performance-only, excludes new contributions)",
    yaxis_tickformat=".0%",
    margin=dict(t=60, b=20, l=20, r=20),
    height=300,
)
st.plotly_chart(dd_fig, use_container_width=True)

st.divider()
st.caption(
    f"Data source: Yahoo Finance (delayed / unofficial), retrieved at "
    f"{datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}. "
    f"Analysis window: {nav_series.index[0].date().isoformat()} (earliest purchase) to {end_date.isoformat()}. "
    "Daily performance returns net out new contributions using a Modified-Dietz-style adjustment "
    "(a simplification of the full platform's time-weighted-return methodology — see "
    "docs/methodology.md). Not investment advice."
)
