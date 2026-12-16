# Mezmurify

**Your Orthodox Mezmur Library. Anytime. Anywhere.**

Mezmurify is a Telegram-first Ethiopian Orthodox Tewahedo music discovery and listening platform. It uses Telegram's native audio player and stores its catalogue, user libraries, playlists, and history in PostgreSQL.

Only upload public-domain recordings, music you own, or recordings you have permission to distribute.

## Features in this release

- Telegram registration and discover/search across song, artist, album, category, Amharic and Geez titles.
- Browse artists, albums, and twelve seeded music categories.
- Telegram-native audio playback using saved Telegram file IDs.
- Favorites and personal playlists, including rename, delete, add and remove tracks.
- Listening history and clear-history command.
- Admin upload and management commands for songs, artists, albums and categories.
- Daily featured song, catalogue API, protected responsive admin dashboard with song publishing controls, album artwork uploads and listener-submission moderation.
- Listener audio suggestions enter a pending-review queue and are not published until an administrator approves them.
- Basic per-IP request throttling for public API and dashboard write routes.
- Optional S3-compatible archive for original audio files.
- FastAPI webhook and Render Blueprint; no separate worker is required.

## Local setup

Requires Python 3.11+.

```bash
git clone https://github.com/opio87512-cpu/mezmurify.git
cd mezmurify
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Set `BOT_TOKEN`, `ADMIN_IDS` (your numeric Telegram ID), and a strong `ADMIN_DASHBOARD_PASSWORD`. For local database use `DATABASE_URL=sqlite:///./mezmurify.db`. To run the bot locally through a webhook, expose the local server through a public HTTPS tunnel and set `WEBHOOK_URL`; for API-only local development the bot token may be left blank.

```bash
alembic upgrade head
uvicorn app.main:app --reload
```

Health endpoint: http://127.0.0.1:8000/health. The admin dashboard is http://127.0.0.1:8000/ with HTTP Basic username `admin` and password `ADMIN_DASHBOARD_PASSWORD`.

## Create and configure Telegram bot

1. Open [@BotFather](https://t.me/BotFather), run `/newbot`, and copy the token.
2. Add the token to `BOT_TOKEN` in Render environment settings; do not commit it.
3. Find your numeric Telegram user ID and add it to `ADMIN_IDS`. Multiple IDs can be comma-separated.
4. Set a unique strong `ADMIN_DASHBOARD_PASSWORD`.

## Telegram user commands

- `/start` — open the main menu.
- `/newplaylist NAME`
- `/renameplaylist PLAYLIST_ID NEW_NAME`
- `/deleteplaylist PLAYLIST_ID` — asks for confirmation.
- `/addtoplaylist PLAYLIST_ID SONG_ID`
- `/removefromplaylist PLAYLIST_ID SONG_ID`
- `/openplaylist PLAYLIST_ID`
- `/clearhistory`

## Admin commands

Only IDs in `ADMIN_IDS` can use these commands.

- `/admin` — show admin help.
- Send audio with caption: `Title | Artist | Album | Category | Amharic title | Geez title`. Album, category, Amharic and Geez values are optional.
- `/addartist Name | Biography | Image URL`
- `/editartist ID | Name | Biography | Image URL`
- `/deleteartist ID` — only when no songs are assigned.
- `/addalbum Title | Artist ID | Year | Cover URL`
- `/editalbum ID | Title | Artist ID | Year | Cover URL`
- `/deletealbum ID` — only when no songs are assigned.
- `/addcategory Category name`
- `/editcategory ID | New name`
- `/deletecategory ID` — only when no songs are assigned.
- `/editsong ID | Title | Artist ID | Album ID | Category ID | Amharic | Geez`
- `/deletesong ID` — unpublishes without erasing history.
- `/feature SONG_ID` — select the daily featured song.
- `/stats` and `/users`.

When S3 storage is configured, the bot also archives original audio uploads. Telegram file IDs are still used for in-chat playback. Keep independent backups of the originals.

## Render deployment

1. Push the repository to GitHub and connect it to Render.
2. Choose **New → Blueprint** and select this repository. The `render.yaml` creates one free Web Service.
3. Create a PostgreSQL database separately and copy its internal connection URL into `DATABASE_URL`. Check Render's current database pricing, free availability and expiry rules; free web service does not mean a permanently free database.
4. Set `BOT_TOKEN`, `ADMIN_IDS`, and `ADMIN_DASHBOARD_PASSWORD`. Render generates `WEBHOOK_SECRET` from the Blueprint.
5. The app automatically reads Render's `RENDER_EXTERNAL_URL` and registers Telegram's `/webhook`. Set optional `WEBHOOK_URL` only to override the detected public URL.
6. For album artwork uploads, configure an S3-compatible bucket with public read access for the `covers/` object prefix, then set `S3_ENDPOINT`, `S3_BUCKET`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`, `S3_REGION`, and `S3_PUBLIC_URL` (the public base URL for that bucket). The app stores the resulting public cover URL. Keep original audio archival optional.
7. Deploy. The start command runs Alembic migrations and then Uvicorn. Check Render logs and open `https://YOUR-SERVICE.onrender.com/health`.
8. Sign in to the dashboard at the service root with username `admin`.

Render free instances can sleep after inactivity, have limited resources, and do not guarantee uninterrupted 24/7 service. Render's filesystem is ephemeral; do not store the music archive on it.

## Environment variables

| Name | Purpose |
|---|---|
| `BOT_TOKEN` | Telegram BotFather token |
| `WEBHOOK_URL` | Optional public HTTPS URL override; Render URL is auto-detected |
| `WEBHOOK_SECRET` | Secret Telegram sends in webhook header; required in production |
| `DATABASE_URL` | PostgreSQL URL in production; SQLite for local tests |
| `ADMIN_IDS` | Comma-separated numeric Telegram admin IDs |
| `ADMIN_DASHBOARD_PASSWORD` | Browser dashboard password |
| `APP_ENV` | Use `production` on Render |
| `PORT` | Port supplied by Render |
| `S3_ENDPOINT` | Optional S3-compatible endpoint |
| `S3_BUCKET` | Optional object-storage bucket |
| `S3_ACCESS_KEY`, `S3_SECRET_KEY` | Object-storage credentials |
| `S3_REGION` | Object-storage region |\n| `S3_PUBLIC_URL` | Public base URL for the artwork bucket (required for dashboard cover uploads) |

## API

- `GET /health`
- `GET /api/songs?q=&limit=20&offset=0`
- `GET /api/songs/{song_id}`
- `GET /api/search?q=`
- `GET /api/artists`, `GET /api/artists/{artist_id}`
- `GET /api/albums`, `GET /api/albums/{album_id}`
- `GET /api/categories`, `GET /api/categories/{category_id}`
- `GET /api/users/{telegram_id}/favorites`
- `GET /api/users/{telegram_id}/playlists`
- `GET /api/users/{telegram_id}/history`

Private user endpoints require a verified Telegram Web App `initData` in `X-Telegram-Init-Data` and check that the requested Telegram ID matches the signed identity.

## Tests

```bash
pytest -q
```

The automated suite runs on GitHub Actions. A passing workflow is required before calling the release verified.

## Known limits

- Telegram's native player is not Spotify-style continuous playback.
- Album artwork uploads require an S3-compatible bucket and a public URL; private-bucket signed delivery and in-dashboard image transformations are not included.
- Listener submissions are reviewed in the dashboard; approved suggestions are published without automatically assigning artist/album/category metadata.
- The dashboard covers song publishing, cover uploads and submission review. Full artist/album/category editing remains available through admin Telegram commands.
- Request throttling is per web-process memory and is a basic abuse guard, not a distributed rate limiter. For multi-instance production deployments, use a shared Redis-backed limiter or gateway-level controls.
- Recommendations are basic favorites-informed ordering, not an AI recommender.
- Render free instances can sleep. No always-on guarantee is made.

Never commit `.env`, credentials, or bot tokens. Use authorized music only and keep database and original audio backups.
