import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_analytics_run, require_export_run, require_portfolio_read
from app.api.provider_deps import get_macro_data_provider, get_market_data_provider
from app.models.calculation import CalculationRun
from app.models.user import User
from app.providers.fred import FREDProvider
from app.providers.yahoo_finance import YahooFinanceProvider
from app.schemas.analytics import AnalyticsRunRequest, AnalyticsRunResult
from app.services import analytics_service, export_service, portfolio_service
from app.services.audit_service import record_audit_event

router = APIRouter(tags=["analytics"])


@router.post("/portfolios/{portfolio_id}/analytics/run", response_model=AnalyticsRunResult)
def run_analytics(
    portfolio_id: uuid.UUID,
    payload: AnalyticsRunRequest,
    current_user: User = Depends(require_analytics_run),
    db: Session = Depends(get_db),
    market_provider: YahooFinanceProvider = Depends(get_market_data_provider),
    macro_provider: FREDProvider = Depends(get_macro_data_provider),
) -> AnalyticsRunResult:
    portfolio = portfolio_service.get_portfolio_or_404(
        db, portfolio_id, current_user.organization_id
    )
    try:
        result = analytics_service.run_analytics(
            db,
            portfolio,
            current_user.id,
            market_provider,
            market_provider,
            macro_provider,
            payload,
        )
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc

    record_audit_event(
        db,
        organization_id=current_user.organization_id,
        user_id=current_user.id,
        action="analytics.run",
        entity_type="calculation_run",
        entity_id=result.calculation_run_id,
        after={"nav": str(result.nav)},
    )
    db.commit()
    return result


@router.get("/calculation-runs/{run_id}", response_model=AnalyticsRunResult)
def get_calculation_run(
    run_id: uuid.UUID,
    current_user: User = Depends(require_portfolio_read),
    db: Session = Depends(get_db),
) -> AnalyticsRunResult:
    run = db.query(CalculationRun).filter(CalculationRun.id == run_id).one_or_none()
    if run is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Calculation run not found")
    # org isolation: verify the run's portfolio belongs to the caller's org
    portfolio_service.get_portfolio_or_404(db, run.portfolio_id, current_user.organization_id)
    raise HTTPException(
        status.HTTP_501_NOT_IMPLEMENTED,
        "Retrieving a full stored AnalyticsRunResult by ID (beyond re-running analytics) is "
        "scaffolded; the vertical slice persists calculation_runs/results but does not yet "
        "rehydrate the full response schema from storage.",
    )


@router.get("/portfolios/{portfolio_id}/export")
def export_portfolio(
    portfolio_id: uuid.UUID,
    format: str = Query(pattern="^(csv|xlsx)$"),
    current_user: User = Depends(require_export_run),
    db: Session = Depends(get_db),
    market_provider: YahooFinanceProvider = Depends(get_market_data_provider),
    macro_provider: FREDProvider = Depends(get_macro_data_provider),
) -> Response:
    portfolio = portfolio_service.get_portfolio_or_404(
        db, portfolio_id, current_user.organization_id
    )
    from app.api.routes.portfolios import _to_read as portfolio_to_read

    try:
        result = analytics_service.run_analytics(
            db,
            portfolio,
            current_user.id,
            market_provider,
            market_provider,
            macro_provider,
            AnalyticsRunRequest(),
        )
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc

    portfolio_read = portfolio_to_read(portfolio)

    if format == "csv":
        content = export_service.export_portfolio_csv(portfolio_read, result)
        media_type = "text/csv"
        filename = f"{portfolio.name}.csv"
    else:
        content = export_service.export_portfolio_excel(portfolio_read, result)
        media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        filename = f"{portfolio.name}.xlsx"

    record_audit_event(
        db,
        organization_id=current_user.organization_id,
        user_id=current_user.id,
        action="report.export",
        entity_type="portfolio",
        entity_id=portfolio.id,
        after={"format": format},
    )
    db.commit()

    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
