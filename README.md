<p align="center">
  <img src="static/logo.svg" alt="AirScrobble" width="96" height="96">
</p>

<h1 align="center">AirScrobble</h1>

<p align="center">
  Mirror your Apple Music and Last.fm listening history to Spotify — without Spotify Premium and without leaving a Mac running 24/7.
</p>

---

If you listen to music on Apple Music but your friends are on Spotify Blends, Spotify normally has no idea what you've been playing. Official Spotify Web API playback requires Premium, and desktop-only bridges force you to keep a Mac awake all day.

AirScrobble runs in a self-hosted Docker container, polls your cloud listening history, and streams matching tracks silently on a Spotify Free web session with **uBlock Origin Lite** baked in. Once each track clears Spotify's 30-second stream threshold, Spotify counts it as a real listen and folds it into your daily Blend updates.

<p align="center">
  <img src="docs/screenshots/dashboard.png" alt="AirScrobble Sync Monitor Dashboard" width="100%">
</p>

## What it does

- **Works on Spotify Free:** Uses a persistent Playwright browser session on `open.spotify.com` routed to a virtual PulseAudio null-sink instead of the Premium-only `/v1/me/player/play` endpoint. The player stays unmuted internally so streams register, while producing zero audio on your server.
- **Built-in ad blocking:** Bundles **uBlock Origin Lite (MV3)** directly into the Docker image alongside Spotify-specific network route blocking and an automatic ad-wait fallback if a new ad endpoint ever slips through.
- **No Mac required for Apple Music:** Polls Apple Music's cloud history endpoint (`GET /v1/me/recent/played/tracks`), capturing plays from iPhone, iPad, HomePod, Apple TV, Mac, Android, and Web.
- **Official MusicKit or Web fallback:** Use your own Apple Developer MusicKit `.p8` key for auto-rotating Developer Tokens and a one-click **Connect Apple Music** button in Settings—or use the Web Token fallback if you don't have an Apple Developer account.
- **Last.fm + Webhook push:** Poll live Now Playing and catch up recently scrobbled tracks from Last.fm, or push tracks directly from iOS Shortcuts and scripts via `POST /api/scrobble`.
- **Persistent SQLite queue:** Tracks aren't dropped if you listen to an album back-to-back or go offline. Everything queues cleanly and streams sequentially past the configurable minimum duration (42 seconds by default).
- **Automatic session maintenance:** Short-lived Spotify access tokens refresh continuously inside the browser session, rotated `sp_dc` cookies are persisted back to SQLite automatically, and optional webhook alerts (ntfy, Discord, or custom JSON) notify you if a token ever expires.
- **Spotify Blends viewer:** Save your Blend playlist links, inspect tracklists from the dashboard, and jump straight to any track in Apple Music.

<p align="center">
  <img src="docs/screenshots/blends.png" alt="AirScrobble Blends View" width="100%">
</p>

## Quick start

### Docker Compose

```sh
git clone https://github.com/kashcotton/AirScrobble.git
cd AirScrobble
cp .env.example .env
```

Edit `.env` to set your own `DASHBOARD_USERNAME`, `DASHBOARD_PASSWORD`, and `FLASK_SECRET_KEY`, then start the container:

```sh
docker compose up -d --build
```

Open `http://localhost:5000`, sign in, and head to **Settings**.

### Portainer

Use the included [`portainer-stack.yml`](portainer-stack.yml) as a Portainer stack and replace the default environment variables before deploying.

### Coolify

AirScrobble works out of the box with [Coolify](https://coolify.io) behind Traefik/Caddy HTTPS reverse proxy (`ProxyFix` is built in).

**Option A — Docker Compose (recommended)**
1. In Coolify, click **+ New Resource → Public Repository** (or Private Repository via GitHub App) and enter `https://github.com/kashcotton/AirScrobble`.
2. Set **Build Pack** to **Docker Compose**.
3. Set **Docker Compose Location** to `/coolify-compose.yml`.
4. Coolify automatically generates your `DASHBOARD_PASSWORD` and `FLASK_SECRET_KEY`, attaches persistent volumes (`/app/data` and `/app/browser_data`), configures `shm_size: 1gb` for Chromium, and wires HTTPS routing to port `5000`.
5. Check **Environment Variables** to view or customize your generated `DASHBOARD_PASSWORD`, assign your domain under **Domains**, and click **Deploy**.

**Option B — Dockerfile build**
1. Create a new resource from `https://github.com/kashcotton/AirScrobble` with **Build Pack = Dockerfile**.
2. Set **Ports Exposes** to `5000` and **Healthcheck Path** to `/health`.
3. Under **Storages**, add two persistent volumes:
   - `/app/data`
   - `/app/browser_data`
4. Under **Environment Variables**, set `DASHBOARD_USERNAME`, `DASHBOARD_PASSWORD`, and `FLASK_SECRET_KEY`.
5. Under **Advanced → Custom Docker Run Options**, add `--shm-size=1g`, then click **Deploy**.

## Setup guide

<p align="center">
  <img src="docs/screenshots/settings.png" alt="AirScrobble Settings" width="100%">
</p>

### 1. Connect Apple Music

Pick any of the three modes in **Settings → Apple Music (Cloud History)**:

**Option A — AirScrobble Auth Portal (1-Click, no Apple Developer account needed)**
1. Leave Apple Music mode on **AirScrobble Auth Portal (1-Click)** (defaults to `https://airscrobble.pages.dev`).
2. Click **Connect Apple Music**, sign in with Apple in the official MusicKit popup, and you'll be returned to Settings with your Music User Token pre-filled.
3. Click **Save Settings** and run **Test Apple Music**.

**Option B — Own MusicKit Key (if you have an Apple Developer account)**
1. In the Apple Developer portal, create a **MusicKit** key under **Certificates, Identifiers & Profiles → Keys** and download the `.p8` file.
2. Switch Apple Music mode to **Own MusicKit Key**, enter your 10-character **Team ID**, 10-character **Key ID**, and `.p8` private key, and click **Save Settings**.
3. Click **Connect Apple Music**, authorize in the MusicKit popup, click **Save Settings**, and run **Test Apple Music**.

**Option C — Web Token Fallback**
1. Switch Apple Music mode to **Web Token Fallback**.
2. Sign in to [music.apple.com](https://music.apple.com), open DevTools (`F12`) → **Application** → **Cookies** → `https://music.apple.com`, and copy `media-user-token`.
3. Paste it into **Music User Token**, click **Save Settings**, and run **Test Apple Music**.

### 2. Connect Spotify (Free or Premium)

1. Sign in to [open.spotify.com](https://open.spotify.com) in your browser.
2. Open DevTools (`F12`) → **Application** → **Cookies** → `https://open.spotify.com` and copy the `sp_dc` cookie value.
3. Paste `sp_dc` into **Settings → Spotify Playback** and leave playback mode on **Free Web Player** (or switch to **Premium Web API** if you have Premium and prefer controlling an existing Spotify Connect device).
4. *(Optional)* Add a Spotify **Client ID** and **Client Secret** from the [Spotify Developer Dashboard](https://developer.spotify.com/dashboard) as an extra search-token fallback.

### 3. Connect Last.fm (optional)

If you use Last.fm (or scrobble Apple Music via Marvis Pro, QuietScrob, Finale, or Cider):
1. Create an API account at [last.fm/api/account/create](https://www.last.fm/api/account/create).
2. Enter your **API Key** and **Username** in Settings.
3. Keep **Catch up recently scrobbled tracks** checked so completed scrobbles are queued even if they weren't caught live.

### 4. Push tracks via Webhook (iOS Shortcuts / scripts)

Every installation generates a bearer token in **Settings → Playback Timing & Alerts**. You can push tracks directly into the sync queue from anywhere:

```sh
curl -X POST http://localhost:5000/api/scrobble \
  -H "Authorization: Bearer YOUR_WEBHOOK_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"track": "Nights", "artist": "Frank Ocean", "source": "shortcut"}'
```

### 5. Expiry alerts (optional)

Set **Expiry Alert Webhook** to an [ntfy.sh](https://ntfy.sh) topic URL, a Discord webhook URL, or any JSON endpoint. If your Apple Music or Spotify session ever expires, AirScrobble sends a single alert (rate-limited to once every 12 hours per service) and displays a banner on the dashboard.

## Environment variables

| Variable | Default | Description |
| :--- | :--- | :--- |
| `DASHBOARD_USERNAME` | `admin` | Web dashboard login username |
| `DASHBOARD_PASSWORD` | `airscrobble` | Web dashboard login password |
| `FLASK_SECRET_KEY` | — | Session signing secret (set a long random string) |
| `SOURCE_MODE` | `apple_music` | `apple_music`, `lastfm`, or `both` |
| `SPOTIFY_MODE` | `free_web` | `free_web` (default) or `premium_api` |
| `MIN_STREAM_SECONDS` | `42` | Minimum seconds to stream each track (30–180) |
| `POLL_INTERVAL_SECONDS` | `15` | Source poll interval in seconds (5–300) |
| `WEBHOOK_TOKEN` | *(auto-generated)* | Bearer token for `POST /api/scrobble` |
| `NOTIFY_WEBHOOK_URL` | — | Optional ntfy / Discord / JSON alert endpoint |

All source and Spotify credentials can also be provided via environment variables (`APPLE_TEAM_ID`, `APPLE_KEY_ID`, `APPLE_PRIVATE_KEY`, `APPLE_USER_TOKEN`, `LASTFM_API_KEY`, `LASTFM_USERNAME`, `SPOTIFY_SP_DC`) or configured through the web UI.

## Good to know

- **Blend update timing:** Spotify recalculates official Blends once per day on their servers using your recent streaming history. Once AirScrobble streams your tracks past 30 seconds, your Blends pick them up on Spotify's next daily refresh.
- **Session longevity:** `sp_dc` cookies typically stay valid for months (and rotated cookies are persisted automatically). Apple Music user tokens typically last around 6 months before needing a quick re-authorization in Settings.
- **Security:** Treat `sp_dc`, `media-user-token`, and `.p8` keys like passwords. Keep AirScrobble on a private network or behind a reverse proxy with HTTPS.

## Hosting the Auth Portal on Cloudflare Pages (`pages.dev`)

The [`web/`](web/) directory is a zero-dependency Cloudflare Pages site + Pages Function (`web/functions/api/token.js`) that signs MusicKit Developer JWTs using Web Crypto and hosts the one-click `/connect` flow.

1. In the Cloudflare dashboard, create a new **Workers & Pages → Pages** project connected to this repository.
2. Set **Root directory** to `web` and leave the build command empty.
3. Under **Settings → Environment variables (Encrypted / Secrets)**, add:
   - `APPLE_TEAM_ID` — your 10-character Apple Developer Team ID
   - `APPLE_KEY_ID` — your 10-character MusicKit Key ID
   - `APPLE_PRIVATE_KEY` — the full PEM contents of your MusicKit `.p8` file
4. Deploy. Your portal will be live at `https://<project>.pages.dev` with `/connect` and `/api/token` ready to use.

## Native macOS app

The original Swift macOS app is still available in [`Sources/AirScrobble/`](Sources/AirScrobble/) if you prefer running locally on macOS 14+:

```sh
./build-mac.sh
open AirScrobble.app
```

## Development & tests

```sh
pip install -r requirements.txt
python3 -m unittest test_dashboard -v
swift test
```

## License

See [LICENSE](LICENSE).
