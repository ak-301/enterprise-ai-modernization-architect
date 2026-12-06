"""Deterministic per-application cost estimation."""

from __future__ import annotations

from typing import Any

from app.cost.models import ApplicationCostEstimate, CategoryLine, CostBand
from app.cost.rates import (
    COMPUTE_MONTHLY_BASE,
    COST_DISCLAIMER,
    CRITICALITY_MULT,
    CURRENCY,
    DATABASE_MONTHLY_BASE,
    ENGINEERING_ONE_TIME_BASE,
    HIGH_FACTOR,
    LOW_FACTOR,
    MAINFRAME_EFFORT_MULT,
    MIGRATION_ONE_TIME_BASE,
    NETWORKING_MONTHLY_PER_EDGE,
    OPERATIONAL_MONTHLY_BASE,
    REPLACE_LICENSE_ONE_TIME,
    SENSITIVE_DATA_DB_MULT,
    STORAGE_MONTHLY_BASE,
    STRATEGY_MONTHLY_MULT,
    STRATEGY_ONE_TIME_MULT,
    TESTING_ONE_TIME_BASE,
    published_assumptions,
)
from app.models.enums import ModernizationStrategy


def size_units(
    *,
    service_count: int = 0,
    database_count: int = 0,
    api_count: int = 0,
    in_degree: int = 0,
    out_degree: int = 0,
) -> float:
    return (
        1.0
        + 0.4 * service_count
        + 0.6 * database_count
        + 0.25 * api_count
        + 0.2 * (in_degree + out_degree)
    )


def band_from_base(base: float) -> CostBand:
    base = max(0.0, float(base))
    return CostBand(
        low=round(base * LOW_FACTOR, 2),
        base=round(base, 2),
        high=round(base * HIGH_FACTOR, 2),
    )


def estimate_confidence(
    app: dict[str, Any],
    *,
    strategy: str,
    catalog_status: str | None = None,
) -> float:
    """ASSUMED-model confidence — never claim invoice accuracy."""
    confidence = 0.7
    if not app.get("version"):
        confidence -= 0.1
    if catalog_status in {"unsupported", "end_of_support", "unknown"}:
        confidence -= 0.1
    if strategy in {
        ModernizationStrategy.REPLACE.value,
        ModernizationStrategy.REPURCHASE.value,
    }:
        confidence -= 0.05
    if strategy == ModernizationStrategy.RETAIN.value:
        confidence -= 0.05
    return max(0.35, min(0.85, round(confidence, 3)))


def estimate_application_cost(
    app: dict[str, Any],
    *,
    strategy: str,
    service_count: int = 0,
    database_count: int = 0,
    api_count: int = 0,
    in_degree: int = 0,
    out_degree: int = 0,
    has_sensitive_database: bool = False,
    catalog_status: str | None = None,
) -> ApplicationCostEstimate:
    """Compute ASSUMED low/base/high one-time and monthly costs."""
    app_id = str(app["application_id"])
    name = str(app.get("application_name") or app.get("name") or "")
    criticality = str(app.get("criticality") or "medium").lower()
    deployment = str(app.get("deployment_model") or "").lower()
    strategy_key = strategy.lower()

    units = size_units(
        service_count=service_count,
        database_count=database_count,
        api_count=api_count,
        in_degree=in_degree,
        out_degree=out_degree,
    )
    crit_mult = CRITICALITY_MULT.get(criticality, 1.0)
    one_time_mult = STRATEGY_ONE_TIME_MULT.get(strategy_key, 1.0)
    monthly_mult = STRATEGY_MONTHLY_MULT.get(strategy_key, 1.0)
    mainframe_mult = MAINFRAME_EFFORT_MULT if deployment == "mainframe" else 1.0
    db_mult = SENSITIVE_DATA_DB_MULT if has_sensitive_database else 1.0

    edges = max(in_degree + out_degree, 0)

    compute_base = COMPUTE_MONTHLY_BASE * units * crit_mult * monthly_mult
    storage_base = STORAGE_MONTHLY_BASE * units * monthly_mult
    database_base = (
        DATABASE_MONTHLY_BASE * max(database_count, 1) * units * 0.5 * db_mult * monthly_mult
    )
    networking_base = NETWORKING_MONTHLY_PER_EDGE * max(edges, 1) * monthly_mult
    operational_base = OPERATIONAL_MONTHLY_BASE * units * crit_mult * monthly_mult

    engineering_base = (
        ENGINEERING_ONE_TIME_BASE * units * crit_mult * one_time_mult * mainframe_mult
    )
    testing_base = TESTING_ONE_TIME_BASE * units * one_time_mult * mainframe_mult
    migration_base = MIGRATION_ONE_TIME_BASE * units * one_time_mult * mainframe_mult

    categories: list[CategoryLine] = [
        CategoryLine("compute", "monthly", band_from_base(compute_base)),
        CategoryLine("storage", "monthly", band_from_base(storage_base)),
        CategoryLine("database", "monthly", band_from_base(database_base)),
        CategoryLine("networking", "monthly", band_from_base(networking_base)),
        CategoryLine("operational", "monthly", band_from_base(operational_base)),
        CategoryLine("engineering", "one_time", band_from_base(engineering_base)),
        CategoryLine("testing", "one_time", band_from_base(testing_base)),
        CategoryLine("migration", "one_time", band_from_base(migration_base)),
    ]

    if strategy_key in {
        ModernizationStrategy.REPLACE.value,
        ModernizationStrategy.REPURCHASE.value,
    }:
        license_base = REPLACE_LICENSE_ONE_TIME * crit_mult
        categories.append(
            CategoryLine("replace_license", "one_time", band_from_base(license_base))
        )

    one_time = _sum_lines(categories, cadence="one_time")
    monthly = _sum_lines(categories, cadence="monthly")

    assumptions = [
        COST_DISCLAIMER,
        f"application_id={app_id}",
        f"strategy={strategy_key}",
        f"size_units={round(units, 3)}",
        f"criticality_mult={crit_mult}",
        f"strategy_one_time_mult={one_time_mult}",
        f"strategy_monthly_mult={monthly_mult}",
        f"mainframe_effort_mult={mainframe_mult}",
        f"sensitive_data_db_mult={db_mult}",
        f"service_count={service_count}",
        f"database_count={database_count}",
        f"api_count={api_count}",
        f"in_degree={in_degree}",
        f"out_degree={out_degree}",
        *published_assumptions()[1:],
    ]

    return ApplicationCostEstimate(
        application_id=app_id,
        name=name,
        criticality=criticality,
        strategy=strategy_key,
        currency=CURRENCY,
        one_time=one_time,
        monthly=monthly,
        confidence=estimate_confidence(
            app, strategy=strategy_key, catalog_status=catalog_status
        ),
        assumptions=assumptions,
        categories=categories,
        size_units=units,
    )


def _sum_lines(categories: list[CategoryLine], *, cadence: str) -> CostBand:
    low = base = high = 0.0
    for line in categories:
        if line.cadence != cadence:
            continue
        low += line.band.low
        base += line.band.base
        high += line.band.high
    return CostBand(low=round(low, 2), base=round(base, 2), high=round(high, 2))
