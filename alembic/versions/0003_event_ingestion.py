"""Add stream observation state and the transactional event outbox."""
from alembic import op
import sqlalchemy as sa

revision = "0003_event_ingestion"
down_revision = "0002_llm_usage"
branch_labels = None
depends_on = None


def upgrade():
    # The legacy initial revision creates the current ORM metadata on fresh databases.
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table("customer_stream_state"):
        op.create_table(
            "customer_stream_state",
            sa.Column("customer_pk", sa.String(36), sa.ForeignKey("customers.id", ondelete="CASCADE"), primary_key=True),
            sa.Column("observation_start", sa.DateTime(timezone=True), nullable=False),
            sa.Column("watermark", sa.DateTime(timezone=True)),
        )
    if not inspector.has_table("event_outbox"):
        op.create_table(
            "event_outbox",
            sa.Column("event_id", sa.String(180), sa.ForeignKey("customer_events.id", ondelete="CASCADE"), primary_key=True),
            sa.Column("partition_key", sa.String(197), nullable=False),
            sa.Column("payload", sa.JSON(), nullable=False),
            sa.Column("attempts", sa.Integer(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("last_attempt_at", sa.DateTime(timezone=True)),
            sa.Column("published_at", sa.DateTime(timezone=True)),
            sa.Column("last_error", sa.String(250)),
        )
        op.create_index("ix_event_outbox_pending", "event_outbox", ["published_at", "created_at"])


def downgrade():
    op.drop_table("event_outbox")
    op.drop_table("customer_stream_state")
