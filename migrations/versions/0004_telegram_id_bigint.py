"""Widen Telegram user IDs to PostgreSQL BIGINT."""
from alembic import op
import sqlalchemy as sa

revision = "0004_telegram_id_bigint"
down_revision = "0003_processed_updates"
branch_labels = None
depends_on = None


def upgrade():
    op.alter_column(
        "users",
        "telegram_id",
        existing_type=sa.Integer(),
        type_=sa.BigInteger(),
        existing_nullable=False,
    )


def downgrade():
    # Reverting can fail if any stored Telegram ID exceeds INTEGER's range.
    op.alter_column(
        "users",
        "telegram_id",
        existing_type=sa.BigInteger(),
        type_=sa.Integer(),
        existing_nullable=False,
    )
