"""Add query indexes and the alert history table."""

from alembic import op
import sqlalchemy as sa

revision = "0003_alerts_and_indexes"
down_revision = "0002_paper_trading"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index(
        "ix_historical_prices_stock_timestamp",
        "historical_prices",
        ["stock_id", "timestamp"],
    )
    op.create_index(
        "ix_paper_orders_portfolio_created_at",
        "paper_orders",
        ["portfolio_id", "created_at"],
    )
    op.create_table(
        "alerts",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("severity", sa.String(length=10), nullable=False),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("ticker", sa.String(length=12), nullable=True),
        sa.Column("payload", sa.Text(), nullable=True),
        sa.Column("acknowledged", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "severity IN ('INFO', 'WARNING', 'CRITICAL')",
            name="valid_alert_severity",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_alerts"),
    )
    op.create_index("ix_alerts_created_at", "alerts", ["created_at"])
    op.create_index(
        "ix_alerts_acknowledged_created_at",
        "alerts",
        ["acknowledged", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_alerts_acknowledged_created_at", table_name="alerts")
    op.drop_index("ix_alerts_created_at", table_name="alerts")
    op.drop_table("alerts")
    op.drop_index(
        "ix_paper_orders_portfolio_created_at", table_name="paper_orders"
    )
    op.drop_index(
        "ix_historical_prices_stock_timestamp", table_name="historical_prices"
    )
