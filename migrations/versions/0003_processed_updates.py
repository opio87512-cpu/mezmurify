"""Track Telegram update IDs to avoid processing webhook retries twice."""
from alembic import op
from app.database import Base
from app import models
revision="0003_processed_updates"
down_revision="0002_featured_submissions"
branch_labels=None
depends_on=None
def upgrade():
    Base.metadata.create_all(bind=op.get_bind(),tables=[models.ProcessedUpdate.__table__])
def downgrade():
    op.drop_table("processed_updates")
