from app import models
from app.services import register,search,favorite
def fixture_song(db):
    u=register(db,987654,"tester","Test")
    a=models.Artist(name="Test Artist"); db.add(a); db.flush()
    s=models.Song(title="Selam Mezmur",artist_id=a.id,telegram_file_id="tg-file",is_published=True); db.add(s); db.commit(); db.refresh(s)
    return u,s
def test_register_idempotent(db):
    a=register(db,987654,"one","One"); b=register(db,987654,"two","Two")
    assert a.id==b.id and b.first_name=="Two"
def test_search_song_and_artist(db):
    _,s=fixture_song(db)
    assert search(db,"selam")[0].id==s.id
    assert search(db,"Test Artist")[0].id==s.id
def test_favorite_toggle(db):
    u,s=fixture_song(db)
    assert favorite(db,u.id,s.id) is True
    assert favorite(db,u.id,s.id) is False
