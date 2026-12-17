<p align="center">
  <img src="static/logo.svg" alt="AirScrobble" width="96" height="96">
</p>

<h1 align="center">AirScrobble</h1>

<p align="center">
  Sync your Apple Music and Last.fm listening history to Spotify — without Spotify Premium and without leaving a Mac running 24/7.
</p>

<p align="center">
  <a href="https://airscrobble.pages.dev">Auth Portal</a> ·
  <a href="#deploy">Deploy</a> ·
  <a href="#first-time-setup">Setup Guide</a> ·
  <a href="#environment-variables">Environment Variables</a> ·
  <a href="#faq--troubleshooting">FAQ</a>
</p>

---

## Why AirScrobble?

If you listen to music on Apple Music while your friends use Spotify Blends, Spotify has no idea what you've been playing. Spotify doesn't provide an API to import external listening history, its playback API requires Spotify Premium, and macOS-only tools require keeping a Mac awake all day.

AirScrobble runs in a self-hosted Docker container on any `amd64` or `arm64` machine (Raspberry Pi 5, VPS, NAS, or home server). It polls your cloud listening history, matches each song on Spotify, and streams it silently on a **Spotify Free** web session with **uBlock Origin Lite** built in. Once a track clears Spotify's 30-second stream threshold, Spotify counts it as a real listen and updates your daily Blends automatically.

<p align="center">
  <img src="docs/screenshots/dashboard.png" alt="AirScrobble Sync Monitor Dashboard" width="100%">
</p>

## How it works

1. **Collects plays automatically:** Polls Apple Music's cloud recently played history (`GET /v1/me/recent/played/tracks`) across all your devices (iPhone, iPad, HomePod, Apple TV, Mac, Android, Web), Last.fm live/recent scrobbles, or tracks pushed via `POST /api/scrobble`.
2. **Queues every song in SQLite:** New tracks are deduplicated and stored in a persistent queue so nothing is dropped if you listen to an album back-to-back or go offline.
3. **Matches the exact Spotify track:** Normalizes titles and artists and scores candidates to pick the real song rather than a cover or radio station.
4. **Streams silently on Spotify Free:** Runs native Google Chrome (with Widevine DRM on both `amd64` and `arm64`) inside the container, routed to a silent PulseAudio null-sink so Spotify's internal volume stays at 100% while producing zero sound on your host.
5. **Blocks ads out of the box:** **uBlock Origin Lite (MV3)** is baked into the Docker image alongside Spotify network-level ad blocking, plus a fallback wait if an ad ever slips through.
6. **Updates Blends, Discord, Instagram, and Tunesimo:** By default (`PLAYBACK_LENGTH=full`), AirScrobble plays each track in full so live Spotify integrations like **Discord ("Listening to Spotify")**, **Instagram**, and **Tunesimo** stay active for the entire song—and transitions cleanly to the next song as soon as you switch tracks (after clearing the 30s stream threshold). Switch to `fast` mode in Settings if you only want 42-second Blend syncs.

<p align="center">
  <img src="docs/screenshots/blends.png" alt="AirScrobble Spotify Blends Tracker" width="100%">
</p>

## Supported platforms

- **Linux `amd64` (`x86_64`):** Any VPS, home server, or desktop running Docker.
- **Linux `arm64` (`aarch64`):** Raspberry Pi 5, AWS Graviton, Oracle ARM, and Apple Silicon Docker.
- **macOS 14+ (optional native app):** Standalone Swift app in [`Sources/AirScrobble/`](Sources/AirScrobble/).

---

## Deploy

### Option 1: Docker Compose (VPS, Raspberry Pi 5, Home Server)

```sh
git clone https://github.com/kashcotton/AirScrobble.git
cd AirScrobble
cp .env.example .env
```

Edit `.env` and set your own `DASHBOARD_USERNAME`, `DASHBOARD_PASSWORD`, and `FLASK_SECRET_KEY`, then build and start:

```sh
docker compose up -d --build
```

Open `http://<your-server-ip>:5000` and sign in.

### Option 2: Coolify

AirScrobble includes a dedicated [`coolify-compose.yml`](coolify-compose.yml) and built-in `ProxyFix` middleware for HTTPS behind Coolify's Traefik/Caddy proxy.

1. In Coolify, click **+ New Resource** and choose **Public Git Repository** (or **Git Repository with GitHub App** for auto-deploys on push).
2. Enter `https://github.com/kashcotton/AirScrobble`.
3. Set **Build Pack** to **Docker Compose**.
4. Set **Docker Compose Location** to `/coolify-compose.yml`.
5. Coolify automatically generates `DASHBOARD_PASSWORD` and `FLASK_SECRET_KEY`, creates persistent volumes (`/app/data` and `/app/browser_data`), configures `shm_size: 1gb` for Chrome, and routes HTTPS to port `5000`.
6. Check **Environment Variables** to view your generated `DASHBOARD_PASSWORD`, set your domain under **Domains**, and click **Deploy**.

> **Proxying from a VPS to a Raspberry Pi 5 over Tailscale / Headscale:** Leave **Domains** blank on the Pi 5 resource, add `BIND_IP=<YOUR_PI_TAILSCALE_IP>` (for example `100.64.0.1`) in Environment Variables so port `5000` binds only to your mesh interface, and point your VPS Traefik/Nginx proxy to `http://<YOUR_PI_TAILSCALE_IP>:5000`.

### Option 3: Portainer

Deploy [`portainer-stack.yml`](portainer-stack.yml) as a Portainer Stack (uses the prebuilt multi-arch `ghcr.io/kashcotton/airscrobble:latest` image). Change `DASHBOARD_USERNAME`, `DASHBOARD_PASSWORD`, and `FLASK_SECRET_KEY` before deploying.

---

## First-time setup

Sign in to your AirScrobble dashboard and open **Settings**.

<p align="center">
  <img src="docs/screenshots/settings.png" alt="AirScrobble Settings Page" width="100%">
</p>

### 1. Connect Apple Music

Choose whichever mode fits you best under **Apple Music (Cloud History)**:

#### Option A — One-Click Auth Portal (Easiest, no Apple Developer account required)
1. Leave Apple Music mode on **AirScrobble Auth Portal (1-Click)** (defaults to `https://airscrobble.pages.dev`).
2. Click **Connect Apple Music**.
3. Sign in with Apple in the official MusicKit popup. You'll be redirected straight back to Settings with your **Music User Token** filled in automatically.
4. Click **Save Settings**, then click **Test Apple Music**.

> `airscrobble.pages.dev` only serves signed MusicKit Developer JWTs and runs Apple's client-side sign-in. Your user token is returned via a URL fragment (`#apple_user_token=...`) and is never stored on the portal.

#### Option B — Own MusicKit Key (If you have an Apple Developer account)
1. In the [Apple Developer Portal](https://developer.apple.com/account), note your 10-character **Team ID** under **Membership details**.
2. Go to **Certificates, Identifiers & Profiles → Identifiers → `+` → Media IDs**, enable **MusicKit**, and register a Media ID (for example `media.com.yourdomain.airscrobble`).
3. Go to **Keys → `+`**, enable **MusicKit**, click **Configure** to link your Media ID, register the key, copy the 10-character **Key ID**, and download the `.p8` file.
4. In AirScrobble Settings, switch Apple Music mode to **Own MusicKit Key**, enter your **Team ID**, **Key ID**, and `.p8` private key, and click **Save Settings**.
5. Click **Connect Apple Music**, authorize in Apple's popup, click **Save Settings**, and run **Test Apple Music**.

#### Option C — Web Token Fallback
1. Switch Apple Music mode to **Web Token Fallback**.
2. Sign in to [music.apple.com](https://music.apple.com), open DevTools (`F12`) → **Application** → **Cookies** → `https://music.apple.com`, and copy `media-user-token`.
3. Paste it into **Music User Token**, click **Save Settings**, and run **Test Apple Music**.

### 2. Connect Spotify (Free or Premium)

1. Sign in to [open.spotify.com](https://open.spotify.com) in your browser.
2. Open DevTools (`F12`) → **Application** → **Cookies** → `https://open.spotify.com` and copy the **`sp_dc`** cookie value.
3. Paste `sp_dc` into **Settings → Spotify Playback** and leave playback mode on **Free Web Player (Recommended)**.
   - If you have Spotify Premium and prefer controlling an existing Spotify Connect device directly, you can switch to **Premium Web API**.
4. *(Optional)* Add a Spotify **Client ID** and **Client Secret** from the [Spotify Developer Dashboard](https://developer.spotify.com/dashboard) as a backup token for track search.
5. Click **Save Settings** and run **Test Spotify**.

### 3. Connect Last.fm (Optional)

Great if you use Last.fm or scrobble Apple Music through apps like Marvis Pro, QuietScrob, Finale, or Cider:

1. Create an API key at [last.fm/api/account/create](https://www.last.fm/api/account/create).
2. Set **Listening Source** to **Last.fm** (or **Both**) and enter your **API Key** and **Username**.
3. Leave **Catch up recently scrobbled tracks** checked so completed scrobbles are queued even when not caught live.

### 4. Push tracks via Webhook (iOS Shortcuts / Scripts)

AirScrobble generates a bearer token automatically under **Settings → Playback Timing & Alerts**. Push any track straight into the queue:

```sh
curl -X POST https://your-airscrobble-url/api/scrobble \
  -H "Authorization: Bearer YOUR_WEBHOOK_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"track": "Nights", "artist": "Frank Ocean", "source": "shortcut"}'
```

### 5. Token expiry alerts (Optional)

Paste an [ntfy.sh](https://ntfy.sh) topic URL, a Discord webhook URL, or any JSON webhook into **Expiry Alert Webhook**. If your Apple Music or Spotify session expires, AirScrobble sends an alert (rate-limited to once every 12 hours per service) and shows a banner on the dashboard.

---

## Environment variables

All credentials can be configured in the web UI or passed via environment variables:

| Variable | Default | Description |
| :--- | :--- | :--- |
| `DASHBOARD_USERNAME` | `admin` | Web dashboard login username |
| `DASHBOARD_PASSWORD` | `airscrobble` | Web dashboard login password |
| `FLASK_SECRET_KEY` | — | Random secret used to sign login sessions |
| `SOURCE_MODE` | `apple_music` | `apple_music`, `lastfm`, or `both` |
| `APPLE_MODE` | `portal` | `portal` (1-click), `musickit` (own `.p8`), or `web` |
| `APPLE_AUTH_SERVER` | `https://airscrobble.pages.dev` | MusicKit auth portal URL for `portal` mode |
| `SPOTIFY_MODE` | `free_web` | `free_web` (no Premium needed) or `premium_api` |
| `PLAYBACK_LENGTH` | `full` | `full` (Discord, Instagram, Tunesimo & Blends) or `fast` (minimum seconds only) |
| `MIN_STREAM_SECONDS` | `42` | Minimum seconds to stream before switching on a new track or in `fast` mode (30–180) |
| `POLL_INTERVAL_SECONDS` | `15` | How often to poll sources in seconds (5–300) |
| `BIND_IP` | `0.0.0.0` | Host IP to bind port `5000` in `coolify-compose.yml` |
| `HOST_PORT` | `5000` | Host port to publish in `coolify-compose.yml` |
| `WEBHOOK_TOKEN` | *(auto-generated)* | Bearer token for `POST /api/scrobble` |
| `NOTIFY_WEBHOOK_URL` | — | Optional ntfy / Discord / JSON alert URL |

Optional credential variables: `APPLE_TEAM_ID`, `APPLE_KEY_ID`, `APPLE_PRIVATE_KEY`, `APPLE_USER_TOKEN`, `LASTFM_API_KEY`, `LASTFM_USERNAME`, `SPOTIFY_SP_DC`, `SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET`.

---

## Hosting your own Auth Portal on Cloudflare Pages

Want to run your own `*.pages.dev` portal with your own Apple Developer MusicKit key? The [`web/`](web/) folder is a zero-dependency Cloudflare Pages site + Pages Function ([`web/functions/api/token.js`](web/functions/api/token.js)).

1. In Cloudflare Dashboard → **Workers & Pages → Create → Pages** *(click "Looking to deploy Pages? Get started" if it defaults to Workers)* → connect this GitHub repo.
2. Configure build settings:
   - **Framework preset:** `None`
   - **Build command:** *(empty)*
   - **Build output directory:** `.`
   - **Root directory (advanced):** `web`
3. Deploy once, then go to **Settings → Variables and Secrets → + Add** and add three **Secret** variables:
   - `APPLE_TEAM_ID`
   - `APPLE_KEY_ID`
   - `APPLE_PRIVATE_KEY` (full `.p8` PEM text)
4. Go to **Deployments → `•••` → Retry deployment**.
5. Verify `https://<your-project>.pages.dev/api/token` returns `{"ok":true,"token":"eyJ..."}`, then point `APPLE_AUTH_SERVER` to your portal URL.

---

## FAQ & Troubleshooting

- **When do my Spotify Blends update?**
  Spotify recalculates official Blends once per day on their servers based on recent listening history. As long as AirScrobble streams your tracks past 30 seconds (default 42s), your Blends update on Spotify's next daily cycle.
- **How long do tokens last?**
  - Short-lived Spotify access tokens refresh continuously inside Chrome, and rotated `sp_dc` cookies are saved back to SQLite automatically (`sp_dc` typically lasts months to a year).
  - Apple Music Developer JWTs auto-rotate automatically. Apple Music User Tokens typically last around 6 months before needing a quick 1-click reconnect in Settings.
- **Why does Compose set `shm_size: 1gb`?**
  Docker defaults `/dev/shm` to 64 MB, which causes headless Chrome tabs to crash during playback. `1gb` keeps Chrome stable long-term.
- **Security note:**
  Treat `sp_dc`, `Music-User-Token`, and `.p8` keys like passwords. Keep your AirScrobble dashboard behind HTTPS and never commit `.env` or `data/airscrobble.db`.

---

## Native macOS app

If you prefer running locally on macOS 14+ without Docker, the Swift app in [`Sources/AirScrobble/`](Sources/AirScrobble/) can still be built directly:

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
