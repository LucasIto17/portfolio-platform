"""CSV/Excel export of an analytics run. Every export carries explicit
"data as of" / "generated at" timestamps and the software version, so a
downloaded file is traceable back to the run that produced it (see
docs/security.md "Data governance and auditability").
"""

from __future__ import annotations

import csv
import io
from datetime import UTC, datetime

from openpyxl import Workbook
from openpyxl.styles import Font

from app.schemas.analytics import AnalyticsRunResult
from app.schemas.portfolio import PortfolioRead


def export_portfolio_csv(portfolio: PortfolioRead, result: AnalyticsRunResult) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer)

    writer.writerow(["Portfolio", portfolio.name])
    writer.writerow(["Base currency", portfolio.base_currency])
    writer.writerow(["Data as of", result.as_of.isoformat()])
    writer.writerow(["Generated at", datetime.now(UTC).isoformat()])
    writer.writerow(["Software version", result.software_version])
    writer.writerow(["NAV", str(result.nav)])
    writer.writerow([])

    writer.writerow(
        ["Symbol", "Quantity", "Price", "Market Value", "Weight", "Unrealised P&L", "Quality"]
    )
    for p in result.positions:
        writer.writerow(
            [
                p.symbol,
                p.quantity,
                p.price,
                p.market_value_base_ccy,
                p.weight,
                p.unrealised_pnl_base_ccy,
                p.quality_status,
            ]
        )
    writer.writerow([])

    writer.writerow(["Metric", "Value"])
    writer.writerow(["Cumulative return", result.returns.simple_cumulative_return])
    writer.writerow(["Annualised return (geometric)", result.returns.geometric_annualised_return])
    writer.writerow(["Annualised volatility", result.risk.annualised_volatility])
    writer.writerow(["Sharpe ratio", result.risk.sharpe_ratio])
    writer.writerow(["Sortino ratio", result.risk.sortino_ratio])
    writer.writerow(["Max drawdown", result.risk.max_drawdown])
    writer.writerow(["Historical VaR", result.risk.var_historical])
    writer.writerow(["Historical CVaR", result.risk.cvar_historical])
    if result.benchmark:
        writer.writerow(["Benchmark", result.benchmark.benchmark_symbol])
        writer.writerow(["Beta", result.benchmark.beta])
        writer.writerow(["Alpha (annualised)", result.benchmark.alpha_annualised])
        writer.writerow(["Tracking error", result.benchmark.tracking_error])
    if result.warnings:
        writer.writerow([])
        writer.writerow(["Warnings"])
        for w in result.warnings:
            writer.writerow([w])

    return buffer.getvalue().encode("utf-8")


def export_portfolio_excel(portfolio: PortfolioRead, result: AnalyticsRunResult) -> bytes:
    wb = Workbook()
    bold = Font(bold=True)

    summary_ws = wb.active
    summary_ws.title = "Summary"
    summary_rows = [
        ("Portfolio", portfolio.name),
        ("Base currency", portfolio.base_currency),
        ("Data as of", result.as_of.isoformat()),
        ("Generated at", datetime.now(UTC).isoformat()),
        ("Software version", result.software_version),
        ("NAV", float(result.nav)),
        ("Cumulative return", result.returns.simple_cumulative_return),
        ("Annualised return (geometric)", result.returns.geometric_annualised_return),
        ("Annualised volatility", result.risk.annualised_volatility),
        ("Sharpe ratio", result.risk.sharpe_ratio),
        ("Sortino ratio", result.risk.sortino_ratio),
        ("Max drawdown", result.risk.max_drawdown),
        ("Historical VaR", result.risk.var_historical),
        ("Historical CVaR", result.risk.cvar_historical),
    ]
    for row in summary_rows:
        summary_ws.append(row)
    for cell in summary_ws["A"]:
        cell.font = bold

    holdings_ws = wb.create_sheet("Holdings")
    holdings_ws.append(
        ["Symbol", "Quantity", "Price", "Market Value", "Weight", "Unrealised P&L", "Quality"]
    )
    for cell in holdings_ws[1]:
        cell.font = bold
    for p in result.positions:
        holdings_ws.append(
            [
                p.symbol,
                float(p.quantity),
                float(p.price) if p.price is not None else None,
                float(p.market_value_base_ccy) if p.market_value_base_ccy is not None else None,
                float(p.weight) if p.weight is not None else None,
                float(p.unrealised_pnl_base_ccy) if p.unrealised_pnl_base_ccy is not None else None,
                p.quality_status,
            ]
        )

    if result.benchmark:
        bench_ws = wb.create_sheet("Benchmark")
        bench_ws.append(["Metric", "Value"])
        bench_ws.append(["Benchmark", result.benchmark.benchmark_symbol])
        bench_ws.append(["Beta", result.benchmark.beta])
        bench_ws.append(["Alpha (annualised)", result.benchmark.alpha_annualised])
        bench_ws.append(["Tracking error", result.benchmark.tracking_error])
        bench_ws.append(["Information ratio", result.benchmark.information_ratio])
        bench_ws.append(["Active return (annualised)", result.benchmark.active_return_annualised])

    if result.warnings:
        warnings_ws = wb.create_sheet("Warnings")
        warnings_ws.append(["Warning"])
        for w in result.warnings:
            warnings_ws.append([w])

    assumptions_ws = wb.create_sheet("Assumptions")
    assumptions_ws.append(["Parameter", "Value"])
    for key, value in result.assumptions.items():
        assumptions_ws.append([key, str(value)])

    output = io.BytesIO()
    wb.save(output)
    return output.getvalue()
