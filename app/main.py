import logging,secrets,os,html
from contextlib import asynccontextmanager
from fastapi import FastAPI,Request,HTTPException,Depends,Form
from fastapi.responses import HTMLResponse,RedirectResponse
from telegram import Update
from sqlalchemy import select,func
from app.config import settings
from app.database import engine,SessionLocal
from app import models
from app.services import seed,claim_telegram_update,release_telegram_update
from app.bot import build_bot
from app.api import router
from app.security import dashboard_auth
logging.basicConfig(level=logging.INFO)
log=logging.getLogger("mezmurify")
bot=build_bot()
@asynccontextmanager
async def lifespan(app):
    # Database schema is managed by Alembic before the web process starts.
    with SessionLocal() as db:
        seed(db)
    if bot:
        await bot.initialize()
        await bot.start()
        public_url=(settings.webhook_url or os.getenv("RENDER_EXTERNAL_URL","")).rstrip("/")
        if public_url:
            if settings.app_env=="production" and not settings.webhook_secret:
                raise RuntimeError("WEBHOOK_SECRET is required in production")
            await bot.bot.set_webhook(public_url+"/webhook",secret_token=settings.webhook_secret or None,allowed_updates=Update.ALL_TYPES)
            log.info("Telegram webhook registered")
    yield
    if bot:
        # Keep the webhook registered while Render restarts the service.
        await bot.stop()
        await bot.shutdown()
app=FastAPI(title="Mezmurify",version="1.1.0",lifespan=lifespan)
app.include_router(router)
@app.get("/health")
def health():
    try:
        with engine.connect() as conn: conn.exec_driver_sql("SELECT 1")
        return {"status":"ok","service":"mezmurify"}
    except Exception:
        log.exception("Health check database failure")
        raise HTTPException(503,"Database unavailable")
@app.post("/webhook")
async def webhook(request:Request):
    if not bot: raise HTTPException(503,"BOT_TOKEN is not configured")
    sent=request.headers.get("X-Telegram-Bot-Api-Secret-Token","")
    if settings.app_env=="production" and not settings.webhook_secret:
        raise HTTPException(503,"Webhook secret is not configured")
    if settings.webhook_secret and not secrets.compare_digest(sent,settings.webhook_secret):
        raise HTTPException(403,"Invalid webhook secret")
    payload=await request.json()
    update_id=payload.get("update_id")
    if isinstance(update_id,int):
        with SessionLocal() as db:
            if not claim_telegram_update(db,update_id):
                return {"ok":True,"duplicate":True}
    try:
        await bot.process_update(Update.de_json(payload,bot.bot))
    except Exception:
        if isinstance(update_id,int):
            with SessionLocal() as db:
                release_telegram_update(db,update_id)
        log.exception("Telegram update processing failed")
        raise HTTPException(500,"Telegram update failed")
    return {"ok":True}
@app.get("/",response_class=HTMLResponse)
def dashboard(_:bool=Depends(dashboard_auth)):
    with SessionLocal() as db:
        songs=db.scalars(select(models.Song).order_by(models.Song.created_at.desc()).limit(100)).all()
        artists=db.scalars(select(models.Artist).order_by(models.Artist.name)).all()
        categories=db.scalars(select(models.Category).order_by(models.Category.name)).all()
        users=db.scalar(select(func.count(models.User.id))) or 0
    rows="".join(
        f"<tr><td>{s.id}</td><td>{html.escape(s.title)}</td><td>{html.escape(s.artist.name if s.artist else '—')}</td><td>{'Live' if s.is_published else 'Hidden'}</td><td><form method='post' action='/dashboard/songs/{s.id}/toggle'><button>Toggle</button></form></td></tr>" for s in songs)
    artist_options="".join(f"<option value='{x.id}'>{html.escape(x.name)}</option>" for x in artists)
    category_options="".join(f"<option value='{x.id}'>{html.escape(x.name)}</option>" for x in categories)
    return f"""<!doctype html><html><head><meta name='viewport' content='width=device-width,initial-scale=1'><title>Mezmurify Admin</title><style>
body{{font:15px system-ui;background:#101712;color:#f2f5f0;padding:25px}}main{{max-width:1050px;margin:auto}}h1{{color:#b6e3b4}}
section{{background:#1b2820;border:1px solid #304235;border-radius:14px;padding:18px;margin:14px 0}}
input,select,button{{padding:10px;border-radius:8px;margin:4px;background:#101712;color:white;border:1px solid #49614d}}
button{{background:#326b43}}table{{width:100%;border-collapse:collapse}}td,th{{padding:9px;border-bottom:1px solid #35463a;text-align:left}}
</style></head><body><main><h1>🎵 Mezmurify</h1><p>Admin dashboard · {users} registered users · {len(artists)} artists</p>
<section><h2>Add a track</h2><p>Send audio to the Telegram bot with caption <b>Title | Artist | Album | Category | Amharic title | Geez title</b>.</p>
<form method='post' action='/dashboard/songs'><input name='title' placeholder='Song title' required><input name='telegram_file_id' placeholder='Telegram file ID' required>
<select name='artist_id'><option value=''>No artist</option>{artist_options}</select><select name='category_id'><option value=''>No category</option>{category_options}</select><button>Add song</button></form></section>
<section><h2>Music library</h2><table><tr><th>ID</th><th>Title</th><th>Artist</th><th>Status</th><th></th></tr>{rows}</table></section>
<section>Publish only recordings you own or have permission to distribute.</section></main></body></html>"""
@app.post("/dashboard/songs")
def add_song(title:str=Form(...),telegram_file_id:str=Form(...),artist_id:int|None=Form(None),category_id:int|None=Form(None),_:bool=Depends(dashboard_auth)):
    title=title.strip()
    if not title or not telegram_file_id.strip(): raise HTTPException(422,"Song title and Telegram file ID are required")
    with SessionLocal() as db:
        db.add(models.Song(title=title[:250],telegram_file_id=telegram_file_id.strip(),artist_id=artist_id,category_id=category_id))
        db.commit()
    return RedirectResponse("/",303)
@app.post("/dashboard/songs/{song_id}/toggle")
def toggle_song(song_id:int,_:bool=Depends(dashboard_auth)):
    with SessionLocal() as db:
        song=db.get(models.Song,song_id)
        if not song: raise HTTPException(404,"Song not found")
        song.is_published=not song.is_published
        db.commit()
    return RedirectResponse("/",303)
