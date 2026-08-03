"""Portfolio Platform — Streamlit prototype.

A single-file, rapid-prototype companion to the full platform (FastAPI +
React + Postgres + Redis, see the rest of this repo). This version has NO
authentication, NO persistence, and NO multi-user isolation — everything
lives in the browser session and resets on refresh. It exists because
Streamlit Community Cloud can only run one Python script with no database,
so it cannot host the real platform's architecture; this reimplements the
same calculation conventions (docs/methodology.md) against live Yahoo
Finance data for a quick, shareable demo.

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
    "No login, no persistence — everything here lives only in this browser session. "
    "Analytical / decision-support only — not an execution system, a regulated adviser, "
    "or a source of guaranteed real-time data."
)

if "positions" not in st.session_state:
    st.session_state.positions = pd.DataFrame(
        [
            {"symbol": "AAPL", "quantity": 10.0, "purchase_price": 150.0},
            {"symbol": "MSFT", "quantity": 8.0, "purchase_price": 300.0},
            {"symbol": "SPY", "quantity": 5.0, "purchase_price": 450.0},
        ]
    )

with st.sidebar:
    st.header("Portfolio inputs")
    base_currency = st.selectbox("Base currency", ["USD", "EUR", "GBP", "JPY"], index=0)
    benchmark_symbol = st.text_input("Benchmark ticker", value="^GSPC")
    lookback_years = st.slider("Lookback (years)", min_value=1, max_value=10, value=3)
    var_confidence = st.slider("VaR / CVaR confidence", min_value=0.90, max_value=0.99, value=0.95, step=0.01)
    risk_free_rate_pct = st.number_input("Risk-free rate (annual %, manual)", value=4.0, step=0.25)

    st.divider()
    st.subheader("Holdings")
    st.session_state.positions = st.data_editor(
        st.session_state.positions,
        num_rows="dynamic",
        use_container_width=True,
        column_config={
            "symbol": st.column_config.TextColumn("Symbol", required=True),
            "quantity": st.column_config.NumberColumn("Quantity", min_value=0.0, step=1.0),
            "purchase_price": st.column_config.NumberColumn("Purchase price", min_value=0.0, step=1.0),
        },
    )

positions = st.session_state.positions.dropna(subset=["symbol"])
positions = positions[positions["symbol"].str.strip() != ""]

if positions.empty:
    st.info("Add at least one position in the sidebar to see analytics.")
    st.stop()

end_date = date.today()
start_date = end_date - timedelta(days=365 * lookback_years)
risk_free_annual = risk_free_rate_pct / 100.0

# --- Valuation ---
rows = []
price_series_by_symbol: dict[str, pd.Series] = {}
warnings: list[str] = []

for _, pos in positions.iterrows():
    symbol = str(pos["symbol"]).strip().upper()
    quantity = float(pos["quantity"]) if pd.notna(pos["quantity"]) else 0.0
    purchase_price = float(pos["purchase_price"]) if pd.notna(pos["purchase_price"]) else None

    latest_price = fetch_latest_price(symbol)
    history = fetch_price_history(symbol, start_date, end_date)

    if latest_price is None:
        warnings.append(f"{symbol}: no price data returned — check the ticker symbol.")
        market_value = None
        unrealised_pnl = None
    else:
        market_value = quantity * latest_price
        unrealised_pnl = quantity * (latest_price - purchase_price) if purchase_price is not None else None

    if history is not None and len(history) >= 2:
        price_series_by_symbol[symbol] = compute_simple_returns(history)
    else:
        warnings.append(f"{symbol}: insufficient history for {lookback_years}y return calculation.")

    rows.append(
        {
            "Symbol": symbol,
            "Quantity": quantity,
            "Purchase price": purchase_price,
            "Latest price": latest_price,
            "Market value": market_value,
            "Unrealised P&L": unrealised_pnl,
        }
    )

holdings_df = pd.DataFrame(rows)
nav = holdings_df["Market value"].sum(skipna=True)
holdings_df["Weight"] = holdings_df["Market value"] / nav if nav else np.nan

st.subheader("Holdings & valuation")
if warnings:
    st.warning("\n".join(warnings))

display_df = holdings_df.copy()
display_df["Market value"] = display_df["Market value"].map(lambda v: f"{v:,.2f}" if pd.notna(v) else "—")
display_df["Unrealised P&L"] = display_df["Unrealised P&L"].map(lambda v: f"{v:,.2f}" if pd.notna(v) else "—")
display_df["Weight"] = display_df["Weight"].map(lambda v: f"{v * 100:,.2f}%" if pd.notna(v) else "—")
display_df["Latest price"] = display_df["Latest price"].map(lambda v: f"{v:,.2f}" if pd.notna(v) else "—")
st.dataframe(display_df, use_container_width=True, hide_index=True)
st.metric(f"NAV ({base_currency})", f"{nav:,.2f}" if nav else "—")

# --- Portfolio return series (constant current-weight combination — same
# documented simplification used by the full platform's analytics engine) ---
weights = {
    row["Symbol"]: row["Market value"] / nav
    for row in rows
    if row["Market value"] is not None and nav
}
returns_df = pd.DataFrame(price_series_by_symbol).dropna(how="any")

if returns_df.empty or not weights:
    st.warning("Not enough overlapping price history to compute performance and risk metrics.")
    st.stop()

weight_vector = pd.Series({s: weights.get(s, 0.0) for s in returns_df.columns})
portfolio_returns = (returns_df * weight_vector).sum(axis=1)

low_sample = len(portfolio_returns) < 60

st.subheader("Performance")
if low_sample:
    st.warning(
        f"Only {len(portfolio_returns)} overlapping return observations — treat these statistics as indicative only."
    )

geo_mean = geometric_mean_return(portfolio_returns)
ann_return = annualise_return(geo_mean)
ann_vol = annualised_volatility(portfolio_returns)
cumulative_return = float(np.prod(1.0 + portfolio_returns.to_numpy()) - 1.0)

col1, col2, col3, col4 = st.columns(4)
col1.metric("Cumulative return", f"{cumulative_return * 100:,.2f}%")
col2.metric("Annualised return (geometric)", f"{ann_return * 100:,.2f}%")
col3.metric("Annualised volatility", f"{ann_vol * 100:,.2f}%")
col4.metric("Sharpe ratio", f"{sharpe_ratio(ann_return, risk_free_annual, ann_vol):,.2f}")

drawdown = max_drawdown_series(portfolio_returns)
col5, col6, col7, col8 = st.columns(4)
col5.metric("Max drawdown", f"{drawdown.min() * 100:,.2f}%")
col6.metric("Current drawdown", f"{drawdown.iloc[-1] * 100:,.2f}%")
col7.metric(f"Historical VaR ({var_confidence:.0%})", f"{historical_var(portfolio_returns, var_confidence) * 100:,.2f}%")
col8.metric(f"Historical CVaR ({var_confidence:.0%})", f"{historical_cvar(portfolio_returns, var_confidence) * 100:,.2f}%")

col9, col10 = st.columns(2)
col9.metric("HHI concentration", f"{herfindahl_index(weight_vector):.3f}")
col10.metric("Effective number of holdings", f"{1 / herfindahl_index(weight_vector):.1f}")

# --- Benchmark comparison ---
bench_history = fetch_price_history(benchmark_symbol, start_date, end_date)
if bench_history is not None and len(bench_history) >= 2:
    bench_returns = compute_simple_returns(bench_history)
    beta, alpha, tracking_error, overlap_n = beta_and_alpha(portfolio_returns, bench_returns)

    st.subheader(f"Benchmark comparison — {benchmark_symbol}")
    bcol1, bcol2, bcol3 = st.columns(3)
    bcol1.metric("Beta", f"{beta:.2f}" if not np.isnan(beta) else "—")
    bcol2.metric("Alpha (annualised)", f"{alpha * 100:,.2f}%" if not np.isnan(alpha) else "—")
    bcol3.metric("Tracking error", f"{tracking_error * 100:,.2f}%" if not np.isnan(tracking_error) else "—")

    aligned = pd.concat(
        [(1 + portfolio_returns).cumprod() - 1, (1 + bench_returns).cumprod() - 1], axis=1, join="inner"
    )
    aligned.columns = ["Portfolio", benchmark_symbol]
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=aligned.index, y=aligned["Portfolio"], name="Portfolio", mode="lines",
            line=dict(color=NAVY, width=2.5),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=aligned.index, y=aligned[benchmark_symbol], name=benchmark_symbol, mode="lines",
            line=dict(color=GOLD, width=2, dash="dot"),
        )
    )
    fig.update_layout(
        **PLOTLY_LAYOUT_DEFAULTS,
        title="Cumulative return: portfolio vs. benchmark",
        yaxis_tickformat=".0%",
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
        margin=dict(t=60, b=20, l=20, r=20),
        height=380,
    )
    st.plotly_chart(fig, use_container_width=True)
else:
    st.info(f"No benchmark data available for '{benchmark_symbol}'.")

# --- Drawdown chart ---
dd_fig = go.Figure()
dd_fig.add_trace(
    go.Scatter(
        x=drawdown.index, y=drawdown, fill="tozeroy", name="Drawdown",
        line=dict(color=MAROON, width=1.5), fillcolor=_hex_to_rgba(MAROON, 0.20),
    )
)
dd_fig.update_layout(
    **PLOTLY_LAYOUT_DEFAULTS,
    title="Portfolio drawdown",
    yaxis_tickformat=".0%",
    margin=dict(t=60, b=20, l=20, r=20),
    height=300,
)
st.plotly_chart(dd_fig, use_container_width=True)

st.divider()
st.caption(
    f"Data source: Yahoo Finance (delayed / unofficial), retrieved at "
    f"{datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}. "
    f"Lookback window: {start_date.isoformat()} to {end_date.isoformat()}. "
    "Portfolio return series uses current weights held constant over the lookback window "
    "(a documented simplification — see the full platform's docs/methodology.md). "
    "Not investment advice."
)
