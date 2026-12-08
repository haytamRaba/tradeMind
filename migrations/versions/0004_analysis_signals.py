"""Add the analysis_signals table for multi-method buy/hold/sell signals."""

from alembic import op
import sqlalchemy as sa

revision = "0004_analysis_signals"
down_revision = "0003_alerts_and_indexes"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "analysis_signals",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column(
            "stock_id",
            sa.Integer(),
            sa.ForeignKey("stocks.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("ticker", sa.String(length=12), nullable=False),
        sa.Column("method", sa.String(length=32), nullable=False),
        sa.Column("signal", sa.String(length=8), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("price_at_signal", sa.Float(), nullable=True),
        sa.Column(
            "generated_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column("payload", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "signal IN ('BUY', 'HOLD', 'SELL')",
            name="valid_analysis_signal",
        ),
        sa.ForeignKeyConstraint(
            ["stock_id"],
            ["stocks.id"],
            name="fk_analysis_signals_stock_id_stocks",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_analysis_signals"),
    )
    op.create_index(
        "ix_analysis_signals_stock_id", "analysis_signals", ["stock_id"]
    )
    op.create_index(
        "ix_analysis_signals_ticker_generated_at",
        "analysis_signals",
        ["ticker", "generated_at"],
    )
    op.create_index(
        "ix_analysis_signals_method", "analysis_signals", ["method"]
    )


def downgrade() -> None:
    op.drop_index("ix_analysis_signals_method", table_name="analysis_signals")
    op.drop_index(
        "ix_analysis_signals_ticker_generated_at", table_name="analysis_signals"
    )
    op.drop_index("ix_analysis_signals_stock_id", table_name="analysis_signals")
    op.drop_table("analysis_signals")
