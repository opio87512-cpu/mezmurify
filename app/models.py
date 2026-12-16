from datetime import datetime,timezone
from sqlalchemy import String,Text,Integer,BigInteger,Boolean,DateTime,ForeignKey,UniqueConstraint,Index
from sqlalchemy.orm import Mapped,mapped_column,relationship
from app.database import Base
def now(): return datetime.now(timezone.utc)
class User(Base):
    __tablename__="users"
    id:Mapped[int]=mapped_column(primary_key=True); telegram_id:Mapped[int]=mapped_column(BigInteger,unique=True,index=True)
    username:Mapped[str|None]=mapped_column(String(64)); first_name:Mapped[str]=mapped_column(String(128),default="")
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now)
    favorites=relationship("Favorite",cascade="all,delete-orphan"); playlists=relationship("Playlist",cascade="all,delete-orphan")
class Artist(Base):
    __tablename__="artists"
    id:Mapped[int]=mapped_column(primary_key=True); name:Mapped[str]=mapped_column(String(200),unique=True,index=True)
    biography:Mapped[str|None]=mapped_column(Text); image_url:Mapped[str|None]=mapped_column(String(1000))
    songs=relationship("Song",back_populates="artist")
class Album(Base):
    __tablename__="albums"
    id:Mapped[int]=mapped_column(primary_key=True); title:Mapped[str]=mapped_column(String(250),index=True)
    artist_id:Mapped[int|None]=mapped_column(ForeignKey("artists.id",ondelete="SET NULL"))
    cover_url:Mapped[str|None]=mapped_column(String(1000)); release_year:Mapped[int|None]=mapped_column(Integer)
    artist=relationship("Artist"); songs=relationship("Song",back_populates="album")
class Category(Base):
    __tablename__="categories"
    id:Mapped[int]=mapped_column(primary_key=True); name:Mapped[str]=mapped_column(String(180),unique=True,index=True)
    songs=relationship("Song",back_populates="category")
class Song(Base):
    __tablename__="songs"
    id:Mapped[int]=mapped_column(primary_key=True); title:Mapped[str]=mapped_column(String(250),index=True)
    title_am:Mapped[str|None]=mapped_column(String(250),index=True); title_geez:Mapped[str|None]=mapped_column(String(250),index=True)
    artist_id:Mapped[int|None]=mapped_column(ForeignKey("artists.id",ondelete="SET NULL")); album_id:Mapped[int|None]=mapped_column(ForeignKey("albums.id",ondelete="SET NULL")); category_id:Mapped[int|None]=mapped_column(ForeignKey("categories.id",ondelete="SET NULL"))
    telegram_file_id:Mapped[str]=mapped_column(Text); telegram_file_unique_id:Mapped[str|None]=mapped_column(String(256),unique=True)
    duration_seconds:Mapped[int|None]=mapped_column(Integer); track_number:Mapped[int|None]=mapped_column(Integer); cover_url:Mapped[str|None]=mapped_column(String(1000)); description:Mapped[str|None]=mapped_column(Text)
    is_published:Mapped[bool]=mapped_column(Boolean,default=True,index=True); created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now)
    artist=relationship("Artist",back_populates="songs"); album=relationship("Album",back_populates="songs"); category=relationship("Category",back_populates="songs")
    __table_args__=(Index("ix_song_title_artist","title","artist_id"),)
class Favorite(Base):
    __tablename__="favorites"
    id:Mapped[int]=mapped_column(primary_key=True); user_id:Mapped[int]=mapped_column(ForeignKey("users.id",ondelete="CASCADE")); song_id:Mapped[int]=mapped_column(ForeignKey("songs.id",ondelete="CASCADE"))
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now); __table_args__=(UniqueConstraint("user_id","song_id",name="uq_favorite_user_song"),)
class Playlist(Base):
    __tablename__="playlists"
    id:Mapped[int]=mapped_column(primary_key=True); user_id:Mapped[int]=mapped_column(ForeignKey("users.id",ondelete="CASCADE"),index=True); name:Mapped[str]=mapped_column(String(120)); created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now)
    tracks=relationship("PlaylistSong",cascade="all,delete-orphan",order_by="PlaylistSong.position")
class PlaylistSong(Base):
    __tablename__="playlist_songs"
    id:Mapped[int]=mapped_column(primary_key=True); playlist_id:Mapped[int]=mapped_column(ForeignKey("playlists.id",ondelete="CASCADE"),index=True); song_id:Mapped[int]=mapped_column(ForeignKey("songs.id",ondelete="CASCADE")); position:Mapped[int]=mapped_column(Integer,default=0)
    __table_args__=(UniqueConstraint("playlist_id","song_id",name="uq_playlist_song"),)
class ListeningHistory(Base):
    __tablename__="listening_history"
    id:Mapped[int]=mapped_column(primary_key=True); user_id:Mapped[int]=mapped_column(ForeignKey("users.id",ondelete="CASCADE"),index=True); song_id:Mapped[int]=mapped_column(ForeignKey("songs.id",ondelete="CASCADE")); played_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now,index=True)

class FeaturedSong(Base):
    __tablename__="featured_songs"
    id:Mapped[int]=mapped_column(primary_key=True)
    song_id:Mapped[int]=mapped_column(ForeignKey("songs.id",ondelete="CASCADE"),unique=True)
    featured_date:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now,index=True)
    active:Mapped[bool]=mapped_column(Boolean,default=True,index=True)
    song=relationship("Song")
class SongSubmission(Base):
    __tablename__="song_submissions"
    id:Mapped[int]=mapped_column(primary_key=True)
    submitted_by:Mapped[int]=mapped_column(ForeignKey("users.id",ondelete="CASCADE"),index=True)
    title:Mapped[str]=mapped_column(String(250))
    artist_name:Mapped[str|None]=mapped_column(String(200))
    telegram_file_id:Mapped[str]=mapped_column(Text)
    telegram_file_unique_id:Mapped[str|None]=mapped_column(String(256),unique=True)
    status:Mapped[str]=mapped_column(String(20),default="pending",index=True)
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now)

class ProcessedUpdate(Base):
    __tablename__="processed_updates"
    update_id:Mapped[int]=mapped_column(primary_key=True)
    processed_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=now,index=True)
