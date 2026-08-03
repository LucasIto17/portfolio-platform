from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_portfolio_read
from app.models.instrument import Benchmark
from app.models.user import User
from app.schemas.instrument import BenchmarkRead

router = APIRouter(prefix="/benchmarks", tags=["benchmarks"])


@router.get("", response_model=list[BenchmarkRead])
def list_benchmarks(
    _current_user: User = Depends(require_portfolio_read),
    db: Session = Depends(get_db),
) -> list[BenchmarkRead]:
    benchmarks = db.query(Benchmark).order_by(Benchmark.symbol).all()
    return [
        BenchmarkRead(id=b.id, symbol=b.symbol, name=b.name, currency=b.currency)
        for b in benchmarks
    ]
