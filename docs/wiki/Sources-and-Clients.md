# Sources & Clients

AirScrobble acts as a multi-source to multi-client scrobble hub. Every play captured from any source passes through your Metadata Transformers and optional ignore filters, then fans out simultaneously to every enabled destination with automatic loop prevention.

## Inbound Sources

### Apple Music (Headless Cloud History)
Polls `GET /v1/me/recent/played/tracks` across iPhone, iPad, HomePod, Apple TV, Mac, Android, and Web — no Mac needed.
- **AirScrobble Auth Portal (Recommended):** Leave Auth Portal URL at `https://airscrobble.pages.dev`, click **Connect Apple Music**, sign in with Apple, and save. Your Music User Token returns via client-side URL fragment (`#apple_user_token=...`) and is never stored on the portal.
- **Own MusicKit Key:** Enter your Apple Developer **Team ID**, **Key ID**, and `.p8` private key in Settings.
- **Web Token Fallback:** Copy `media-user-token` from cookies on `music.apple.com`.

### Plex Media Server
Configure under **Pipeline → Media Servers & Clients**:
- **Direct Polling:** Enter your Plex URL (e.g. `http://100.64.0.1:32400`), `X-Plex-Token`, optional username filter, and enable polling.
- **Webhook:** Copy the pre-authenticated Plex Webhook URL (`/api/webhook/plex?token=...`) into **Plex Settings → Webhooks**.

### Jellyfin
Configure under **Pipeline → Media Servers & Clients**:
- **Direct Polling:** Enter your Jellyfin URL, API Key, optional username filter, and enable polling.
- **Webhook:** Copy `/api/webhook/jellyfin?token=...` into the Jellyfin Webhook plugin.

### Navidrome / Subsonic
Works with Navidrome, Airsonic, Gonic, Ampache, and any Subsonic API 1.16.1 server using salted MD5 authentication (`getNowPlaying.view`). Enter URL, username, and password in **Pipeline**.

### WebScrobbler (300+ Web Players)
Copy `/api/webhook/webscrobbler?token=...` from **Pipeline** into the WebScrobbler browser extension's Webhook settings to capture plays from YouTube, SoundCloud, Bandcamp, Tidal Web, Deezer, Mixcloud, and more.

### ListenBrainz & Koito (Recommended — 100% Free)
Enter your ListenBrainz username in **Settings** (no API key required). For self-hosted ListenBrainz-compatible servers such as **Koito**, set **API Base URL** (e.g. `https://koito.yourdomain.com/apis/listenbrainz/1`).

### Last.fm
> **Note:** Last.fm enforces an active **Last.fm Pro** subscription on the API key owner's account (`error 33`) to read `user.getRecentTracks`. If you do not have Last.fm Pro, use ListenBrainz, Plex, Jellyfin, Navidrome, or WebScrobbler instead.

### iOS Shortcuts & Custom Webhooks
Send a `POST` request with your bearer token (or `?token=...`):

```sh
curl -X POST https://your-airscrobble-url/api/scrobble \
  -H "Authorization: Bearer YOUR_WEBHOOK_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"track": "Chasing Cars", "artist": "Snow Patrol", "source": "shortcut"}'
```

## Outbound Clients

| Client | Details |
| :--- | :--- |
| **Spotify (Free & Blends)** | Headless Google Chrome (`amd64` & `arm64`) with Widevine DRM and uBlock Origin Lite routed to a silent PulseAudio null-sink. Paste your `sp_dc` cookie from `open.spotify.com` in Settings. Rotated cookies persist automatically. |
| **Last.fm (API 2.0)** | Official `track.scrobble` with 1-click OAuth and three layers of anti-duplicate and anti-loop protection. |
| **ListenBrainz / Koito** | Submits plays via `submit-listens` to ListenBrainz or your custom `LISTENBRAINZ_URL`. |
| **Maloja** | Native `/apis/mlj_1/newscrobble` integration using your Maloja server URL and API key. |
