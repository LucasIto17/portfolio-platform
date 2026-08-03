"""Permission keys and the default role -> permission matrix. Seeded into the
`roles` table (see scripts/seed.py); checked at request time via
`app.api.deps.require_permission`.
"""

from app.models.enums import RoleName

PERM_PORTFOLIO_READ = "portfolio:read"
PERM_PORTFOLIO_WRITE = "portfolio:write"
PERM_PORTFOLIO_ARCHIVE = "portfolio:archive"
PERM_POSITION_WRITE = "position:write"
PERM_ANALYTICS_RUN = "analytics:run"
PERM_OPTIMISATION_RUN = "optimisation:run"
PERM_EXPORT_RUN = "export:run"
PERM_ADMIN_MANAGE_USERS = "admin:manage_users"
PERM_AUDIT_READ = "audit:read"
PERM_MARKET_DATA_REFRESH = "market_data:refresh"

ALL_PERMISSIONS = [
    PERM_PORTFOLIO_READ,
    PERM_PORTFOLIO_WRITE,
    PERM_PORTFOLIO_ARCHIVE,
    PERM_POSITION_WRITE,
    PERM_ANALYTICS_RUN,
    PERM_OPTIMISATION_RUN,
    PERM_EXPORT_RUN,
    PERM_ADMIN_MANAGE_USERS,
    PERM_AUDIT_READ,
    PERM_MARKET_DATA_REFRESH,
]

DEFAULT_ROLE_PERMISSIONS: dict[RoleName, dict[str, bool]] = {
    RoleName.ADMINISTRATOR: dict.fromkeys(ALL_PERMISSIONS, True),
    RoleName.PORTFOLIO_MANAGER: {
        PERM_PORTFOLIO_READ: True,
        PERM_PORTFOLIO_WRITE: True,
        PERM_PORTFOLIO_ARCHIVE: True,
        PERM_POSITION_WRITE: True,
        PERM_ANALYTICS_RUN: True,
        PERM_OPTIMISATION_RUN: True,
        PERM_EXPORT_RUN: True,
        PERM_ADMIN_MANAGE_USERS: False,
        PERM_AUDIT_READ: False,
        PERM_MARKET_DATA_REFRESH: True,
    },
    RoleName.ANALYST: {
        PERM_PORTFOLIO_READ: True,
        PERM_PORTFOLIO_WRITE: False,
        PERM_PORTFOLIO_ARCHIVE: False,
        PERM_POSITION_WRITE: False,
        PERM_ANALYTICS_RUN: True,
        PERM_OPTIMISATION_RUN: True,
        PERM_EXPORT_RUN: True,
        PERM_ADMIN_MANAGE_USERS: False,
        PERM_AUDIT_READ: False,
        PERM_MARKET_DATA_REFRESH: False,
    },
    RoleName.RISK_REVIEWER: {
        PERM_PORTFOLIO_READ: True,
        PERM_PORTFOLIO_WRITE: False,
        PERM_PORTFOLIO_ARCHIVE: False,
        PERM_POSITION_WRITE: False,
        PERM_ANALYTICS_RUN: True,
        PERM_OPTIMISATION_RUN: False,
        PERM_EXPORT_RUN: True,
        PERM_ADMIN_MANAGE_USERS: False,
        PERM_AUDIT_READ: True,
        PERM_MARKET_DATA_REFRESH: False,
    },
    RoleName.READ_ONLY: {
        PERM_PORTFOLIO_READ: True,
        PERM_PORTFOLIO_WRITE: False,
        PERM_PORTFOLIO_ARCHIVE: False,
        PERM_POSITION_WRITE: False,
        PERM_ANALYTICS_RUN: False,
        PERM_OPTIMISATION_RUN: False,
        PERM_EXPORT_RUN: False,
        PERM_ADMIN_MANAGE_USERS: False,
        PERM_AUDIT_READ: False,
        PERM_MARKET_DATA_REFRESH: False,
    },
}
