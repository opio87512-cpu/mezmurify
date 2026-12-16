import logging, secrets, os, html, time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, HTTPException, Depends, Form, UploadFile, File
from fastapi.responses import HTMLResponse, RedirectResponse
from telegram import Update
from sqlalchemy import select, func
from app.config import settings
from app.database import engine, SessionLocal
from app import models
from app.services import seed, claim_telegram_update, release_telegram_update
from app.bot import build_bot
from app.api import router
from app.security import dashboard_auth
from app.storage import upload_bytes

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("mezmurify")
bot = build_bot()
_rate_buckets = defaultdict(deque)

@asynccontextmanager
async def lifespan(app):
    with SessionLocal() as db:
        seed(db)
    if bot:
        await bot.initialize()
        await bot.start()
        public_url = (settings.webhook_url or os.getenv("RENDER_EXTERNAL_URL", "")).rstrip("/")
        if public_url:
            if settings.app_env == "production" and not settings.webhook_secret:
                raise RuntimeError("WEBHOOK_SECRET is required in production")
            await bot.bot.set_webhook(public_url + "/webhook", secret_token=settings.webhook_secret or None, allowed_updates=Update.ALL_TYPES)
            log.info("Telegram webhook registered")
    yield
    if bot:
        await bot.stop()
        await bot.shutdown()

app = FastAPI(title="Mezmurify", version="1.2.0", lifespan=lifespan)
app.include_router(router)

@app.middleware("http")
async def request_rate_limit(request: Request, call_next):
    # Per-process guardrail for public API and browser dashboard endpoints.
    if request.url.path.startswith("/api/") or request.url.path.startswith("/dashboard/"):
        key = (request.client.host if request.client else "unknown", request.url.path.split("/")[1])
        now = time.monotonic()
        bucket = _rate_buckets[key]
        while bucket and now - bucket[0] > 60:
            bucket.popleft()
        limit = 120 if key[1] == "api" else 40
        if len(bucket) >= limit:
            return HTMLResponse("Too many requests. Please wait one minute.", status_code=429)
        bucket.append(now)
    return await call_next(request)

@app.get("/health")
def health():
    try:
        with engine.connect() as conn:
            conn.exec_driver_sql("SELECT 1")
        return {"status": "ok", "service": "mezmurify"}
    except Exception:
        log.exception("Health check database failure")
        raise HTTPException(503, "Database unavailable")

@app.post("/webhook")
async def webhook(request: Request):
    if not bot:
        raise HTTPException(503, "BOT_TOKEN is not configured")
    sent = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
    if settings.app_env == "production" and not settings.webhook_secret:
        raise HTTPException(503, "Webhook secret is not configured")
    if settings.webhook_secret and not secrets.compare_digest(sent, settings.webhook_secret):
        raise HTTPException(403, "Invalid webhook secret")
    payload = await request.json()
    update_id = payload.get("update_id")
    if isinstance(update_id, int):
        with SessionLocal() as db:
            if not claim_telegram_update(db, update_id):
                return {"ok": True, "duplicate": True}
    try:
        await bot.process_update(Update.de_json(payload, bot.bot))
    except Exception:
        if isinstance(update_id, int):
            with SessionLocal() as db:
                release_telegram_update(db, update_id)
        log.exception("Telegram update processing failed")
        raise HTTPException(500, "Telegram update failed")
    return {"ok": True}

def _layout(body: str, title: str = "Admin"):
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Mezmurify · {html.escape(title)}</title>
<style>
:root{{--bg:#0b1110;--panel:#121d19;--panel2:#182720;--line:#293d32;--text:#edf5ef;--muted:#9aafa1;--accent:#9ad5a8;--gold:#e7c77d}}
*{{box-sizing:border-box}}body{{margin:0;background:radial-gradient(ellipse at top left,#1b3426 0,#0b1110 48%);color:var(--text);font:15px Inter,system-ui,sans-serif;padding:28px}}
main{{max-width:1180px;margin:auto}}header{{display:flex;justify-content:space-between;align-items:center;gap:16px;flex-wrap:wrap;margin-bottom:22px}}
h1{{font-size:30px;margin:0;color:var(--accent)}}h2{{font-size:18px;margin:0 0 14px}}p,.muted{{color:var(--muted)}}section,.stat{{background:linear-gradient(145deg,var(--panel2),var(--panel));border:1px solid var(--line);border-radius:18px;padding:20px;margin:14px 0;box-shadow:0 12px 32px #0003}}
.stats{{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px}}.stat strong{{display:block;font-size:27px;color:var(--accent)}}.stat span{{color:var(--muted);font-size:13px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:10px}}input,select,textarea{{width:100%;padding:11px 12px;border-radius:10px;margin:5px 0 10px;background:#0c1511;color:var(--text);border:1px solid #385142}}label{{display:block;color:var(--muted);font-size:13px}}
button,.btn{{display:inline-block;border:0;border-radius:10px;padding:10px 15px;background:#2d6942;color:white;font-weight:650;cursor:pointer;text-decoration:none}}button.secondary{{background:#34453b}}button.danger{{background:#713d39}}button.gold{{background:#705b2e}}
table{{width:100%;border-collapse:collapse;min-width:620px}}th,td{{padding:12px 10px;border-bottom:1px solid var(--line);text-align:left}}th{{color:var(--muted);font-size:12px;text-transform:uppercase;letter-spacing:.06em}}
.tablewrap{{overflow:auto}}.pill{{display:inline-block;padding:4px 9px;border-radius:99px;background:#23412d;color:#b9e8c2;font-size:12px}}.pending{{background:#4a3c20;color:#f3d994}}
form.inline{{display:inline}}.cover{{width:52px;height:52px;object-fit:cover;border-radius:9px;background:#26352c}}.empty{{padding:20px;color:var(--muted);text-align:center}}
@media(max-width:600px){{body{{padding:14px}}h1{{font-size:24px}}section{{padding:15px}}}}
</style></head><body><main>{body}<p class="muted">Mezmurify · Publish only recordings you own or are authorized to distribute.</p></main></body></html>"""

@app.get("/", response_class=HTMLResponse)
def dashboard(_: bool = Depends(dashboard_auth)):
    with SessionLocal() as db:
        songs = db.scalars(select(models.Song).order_by(models.Song.created_at.desc()).limit(100)).all()
        artists = db.scalars(select(models.Artist).order_by(models.Artist.name)).all()
        albums = db.scalars(select(models.Album).order_by(models.Album.title)).all()
        categories = db.scalars(select(models.Category).order_by(models.Category.name)).all()
        users = db.scalar(select(func.count(models.User.id))) or 0
        pending = db.scalar(select(func.count(models.SongSubmission.id)).where(models.SongSubmission.status == "pending")) or 0
        plays = db.scalar(select(func.count(models.ListeningHistory.id))) or 0
        submissions = db.scalars(select(models.SongSubmission).where(models.SongSubmission.status == "pending").order_by(models.SongSubmission.created_at.desc()).limit(30)).all()
        # Render relationship fields while the SQLAlchemy session is still open.
        song_rows = "".join(f"<tr><td>#{s.id}</td><td>{s.track_number if s.track_number is not None else '—'}</td><td>{html.escape(s.title)}</td><td>{html.escape(s.artist.name if s.artist else '—')}</td><td>{html.escape(s.album.title if s.album else '—')}</td><td><span class='pill'>{'Published' if s.is_published else 'Hidden'}</span></td><td><a class='btn' href='/dashboard/songs/{s.id}/edit'>Edit</a> <form class='inline' method='post' action='/dashboard/songs/{s.id}/toggle'><button class='secondary'>{'Hide' if s.is_published else 'Publish'}</button></form> <form class='inline' method='post' action='/dashboard/songs/{s.id}/delete' onsubmit='return confirm(&quot;Delete this song from Mezmurify? This cannot be undone. The Telegram audio file itself will not be deleted.&quot;)'><button class='danger'>Delete</button></form></td></tr>" for s in songs)
    artist_options = "".join(f"<option value='{x.id}'>{html.escape(x.name)}</option>" for x in artists)
    category_options = "".join(f"<option value='{x.id}'>{html.escape(x.name)}</option>" for x in categories)
    album_options = "".join(f"<option value='{x.id}'>{html.escape(x.title)}</option>" for x in albums)
    submission_rows = "".join(f"<tr><td>#{x.id}</td><td>{html.escape(x.title)}</td><td>{html.escape(x.artist_name or 'Unknown')}</td><td>{x.submitted_by}</td><td><form class='inline' method='post' action='/dashboard/submissions/{x.id}/approve'><button>Approve</button></form> <form class='inline' method='post' action='/dashboard/submissions/{x.id}/reject'><button class='danger'>Reject</button></form></td></tr>" for x in submissions)
    body = f"""<header><div><h1>🎵 Mezmurify</h1><p>Music library control center</p></div><span class="pill">Protected administrator area</span></header>
<div class="stats"><div class="stat"><strong>{users}</strong><span>Registered listeners</span></div><div class="stat"><strong>{len(songs)}</strong><span>Recent tracks shown</span></div><div class="stat"><strong>{len(artists)}</strong><span>Artists</span></div><div class="stat"><strong>{plays}</strong><span>Listening events</span></div><div class="stat"><strong>{pending}</strong><span>Pending submissions</span></div></div>
<section><h2>➕ Add a song</h2><p>Use a Telegram audio file ID from an authorized recording. Or upload audio through the Telegram admin account.</p><form method="post" action="/dashboard/songs" class="grid"><label>Song title<input name="title" required maxlength="250"></label><label>Telegram audio file ID<input name="telegram_file_id" required></label><label>Artist<select name="artist_id"><option value="">No artist</option>{artist_options}</select></label><label>Album<select name="album_id"><option value="">No album</option>{album_options}</select></label><label>Category<select name="category_id"><option value="">No category</option>{category_options}</select></label><label>Track number<input name="track_number" type="number" min="1" step="1" placeholder="Optional"></label><label>Amharic title<input name="title_am"></label><label>Geez title<input name="title_geez"></label><div><button>Add track</button></div></form></section>
<section><h2>💿 Album artwork</h2><p>Upload JPG, PNG or WebP artwork to your configured public S3-compatible bucket.</p><form method="post" action="/dashboard/albums/cover" enctype="multipart/form-data" class="grid"><label>Album<select name="album_id" required><option value="">Choose album</option>{album_options}</select></label><label>Cover image<input type="file" name="cover" accept="image/jpeg,image/png,image/webp" required></label><div><button>Upload cover</button></div></form></section>
<section><h2>🛡️ Listener submissions <span class="pill pending">{pending} pending</span></h2><div class="tablewrap"><table><tr><th>ID</th><th>Track</th><th>Artist</th><th>Submitted by</th><th>Review</th></tr>{submission_rows or "<tr><td colspan='5' class='empty'>No pending submissions.</td></tr>"}</table></div></section>
<section><h2>🎼 Music library</h2><div class="tablewrap"><table><tr><th>ID</th><th>No.</th><th>Title</th><th>Artist</th><th>Album</th><th>Status</th><th>Actions</th></tr>{song_rows or "<tr><td colspan='7' class='empty'>No songs yet.</td></tr>"}</table></div></section>"""
    return _layout(body, "Dashboard")

@app.post("/dashboard/songs")
def add_song(title: str = Form(...), telegram_file_id: str = Form(...), artist_id: int | None = Form(None), album_id: int | None = Form(None), category_id: int | None = Form(None), track_number: int | None = Form(None), title_am: str = Form(""), title_geez: str = Form(""), _: bool = Depends(dashboard_auth)):
    title = title.strip()
    if not title or not telegram_file_id.strip():
        raise HTTPException(422, "Song title and Telegram file ID are required")
    with SessionLocal() as db:
        db.add(models.Song(title=title[:250], title_am=title_am.strip()[:250] or None, title_geez=title_geez.strip()[:250] or None, telegram_file_id=telegram_file_id.strip(), artist_id=artist_id, album_id=album_id, category_id=category_id, track_number=track_number))
        db.commit()
    return RedirectResponse("/", 303)


@app.get("/dashboard/songs/{song_id}/edit", response_class=HTMLResponse)
def edit_song_page(song_id: int, _: bool = Depends(dashboard_auth)):
    with SessionLocal() as db:
        song = db.get(models.Song, song_id)
        if not song:
            raise HTTPException(404, "Song not found")
        artists = db.scalars(select(models.Artist).order_by(models.Artist.name)).all()
        albums = db.scalars(select(models.Album).order_by(models.Album.title)).all()
        categories = db.scalars(select(models.Category).order_by(models.Category.name)).all()
        artist_id, album_id, category_id = song.artist_id, song.album_id, song.category_id
        title, title_am, title_geez = song.title, song.title_am or "", song.title_geez or ""
        track_number, telegram_file_id = song.track_number, song.telegram_file_id
    def opts(rows, selected, label):
        return "<option value=''>" + label + "</option>" + "".join(
            f"<option value='{x.id}' {'selected' if x.id == selected else ''}>{html.escape(x.name if hasattr(x, 'name') else x.title)}</option>" for x in rows
        )
    body = f"""<header><div><h1>✏️ Edit song</h1><p>Update song details without re-uploading audio.</p></div><a class='btn secondary' href='/'>← Back to dashboard</a></header>
<section><form method='post' action='/dashboard/songs/{song_id}/edit' class='grid'>
<label>Song title<input name='title' required maxlength='250' value='{html.escape(title, quote=True)}'></label>
<label>Artist<select name='artist_id'>{opts(artists, artist_id, 'No artist')}</select></label>
<label>Album<select name='album_id'>{opts(albums, album_id, 'No album')}</select></label>
<label>Category<select name='category_id'>{opts(categories, category_id, 'No category')}</select></label>
<label>Track number<input name='track_number' type='number' min='1' step='1' value='{track_number if track_number is not None else ''}' placeholder='Optional'></label>
<label>Amharic title<input name='title_am' value='{html.escape(title_am, quote=True)}'></label>
<label>Geez title<input name='title_geez' value='{html.escape(title_geez, quote=True)}'></label>
<label>Telegram audio file ID<input value='{html.escape(telegram_file_id, quote=True)}' disabled><small>Audio is kept unchanged.</small></label>
<div><button>Save changes</button> <a class='btn secondary' href='/'>Cancel</a></div></form></section>"""
    return _layout(body, "Edit song")

@app.post("/dashboard/songs/{song_id}/edit")
def edit_song(song_id: int, title: str = Form(...), artist_id: int | None = Form(None), album_id: int | None = Form(None), category_id: int | None = Form(None), track_number: int | None = Form(None), title_am: str = Form(""), title_geez: str = Form(""), _: bool = Depends(dashboard_auth)):
    title = title.strip()
    if not title or len(title) > 250:
        raise HTTPException(422, "Song title must be 1–250 characters")
    if track_number is not None and track_number < 1:
        raise HTTPException(422, "Track number must be at least 1")
    with SessionLocal() as db:
        song = db.get(models.Song, song_id)
        if not song:
            raise HTTPException(404, "Song not found")
        for model, item_id, label in ((models.Artist, artist_id, "Artist"), (models.Album, album_id, "Album"), (models.Category, category_id, "Category")):
            if item_id is not None and not db.get(model, item_id):
                raise HTTPException(422, f"{label} not found")
        song.title = title
        song.artist_id = artist_id
        song.album_id = album_id
        song.category_id = category_id
        song.track_number = track_number
        song.title_am = title_am.strip()[:250] or None
        song.title_geez = title_geez.strip()[:250] or None
        db.commit()
    return RedirectResponse("/", 303)

@app.post("/dashboard/songs/{song_id}/delete")
def delete_song(song_id: int, _: bool = Depends(dashboard_auth)):
    with SessionLocal() as db:
        song = db.get(models.Song, song_id)
        if not song:
            raise HTTPException(404, "Song not found")
        # Remove dependent library references first; Telegram-hosted audio is untouched.
        db.query(models.Favorite).filter(models.Favorite.song_id == song_id).delete(synchronize_session=False)
        db.query(models.ListeningHistory).filter(models.ListeningHistory.song_id == song_id).delete(synchronize_session=False)
        db.query(models.PlaylistSong).filter(models.PlaylistSong.song_id == song_id).delete(synchronize_session=False)
        db.query(models.FeaturedSong).filter(models.FeaturedSong.song_id == song_id).delete(synchronize_session=False)
        db.delete(song)
        db.commit()
    return RedirectResponse("/", 303)

@app.post("/dashboard/songs/{song_id}/toggle")
def toggle_song(song_id: int, _: bool = Depends(dashboard_auth)):
    with SessionLocal() as db:
        song = db.get(models.Song, song_id)
        if not song:
            raise HTTPException(404, "Song not found")
        song.is_published = not song.is_published
        db.commit()
    return RedirectResponse("/", 303)

@app.post("/dashboard/albums/cover")
async def upload_album_cover(album_id: int = Form(...), cover: UploadFile = File(...), _: bool = Depends(dashboard_auth)):
    allowed = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
    if cover.content_type not in allowed:
        raise HTTPException(415, "Cover must be JPG, PNG, or WebP")
    payload = await cover.read()
    if not payload or len(payload) > 5 * 1024 * 1024:
        raise HTTPException(413, "Cover image must be under 5 MB")
    if not settings.s3_public_url:
        raise HTTPException(503, "Configure S3_PUBLIC_URL and S3 storage credentials before uploading artwork")
    with SessionLocal() as db:
        album = db.get(models.Album, album_id)
        if not album:
            raise HTTPException(404, "Album not found")
        key = f"covers/album-{album_id}.{allowed[cover.content_type]}"
        uri = upload_bytes(payload, key, cover.content_type)
        if not uri:
            raise HTTPException(503, "S3-compatible storage is not configured")
        album.cover_url = settings.s3_public_url.rstrip("/") + "/" + key
        db.commit()
    return RedirectResponse("/", 303)

@app.post("/dashboard/submissions/{submission_id}/approve")
def approve_submission(submission_id: int, _: bool = Depends(dashboard_auth)):
    with SessionLocal() as db:
        item = db.get(models.SongSubmission, submission_id)
        if not item or item.status != "pending":
            raise HTTPException(404, "Pending submission not found")
        db.add(models.Song(title=item.title, telegram_file_id=item.telegram_file_id, telegram_file_unique_id=item.telegram_file_unique_id, is_published=True))
        item.status = "approved"
        db.commit()
    return RedirectResponse("/", 303)

@app.post("/dashboard/submissions/{submission_id}/reject")
def reject_submission(submission_id: int, _: bool = Depends(dashboard_auth)):
    with SessionLocal() as db:
        item = db.get(models.SongSubmission, submission_id)
        if not item or item.status != "pending":
            raise HTTPException(404, "Pending submission not found")
        item.status = "rejected"
        db.commit()
    return RedirectResponse("/", 303)
