"""Add S3 ETag and chunk versioning/conflict-resolution metadata."""
from alembic import op
import sqlalchemy as sa

revision = "002_chunk_versioning"
down_revision = "001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("documents", sa.Column("etag", sa.String(128), nullable=True))
    op.add_column("document_chunks", sa.Column("version", sa.Integer, server_default="1", nullable=False))
    op.add_column("document_chunks", sa.Column("effective_date", sa.Date, server_default=sa.func.current_date(), nullable=False))
    op.add_column("document_chunks", sa.Column("status", sa.String(16), server_default="active", nullable=False))
    op.add_column("document_chunks", sa.Column("is_latest", sa.Boolean, server_default=sa.true(), nullable=False))
    op.add_column("document_chunks", sa.Column("department", sa.String(64), nullable=True))


def downgrade() -> None:
    op.drop_column("document_chunks", "department")
    op.drop_column("document_chunks", "is_latest")
    op.drop_column("document_chunks", "status")
    op.drop_column("document_chunks", "effective_date")
    op.drop_column("document_chunks", "version")
    op.drop_column("documents", "etag")
