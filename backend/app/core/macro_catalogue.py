"""Curated starter macro-series catalogue, used only to seed the
`macro_series_definitions` table (see scripts/seed.py). Business logic reads
the table, never this list directly, so operators can edit the catalogue
without a code change.
"""

STARTER_MACRO_CATALOGUE: list[dict[str, str]] = [
    {
        "series_code": "DFF",
        "display_name": "Effective Federal Funds Rate",
        "units": "Percent",
        "frequency": "daily",
        "category": "rates",
    },
    {
        "series_code": "DGS3MO",
        "display_name": "3-Month Treasury Yield",
        "units": "Percent",
        "frequency": "daily",
        "category": "rates",
    },
    {
        "series_code": "DGS2",
        "display_name": "2-Year Treasury Yield",
        "units": "Percent",
        "frequency": "daily",
        "category": "rates",
    },
    {
        "series_code": "DGS10",
        "display_name": "10-Year Treasury Yield",
        "units": "Percent",
        "frequency": "daily",
        "category": "rates",
    },
    {
        "series_code": "DGS30",
        "display_name": "30-Year Treasury Yield",
        "units": "Percent",
        "frequency": "daily",
        "category": "rates",
    },
    {
        "series_code": "CPIAUCSL",
        "display_name": "CPI (All Urban Consumers)",
        "units": "Index 1982-84=100",
        "frequency": "monthly",
        "category": "inflation",
    },
    {
        "series_code": "UNRATE",
        "display_name": "Unemployment Rate",
        "units": "Percent",
        "frequency": "monthly",
        "category": "labor",
    },
    {
        "series_code": "INDPRO",
        "display_name": "Industrial Production Index",
        "units": "Index 2017=100",
        "frequency": "monthly",
        "category": "activity",
    },
    {
        "series_code": "GDPC1",
        "display_name": "Real Gross Domestic Product",
        "units": "Billions of Chained 2017 Dollars",
        "frequency": "quarterly",
        "category": "activity",
    },
    {
        "series_code": "BAMLH0A0HYM2",
        "display_name": "High-Yield Credit Spread (OAS)",
        "units": "Percent",
        "frequency": "daily",
        "category": "credit",
    },
    {
        "series_code": "NFCI",
        "display_name": "Chicago Fed National Financial Conditions Index",
        "units": "Index",
        "frequency": "weekly",
        "category": "financial_conditions",
    },
    {
        "series_code": "USREC",
        "display_name": "NBER Recession Indicator",
        "units": "Binary (1=recession)",
        "frequency": "monthly",
        "category": "recession",
    },
    {
        "series_code": "M2SL",
        "display_name": "M2 Money Supply",
        "units": "Billions of Dollars",
        "frequency": "monthly",
        "category": "money_supply",
    },
    {
        "series_code": "MORTGAGE30US",
        "display_name": "30-Year Fixed Mortgage Rate",
        "units": "Percent",
        "frequency": "weekly",
        "category": "rates",
    },
]
