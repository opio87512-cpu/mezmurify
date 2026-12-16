from app import models
from app.services import register
def test_playlist_create_and_track_order(db):
    user=register(db,111222,"playlist_user","Playlist")
    first=models.Song(title="First",telegram_file_id="first")
    second=models.Song(title="Second",telegram_file_id="second")
    db.add_all([first,second]); db.flush()
    playlist=models.Playlist(user_id=user.id,name="Test")
    db.add(playlist); db.flush()
    db.add_all([models.PlaylistSong(playlist_id=playlist.id,song_id=first.id,position=0),models.PlaylistSong(playlist_id=playlist.id,song_id=second.id,position=1)])
    db.commit(); db.refresh(playlist)
    assert [track.song_id for track in playlist.tracks]==[first.id,second.id]
    assert playlist.user_id==user.id
