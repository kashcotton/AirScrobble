# Unified Library & Playlist Sync

## Unified Cross-Platform Library (`/library`)

Centralize your saved music across **Apple Music**, **Spotify**, **YouTube Music** (public/unlisted playlists), and **SoundCloud** (public likes) in one searchable dark-mode catalog.

- **Views & Sorting:** Switch between **Songs Grid**, **Albums**, **Artists**, and **List** views, filter by platform or missing tracks, and sort by title, artist, album, or recent.
- **Two-Way Sync:** Click **Sync Missing → Apple** or **Sync Missing → Spotify** to fill gaps across platforms (works on Spotify Free).
- **Artwork Enrichment:** Click **Enrich Art** to backfill missing 600×600 covers via iTunes Search.
- **Export:** Download your entire unified catalog as CSV or JSON.

## Automatic Spotify → Apple Music Playlist Sync (`/blends`)

Mirror any Spotify playlist or **Spotify Blend** into your Apple Music library:

1. Paste any Spotify playlist or Blend URL under **Playlists & Blends**.
2. AirScrobble resolves tracks using batched ISRC matching (with title/artist fallback), creates or updates the linked Apple Music playlist, syncs the playlist description, and caches cover artwork with 1-click download.
3. Background auto-sync checks snapshots every 30 minutes and only adds new tracks when the playlist changes.

## 4-Tier Track Matching & Custom URL Overrides

When syncing a track to Spotify, AirScrobble resolves the Spotify Track ID through four fast tiers:

1. **Persistent SQLite Cache:** Instant `0ms` hit for previously matched songs or ISRCs.
2. **Parallel Race (Songlink + Spotify API):** Races `itunes.apple.com` + `api.song.link` against Spotify's API (with automatic 15-minute cooldown if Spotify returns HTTP `429`).
3. **Background Pre-Resolution:** Starts resolving queued tracks immediately on a background thread while Chrome wakes or finishes switching.
4. **Live Spotify Web Player UI Search:** Searches `open.spotify.com/search/<query>/tracks` inside the logged-in browser session and transitions via Spotify's SPA without reloading the page.

For unreleased tracks, local files, or alternate titles that don't exist on Spotify, click **Map URL** on any track in the dashboard to save a permanent custom Spotify URL override.

## Universal Link Converter

Paste any **Spotify**, **Apple Music**, **YouTube Music**, or **SoundCloud** track URL on the dashboard — or call `POST /api/convert` with your webhook token from an iOS Shortcut — to get instant cross-platform links.
