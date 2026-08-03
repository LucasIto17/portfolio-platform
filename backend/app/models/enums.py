import enum


class PortfolioStatus(enum.StrEnum):
    ACTIVE = "active"
    ARCHIVED = "archived"


class QualityStatus(enum.StrEnum):
    VALID = "valid"
    WARNING = "warning"
    STALE = "stale"
    INCOMPLETE = "incomplete"
    FAILED = "failed"
    OVERRIDDEN = "overridden"


class PriceField(enum.StrEnum):
    OPEN = "open"
    HIGH = "high"
    LOW = "low"
    CLOSE = "close"
    ADJ_CLOSE = "adj_close"
    VOLUME = "volume"
    DIVIDEND = "dividend"
    SPLIT_RATIO = "split_ratio"


class AssetClass(enum.StrEnum):
    EQUITY = "equity"
    ETF = "etf"
    CASH = "cash"
    FX = "fx"
    INDEX = "index"
    CRYPTO = "crypto"
    BOND = "bond"
    FUND = "fund"
    FUTURE = "future"
    OPTION = "option"
    PRIVATE = "private"


class RoleName(enum.StrEnum):
    ADMINISTRATOR = "administrator"
    PORTFOLIO_MANAGER = "portfolio_manager"
    ANALYST = "analyst"
    RISK_REVIEWER = "risk_reviewer"
    READ_ONLY = "read_only"


class IncidentType(enum.StrEnum):
    MISSING_PRICE = "missing_price"
    STALE_PRICE = "stale_price"
    EXTREME_RETURN = "extreme_return"
    DUPLICATE_RECORD = "duplicate_record"
    NON_MONOTONIC_DATES = "non_monotonic_dates"
    INVALID_CURRENCY = "invalid_currency"
    INCONSISTENT_SPLIT = "inconsistent_split"
    PRICE_DISCONTINUITY = "price_discontinuity"
    INSUFFICIENT_HISTORY = "insufficient_history"
    PROVIDER_FAILURE = "provider_failure"
    PARTIAL_BATCH = "partial_batch"


class IncidentSeverity(enum.StrEnum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"
