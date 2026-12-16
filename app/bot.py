import logging
from datetime import datetime,timezone
from telegram import Update,InlineKeyboardButton,InlineKeyboardMarkup,InlineQueryResultCachedAudio,InlineQueryResultArticle,InputTextMessageContent
from telegram.ext import Application,CommandHandler,MessageHandler,CallbackQueryHandler,InlineQueryHandler,ContextTypes,filters
from sqlalchemy import select,func
from app.config import settings
from app.database import SessionLocal
from app import models
from app.services import (register,search,favorite,create_playlist,rename_playlist,delete_playlist,
                          add_playlist_song,remove_playlist_song,clear_history)
from app.security import admin
from app.storage import upload_bytes
log=logging.getLogger(__name__)
PAGE_SIZE=8
def home():
    return InlineKeyboardMarkup([
      [InlineKeyboardButton("🎵 Discover Mezmur",callback_data="m:discover"),InlineKeyboardButton("🔍 Search Music",callback_data="m:search")],
      [InlineKeyboardButton("🎤 Artists",callback_data="m:artists"),InlineKeyboardButton("💿 Albums",callback_data="m:albums")],
      [InlineKeyboardButton("🗂 Categories",callback_data="m:categories"),InlineKeyboardButton("❤️ My Favorites",callback_data="m:favorites")],
      [InlineKeyboardButton("📂 My Playlists",callback_data="m:playlists"),InlineKeyboardButton("🕘 Recently Played",callback_data="m:history")],
      [InlineKeyboardButton("⭐ Recommended",callback_data="m:recommended"),InlineKeyboardButton("🌅 Daily Mezmur",callback_data="m:daily")],
      [InlineKeyboardButton("ℹ️ About",callback_data="m:about")]])
def song_keyboard(song_id):
    return InlineKeyboardMarkup([[InlineKeyboardButton("▶️ Play",callback_data=f"p:{song_id}"),InlineKeyboardButton("❤️ Favorite",callback_data=f"f:{song_id}")],
      [InlineKeyboardButton("ℹ️ Song information",callback_data=f"info:{song_id}")],
      [InlineKeyboardButton("➕ Add to playlist",callback_data=f"choosepl:{song_id}")],[InlineKeyboardButton("🏠 Home",callback_data="m:home")]])
def admin_only(update):
    return bool(update.effective_user and admin(update.effective_user.id))
async def start(update:Update,context:ContextTypes.DEFAULT_TYPE):
    u=update.effective_user
    with SessionLocal() as db: register(db,u.id,u.username,u.first_name or "")
    await update.message.reply_text(f"🙏 Welcome to Mezmurify, {u.first_name or 'friend'}!\nYour Orthodox Mezmur Library. Anytime. Anywhere.\n\nYou can suggest a recording by sending audio with caption: Title | Artist (submissions are reviewed before publishing).",reply_markup=home())
async def send_song_list(target,rows,title,page=0,context=None,use_track_numbers=True):
    rows=[x for x in rows if x and x.is_published]
    if context is not None:
        context.user_data['page_song_ids']=[x.id for x in rows]
        context.user_data['page_title']=title
        context.user_data['page_use_track_numbers']=use_track_numbers
    start=page*PAGE_SIZE; current=rows[start:start+PAGE_SIZE]
    lines=[title]
    buttons=[]
    for s in current:
        display_number = (s.track_number if s.track_number is not None else '—') if use_track_numbers else s.id
        lines.append(f"{display_number}. {s.title} — {s.artist.name if s.artist else 'Unknown artist'}"+(f" · {s.album.title}" if s.album else ""))
        buttons.append([InlineKeyboardButton("▶️ "+s.title[:24],callback_data=f"p:{s.id}"),InlineKeyboardButton("❤️",callback_data=f"f:{s.id}")])
    if not current: lines.append("No songs found yet.")
    nav=[]
    if page>0: nav.append(InlineKeyboardButton("⬅️ Previous",callback_data=f"page:{page-1}"))
    if start+PAGE_SIZE<len(rows): nav.append(InlineKeyboardButton("Next ➡️",callback_data=f"page:{page+1}"))
    if nav: buttons.append(nav)
    buttons.append([InlineKeyboardButton("🏠 Home",callback_data="m:home")])
    await target.reply_text("\n".join(lines),reply_markup=InlineKeyboardMarkup(buttons))
async def menu(update:Update,context:ContextTypes.DEFAULT_TYPE):
    q=update.callback_query; action=q.data[2:]
    await q.answer()
    if action in ("home","about"):
        await q.edit_message_text("Mezmurify — discover and listen to Ethiopian Orthodox Tewahedo Mezmur. Only properly licensed or authorized recordings are published." if action=="about" else "🙏 Choose a Mezmurify feature:",reply_markup=home()); return
    if action=="search":
        context.user_data["search"]=True; await q.message.reply_text("Send a song, artist, album, category, Amharic or Geez title to search."); return
    with SessionLocal() as db:
        u=register(db,q.from_user.id,q.from_user.username,q.from_user.first_name or "")
        if action in ("discover","recommended"):
            rows=search(db,"",100,0)
            if action=="recommended":
                fav_ids=db.scalars(select(models.Favorite.song_id).where(models.Favorite.user_id==u.id)).all()
                fav_artists={s.artist_id for s in db.scalars(select(models.Song).where(models.Song.id.in_(fav_ids))).all() if s.artist_id}
                rows=sorted(rows,key=lambda s:(s.artist_id not in fav_artists,s.title))
            await send_song_list(q.message,rows,"⭐ Recommended Mezmur" if action=="recommended" else "🎵 Discover Mezmur",context=context); return
        if action=="artists":
            xs=db.scalars(select(models.Artist).order_by(models.Artist.name).limit(40)).all()
            buttons=[[InlineKeyboardButton(x.name[:50],callback_data=f"artist:{x.id}")] for x in xs]
            buttons.append([InlineKeyboardButton("🏠 Home",callback_data="m:home")])
            await q.edit_message_text("🎤 Artists\nChoose an artist:",reply_markup=InlineKeyboardMarkup(buttons)); return
        if action=="albums":
            xs=db.scalars(select(models.Album).order_by(models.Album.title).limit(40)).all()
            buttons=[[InlineKeyboardButton(x.title[:50],callback_data=f"album:{x.id}")] for x in xs]
            buttons.append([InlineKeyboardButton("🏠 Home",callback_data="m:home")])
            await q.edit_message_text("💿 Albums\nChoose an album:",reply_markup=InlineKeyboardMarkup(buttons)); return
        if action=="categories":
            xs=db.scalars(select(models.Category).order_by(models.Category.name)).all()
            buttons=[[InlineKeyboardButton(x.name[:50],callback_data=f"category:{x.id}")] for x in xs]
            buttons.append([InlineKeyboardButton("🏠 Home",callback_data="m:home")])
            await q.edit_message_text("🗂 Music categories:",reply_markup=InlineKeyboardMarkup(buttons)); return
        if action=="favorites":
            rows=db.scalars(select(models.Song).join(models.Favorite,models.Favorite.song_id==models.Song.id).where(models.Favorite.user_id==u.id,models.Song.is_published.is_(True)).order_by(models.Favorite.created_at.desc())).all()
            await send_song_list(q.message,rows,"❤️ Your Favorites",context=context); return
        if action=="history":
            hs=db.scalars(select(models.ListeningHistory).where(models.ListeningHistory.user_id==u.id).order_by(models.ListeningHistory.played_at.desc()).limit(50)).all()
            rows=[db.get(models.Song,h.song_id) for h in hs]
            await send_song_list(q.message,rows,"🕘 Recently Played",context=context); return
        if action=="playlists":
            ps=db.scalars(select(models.Playlist).where(models.Playlist.user_id==u.id).order_by(models.Playlist.created_at.desc())).all()
            buttons=[[InlineKeyboardButton(p.name[:35],callback_data=f"playlist:{p.id}")] for p in ps]
            buttons.append([InlineKeyboardButton("🏠 Home",callback_data="m:home")])
            await q.edit_message_text("📂 Your playlists\nCreate one with /newplaylist My Playlist",reply_markup=InlineKeyboardMarkup(buttons)); return
        if action=="daily":
            featured=db.scalar(select(models.FeaturedSong).where(models.FeaturedSong.active.is_(True)).order_by(models.FeaturedSong.featured_date.desc()))
            s=db.get(models.Song,featured.song_id) if featured else None
            if s and s.is_published:
                await q.message.reply_text(f"🌅 Daily Orthodox Mezmur\n{s.title} — {s.artist.name if s.artist else 'Unknown artist'}",reply_markup=song_keyboard(s.id))
            else: await q.message.reply_text("No daily song has been selected yet.")
            return
async def callback(update:Update,context:ContextTypes.DEFAULT_TYPE):
    q=update.callback_query; data=q.data
    if data.startswith("m:"): return await menu(update,context)
    await q.answer()
    with SessionLocal() as db:
        u=register(db,q.from_user.id,q.from_user.username,q.from_user.first_name or "")
        if data.startswith("page:"):
            page=int(data.split(":")[1]); ids=context.user_data.get("page_song_ids",[]); rows=[db.get(models.Song,i) for i in ids]; await send_song_list(q.message,rows,context.user_data.get("page_title","🎵 Music"),page,context,use_track_numbers=context.user_data.get('page_use_track_numbers',True)); return
        if data.startswith("artist:"):
            x=db.get(models.Artist,int(data.split(":")[1]))
            if not x: await q.message.reply_text("Artist not found."); return
            rows=search(db,x.name,100,0); await send_song_list(q.message,rows,f"🎤 {x.name}\n{x.biography or ''}",context=context); return
        if data.startswith("album:"):
            x=db.get(models.Album,int(data.split(":")[1]))
            if not x: await q.message.reply_text("Album not found."); return
            rows=db.scalars(select(models.Song).where(models.Song.album_id==x.id,models.Song.is_published.is_(True)) .order_by(models.Song.track_number.asc().nullslast(), models.Song.title.asc())).all()
            await send_song_list(q.message,rows,f"💿 {x.title}",context=context,use_track_numbers=True); return
        if data.startswith("category:"):
            x=db.get(models.Category,int(data.split(":")[1]))
            if not x: await q.message.reply_text("Category not found."); return
            rows=db.scalars(select(models.Song).where(models.Song.category_id==x.id,models.Song.is_published.is_(True)).order_by(models.Song.title)).all()
            await send_song_list(q.message,rows,f"🗂 {x.name}",context=context); return
        if data.startswith("playlist:"):
            p=db.scalar(select(models.Playlist).where(models.Playlist.id==int(data.split(":")[1]),models.Playlist.user_id==u.id))
            if not p: await q.message.reply_text("Playlist not found."); return
            rows=[db.get(models.Song,t.song_id) for t in p.tracks]
            await send_song_list(q.message,rows,f"📂 {p.name}",context=context); return
        if data.startswith("choosepl:"):
            sid=int(data.split(":")[1]); ps=db.scalars(select(models.Playlist).where(models.Playlist.user_id==u.id)).all()
            if not ps: await q.message.reply_text("Create a playlist first with /newplaylist My Playlist."); return
            kb=[[InlineKeyboardButton(p.name[:35],callback_data=f"addpl:{p.id}:{sid}")] for p in ps]
            await q.message.reply_text("Choose a playlist:",reply_markup=InlineKeyboardMarkup(kb)); return
        if data.startswith("addpl:"):
            _,pid,sid=data.split(":")
            ok=add_playlist_song(db,u.id,int(pid),int(sid))
            await q.message.reply_text("Added to your playlist." if ok else "Could not add that song."); return
        if data.startswith("info:"):
            sid=int(data.split(":")[1]); song=db.get(models.Song,sid)
            if not song or not song.is_published: await q.message.reply_text("Song unavailable."); return
            details=[f"🎵 {song.title}",f"🎤 {song.artist.name if song.artist else 'Unknown artist'}"]
            if song.album: details.append(f"💿 {song.album.title}")
            if song.category: details.append(f"🗂 {song.category.name}")
            if song.duration_seconds: details.append(f"⏱ {song.duration_seconds//60}:{song.duration_seconds%60:02d}")
            if song.title_am: details.append(f"🇪🇹 {song.title_am}")
            if song.title_geez: details.append(f"✝️ {song.title_geez}")
            cover=song.cover_url or (song.album.cover_url if song.album else None)
            if cover:
                try: await q.message.reply_photo(cover)
                except Exception: log.warning("Cover image could not be displayed")
            await q.message.reply_text("\n".join(details),reply_markup=song_keyboard(song.id)); return
        if data.startswith("f:"):
            sid=int(data.split(":")[1]); s=db.get(models.Song,sid)
            if not s or not s.is_published: await q.message.reply_text("Song unavailable."); return
            added=favorite(db,u.id,sid); await q.message.reply_text("Added to favorites ❤️" if added else "Removed from favorites."); return
        if data.startswith("p:"):
            sid=int(data.split(":")[1]); s=db.get(models.Song,sid)
            if not s or not s.is_published: await q.message.reply_text("Song unavailable."); return
            db.add(models.ListeningHistory(user_id=u.id,song_id=sid)); db.commit()
            try: await q.message.reply_audio(s.telegram_file_id,title=s.title,performer=s.artist.name if s.artist else "Mezmurify",caption=f"🎵 {s.title}"+(f"\n💿 {s.album.title}" if s.album else ""))
            except Exception: log.exception("Audio send failed"); await q.message.reply_text("Audio temporarily unavailable. Please contact an administrator.")
            return
        if data.startswith("clearhistory:"):
            clear_history(db,u.id); await q.message.reply_text("Listening history cleared."); return
        if data.startswith("deletepl:"):
            pid=int(data.split(":")[1]); ok=delete_playlist(db,u.id,pid); await q.message.reply_text("Playlist deleted." if ok else "Playlist not found."); return
async def text_search(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if not context.user_data.pop("search",False):
        await update.message.reply_text("Use /start to open the menu."); return
    with SessionLocal() as db: rows=search(db,update.message.text,50,0)
    await send_song_list(update.message,rows,f"🔍 Search results for: {update.message.text}",context=context)
async def new_playlist(update:Update,context:ContextTypes.DEFAULT_TYPE):
    name=" ".join(context.args).strip()
    if not name: await update.message.reply_text("Usage: /newplaylist My Playlist"); return
    with SessionLocal() as db:
        u=register(db,update.effective_user.id,update.effective_user.username,update.effective_user.first_name or "")
        try: p=create_playlist(db,u.id,name)
        except ValueError as e: await update.message.reply_text(str(e)); return
    await update.message.reply_text(f"Playlist created: {p.name} (ID {p.id})")
async def rename_pl(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if len(context.args)<2: await update.message.reply_text("Usage: /renameplaylist PLAYLIST_ID New name"); return
    try: pid=int(context.args[0])
    except ValueError: await update.message.reply_text("Playlist ID must be a number."); return
    with SessionLocal() as db:
        u=db.scalar(select(models.User).where(models.User.telegram_id==update.effective_user.id))
        try: p=rename_playlist(db,u.id,pid," ".join(context.args[1:])) if u else None
        except ValueError as e: await update.message.reply_text(str(e)); return
    await update.message.reply_text("Playlist renamed." if p else "Playlist not found.")
async def delete_pl(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if not context.args or not context.args[0].isdigit(): await update.message.reply_text("Usage: /deleteplaylist PLAYLIST_ID"); return
    with SessionLocal() as db:
        u=db.scalar(select(models.User).where(models.User.telegram_id==update.effective_user.id))
        p=db.scalar(select(models.Playlist).where(models.Playlist.id==int(context.args[0]),models.Playlist.user_id==u.id)) if u else None
        if not p: await update.message.reply_text("Playlist not found."); return
        kb=InlineKeyboardMarkup([[InlineKeyboardButton("Confirm delete",callback_data=f"deletepl:{p.id}")]])
    await update.message.reply_text(f"Delete playlist '{p.name}'? This cannot be undone.",reply_markup=kb)
async def add_track(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if len(context.args)<2: await update.message.reply_text("Usage: /addtoplaylist PLAYLIST_ID SONG_ID"); return
    try: pid,sid=map(int,context.args[:2])
    except ValueError: await update.message.reply_text("IDs must be numeric."); return
    with SessionLocal() as db:
        u=db.scalar(select(models.User).where(models.User.telegram_id==update.effective_user.id))
        ok=add_playlist_song(db,u.id,pid,sid) if u else False
    await update.message.reply_text("Added to playlist." if ok else "Playlist or published song not found.")
async def remove_track(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if len(context.args)<2: await update.message.reply_text("Usage: /removefromplaylist PLAYLIST_ID SONG_ID"); return
    try: pid,sid=map(int,context.args[:2])
    except ValueError: await update.message.reply_text("IDs must be numeric."); return
    with SessionLocal() as db:
        u=db.scalar(select(models.User).where(models.User.telegram_id==update.effective_user.id))
        ok=remove_playlist_song(db,u.id,pid,sid) if u else False
    await update.message.reply_text("Track removed." if ok else "Playlist or track not found.")
async def open_playlist(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if not context.args or not context.args[0].isdigit(): await update.message.reply_text("Usage: /openplaylist ID"); return
    with SessionLocal() as db:
        u=db.scalar(select(models.User).where(models.User.telegram_id==update.effective_user.id))
        p=db.scalar(select(models.Playlist).where(models.Playlist.id==int(context.args[0]),models.Playlist.user_id==u.id)) if u else None
        rows=[db.get(models.Song,t.song_id) for t in p.tracks] if p else []
    if not p: await update.message.reply_text("Playlist not found."); return
    await send_song_list(update.message,rows,f"📂 {p.name}",context=context)
async def clear_history_cmd(update:Update,context:ContextTypes.DEFAULT_TYPE):
    with SessionLocal() as db:
        u=db.scalar(select(models.User).where(models.User.telegram_id==update.effective_user.id))
        if u: clear_history(db,u.id)
    await update.message.reply_text("Your listening history has been cleared.")
async def admin_help(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if not admin_only(update): await update.message.reply_text("Not authorized."); return
    await update.message.reply_text("Admin commands:\n/addsong — upload audio with caption Title | Artist | Album | Category | Amharic title | Geez title\n/addartist Name | Biography | Image URL\n/addalbum Title | Artist ID | Year | Cover URL\n/addcategory Category name\n/editsong ID | Title | Artist ID | Album ID | Category ID | Amharic | Geez\n/deletesong ID\n/feature SONG_ID\n/stats\n/users")
async def admin_audio(update:Update,context:ContextTypes.DEFAULT_TYPE):
    # Audio uploads and song suggestions are handled only in private chats with the bot.
    # Group audio messages should remain ordinary shared audio without upload prompts.
    if not update.effective_chat or update.effective_chat.type != "private":
        return
    a=update.message.audio
    parts=(update.message.caption or "").split("|")
    if not admin_only(update):
        if len(parts)<1 or not parts[0].strip():
            await update.message.reply_text("To suggest a song, send audio with caption: Title | Artist (your suggestion will be reviewed).")
            return
        with SessionLocal() as db:
            user=register(db,update.effective_user.id,update.effective_user.username,update.effective_user.first_name or "")
            duplicate=db.scalar(select(models.Song).where(models.Song.telegram_file_unique_id==a.file_unique_id))
            duplicate_submission=db.scalar(select(models.SongSubmission).where(models.SongSubmission.telegram_file_unique_id==a.file_unique_id))
            if duplicate or duplicate_submission:
                await update.message.reply_text("This recording has already been submitted or is in the library.")
                return
            item=models.SongSubmission(submitted_by=user.id,title=parts[0].strip()[:250],artist_name=parts[1].strip()[:200] if len(parts)>1 and parts[1].strip() else None,telegram_file_id=a.file_id,telegram_file_unique_id=a.file_unique_id,status="pending")
            db.add(item); db.commit(); submission_id=item.id
        await update.message.reply_text(f"🙏 Thank you. Your song suggestion #{submission_id} has been sent for administrator review. It will not appear publicly until approved.")
        for admin_id in settings.admins:
            try:
                await context.bot.send_message(admin_id,f"🎧 New Mezmurify submission #{submission_id}: {parts[0].strip()}\nReview it in the protected web dashboard.")
            except Exception:
                log.info("Could not notify administrator %s about submission",admin_id)
        return
    if len(parts)<2 or not parts[0].strip() or not parts[1].strip():
        await update.message.reply_text("Caption: Title | Artist | Album | Category | Amharic title | Geez title"); return
    with SessionLocal() as db:
        an=parts[1].strip()[:200]; artist=db.scalar(select(models.Artist).where(func.lower(models.Artist.name)==an.lower()))
        if not artist: artist=models.Artist(name=an); db.add(artist); db.flush()
        album=None
        if len(parts)>2 and parts[2].strip():
            album=db.scalar(select(models.Album).where(func.lower(models.Album.title)==parts[2].strip().lower(),models.Album.artist_id==artist.id))
            if not album: album=models.Album(title=parts[2].strip()[:250],artist_id=artist.id); db.add(album); db.flush()
        category=None
        if len(parts)>3 and parts[3].strip():
            cn=parts[3].strip()[:180]; category=db.scalar(select(models.Category).where(func.lower(models.Category.name)==cn.lower()))
            if not category: category=models.Category(name=cn); db.add(category); db.flush()
        if db.scalar(select(models.Song).where(models.Song.telegram_file_unique_id==a.file_unique_id)):
            await update.message.reply_text("This audio is already in the library."); return
        archive_uri=None
        if settings.s3_bucket:
            try:
                tgfile=await context.bot.get_file(a.file_id); payload=await tgfile.download_as_bytearray()
                archive_uri=upload_bytes(bytes(payload),f"audio/{a.file_unique_id}.mp3",a.mime_type or "audio/mpeg")
            except Exception: log.exception("Original audio archival failed")
        s=models.Song(title=parts[0].strip()[:250],title_am=parts[4].strip()[:250] if len(parts)>4 and parts[4].strip() else None,title_geez=parts[5].strip()[:250] if len(parts)>5 and parts[5].strip() else None,artist_id=artist.id,album_id=album.id if album else None,category_id=category.id if category else None,telegram_file_id=a.file_id,telegram_file_unique_id=a.file_unique_id,duration_seconds=a.duration,description=archive_uri)
        db.add(s); db.commit()
    await update.message.reply_text("✅ Song added to Mezmurify."+("\nOriginal archived to object storage." if archive_uri else "\nNote: S3 storage is not configured; retain your original audio backup."))
async def add_artist(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if not admin_only(update): await update.message.reply_text("Not authorized."); return
    p="|".join(context.args).split("|")
    if not p or not p[0].strip(): await update.message.reply_text("Usage: /addartist Name | Biography | Image URL"); return
    with SessionLocal() as db:
        if db.scalar(select(models.Artist).where(func.lower(models.Artist.name)==p[0].strip().lower())): await update.message.reply_text("Artist already exists."); return
        db.add(models.Artist(name=p[0].strip()[:200],biography=p[1].strip() if len(p)>1 else None,image_url=p[2].strip() if len(p)>2 else None)); db.commit()
    await update.message.reply_text("Artist added.")
async def add_album(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if not admin_only(update): await update.message.reply_text("Not authorized."); return
    p="|".join(context.args).split("|")
    if len(p)<2 or not p[0].strip() or not p[1].strip().isdigit(): await update.message.reply_text("Usage: /addalbum Title | Artist ID | Year | Cover URL"); return
    with SessionLocal() as db:
        artist=db.get(models.Artist,int(p[1]))
        if not artist: await update.message.reply_text("Artist not found."); return
        year=int(p[2]) if len(p)>2 and p[2].strip().isdigit() else None
        cover=p[3].strip() if len(p)>3 else None
        db.add(models.Album(title=p[0].strip()[:250],artist_id=artist.id,release_year=year,cover_url=cover)); db.commit()
    await update.message.reply_text("Album added.")
async def add_category(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if not admin_only(update): await update.message.reply_text("Not authorized."); return
    name=" ".join(context.args).strip()
    if not name: await update.message.reply_text("Usage: /addcategory Category name"); return
    with SessionLocal() as db:
        if db.scalar(select(models.Category).where(func.lower(models.Category.name)==name.lower())): await update.message.reply_text("Category already exists."); return
        db.add(models.Category(name=name[:180])); db.commit()
    await update.message.reply_text("Category added.")
async def edit_song(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if not admin_only(update): await update.message.reply_text("Not authorized."); return
    p="|".join(context.args).split("|")
    if len(p)<2 or not p[0].strip().isdigit(): await update.message.reply_text("Usage: /editsong ID | Title | Artist ID | Album ID | Category ID | Amharic | Geez"); return
    with SessionLocal() as db:
        s=db.get(models.Song,int(p[0]))
        if not s: await update.message.reply_text("Song not found."); return
        s.title=p[1].strip()[:250] or s.title
        for idx,field in [(2,"artist_id"),(3,"album_id"),(4,"category_id")]:
            if len(p)>idx and p[idx].strip(): setattr(s,field,int(p[idx]) if p[idx].strip().isdigit() else None)
        if len(p)>5: s.title_am=p[5].strip() or None
        if len(p)>6: s.title_geez=p[6].strip() or None
        db.commit()
    await update.message.reply_text("Song updated.")
async def delete_song(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if not admin_only(update): await update.message.reply_text("Not authorized."); return
    if not context.args or not context.args[0].isdigit(): await update.message.reply_text("Usage: /deletesong ID"); return
    with SessionLocal() as db:
        s=db.get(models.Song,int(context.args[0]))
        if not s: await update.message.reply_text("Song not found."); return
        s.is_published=False; db.commit()
    await update.message.reply_text("Song unpublished. Existing listening history is retained.")

async def edit_artist(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if not admin_only(update): await update.message.reply_text("Not authorized."); return
    p="|".join(context.args).split("|")
    if len(p)<2 or not p[0].strip().isdigit(): await update.message.reply_text("Usage: /editartist ID | Name | Biography | Image URL"); return
    with SessionLocal() as db:
        x=db.get(models.Artist,int(p[0]))
        if not x: await update.message.reply_text("Artist not found."); return
        x.name=p[1].strip()[:200]
        if len(p)>2: x.biography=p[2].strip() or None
        if len(p)>3: x.image_url=p[3].strip() or None
        db.commit()
    await update.message.reply_text("Artist updated.")
async def delete_artist(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if not admin_only(update): await update.message.reply_text("Not authorized."); return
    if not context.args or not context.args[0].isdigit(): await update.message.reply_text("Usage: /deleteartist ID"); return
    with SessionLocal() as db:
        x=db.get(models.Artist,int(context.args[0]))
        if not x: await update.message.reply_text("Artist not found."); return
        if db.scalar(select(func.count(models.Song.id)).where(models.Song.artist_id==x.id)): await update.message.reply_text("Artist still has songs. Reassign or unpublish them first."); return
        db.delete(x); db.commit()
    await update.message.reply_text("Artist deleted.")
async def edit_album(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if not admin_only(update): await update.message.reply_text("Not authorized."); return
    p="|".join(context.args).split("|")
    if len(p)<2 or not p[0].strip().isdigit(): await update.message.reply_text("Usage: /editalbum ID | Title | Artist ID | Year | Cover URL"); return
    with SessionLocal() as db:
        x=db.get(models.Album,int(p[0]))
        if not x: await update.message.reply_text("Album not found."); return
        x.title=p[1].strip()[:250]
        if len(p)>2 and p[2].strip(): x.artist_id=int(p[2]) if p[2].strip().isdigit() else None
        if len(p)>3: x.release_year=int(p[3]) if p[3].strip().isdigit() else None
        if len(p)>4: x.cover_url=p[4].strip() or None
        db.commit()
    await update.message.reply_text("Album updated.")
async def delete_album(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if not admin_only(update): await update.message.reply_text("Not authorized."); return
    if not context.args or not context.args[0].isdigit(): await update.message.reply_text("Usage: /deletealbum ID"); return
    with SessionLocal() as db:
        x=db.get(models.Album,int(context.args[0]))
        if not x: await update.message.reply_text("Album not found."); return
        if db.scalar(select(func.count(models.Song.id)).where(models.Song.album_id==x.id)): await update.message.reply_text("Album still has songs. Reassign them first."); return
        db.delete(x); db.commit()
    await update.message.reply_text("Album deleted.")
async def edit_category(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if not admin_only(update): await update.message.reply_text("Not authorized."); return
    p="|".join(context.args).split("|")
    if len(p)<2 or not p[0].strip().isdigit(): await update.message.reply_text("Usage: /editcategory ID | New category name"); return
    with SessionLocal() as db:
        x=db.get(models.Category,int(p[0]))
        if not x: await update.message.reply_text("Category not found."); return
        x.name=p[1].strip()[:180]; db.commit()
    await update.message.reply_text("Category updated.")
async def delete_category(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if not admin_only(update): await update.message.reply_text("Not authorized."); return
    if not context.args or not context.args[0].isdigit(): await update.message.reply_text("Usage: /deletecategory ID"); return
    with SessionLocal() as db:
        x=db.get(models.Category,int(context.args[0]))
        if not x: await update.message.reply_text("Category not found."); return
        if db.scalar(select(func.count(models.Song.id)).where(models.Song.category_id==x.id)): await update.message.reply_text("Category still has songs. Reassign them first."); return
        db.delete(x); db.commit()
    await update.message.reply_text("Category deleted.")
async def feature_song(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if not admin_only(update): await update.message.reply_text("Not authorized."); return
    if not context.args or not context.args[0].isdigit(): await update.message.reply_text("Usage: /feature SONG_ID"); return
    with SessionLocal() as db:
        s=db.get(models.Song,int(context.args[0]))
        if not s or not s.is_published: await update.message.reply_text("Published song not found."); return
        existing=db.scalar(select(models.FeaturedSong).where(models.FeaturedSong.song_id==s.id))
        db.query(models.FeaturedSong).update({models.FeaturedSong.active:False})
        if existing:
            existing.active=True; existing.featured_date=datetime.now(timezone.utc)
        else:
            db.add(models.FeaturedSong(song_id=s.id,featured_date=datetime.now(timezone.utc)))
        db.commit()
    await update.message.reply_text("Daily Mezmur updated.")
async def stats(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if not admin_only(update): await update.message.reply_text("Not authorized."); return
    with SessionLocal() as db:
        counts=[db.query(m).count() for m in (models.User,models.Song,models.Artist,models.Album,models.ListeningHistory)]
        popular=db.execute(select(models.Song.title,func.count(models.ListeningHistory.id).label("plays")).join(models.ListeningHistory,models.ListeningHistory.song_id==models.Song.id).group_by(models.Song.id).order_by(func.count(models.ListeningHistory.id).desc()).limit(5)).all()
    await update.message.reply_text(f"Users: {counts[0]}\nSongs: {counts[1]}\nArtists: {counts[2]}\nAlbums: {counts[3]}\nPlays: {counts[4]}\n\nPopular:\n"+("\n".join(f"{x.title}: {x.plays}" for x in popular) or "No plays yet."))
async def users(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if not admin_only(update): await update.message.reply_text("Not authorized."); return
    with SessionLocal() as db:
        total=db.scalar(select(func.count(models.User.id))) or 0
        recent=db.scalars(select(models.User).order_by(models.User.created_at.desc()).limit(15)).all()
    await update.message.reply_text(f"Registered users: {total}\nRecent:\n"+("\n".join(f"{u.first_name} (@{u.username or 'no username'})" for u in recent) or "No users yet."))
async def inline_search(update:Update,context:ContextTypes.DEFAULT_TYPE):
    query=(update.inline_query.query or "").strip()
    if not query:
        results=[InlineQueryResultArticle(
            id="help",
            title="Search Ethiopian Orthodox mezmur",
            description="Type a song title, artist, or album",
            input_message_content=InputTextMessageContent(
                "🎵 Search Mezmurify: type a mezmur title, artist, or album after @MEZMURIFY_BOT."
            )
        )]
        await update.inline_query.answer(results,cache_time=5,is_personal=True)
        return
    with SessionLocal() as db:
        rows=search(db,query,50,0)
        results=[
            InlineQueryResultCachedAudio(
                id=str(song.id),
                audio_file_id=song.telegram_file_id,
                caption=f"🎵 {song.title}\n🎤 {song.artist.name if song.artist else 'Unknown artist'}"
                       +(f"\n💿 {song.album.title}" if song.album else "")
            )
            for song in rows if song.telegram_file_id
        ]
    if not results:
        results=[InlineQueryResultArticle(
            id="not-found",
            title="No mezmur found",
            description="Try another spelling or search by artist",
            input_message_content=InputTextMessageContent(
                f"No published mezmur found for: {query}"
            )
        )]
    await update.inline_query.answer(results,cache_time=10,is_personal=False)

def build_bot():
    if not settings.bot_token: return None
    a=Application.builder().token(settings.bot_token).build()
    commands=[("start",start),("newplaylist",new_playlist),("renameplaylist",rename_pl),("deleteplaylist",delete_pl),("addtoplaylist",add_track),("removefromplaylist",remove_track),("openplaylist",open_playlist),("clearhistory",clear_history_cmd),("admin",admin_help),("addsong",admin_help),("addartist",add_artist),("addalbum",add_album),("addcategory",add_category),("editartist",edit_artist),("deleteartist",delete_artist),("editalbum",edit_album),("deletealbum",delete_album),("editcategory",edit_category),("deletecategory",delete_category),("editsong",edit_song),("deletesong",delete_song),("feature",feature_song),("stats",stats),("users",users)]
    for name,fn in commands: a.add_handler(CommandHandler(name,fn))
    a.add_handler(MessageHandler(filters.AUDIO,admin_audio))
    a.add_handler(CallbackQueryHandler(callback))
    a.add_handler(InlineQueryHandler(inline_search))
    a.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND,text_search))
    return a
