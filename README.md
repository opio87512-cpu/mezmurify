# 🎵 Mezmurify

**Your Orthodox Mezmur Library. Anytime. Anywhere.**

Mezmurify is a Telegram-first Ethiopian Orthodox Tewahedo Mezmur discovery and listening service. Version 1 includes user registration, music search, artist and album catalogues, Telegram-native audio playback, favorites, personal playlists, listening history, admin upload commands, a FastAPI read API, and a password-protected browser dashboard.

**Copyright rule:** upload only public-domain recordings, music you own, or recordings you have explicit permission to distribute. Mezmurify does not scrape unauthorized music or bypass copyright restrictions.

## Stack

Python 3.11+, FastAPI, python-telegram-bot webhook, SQLAlchemy 2, PostgreSQL, Alembic, Uvicorn, Render Web Service.

## Run locally

```bash
git clone https://github.com/opio87512-cpu/mezmurify.git
cd mezmurify
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Edit `.env`: add `BOT_TOKEN`, numeric `ADMIN_IDS`, and a strong `ADMIN_DASHBOARD_PASSWORD`. For local development use `DATABASE_URL=sqlite:///./mezmurify.db`. Then run:

```bash
alembic upgrade head
uvicorn app.main:app --reload
```

Check http://127.0.0.1:8000/health. The dashboard is at http://127.0.0.1:8000/ (HTTP Basic username `admin`, password from `ADMIN_DASHBOARD_PASSWORD`).

## Create your Telegram bot

1. Open [@BotFather](https://t.me/BotFather).
2. Send `/newbot`, follow the prompts, and copy the token.
3. Store it as `BOT_TOKEN` in Render or your local `.env`. Never commit it.
4. Find your numeric Telegram user ID and set `ADMIN_IDS` to that number. Multiple admins are comma-separated.
5. Set a strong `ADMIN_DASHBOARD_PASSWORD`; it is independent of Telegram admin IDs.

## Add music

As an authorized admin, send an audio file directly to your bot with this caption:

`Song title | Artist name | Album name | Category name`

Album and category are optional. The bot creates a missing artist, album, or category and saves Telegram's file ID for later playback. Duplicate Telegram audio unique IDs are rejected. Use `/stats` to inspect counts and `/deletesong ID` to unpublish a track without deleting the listening history.

User playlist commands:
- `/newplaylist My Playlist`
- `/addtoplaylist PLAYLIST_ID SONG_ID`
- `/openplaylist PLAYLIST_ID`

## Render deployment

1. Push the repository to GitHub and connect it to Render.
2. Select **New → Blueprint** and choose this repository, or create a Python Web Service using `pip install -r requirements.txt` and `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
3. Create/connect PostgreSQL. Render database pricing, free availability, storage, and expiry policies can change; check the current Render dashboard/pricing. The free web service does not imply a permanently free database.
4. Set `DATABASE_URL` to the PostgreSQL internal connection URL (when database and service are in the same Render region).
5. Set `BOT_TOKEN`, `ADMIN_IDS`, `ADMIN_DASHBOARD_PASSWORD`, and `WEBHOOK_URL` to the service's public base URL (for example `https://your-service.onrender.com`, no trailing slash).
6. Set `WEBHOOK_SECRET` to a long random secret. Render Blueprint can generate it.
7. Deploy. On startup the application registers `/webhook` with Telegram. Check logs and visit `/health`.
8. Sign into the dashboard at the service root using username `admin`.

## Environment variables

| Variable | Purpose |
|---|---|
| `BOT_TOKEN` | BotFather token |
| `WEBHOOK_URL` | Public HTTPS Render base URL |
| `WEBHOOK_SECRET` | Telegram webhook secret header |
| `DATABASE_URL` | PostgreSQL connection string in production |
| `ADMIN_IDS` | Comma-separated numeric Telegram admin IDs |
| `ADMIN_DASHBOARD_PASSWORD` | Browser dashboard password |
| `APP_ENV` | Environment label |
| `PORT` | Render supplies the listening port |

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

Private user API endpoints require a valid Telegram Web App `initData` value in the `X-Telegram-Init-Data` header and verify that the requested Telegram ID matches the signed Telegram identity. A plain user ID in a URL is not sufficient.

## Tests

```bash
pytest -q
```

The tests use an isolated in-memory SQLite database. Production should use PostgreSQL.

## Important limits and operational notes

- Render free web services can sleep after inactivity; cold starts can be delayed. Continuous 24/7 availability is not guaranteed.
- Free compute has limited CPU and memory. The app uses a small database connection pool.
- Render local filesystems are ephemeral. Do not store your music archive on the service disk.
- Telegram file IDs are playback references, not a substitute for keeping original authorized audio files. For a growing library, archive originals and cover images in durable S3-compatible object storage and maintain independent backups.
- The project uses Telegram file IDs for playback. When optional S3-compatible storage is configured, admin audio uploads are also archived as original audio objects. Album-cover image upload and object-storage retrieval/presentation are not yet implemented.
- The database schema is migrated during deployment. Back up production data before schema changes.

## Troubleshooting

- **Bot silent:** verify `BOT_TOKEN`, public HTTPS `WEBHOOK_URL`, and Render logs.
- **Webhook 403:** make sure `WEBHOOK_SECRET` matches the configured Telegram webhook secret.
- **Health 503:** check PostgreSQL URL, credentials, networking, and migration logs.
- **Admin denied:** verify numeric IDs in `ADMIN_IDS`.
- **Dashboard login fails:** username is exactly `admin`; check `ADMIN_DASHBOARD_PASSWORD`.
- **Audio unavailable:** re-upload the authorized recording; Telegram file IDs can become unavailable.

## Security

Never commit `.env` or tokens. Use HTTPS and strong secrets, keep admin IDs private, restrict dashboard access, back up PostgreSQL and source audio independently, and upload only properly licensed recordings.

## Scope

This is the first committed MVP foundation. The schema and app support the principal catalogue and personal-library flows. Advanced artist/album management screens, playlist rename/delete/reorder, category editing screens, complete migration evolution, S3 archival automation, and recommendation/trending features are not represented as finished features yet; they should be added and tested in subsequent iterations.
