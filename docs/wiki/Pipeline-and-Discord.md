# Pipeline, Discord RPC & Live Badge

## Multi-Scrobble Pipeline (`/pipeline`)

The **Pipeline** tab gives you live health cards, capture/delivery counters, and routing controls for every configured source and client.

### Metadata Transformers
Clean messy track titles, artist names, and albums before scrobbling:
- **Built-in Presets:** Strip YouTube/video tags (`(Official Video)`, `(Official Audio)`, `[HD]`), strip Remaster/Deluxe suffixes, or strip featuring credits (`(feat. ...)`).
- **Custom Regex Rules:** Add prioritized regex find-and-replace rules targeting `track`, `artist`, `album`, or `all`.
- **Live Playground:** Test any messy track/artist/album string right in the UI before saving.

### Dead Letter Queue (DLQ)
If an outbound scrobble destination (Last.fm, ListenBrainz, Koito, or Maloja) is temporarily offline, rate-limited, or returns a server error, Nowheard saves the failed play in SQLite and retries automatically with exponential backoff (`60s` up to `1h`, up to 10 attempts). You can inspect errors and click **Retry**, **Retry All**, or **Dismiss** at any time.

## Native Discord Rich Presence

Nowheard supports official Discord Rich Presence (`activity_type: 2`, "Listening to...") with real album art, live timestamps, and up to two custom link buttons.

1. Create a free Discord application named **Nowheard** at [discord.com/developers/applications](https://discord.com/developers/applications) and copy its **Application ID**.
2. In **Pipeline → Discord Rich Presence**, paste the Application ID, pick your status header mode (**Listening to Artist**, **Listening to Song**, or **Listening to Nowheard**), customize Button 1 (track link to Spotify, Apple Music, YouTube Music, SoundCloud, Tidal, Last.fm, or Songlink) and Button 2 (e.g. GitHub link), enable it, and click **Save Discord**.
3. **Choose how it connects:**
   - **Remote Server (Pi 5 / VPS → Mac/PC):** Click **Download Helper** under **Connections → Discord Status** and run `python3 nowheard-discord.py` on your Mac, Windows, or Linux computer (uses Python's standard library only — zero `pip install`).
   - **Same Host / Docker IPC:** Mount your local Discord IPC socket and optionally set `DISCORD_IPC_PATH` (works with Discord Desktop, Flatpak, Snap, Vesktop, and arRPC).
   - **24/7 with PC Off:** Link your Spotify account in **Discord → Settings → Connections → Spotify** so Discord's own servers show your live `Listening to Spotify` card around the clock directly from your Pi 5.

## Live SVG Badge (`/badge.svg`)

Embed your live Apple Lock Screen–style **Now Playing / Last Played** card in any GitHub README or website:

```markdown
![Now Playing](https://your-nowheard-url/badge.svg?token=YOUR_BADGE_TOKEN)
```

- Automatically shows a smooth live-animated scrub bar while playing and falls back to **Last Played** (`Played 14m ago · Apple Music`) when idle.
- Album artwork is fetched server-side (with iTunes fallback), cached in memory, and inlined as base64 inside the SVG so it renders cleanly through GitHub's Camo image proxy.
