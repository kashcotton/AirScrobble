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
2. Nowheard resolves tracks using batched ISRC matching (with title/artist fallback), creates or updates the linked Apple Music playlist, syncs the playlist description, and caches cover artwork with 1-click download.
3. Background auto-sync checks snapshots every 30 minutes and only adds new tracks when the playlist changes.

## Spotify Track Matching & Custom URL Overrides

Nowheard collects candidates from several places and ranks all of them together instead of taking the first answer:

1. **Cache:** Songs, ISRCs, and manual overrides you've matched before resolve instantly. Songs that couldn't be found are remembered for 6 hours so they aren't searched again and again.
2. **Spotify search:** Exact ISRC lookup first, then up to four cleaned-up searches (title without "feat." or "Remastered", version kept for live or remix plays, and a plain-Latin spelling). Spotify's `429` rate limit pauses API search for 15 minutes.
3. **Deezer:** Finds the song's ISRC for free when your source didn't provide one, then looks that exact recording up on Spotify.
4. **Spotify web player search:** Searches inside the browser session, reads the full results (title, artists, album, length, and whether the track can play in your country), and tries an `isrc:` search first when an ISRC is known.

Every candidate is scored on title, artists, song length, album, and version. Live, remix, acoustic, instrumental, sped-up, karaoke, and cover versions are only picked when that's what you played, and tribute or karaoke artists are rejected. Japanese, Korean, Chinese, and accented titles are compared as written.

For unreleased tracks, local files, or alternate titles that don't exist on Spotify, click **Map URL** on any track in the dashboard to save a permanent custom Spotify URL override.

## Universal Link Converter

Paste any **Spotify**, **Apple Music**, **YouTube Music**, or **SoundCloud** track URL on the dashboard — or call `POST /api/convert` with your webhook token from an iOS Shortcut — to get instant cross-platform links.
