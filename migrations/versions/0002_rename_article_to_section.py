from collections.abc import Sequence

from alembic import op

revision: str = "0002"
down_revision: str | Sequence[str] | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column("chunks", "article", new_column_name="section")


def downgrade() -> None:
    op.alter_column("chunks", "section", new_column_name="article")
