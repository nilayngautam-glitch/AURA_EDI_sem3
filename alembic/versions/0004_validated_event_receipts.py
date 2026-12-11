"""Add durable validated-event receipts and analysis links."""
from alembic import op
import sqlalchemy as sa

revision = "0004_validated_event_receipts"
down_revision = "0003_event_ingestion"
branch_labels = None
depends_on = None


def upgrade():
    # Fresh databases already see the current ORM metadata in the initial revision.
    if not sa.inspect(op.get_bind()).has_table("validated_event_receipts"):
        op.create_table(
            "validated_event_receipts",
            sa.Column("event_id", sa.String(180), sa.ForeignKey("customer_events.id", ondelete="CASCADE"), primary_key=True),
            sa.Column("analysis_run_id", sa.String(36), sa.ForeignKey("analysis_runs.id", ondelete="CASCADE")),
            sa.Column("eligible", sa.Boolean(), nullable=False),
            sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_validated_receipts_pending", "validated_event_receipts",
                        ["analysis_run_id", "eligible", "received_at"])


def downgrade():
    op.drop_table("validated_event_receipts")
