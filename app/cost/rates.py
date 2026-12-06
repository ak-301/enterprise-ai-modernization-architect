"""ASSUMED cost rates and multipliers (not Azure invoices).

Interview rule: every number here is a published model assumption.
Stakeholders can challenge inputs; the LLM must not invent rates.
"""

from __future__ import annotations

from app.models.enums import ModernizationStrategy

COST_DISCLAIMER = (
    "ASSUMED synthetic cost model — not Azure Cost Management, not measured bills."
)

CURRENCY = "USD"

# Band shape around each category base (transparent uncertainty).
LOW_FACTOR = 0.75
HIGH_FACTOR = 1.45

# Monthly run-rate bases (USD) per size unit.
COMPUTE_MONTHLY_BASE = 400.0
STORAGE_MONTHLY_BASE = 80.0
DATABASE_MONTHLY_BASE = 250.0
NETWORKING_MONTHLY_PER_EDGE = 40.0
OPERATIONAL_MONTHLY_BASE = 300.0

# One-time migration effort bases (USD) per size unit.
ENGINEERING_ONE_TIME_BASE = 25_000.0
TESTING_ONE_TIME_BASE = 12_000.0
MIGRATION_ONE_TIME_BASE = 18_000.0

# Extra one-time when replacing / repurchasing (licenses, cutover).
REPLACE_LICENSE_ONE_TIME = 40_000.0

SENSITIVE_DATA_DB_MULT = 1.4
MAINFRAME_EFFORT_MULT = 1.5

CRITICALITY_MULT: dict[str, float] = {
    "low": 0.75,
    "medium": 1.0,
    "high": 1.25,
    "critical": 1.5,
}

# Strategy multipliers on one-time effort.
STRATEGY_ONE_TIME_MULT: dict[str, float] = {
    ModernizationStrategy.RETAIN.value: 0.15,
    ModernizationStrategy.RETIRE.value: 0.35,
    ModernizationStrategy.REHOST.value: 0.85,
    ModernizationStrategy.REPLATFORM.value: 1.15,
    ModernizationStrategy.REFACTOR.value: 1.55,
    ModernizationStrategy.REPURCHASE.value: 1.25,
    ModernizationStrategy.REPLACE.value: 1.4,
}

# Strategy multipliers on monthly cloud/ops run-rate.
STRATEGY_MONTHLY_MULT: dict[str, float] = {
    ModernizationStrategy.RETAIN.value: 0.55,
    ModernizationStrategy.RETIRE.value: 0.05,
    ModernizationStrategy.REHOST.value: 1.0,
    ModernizationStrategy.REPLATFORM.value: 1.1,
    ModernizationStrategy.REFACTOR.value: 1.2,
    ModernizationStrategy.REPURCHASE.value: 1.35,
    ModernizationStrategy.REPLACE.value: 1.15,
}

COST_CATEGORIES = (
    "compute",
    "storage",
    "database",
    "networking",
    "engineering",
    "testing",
    "migration",
    "operational",
)

ONE_TIME_CATEGORIES = frozenset({"engineering", "testing", "migration", "replace_license"})
MONTHLY_CATEGORIES = frozenset(
    {"compute", "storage", "database", "networking", "operational"}
)


def published_assumptions() -> list[str]:
    """Human-readable assumption list for reports and ORM text field."""
    return [
        COST_DISCLAIMER,
        f"currency={CURRENCY}",
        f"band_factors low={LOW_FACTOR} high={HIGH_FACTOR}",
        (
            "size_units = 1 + 0.4*services + 0.6*databases + 0.25*apis "
            "+ 0.2*(in_degree+out_degree)"
        ),
        f"compute_monthly_base={COMPUTE_MONTHLY_BASE}",
        f"storage_monthly_base={STORAGE_MONTHLY_BASE}",
        f"database_monthly_base={DATABASE_MONTHLY_BASE}",
        f"networking_monthly_per_edge={NETWORKING_MONTHLY_PER_EDGE}",
        f"operational_monthly_base={OPERATIONAL_MONTHLY_BASE}",
        f"engineering_one_time_base={ENGINEERING_ONE_TIME_BASE}",
        f"testing_one_time_base={TESTING_ONE_TIME_BASE}",
        f"migration_one_time_base={MIGRATION_ONE_TIME_BASE}",
        f"replace_license_one_time={REPLACE_LICENSE_ONE_TIME}",
        f"sensitive_data_db_mult={SENSITIVE_DATA_DB_MULT}",
        f"mainframe_effort_mult={MAINFRAME_EFFORT_MULT}",
        f"criticality_mult={CRITICALITY_MULT}",
        f"strategy_one_time_mult={STRATEGY_ONE_TIME_MULT}",
        f"strategy_monthly_mult={STRATEGY_MONTHLY_MULT}",
    ]
