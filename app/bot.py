import logging
from telegram import Update,InlineKeyboardButton,InlineKeyboardMarkup
from telegram.ext import Application,CommandHandler,MessageHandler,CallbackQueryHandler,ContextTypes,filters
from sqlalchemy import select,func
from app.config import settings
from app.database import SessionLocal
from app import models
from app.services import register,search,favorite
from app.security import admin
log=logging.getLogger(__name__)
def home():
    return InlineKeyboardMarkup([[InlineKeyboardButton("🎵 Discover",callback_data="m:discover"),InlineKeyboardButton("🔍 Search",callback_data="m:search")],[InlineKeyboardButton("🎤 Artists",callback_data="m:artists"),InlineKeyboardButton("💿 Albums",callback_data="m:albums")],[InlineKeyboardButton("❤️ Favorites",callback_data="m:favorites"),InlineKeyboardButton("📂 Playlists",callback_data="m:playlists")],[InlineKeyboardButton("🕘 History",callback_data="m:history"),InlineKeyboardButton("ℹ️ About",callback_data="m:about")]])
def song_buttons(i): return InlineKeyboardMarkup([[InlineKeyboardButton("▶️ Play",callback_data=f"p:{i}"),InlineKeyboardButton("❤️ Favorite",callback_data=f"f:{i}")],[InlineKeyboardButton("🏠 Home",callback_data="m:home")]])
async def start(update:Update,context:ContextTypes.DEFAULT_TYPE):
    u=update.effective_user
    with SessionLocal() as db: register(db,u.id,u.username,u.first_name or "")
    await update.message.reply_text(f"🙏 Welcome to Mezmurify, {u.first_name or 'friend'}!\nYour Orthodox Mezmur Library. Anytime. Anywhere.",reply_markup=home())
async def menu(update:Update,context:ContextTypes.DEFAULT_TYPE):
    q=update.callback_query; await q.answer(); action=q.data[2:]
    if action in ("home","about"):
        await q.edit_message_text("Mezmurify — discover and listen to Ethiopian Orthodox Tewahedo Mezmur. Upload only music you own or are authorized to distribute." if action=="about" else "🙏 Choose a Mezmurify feature:",reply_markup=home()); return
    if action=="search":
        context.user_data["search"]=True; await q.message.reply_text("Send a song, artist, album, or category name to search."); return
    with SessionLocal() as db:
        u=register(db,q.from_user.id,q.from_user.username,q.from_user.first_name or "")
        if action in ("discover","recommended"): rows=search(db,"",12,0); title="🎵 Discover Mezmur"
        elif action=="artists":
            xs=db.scalars(select(models.Artist).order_by(models.Artist.name).limit(25)).all()
            await q.edit_message_text("🎤 Artists\n"+("\n".join("• "+x.name for x in xs) if xs else "No artists added yet."),reply_markup=home()); return
        elif action=="albums":
            xs=db.scalars(select(models.Album).order_by(models.Album.title).limit(25)).all()
            await q.edit_message_text("💿 Albums\n"+("\n".join("• "+x.title for x in xs) if xs else "No albums added yet."),reply_markup=home()); return
        elif action=="favorites":
            ids=db.scalars(select(models.Favorite.song_id).where(models.Favorite.user_id==u.id)).all(); rows=[db.get(models.Song,i) for i in ids]; title="❤️ Your Favorites"
        elif action=="history":
            hs=db.scalars(select(models.ListeningHistory).where(models.ListeningHistory.user_id==u.id).order_by(models.ListeningHistory.played_at.desc()).limit(15)).all(); rows=[db.get(models.Song,h.song_id) for h in hs]; title="🕘 Recently Played"
        elif action=="playlists":
            ps=db.scalars(select(models.Playlist).where(models.Playlist.user_id==u.id)).all()
            msg="📂 Your playlists\n"+("\n".join(f"/openplaylist {p.id} — {p.name}" for p in ps) if ps else "No playlists yet.")+"\nCreate one: /newplaylist My Playlist"
            await q.edit_message_text(msg,reply_markup=home()); return
        else: rows=[]; title="Music"
        rows=[x for x in rows if x and x.is_published]
        lines=[title]; buttons=[]
        for s in rows[:12]:
            artist=s.artist.name if s.artist else "Unknown artist"; lines.append(f"{s.id}. {s.title} — {artist}")
            buttons.append([InlineKeyboardButton("▶️ "+s.title[:28],callback_data=f"p:{s.id}"),InlineKeyboardButton("❤️",callback_data=f"f:{s.id}")])
        if not rows: lines.append("No songs yet. Please check back later.")
        buttons.append([InlineKeyboardButton("🏠 Home",callback_data="m:home")])
        await q.edit_message_text("\n".join(lines),reply_markup=InlineKeyboardMarkup(buttons))
async def callback(update:Update,context:ContextTypes.DEFAULT_TYPE):
    q=update.callback_query
    if q.data.startswith("m:"): return await menu(update,context)
    await q.answer()
    action,raw=q.data.split(":",1); sid=int(raw)
    with SessionLocal() as db:
        u=register(db,q.from_user.id,q.from_user.username,q.from_user.first_name or "")
        s=db.get(models.Song,sid)
        if not s or not s.is_published: await q.message.reply_text("Song unavailable."); return
        if action=="f":
            added=favorite(db,u.id,sid); await q.message.reply_text("Added to favorites ❤️" if added else "Removed from favorites."); return
        if action=="p":
            db.add(models.ListeningHistory(user_id=u.id,song_id=sid)); db.commit()
            try: await q.message.reply_audio(s.telegram_file_id,title=s.title,performer=s.artist.name if s.artist else "Mezmurify",caption=f"🎵 {s.title}")
            except Exception: log.exception("Audio send failed"); await q.message.reply_text("Audio temporarily unavailable. Contact an administrator.")
async def text_search(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if not context.user_data.pop("search",False):
        await update.message.reply_text("Use /start to open the menu."); return
    with SessionLocal() as db: rows=search(db,update.message.text,12,0)
    if not rows: await update.message.reply_text("No matches. Try another search."); return
    for s in rows:
        await update.message.reply_text(f"🎵 {s.title}\n🎤 {s.artist.name if s.artist else 'Unknown artist'}",reply_markup=song_buttons(s.id))
async def new_playlist(update:Update,context:ContextTypes.DEFAULT_TYPE):
    name=" ".join(context.args).strip()
    if not name: await update.message.reply_text("Usage: /newplaylist My Playlist"); return
    with SessionLocal() as db:
        u=register(db,update.effective_user.id,update.effective_user.username,update.effective_user.first_name or "")
        db.add(models.Playlist(user_id=u.id,name=name[:120])); db.commit()
    await update.message.reply_text("Playlist created.")
async def add_track(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if len(context.args)<2: await update.message.reply_text("Usage: /addtoplaylist PLAYLIST_ID SONG_ID"); return
    try: pid,sid=map(int,context.args[:2])
    except ValueError: await update.message.reply_text("IDs must be numeric."); return
    with SessionLocal() as db:
        u=db.scalar(select(models.User).where(models.User.telegram_id==update.effective_user.id))
        p=db.scalar(select(models.Playlist).where(models.Playlist.id==pid,models.Playlist.user_id==u.id)) if u else None
        s=db.get(models.Song,sid)
        if not p or not s: await update.message.reply_text("Playlist or song not found."); return
        if not any(t.song_id==sid for t in p.tracks): db.add(models.PlaylistSong(playlist_id=pid,song_id=sid,position=len(p.tracks))); db.commit()
    await update.message.reply_text("Added to playlist.")
async def open_playlist(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if not context.args or not context.args[0].isdigit(): await update.message.reply_text("Usage: /openplaylist ID"); return
    with SessionLocal() as db:
        u=db.scalar(select(models.User).where(models.User.telegram_id==update.effective_user.id))
        p=db.scalar(select(models.Playlist).where(models.Playlist.id==int(context.args[0]),models.Playlist.user_id==u.id)) if u else None
        if not p: await update.message.reply_text("Playlist not found."); return
        msg=p.name+"\n"+("\n".join(f"{t.song_id}. {db.get(models.Song,t.song_id).title}" for t in p.tracks if db.get(models.Song,t.song_id)) or "Empty playlist")
    await update.message.reply_text(msg)
async def admin_help(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if not admin(update.effective_user.id): await update.message.reply_text("Not authorized."); return
    await update.message.reply_text("Send audio with caption: Title | Artist | Album | Category\nCommands: /stats, /deletesong ID")
async def admin_audio(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if not admin(update.effective_user.id): return
    a=update.message.audio; parts=(update.message.caption or "").split("|")
    if len(parts)<2 or not parts[0].strip() or not parts[1].strip():
        await update.message.reply_text("Caption format: Title | Artist | Album | Category"); return
    with SessionLocal() as db:
        an=parts[1].strip()[:200]; artist=db.scalar(select(models.Artist).where(func.lower(models.Artist.name)==an.lower()))
        if not artist: artist=models.Artist(name=an); db.add(artist); db.flush()
        album=None
        if len(parts)>2 and parts[2].strip():
            album=db.scalar(select(models.Album).where(func.lower(models.Album.title)==parts[2].strip().lower(),models.Album.artist_id==artist.id))
            if not album: album=models.Album(title=parts[2].strip()[:250],artist_id=artist.id); db.add(album); db.flush()
        category=None
        if len(parts)>3 and parts[3].strip():
            category=db.scalar(select(models.Category).where(func.lower(models.Category.name)==parts[3].strip().lower()))
            if not category: category=models.Category(name=parts[3].strip()[:180]); db.add(category); db.flush()
        if db.scalar(select(models.Song).where(models.Song.telegram_file_unique_id==a.file_unique_id)):
            await update.message.reply_text("This audio is already in the library."); return
        db.add(models.Song(title=parts[0].strip()[:250],artist_id=artist.id,album_id=album.id if album else None,category_id=category.id if category else None,telegram_file_id=a.file_id,telegram_file_unique_id=a.file_unique_id,duration_seconds=a.duration)); db.commit()
    await update.message.reply_text("✅ Song added to Mezmurify.")
async def delete_song(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if not admin(update.effective_user.id): await update.message.reply_text("Not authorized."); return
    if not context.args or not context.args[0].isdigit(): await update.message.reply_text("Usage: /deletesong ID"); return
    with SessionLocal() as db:
        s=db.get(models.Song,int(context.args[0]))
        if not s: await update.message.reply_text("Song not found."); return
        s.is_published=False; db.commit()
    await update.message.reply_text("Song unpublished; user history is preserved.")
async def stats(update:Update,context:ContextTypes.DEFAULT_TYPE):
    if not admin(update.effective_user.id): await update.message.reply_text("Not authorized."); return
    with SessionLocal() as db: counts=[db.query(m).count() for m in (models.User,models.Song,models.Artist,models.ListeningHistory)]
    await update.message.reply_text(f"Users: {counts[0]}\nSongs: {counts[1]}\nArtists: {counts[2]}\nPlays: {counts[3]}")
def build_bot():
    if not settings.bot_token: return None
    a=Application.builder().token(settings.bot_token).build()
    for command,fn in [("start",start),("newplaylist",new_playlist),("addtoplaylist",add_track),("openplaylist",open_playlist),("admin",admin_help),("addsong",admin_help),("deletesong",delete_song),("stats",stats)]: a.add_handler(CommandHandler(command,fn))
    a.add_handler(MessageHandler(filters.AUDIO,admin_audio)); a.add_handler(CallbackQueryHandler(callback)); a.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND,text_search))
    return a
