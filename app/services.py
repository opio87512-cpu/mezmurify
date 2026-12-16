from sqlalchemy import select,or_
from sqlalchemy.orm import Session,joinedload
from app import models
CATEGORIES=["Ethiopian Orthodox Mezmur","Saint-related Mezmur","Kidist Mariam Mezmur","Jesus Christ Mezmur","Holy Trinity Mezmur","Christmas (Gena)","Epiphany (Timket)","Easter (Fasika)","Holy Week (Semune Himamat)","Traditional Orthodox spiritual songs","Children's Orthodox songs","Modern Orthodox Mezmur"]
def seed(db):
    names=set(db.scalars(select(models.Category.name)).all())
    for n in CATEGORIES:
        if n not in names: db.add(models.Category(name=n))
    db.commit()
def register(db,tid,username,first):
    u=db.scalar(select(models.User).where(models.User.telegram_id==tid))
    if not u: u=models.User(telegram_id=tid,username=username,first_name=first); db.add(u)
    else: u.username=username; u.first_name=first
    db.commit(); db.refresh(u); return u
def search(db,q="",limit=20,offset=0):
    s=select(models.Song).options(joinedload(models.Song.artist),joinedload(models.Song.album),joinedload(models.Song.category)).where(models.Song.is_published.is_(True))
    if q:
        t=f"%{q.strip()}%"
        s=s.outerjoin(models.Artist).outerjoin(models.Album).outerjoin(models.Category).where(or_(models.Song.title.ilike(t),models.Song.title_am.ilike(t),models.Song.title_geez.ilike(t),models.Artist.name.ilike(t),models.Album.title.ilike(t),models.Category.name.ilike(t)))
    return list(db.scalars(s.order_by(models.Song.title).offset(offset).limit(min(limit,50))).unique().all())
def song_json(s):
    return {"id":s.id,"title":s.title,"title_am":s.title_am,"title_geez":s.title_geez,"artist":s.artist.name if s.artist else None,"album":s.album.title if s.album else None,"category":s.category.name if s.category else None,"duration_seconds":s.duration_seconds,"cover_url":s.cover_url or (s.album.cover_url if s.album else None)}
def favorite(db,uid,sid):
    f=db.scalar(select(models.Favorite).where(models.Favorite.user_id==uid,models.Favorite.song_id==sid))
    if f: db.delete(f); db.commit(); return False
    db.add(models.Favorite(user_id=uid,song_id=sid)); db.commit(); return True
