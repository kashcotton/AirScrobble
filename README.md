<p align="center">
  <img src="static/logo.svg" alt="AirScrobble" width="88" height="88">
</p>

<h1 align="center">AirScrobble</h1>

<p align="center">
  <strong>Keep Spotify's social features without using Spotify.</strong><br>
  Built for people who listen on Apple Music, Plex, Jellyfin, Navidrome, or any other player — but still want Spotify Blends, Discord, Instagram, and Tunesimo because everyone and everything uses Spotify. No Spotify Premium and no 24/7 Mac required.
</p>

<p align="center">
  <a href="https://airscrobble.pages.dev/demo">Live Demo</a> ·
  <a href="https://airscrobble.pages.dev">Auth Portal</a> ·
  <a href="docs/wiki/Home.md">Wiki</a> ·
  <a href="https://airscrobble.pages.dev/wiki">Web Docs</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#deployment">Deployment</a> ·
  <a href="https://ko-fi.com/kashcotton">Donate on Ko-fi</a> ·
  <a href="#legal--disclaimers">Legal &amp; Disclaimers</a>
</p>

---

> [!WARNING]
> **Use at your own risk.** AirScrobble is provided strictly for personal, educational, and self-hosted use. The maintainers and contributors are **not responsible** for your Spotify, Apple Music, Last.fm, ListenBrainz, Discord, Instagram, or any other connected platform accounts — including any warnings, session revocations, rate limits, restrictions, suspensions, bans, or unintended changes to your listening history, scrobbles, or playlists. Automated web playback and session-cookie usage may conflict with third-party Terms of Service; you assume full responsibility for how you configure and run this software.

## Why AirScrobble?

If you prefer **Apple Music** — or self-host your music on **Plex, Jellyfin, or Navidrome**, or listen on **YouTube Music, Tidal, Qobuz, SoundCloud, or Bandcamp** — you shouldn't have to switch to Spotify or pay for a second subscription just because your friends use **Spotify Blends** and apps like **Discord, Instagram, and Tunesimo** are built around Spotify.

AirScrobble solves this cleanly: it runs headless on any `amd64` or `arm64` Docker host (Raspberry Pi 5, Linux VPS, NAS, or home server), captures what you're listening to across all your devices, matches each track on Spotify, and streams it silently inside an isolated **Spotify Free** web session with **uBlock Origin Lite** built in — while also acting as a full multi-scrobble hub for **Last.fm**, **ListenBrainz / Koito**, and **Maloja**.

<p align="center">
  <img src="docs/screenshots/dashboard.png" alt="AirScrobble Sync Monitor Dashboard" width="100%">
</p>

## Key Capabilities

| Capability | Details |
| :--- | :--- |
| **Spotify Free Playback** | Drives native Google Chrome (with Widevine DRM on both `amd64` and `arm64`) routed to a silent PulseAudio null-sink. No Spotify Premium subscription required. |
| **Full-Song & Fast Modes** | Streams full tracks by default so **Discord ("Listening to Spotify")**, **Instagram**, **Tunesimo**, and **Spotify Blends** stay live; transitions cleanly when you switch songs after clearing the 30-second stream threshold. |
| **Built-in Ad Blocking** | Bundles **uBlock Origin Lite (MV3)** in the container image alongside Spotify network-level route blocking and an automatic ad-wait fallback. |
| **Headless Apple Music** | Polls Apple Music cloud history (`GET /v1/me/recent/played/tracks`) across iPhone, iPad, HomePod, Apple TV, Mac, Android, and Web — no Mac required. |
| **Apple Music → Last.fm Scrobbler** | Optional built-in Last.fm API 2.0 scrobbler with 1-click OAuth and three layers of anti-duplicate & anti-loop protection (local dedupe log, 15-minute poll suppression, and live check against your recent Last.fm history before scrobbling). |
| **One-Click MusicKit Auth** | Authorize via official Apple MusicKit JS at [airscrobble.pages.dev](https://airscrobble.pages.dev/connect) with zero Apple Developer account required, or bring your own `.p8` MusicKit key. |
| **Works With Any Last.fm Source** | Not limited to Apple Music — any platform or player that scrobbles to Last.fm (YouTube Music, Tidal, Qobuz, SoundCloud, Plex / Plexamp, Jellyfin, Navidrome, Deezer, Bandcamp, Amazon Music, and more) syncs automatically with live Now Playing and recent-scrobble catch-up, plus `POST /api/scrobble` for iOS Shortcuts and scripts. |
| **Persistent SQLite Queue** | Deduplicates and queues every track so back-to-back albums and offline listening sessions are never dropped. |
| **Unified Music Library** | Centralize your saved songs across **Apple Music**, **Spotify**, **YouTube Music** (playlists), and **SoundCloud** (public likes) in one searchable dark-mode catalog with platform badges, two-way **Sync Missing → Apple / Spotify** (works on Spotify Free), and CSV/JSON export. |
| **Blends & Playlist Sync** | Mirror any Spotify playlist or Blend directly into your Apple Music library with batched ISRC matching, description sync, cached cover thumbnails (with 1-click download), and automatic 30-minute snapshot-based updates. |
| **Universal Link Converter** | Paste any Spotify, Apple Music, YouTube Music, or SoundCloud track URL in the dashboard (or call `POST /api/convert` from an iOS Shortcut) for instant cross-platform links. |
| **ListenBrainz, Koito & Maloja** | 100% free ListenBrainz-compatible inbound sync and outbound scrobbling with custom API URL support (`LISTENBRAINZ_URL`) for self-hosted servers like **Koito** and **Maloja**. |
| **Private Insights & Export** | Built-in local analytics (7d / 30d / all-time top artists, top tracks, active streak, match accuracy) with 1-click CSV and JSON history export. |
| **Ignore Filters & Quiet Hours** | Exclude ambient/sleep artists or keywords (e.g. *White Noise, Rain Sounds*) and pause Spotify syncing during quiet hours so background audio never pollutes your Blends or Discord status. |
| **ISRC-First Matching & Overrides** | Matches tracks via persistent SQLite cache → exact Spotify ISRC lookup → scored title/artist fallback, plus 1-click custom Spotify URL override mapping for unreleased or alternate-titled tracks. |
| **Performance & Ops** | Runs on Gunicorn WSGI with real-time Server-Sent Events (`/api/stream`), automatic Idle Chrome Sleep mode (~45 MB idle RAM on Pi 5), live in-app Logs (`/logs`), global Pause/Skip controls, 1-click SQLite Backup & Restore, PWA installability, and an embeddable Live "Now Playing" SVG Badge (`/badge.svg`). |
| **Security & Multi-User** | Encrypts all stored tokens and keys at rest with **AES-256-GCM** (`AIRSCROBBLE_ENCRYPTION_KEY` or `0600` master key), hashes passwords with salted **scrypt**, enforces brute-force login rate limiting, CSRF tokens, strict HTTP security headers, and full admin/user management (`/account`). |
| **Multi-Scrobble Pipeline** | Full multi-source to multi-client engine (`/pipeline`): poll or receive webhooks from **Apple Music**, **Plex**, **Jellyfin**, **Navidrome / Subsonic**, **WebScrobbler**, **Last.fm**, **ListenBrainz / Koito**, and **iOS Shortcuts**, clean metadata with **Regex Transformers** (with live playground), fan out simultaneously to **Spotify**, **Last.fm**, **ListenBrainz / Koito**, and **Maloja** with loop protection, and automatically recover failed deliveries via the **Dead Letter Queue**. |

<p align="center">
  <img src="docs/screenshots/library.png" alt="AirScrobble Unified Music Library" width="100%">
</p>

<p align="center">
  <img src="docs/screenshots/blends.png" alt="AirScrobble Spotify Blends Tracker" width="100%">
</p>

## Architecture

```
Sources: Apple Music · Plex · Jellyfin · Navidrome/Subsonic
         WebScrobbler · Last.fm · ListenBrainz/Koito · iOS Shortcuts
                                │
                                ▼
             Metadata Transformers (Presets + Custom Regex)
                   & Optional Ignore Filters / Quiet Hours
                                │
                                ▼
                   SQLite Queue & Fan-Out Dispatcher
          ┌─────────────────────┴─────────────────────┐
          ▼                                           ▼
  Spotify Free Engine                        Scrobble Clients
  (ISRC-First Matcher + Override)            · Last.fm (API 2.0)
  Headless Chrome (amd64/arm64 +             · ListenBrainz / Koito
   Widevine DRM + uBlock Origin Lite)        · Maloja
  Silent PulseAudio Null-Sink                └─► Dead Letter Queue
          │                                      (auto-retry backoff)
          ▼
  Spotify Blends · Discord · Instagram · Tunesimo
```

- **Decoupled low-RAM workers:** Source polling, Spotify playback, playlist sync, and Dead Letter Queue recovery run on separate background threads. Idle Chrome Sleep mode automatically shuts down the browser when inactive (~45 MB idle RAM on Raspberry Pi 5).
- **Encrypted at rest:** Every stored token, cookie, API key, and private key is encrypted in SQLite using **AES-256-GCM** (`AIRSCROBBLE_ENCRYPTION_KEY` or an auto-generated `0600` master key).
- **Session resilience:** Short-lived Spotify access tokens refresh automatically inside the browser session, rotated `sp_dc` cookies are persisted back to SQLite, and optional webhook alerts notify you if a session ever requires re-authentication.
- **Reverse-proxy ready:** Built-in Werkzeug `ProxyFix` middleware, strict security headers, and CSRF protection work cleanly behind Traefik, Caddy, Nginx, or Cloudflare Tunnel.

---

## Deployment

### Docker Compose (VPS, Raspberry Pi 5, Home Server)

```sh
git clone https://github.com/kashcotton/AirScrobble.git
cd AirScrobble
cp .env.example .env
```

Update `DASHBOARD_USERNAME`, `DASHBOARD_PASSWORD`, and `FLASK_SECRET_KEY` in `.env`, then start the container:

```sh
docker compose up -d --build
```

Open `http://<your-server-ip>:5000` and sign in.

### Coolify

AirScrobble ships with [`coolify-compose.yml`](coolify-compose.yml) pre-configured for Coolify.

1. In Coolify, select **+ New Resource** → **Public Git Repository** (or **Git Repository with GitHub App** for automatic deployments).
2. Enter `https://github.com/kashcotton/AirScrobble`.
3. Set **Build Pack** to **Docker Compose** and **Docker Compose Location** to `/coolify-compose.yml`.
4. Coolify automatically generates `DASHBOARD_PASSWORD` and `FLASK_SECRET_KEY`, attaches persistent volumes (`/app/data`, `/app/browser_data`), allocates `shm_size: 1gb` for Chrome, and routes HTTPS to port `5000`.
5. Review **Environment Variables** to note your generated `DASHBOARD_PASSWORD`, assign your domain under **Domains**, and click **Deploy**.

> **Tailscale / Headscale VPS-to-Pi proxy:** Leave **Domains** empty on the Pi 5 resource, set `BIND_IP=<PI_MESH_IP>` (e.g. `100.64.0.1`) in Environment Variables, and proxy your VPS domain to `http://<PI_MESH_IP>:5000`.

### Portainer

Deploy [`portainer-stack.yml`](portainer-stack.yml) as a Portainer Stack using the multi-arch `ghcr.io/kashcotton/airscrobble:latest` image (`linux/amd64` and `linux/arm64`). Replace the default credentials before deploying.

---

## Configuration

Sign in to the web dashboard and open **Settings**.

<p align="center">
  <img src="docs/screenshots/settings.png" alt="AirScrobble Settings" width="100%">
</p>

### 1. Apple Music

Select one of three modes under **Apple Music (Cloud History)**:

- **AirScrobble Auth Portal (Recommended — 1-Click, no Apple Developer account):**
  1. Leave the Auth Portal URL at `https://airscrobble.pages.dev`.
  2. Click **Connect Apple Music** and complete Apple's official MusicKit sign-in.
  3. You are returned to Settings with **Music User Token** pre-filled. Click **Save Settings** and run **Test Apple Music**.
- **Own MusicKit Key (Apple Developer account):**
  1. In the [Apple Developer Portal](https://developer.apple.com/account), copy your 10-character **Team ID** under **Membership details**.
  2. Under **Identifiers → `+` → Media IDs**, register a Media ID with **MusicKit** enabled.
  3. Under **Keys → `+`**, create a **MusicKit** key linked to that Media ID, copy the 10-character **Key ID**, and download the `.p8` file.
  4. Enter your Team ID, Key ID, and `.p8` key in Settings, click **Save Settings**, then click **Connect Apple Music**.
- **Web Token Fallback:**
  1. Sign in to [music.apple.com](https://music.apple.com), open DevTools (`F12`) → **Application** → **Cookies**, and copy `media-user-token`.
  2. Paste it into **Music User Token**, click **Save Settings**, and run **Test Apple Music**.

### 2. Spotify

1. Sign in to [open.spotify.com](https://open.spotify.com), open DevTools (`F12`) → **Application** → **Cookies**, and copy the **`sp_dc`** cookie.
2. Paste `sp_dc` under **Spotify Playback** and keep mode on **Free Web Player (Recommended)** (or select **Premium Web API** if you have Premium and want to target an active Spotify Connect device).
3. *(Optional)* Provide a Spotify **Client ID** and **Client Secret** from the [Spotify Developer Dashboard](https://developer.spotify.com/dashboard) as an additional search-token fallback.
4. Click **Save Settings** and run **Test Spotify**.

### 3. ListenBrainz (Recommended — 100% Free) & Last.fm

**Using ListenBrainz (any music platform — free, zero API key needed):**
If you listen on **YouTube Music, Tidal, Qobuz, SoundCloud, Plex / Plexamp, Jellyfin, Navidrome, Deezer, Bandcamp, Amazon Music**, or any player supported by Web Scrobbler / Pano Scrobbler / Finale / Cider:
1. Create a free account at [listenbrainz.org](https://listenbrainz.org) — or use any self-hosted ListenBrainz-compatible server like **Koito** (`https://koito.yourdomain.com/apis/listenbrainz/1`) or **Maloja** by setting **API Base URL**.
2. In AirScrobble Settings, select **ListenBrainz** (or **All Enabled**), enter just your **ListenBrainz Username**, click **Save Settings**, and run **Test ListenBrainz**.
3. *(Optional)* Paste your ListenBrainz User Token to also submit Apple Music plays to ListenBrainz automatically.

**Using Last.fm (requires a Last.fm Pro API key):**
> **Note:** Last.fm now enforces an active **Last.fm Pro** subscription on the API key owner's account (`error 33`) to read `user.getRecentTracks`. If you do not have Last.fm Pro, use **ListenBrainz** above instead.

1. If you have a Last.fm Pro API key, set **Listening Source** to **Last.fm** (or **All Enabled**), enter your **Last.fm Pro API Key** and **Username**, click **Save Settings**, and run **Test Last.fm**.
2. **Scrobbling Apple Music plays to Last.fm (zero dual scrobbles):** Enter your Last.fm **API Key** and **Shared Secret**, save, then click **Connect Last.fm Scrobbler**. Built-in duplicate and loop protection checks both AirScrobble's local scrobble log and your last 5 tracks on Last.fm before scrobbling, so external scrobblers never create duplicates and outbound scrobbles never loop back into your Spotify queue.

### 4. Multi-Scrobble Pipeline (Plex, Jellyfin, Navidrome, WebScrobbler & Maloja)

Open **Pipeline** (`/pipeline`) in the dashboard to configure additional self-hosted sources, outbound scrobble destinations, metadata transformers, and failure recovery:

- **Direct Polling & Webhooks:** Connect **Plex** (`X-Plex-Token` or `POST /api/webhook/plex`), **Jellyfin** (API key or `POST /api/webhook/jellyfin`), **Navidrome / Subsonic** (`getNowPlaying.view`), and **WebScrobbler** (`POST /api/webhook/webscrobbler` — supports SoundCloud, YouTube, Bandcamp, Tidal Web, Deezer, Mixcloud, and 300+ web players).
- **Multi-Client Fan-Out:** Enable any combination of **Spotify (Free & Blends)**, **Last.fm**, **ListenBrainz / Koito**, and **Maloja** (`/apis/mlj_1/newscrobble`). Same-source loop protection ensures plays never bounce back to their originating service.
- **Metadata Transformers:** Toggle built-in cleaners (strip YouTube/video tags, Remaster/Deluxe tags, or featuring credits) or add custom regex rules targeting `track`, `artist`, `album`, or `all`, and preview changes live in the **Transformer Playground**.
- **Dead Letter Queue (DLQ):** Any failed scrobble delivery due to network drops or server downtime is preserved in SQLite and automatically retried with exponential backoff (`60s` up to `1h`, 10 attempts), with 1-click **Retry**, **Retry All**, and **Dismiss** controls.

### 5. Security & Multi-User Accounts

Open **Account** (`/account`) after signing in as admin:

- **Credential Management:** Update your admin username and password at any time (changing a password immediately invalidates all other active sessions via `session_version`).
- **Multi-User & Roles:** Admins can create additional users, assign `admin` or `user` roles, reset passwords, and remove accounts (with built-in protection against removing or demoting the last admin).
- **Encryption & Hardening:** Passwords are stored with salted **scrypt**, all third-party credentials are encrypted at rest with **AES-256-GCM**, logins are protected by a sliding-window IP rate limiter (5 attempts / 15 min), and all mutating routes enforce CSRF validation and strict HTTP security headers.

### 6. Webhook Push (iOS Shortcuts / Scripts)

Use the generated bearer token under **Settings → Playback Timing & Alerts** or copy your pre-authenticated webhook URLs from **Pipeline**:

```sh
curl -X POST https://your-airscrobble-url/api/scrobble \
  -H "Authorization: Bearer YOUR_WEBHOOK_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"track": "Nights", "artist": "Frank Ocean", "source": "shortcut"}'
```

### 7. Expiry Alerts (Optional)

Enter an [ntfy.sh](https://ntfy.sh) topic URL, a Discord webhook URL, or any JSON endpoint in **Expiry Alert Webhook** to receive rate-limited notifications (at most once every 12 hours per service) if a session expires.

---

## Environment Variables

| Variable | Default | Description |
| :--- | :--- | :--- |
| `DASHBOARD_USERNAME` | `admin` | Web dashboard login username |
| `DASHBOARD_PASSWORD` | `airscrobble` | Web dashboard login password |
| `FLASK_SECRET_KEY` | — | Random secret used to sign login sessions |
| `AIRSCROBBLE_ENCRYPTION_KEY` | *(auto-generated)* | Optional master passphrase/key for AES-256-GCM credential encryption (defaults to `data/.master.key` with `0600` permissions) |
| `SOURCE_MODE` | `apple_music` | `apple_music`, `lastfm`, `listenbrainz`, `both`, or `all` |
| `APPLE_MODE` | `portal` | `portal` (1-click), `musickit` (own `.p8`), or `web` |
| `APPLE_AUTH_SERVER` | `https://airscrobble.pages.dev` | MusicKit auth portal URL for `portal` mode |
| `LISTENBRAINZ_URL` | `https://api.listenbrainz.org/1` | Custom ListenBrainz-compatible base URL (e.g. Koito) |
| `SPOTIFY_MODE` | `free_web` | `free_web` (no Premium needed) or `premium_api` |
| `PLAYBACK_LENGTH` | `full` | `full` (Discord, Instagram, Tunesimo & Blends) or `fast` (minimum seconds only) |
| `MIN_STREAM_SECONDS` | `42` | Minimum stream duration before switching or in `fast` mode (30–180) |
| `POLL_INTERVAL_SECONDS` | `15` | Source polling interval in seconds (5–300) |
| `IDLE_SLEEP_MINUTES` | `20` | Minutes of inactivity before sleeping Chrome to save RAM (`0` disables) |
| `BIND_IP` | `0.0.0.0` | Host interface binding in `coolify-compose.yml` |
| `HOST_PORT` | `5000` | Published host port in `coolify-compose.yml` |
| `WEBHOOK_TOKEN` | *(auto-generated)* | Bearer/query token for `/api/scrobble` and `/api/webhook/*` |
| `NOTIFY_WEBHOOK_URL` | — | Optional ntfy / Discord / JSON alert endpoint |

Optional credential overrides: `APPLE_TEAM_ID`, `APPLE_KEY_ID`, `APPLE_PRIVATE_KEY`, `APPLE_USER_TOKEN`, `LASTFM_API_KEY`, `LASTFM_API_SECRET`, `LASTFM_SESSION_KEY`, `LASTFM_USERNAME`, `APPLE_TO_LASTFM`, `LISTENBRAINZ_USERNAME`, `LISTENBRAINZ_TOKEN`, `APPLE_TO_LISTENBRAINZ`, `SPOTIFY_SP_DC`, `SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET`, `PLEX_URL`, `PLEX_TOKEN`, `PLEX_USER`, `PLEX_ENABLED`, `JELLYFIN_URL`, `JELLYFIN_API_KEY`, `JELLYFIN_USER`, `JELLYFIN_ENABLED`, `SUBSONIC_URL`, `SUBSONIC_USER`, `SUBSONIC_PASSWORD`, `SUBSONIC_ENABLED`, `MALOJA_URL`, `MALOJA_API_KEY`, `MALOJA_ENABLED`.

---

## Self-Hosting the Auth Portal (Cloudflare Pages)

The [`web/`](web/) directory is a zero-dependency Cloudflare Pages site and Pages Function ([`web/functions/api/token.js`](web/functions/api/token.js)) that signs MusicKit JWTs using Web Crypto.

1. In Cloudflare Dashboard → **Workers & Pages → Create → Pages** *(select "Looking to deploy Pages? Get started" if it defaults to Workers)* → connect this repository.
2. Set **Framework preset** to `None`, **Build command** empty, **Build output directory** to `.`, and **Root directory (advanced)** to `web`.
3. Deploy once, then add four **Secret** variables under **Settings → Variables and Secrets**: `APPLE_TEAM_ID`, `APPLE_KEY_ID`, `APPLE_PRIVATE_KEY`, and *(optional)* `LASTFM_API_KEY`.
4. Retry the latest deployment and confirm `https://<your-project>.pages.dev/api/token` returns `{"ok":true,"token":"eyJ..."}`.

---

## Native macOS App & Development

The standalone Swift macOS 14+ app remains available in [`Sources/AirScrobble/`](Sources/AirScrobble/):

```sh
./build-mac.sh
open AirScrobble.app
```

Run the test suites locally:

```sh
pip install -r requirements.txt
python3 -m unittest test_dashboard -v
swift test
```

---

## Support the Project

If you like AirScrobble, please consider donating on [Ko-fi](https://ko-fi.com/kashcotton) — it helps keep the hosted auth portal running and supports me while I build my other apps.

---

## Legal & Disclaimers

- **Independent Open-Source Project:** AirScrobble is an independent, community-maintained open-source software project developed by individual contributors, not a commercial entity or incorporated company.
- **No Affiliation & Trademarks:** AirScrobble is **not affiliated with, endorsed by, sponsored by, or officially connected with** Apple Inc. (Apple Music, MusicKit), Spotify AB (Spotify, Spotify Blend), Last.fm Ltd., MetaBrainz Foundation (ListenBrainz), Discord Inc., Meta Platforms, Inc. (Instagram), Tunesimo, Google LLC (YouTube Music, Chrome, Widevine), Tidal, Qobuz, SoundCloud, Plex Inc. (Plex, Plexamp), Jellyfin, Navidrome, Subsonic, Maloja, Koito, WebScrobbler, Deezer, Bandcamp, Amazon Music, Cloudflare, Inc., or uBlock Origin. All product names, trademarks, service marks, and logos are the property of their respective owners and are referenced strictly for identification and interoperability purposes.
- **Third-Party Terms & User Responsibility:** AirScrobble interacts with third-party platforms, media servers, and web interfaces using credentials that you supply. You are solely responsible for how you deploy and operate this software, for safeguarding your own credentials and encryption keys (`AIRSCROBBLE_ENCRYPTION_KEY`, `sp_dc`, `Music-User-Token`, `.p8` keys, media server tokens, and API keys), and for ensuring your usage complies with the applicable Terms of Service and Acceptable Use Policies of each connected service.
- **Privacy & Local Storage:** AirScrobble is self-hosted by design. All listening history, queues, metadata rules, user accounts, and encrypted credentials remain exclusively on your own hardware. The optional public auth portal at `airscrobble.pages.dev` only serves signed MusicKit Developer JWTs and passes your Music User Token back to your browser via a client-side URL fragment (`#apple_user_token=...`); it does not log, store, or transmit your listening history, Spotify cookies, or media server tokens.
- **No Warranty:** This software is provided **"AS IS"**, without warranty of any kind, express or implied, as detailed in the [LICENSE](LICENSE).
