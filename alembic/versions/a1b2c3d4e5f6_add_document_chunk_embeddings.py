"""Add embedding JSONB column for document_chunks (Stage 6).

Revision ID: a1b2c3d4e5f6
Revises: d5df7dcba761
Create Date: 2026-09-08

Embeddings are stored as JSONB float arrays for portability across local
Postgres installs. Docker Compose still uses pgvector/pgvector:pg16 so a
native vector index can be added later without changing the RAG API.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "a1b2c3d4e5f6"
down_revision: str | None = "d5df7dcba761"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "document_chunks",
        sa.Column("embedding", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("document_chunks", "embedding")
