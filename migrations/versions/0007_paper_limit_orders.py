"""Add resting paper limit orders and their execution links."""

from alembic import op
import sqlalchemy as sa

revision = "0007_paper_limit_orders"
down_revision = "0006_paper_execution_fees"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "paper_limit_orders",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("portfolio_id", sa.Integer(), sa.ForeignKey("paper_portfolios.id", ondelete="CASCADE"), nullable=False),
        sa.Column("stock_id", sa.Integer(), sa.ForeignKey("stocks.id", ondelete="CASCADE"), nullable=False),
        sa.Column("client_key", sa.String(64), nullable=False),
        sa.Column("side", sa.String(4), nullable=False),
        sa.Column("status", sa.String(10), nullable=False),
        sa.Column("quantity", sa.Numeric(20, 8), nullable=False),
        sa.Column("filled_quantity", sa.Numeric(20, 8), nullable=False),
        sa.Column("limit_price", sa.Numeric(20, 8), nullable=False),
        sa.Column("stop_loss", sa.Numeric(20, 8)),
        sa.Column("take_profit", sa.Numeric(20, 8)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reason", sa.Text()),
        sa.UniqueConstraint("portfolio_id", "client_key", name="uq_paper_limit_client_key"),
        sa.CheckConstraint("side IN ('BUY', 'SELL')", name="valid_paper_limit_side"),
        sa.CheckConstraint("status IN ('OPEN', 'PARTIAL', 'FILLED', 'CANCELLED', 'REJECTED')", name="valid_paper_limit_status"),
        sa.CheckConstraint("quantity > 0 AND filled_quantity >= 0 AND filled_quantity <= quantity", name="valid_paper_limit_quantity"),
        sa.CheckConstraint("limit_price > 0", name="positive_paper_limit_price"),
    )
    op.create_index("ix_paper_limit_orders_portfolio_id", "paper_limit_orders", ["portfolio_id"])
    op.create_index("ix_paper_limit_orders_stock_id", "paper_limit_orders", ["stock_id"])
    op.create_table(
        "paper_limit_executions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("limit_order_id", sa.Integer(), sa.ForeignKey("paper_limit_orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("paper_order_id", sa.Integer(), sa.ForeignKey("paper_orders.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("bar_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("quantity", sa.Numeric(20, 8), nullable=False),
        sa.UniqueConstraint("limit_order_id", "bar_timestamp", name="uq_paper_limit_bar"),
    )
    op.create_index("ix_paper_limit_executions_limit_order_id", "paper_limit_executions", ["limit_order_id"])


def downgrade() -> None:
    op.drop_table("paper_limit_executions")
    op.drop_table("paper_limit_orders")
