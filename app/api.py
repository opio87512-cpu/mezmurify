from fastapi import APIRouter,Depends,HTTPException,Query
from sqlalchemy.orm import Session,joinedload
from sqlalchemy import select
from app.database import get_db
from app import models
from app.services import search,song_json
from app.security import telegram_identity
router=APIRouter(prefix="/api")
@router.get("/songs")
def songs(q:str="",limit:int=Query(20,ge=1,le=50),offset:int=Query(0,ge=0),db:Session=Depends(get_db)):
    rows=search(db,q,limit,offset); return {"items":[song_json(x) for x in rows],"limit":limit,"offset":offset}
@router.get("/songs/{song_id}")
def song(song_id:int,db:Session=Depends(get_db)):
    x=db.scalar(select(models.Song).options(joinedload(models.Song.artist),joinedload(models.Song.album),joinedload(models.Song.category)).where(models.Song.id==song_id,models.Song.is_published.is_(True)))
    if not x: raise HTTPException(404,"Song not found")
    return song_json(x)
@router.get("/search")
def search_api(q:str=Query(min_length=1),limit:int=Query(20,ge=1,le=50),offset:int=Query(0,ge=0),db:Session=Depends(get_db)):
    rows=search(db,q,limit,offset); return {"items":[song_json(x) for x in rows],"limit":limit,"offset":offset}
@router.get("/artists")
def artists(q:str="",db:Session=Depends(get_db)):
    stmt=select(models.Artist)
    if q: stmt=stmt.where(models.Artist.name.ilike(f"%{q}%"))
    return [{"id":x.id,"name":x.name,"biography":x.biography,"image_url":x.image_url} for x in db.scalars(stmt.order_by(models.Artist.name).limit(50)).all()]
@router.get("/artists/{artist_id}")
def artist(artist_id:int,db:Session=Depends(get_db)):
    x=db.get(models.Artist,artist_id)
    if not x: raise HTTPException(404,"Artist not found")
    return {"id":x.id,"name":x.name,"biography":x.biography,"songs":[song_json(s) for s in sorted(x.songs, key=lambda song: (song.track_number is None, song.track_number or 0, song.title.casefold())) if s.is_published]}
@router.get("/albums")
def albums(q:str="",db:Session=Depends(get_db)):
    stmt=select(models.Album).options(joinedload(models.Album.artist))
    if q: stmt=stmt.where(models.Album.title.ilike(f"%{q}%"))
    return [{"id":x.id,"title":x.title,"artist":x.artist.name if x.artist else None,"cover_url":x.cover_url,"release_year":x.release_year,"total_songs":len(x.songs)} for x in db.scalars(stmt.order_by(models.Album.title).limit(50)).all()]
@router.get("/albums/{album_id}")
def album(album_id:int,db:Session=Depends(get_db)):
    x=db.execute(select(models.Album).options(joinedload(models.Album.artist),joinedload(models.Album.songs)).where(models.Album.id==album_id)).unique().scalar_one_or_none()
    if not x: raise HTTPException(404,"Album not found")
    return {"id":x.id,"title":x.title,"artist":x.artist.name if x.artist else None,"cover_url":x.cover_url,"release_year":x.release_year,"total_songs":len([s for s in x.songs if s.is_published]),"songs":[song_json(s) for s in x.songs if s.is_published]}
@router.get("/categories")
def categories(db:Session=Depends(get_db)):
    return [{"id":x.id,"name":x.name} for x in db.scalars(select(models.Category).order_by(models.Category.name)).all()]
@router.get("/categories/{category_id}")
def category(category_id:int,db:Session=Depends(get_db)):
    x=db.get(models.Category,category_id)
    if not x: raise HTTPException(404,"Category not found")
    return {"id":x.id,"name":x.name,"songs":[song_json(s) for s in x.songs if s.is_published]}
def own_user(db,identity):
    u=db.scalar(select(models.User).where(models.User.telegram_id==int(identity["id"])))
    if not u: raise HTTPException(404,"User not registered")
    return u
def verify_owner(telegram_id,identity):
    if int(identity["id"])!=telegram_id: raise HTTPException(403,"You may only access your own data")
@router.get("/users/{telegram_id}/favorites")
def favorites(telegram_id:int,identity:dict=Depends(telegram_identity),db:Session=Depends(get_db)):
    verify_owner(telegram_id,identity); u=own_user(db,identity)
    rows=db.scalars(select(models.Favorite).where(models.Favorite.user_id==u.id)).all()
    return {"items":[song_json(db.get(models.Song,r.song_id)) for r in rows if db.get(models.Song,r.song_id) and db.get(models.Song,r.song_id).is_published]}
@router.get("/users/{telegram_id}/playlists")
def playlists(telegram_id:int,identity:dict=Depends(telegram_identity),db:Session=Depends(get_db)):
    verify_owner(telegram_id,identity); u=own_user(db,identity)
    return [{"id":p.id,"name":p.name,"songs":[song_json(db.get(models.Song,t.song_id)) for t in p.tracks if db.get(models.Song,t.song_id) and db.get(models.Song,t.song_id).is_published]} for p in u.playlists]
@router.get("/users/{telegram_id}/history")
def history(telegram_id:int,identity:dict=Depends(telegram_identity),db:Session=Depends(get_db)):
    verify_owner(telegram_id,identity); u=own_user(db,identity)
    rows=db.scalars(select(models.ListeningHistory).where(models.ListeningHistory.user_id==u.id).order_by(models.ListeningHistory.played_at.desc()).limit(50)).all()
    return {"items":[song_json(db.get(models.Song,r.song_id)) for r in rows if db.get(models.Song,r.song_id) and db.get(models.Song,r.song_id).is_published]}
