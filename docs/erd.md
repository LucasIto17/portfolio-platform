# Entity-Relationship Diagram

Tables in **bold** below are implemented in the Phase C vertical slice with full
CRUD + business logic. Others are modeled (SQLAlchemy classes exist, migrations
create the tables) but business logic ships in Phase D.

```mermaid
erDiagram
    ORGANIZATION ||--o{ USER : employs
    ORGANIZATION ||--o{ PORTFOLIO : owns
    USER ||--o{ AUDIT_EVENT : performs
    USER }o--|| ROLE : has

    PORTFOLIO ||--o{ PORTFOLIO_VERSION : "versioned as"
    PORTFOLIO ||--o{ POSITION : contains
    PORTFOLIO ||--o{ CASH_BALANCE : holds
    PORTFOLIO ||--o{ PORTFOLIO_SNAPSHOT : snapshots
    PORTFOLIO ||--o{ CALCULATION_RUN : "analysed by"
    PORTFOLIO ||--o{ OPTIMISATION_RUN : "optimised by"
    PORTFOLIO ||--o{ REBALANCING_PROPOSAL : rebalances
    PORTFOLIO }o--|| BENCHMARK : "compared to"
    PORTFOLIO ||--o{ TRANSACTION : records

    POSITION }o--|| INSTRUMENT : references
    INSTRUMENT ||--o{ INSTRUMENT_IDENTIFIER : has
    INSTRUMENT ||--o{ PRICE_OBSERVATION : "priced by"
    INSTRUMENT ||--o{ CORPORATE_ACTION : "subject to"
    INSTRUMENT }o--|| EXCHANGE : "listed on"
    INSTRUMENT }o--|| CURRENCY : "denominated in"

    REBALANCING_PROPOSAL ||--o{ PROPOSED_TRADE : contains
    OPTIMISATION_RUN ||--o{ CALCULATION_RUN : "based on"
    SCENARIO_DEFINITION ||--o{ SCENARIO_RESULT : produces
    PORTFOLIO ||--o{ SCENARIO_RESULT : "evaluated under"

    CALCULATION_RUN ||--o{ AUDIT_EVENT : "logged as"
    PRICE_OBSERVATION }o--|| DATA_QUALITY_INCIDENT : "may trigger"

    ORGANIZATION {
        uuid id PK
        string name
        timestamptz created_at
    }
    USER {
        uuid id PK
        uuid organization_id FK
        string email
        string hashed_password
        uuid role_id FK
        boolean is_active
        timestamptz created_at
    }
    ROLE {
        uuid id PK
        string name
        jsonb permissions
    }
    PORTFOLIO {
        uuid id PK
        uuid organization_id FK
        uuid owner_user_id FK
        string name
        string base_currency
        string status "active|archived"
        uuid benchmark_id FK
        timestamptz created_at
        timestamptz updated_at
    }
    PORTFOLIO_VERSION {
        uuid id PK
        uuid portfolio_id FK
        int version_number
        jsonb snapshot_of_positions
        string change_reason
        uuid created_by FK
        timestamptz created_at
    }
    INSTRUMENT {
        uuid id PK
        string symbol
        string name
        string asset_class
        string currency
        uuid exchange_id FK
        jsonb metadata
    }
    POSITION {
        uuid id PK
        uuid portfolio_id FK
        uuid instrument_id FK
        numeric quantity
        numeric purchase_price
        numeric target_weight
        string currency
        timestamptz opened_at
    }
    CASH_BALANCE {
        uuid id PK
        uuid portfolio_id FK
        string currency
        numeric amount
    }
    PRICE_OBSERVATION {
        uuid id PK
        uuid instrument_id FK
        string provider
        string field "close|adj_close|open|high|low|volume"
        numeric value
        string currency
        date observation_date
        timestamptz retrieved_at
        string timezone
        boolean is_adjusted
        string source_frequency
        string quality_status
    }
    PORTFOLIO_SNAPSHOT {
        uuid id PK
        uuid portfolio_id FK
        uuid calculation_run_id FK
        jsonb positions_json
        numeric nav
        string base_currency
        timestamptz as_of
        timestamptz created_at
    }
    CALCULATION_RUN {
        uuid id PK
        uuid portfolio_id FK
        uuid benchmark_id FK
        jsonb parameters
        jsonb results
        string software_version
        timestamptz created_at
    }
    AUDIT_EVENT {
        uuid id PK
        uuid organization_id FK
        uuid user_id FK
        string action
        jsonb before
        jsonb after
        string reason
        timestamptz created_at
    }
    DATA_QUALITY_INCIDENT {
        uuid id PK
        uuid instrument_id FK
        string incident_type
        string severity
        jsonb details
        timestamptz detected_at
        timestamptz resolved_at
    }
    BENCHMARK {
        uuid id PK
        string symbol
        string name
    }
```
