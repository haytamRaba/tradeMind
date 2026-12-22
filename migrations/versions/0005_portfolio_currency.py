"""Record the currency used by each paper portfolio."""

from alembic import op
import sqlalchemy as sa

revision = "0005_portfolio_currency"
down_revision = "0004_analysis_signals"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("paper_portfolios", sa.Column("currency", sa.String(3), nullable=False, server_default="USD"))
    op.execute("UPDATE paper_portfolios SET currency = 'MAD' WHERE name LIKE 'demo-%'")


def downgrade() -> None:
    op.drop_column("paper_portfolios", "currency")
