"""Add optional album track numbering to songs."""
from alembic import op
import sqlalchemy as sa

revision = "0002_song_track_number"
down_revision = "0001_initial"
branch_labels = None
depends_on = None

def upgrade():
    bind = op.get_bind()
    columns = {column["name"] for column in sa.inspect(bind).get_columns("songs")}
    if "track_number" not in columns:
        op.add_column("songs", sa.Column("track_number", sa.Integer(), nullable=True))

def downgrade():
    bind = op.get_bind()
    columns = {column["name"] for column in sa.inspect(bind).get_columns("songs")}
    if "track_number" in columns:
        op.drop_column("songs", "track_number")
