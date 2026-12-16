"""Add daily featured songs and moderated user submissions."""
from alembic import op
from app.database import Base
from app import models
revision="0002_featured_submissions"
down_revision="0001_initial"
branch_labels=None
depends_on=None
def upgrade():
    Base.metadata.create_all(bind=op.get_bind(),tables=[models.FeaturedSong.__table__,models.SongSubmission.__table__])
def downgrade():
    op.drop_table("song_submissions")
    op.drop_table("featured_songs")
