"""Merge the featured-submissions and song-track-number migration branches."""

revision = "0005_merge_migration_heads"
down_revision = ("0004_telegram_id_bigint", "0002_song_track_number")
branch_labels = None
depends_on = None


def upgrade():
    pass


def downgrade():
    pass
