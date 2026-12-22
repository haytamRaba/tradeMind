"""Store simulated execution commissions on paper orders."""

from alembic import op
import sqlalchemy as sa

revision = "0006_paper_execution_fees"
down_revision = "0005_portfolio_currency"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "paper_orders",
        sa.Column("fee", sa.Numeric(20, 8), nullable=False, server_default="0"),
    )


def downgrade() -> None:
    op.drop_column("paper_orders", "fee")
