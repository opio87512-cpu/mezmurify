from app import models
from app.services import register,create_playlist,add_playlist_song,remove_playlist_song,rename_playlist,delete_playlist,search
from app.security import admin
from app.config import settings

def test_playlist_crud_and_user_isolation(db):
    owner=register(db,10001,"owner","Owner")
    other=register(db,10002,"other","Other")
    song=models.Song(title="Psalm Song",telegram_file_id="tg1")
    db.add(song); db.commit()
    playlist=create_playlist(db,owner.id,"My songs")
    assert add_playlist_song(db,owner.id,playlist.id,song.id)
    assert not add_playlist_song(db,other.id,playlist.id,song.id)
    assert rename_playlist(db,owner.id,playlist.id,"Renamed").name=="Renamed"
    assert remove_playlist_song(db,owner.id,playlist.id,song.id)
    assert delete_playlist(db,owner.id,playlist.id)
    assert not delete_playlist(db,other.id,playlist.id)

def test_search_amharic_and_geez_titles(db):
    register(db,10003,"language","Language")
    song=models.Song(title="English",title_am="ሰላም",title_geez="ሰላም",telegram_file_id="tg2")
    db.add(song); db.commit()
    assert search(db,"ሰላም")[0].id==song.id

def test_admin_id_parser(monkeypatch):
    monkeypatch.setattr(settings,"admin_ids","101, 202")
    assert admin(101)
    assert admin(202)
    assert not admin(303)

def test_featured_and_submission_schema(db):
    user=register(db,10004,"submitter","Submitter")
    song=models.Song(title="Featured",telegram_file_id="tg3")
    db.add(song); db.flush()
    db.add(models.FeaturedSong(song_id=song.id))
    db.add(models.SongSubmission(submitted_by=user.id,title="Pending",telegram_file_id="tg4"))
    db.commit()
    assert db.query(models.FeaturedSong).count()==1
    assert db.query(models.SongSubmission).filter_by(status="pending").count()==1
