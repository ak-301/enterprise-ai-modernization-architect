"""Stage 11 — thin agent tool wrappers over the deterministic engines.

Every tool defaults to the synthetic Acme file path. Pass ``session=`` (and
``project_id=``) to run against persisted PostgreSQL inventory instead.
"""

from app.tools.engines import (
    calculate_cost,
    calculate_risk,
    evaluate_modernization_strategy,
    generate_migration_wave,
)
from app.tools.inventory import get_application, query_dependency_graph, search_dependencies
from app.tools.knowledge import retrieve_architecture_docs
from app.tools.portfolio import DEFAULT_PROJECT_ID, ProjectNotFoundError, project_in_db

TOOL_REGISTRY = {
    "get_application": get_application,
    "search_dependencies": search_dependencies,
    "query_dependency_graph": query_dependency_graph,
    "retrieve_architecture_docs": retrieve_architecture_docs,
    "evaluate_modernization_strategy": evaluate_modernization_strategy,
    "calculate_risk": calculate_risk,
    "calculate_cost": calculate_cost,
    "generate_migration_wave": generate_migration_wave,
}

__all__ = [
    "DEFAULT_PROJECT_ID",
    "TOOL_REGISTRY",
    "ProjectNotFoundError",
    "calculate_cost",
    "calculate_risk",
    "evaluate_modernization_strategy",
    "generate_migration_wave",
    "get_application",
    "project_in_db",
    "query_dependency_graph",
    "retrieve_architecture_docs",
    "search_dependencies",
]
