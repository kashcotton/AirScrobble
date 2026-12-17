from __future__ import annotations

import csv
import hmac
import io
import logging
import os
import secrets
import threading
import time
import urllib.parse
from functools import wraps
from typing import Optional

from dotenv import load_dotenv
from flask import (
    Flask,
    Response,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.middleware.proxy_fix import ProxyFix

import sources
import spotify_worker
import storage

load_dotenv()

DASHBOARD_USER = os.getenv("DASHBOARD_USERNAME", "admin")
DASHBOARD_PASS = os.getenv("DASHBOARD_PASSWORD", "airscrobble")
FLASK_SECRET = os.getenv("FLASK_SECRET_KEY", "change-me-to-something-random")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-5s  %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("airscrobble")

app = Flask(__name__)
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)
app.secret_key = FLASK_SECRET
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

_restart_event = threading.Event()
_queue_wakeup = threading.Event()
_apple_client = sources.AppleMusicClient()
_lastfm_client = sources.LastFmClient()
_listenbrainz_client = sources.ListenBrainzClient()
_soundcloud_client = sources.SoundCloudClient()
_ytmusic_client = sources.YouTubeMusicClient()
_spotify_player = spotify_worker.SpotifyPlayer()


def signal_restart() -> None:
    _restart_event.set()
    _queue_wakeup.set()


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("authed"):
            if request.path.startswith("/api/"):
                return jsonify({"error": "unauthorized"}), 401
            return redirect(url_for("login"))
        return fn(*args, **kwargs)

    return wrapper


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("authed"):
        return redirect(url_for("index"))
    error = None
    if request.method == "POST":
        u = request.form.get("username", "")
        p = request.form.get("password", "")
        if hmac.compare_digest(u, DASHBOARD_USER) and hmac.compare_digest(p, DASHBOARD_PASS):
            session["authed"] = True
            session.permanent = True
            return redirect(url_for("index"))
        error = "Invalid username or password."
    return render_template("login.html", error=error)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/")
@login_required
def index():
    return render_template("index.html", active_nav="dashboard")


@app.route("/library")
@login_required
def library_page():
    return render_template("library.html", active_nav="library")


@app.route("/blends")
@login_required
def blends_page():
    return render_template("blends.html", active_nav="blends")


@app.route("/insights")
@login_required
def insights_page():
    return render_template("insights.html", active_nav="insights")


@app.route("/settings")
@login_required
def settings_page():
    cfg = storage.get_all_config()
    return render_template(
        "settings.html",
        active_nav="settings",
        config=cfg,
        has_private_key=bool(cfg.get("apple_private_key")),
        has_spotify_secret=bool(cfg.get("spotify_client_secret")),
        has_lastfm_secret=bool(cfg.get("lastfm_api_secret")),
        has_lastfm_session=bool(cfg.get("lastfm_session_key")),
        has_listenbrainz_token=bool(cfg.get("listenbrainz_token")),
    )


@app.route("/health")
def health():
    return "ok", 200


@app.route("/api/status")
@login_required
def api_status():
    st = storage.db_get_status()
    cfg = storage.get_all_config()
    st["configured"] = storage.is_configured(cfg)
    st["source_mode"] = cfg.get("source_mode", "apple_music")
    st["spotify_mode"] = cfg.get("spotify_mode", "free_web")
    st["stats"] = storage.queue_stats()
    st["stats"]["scrobbled_lastfm"] = storage.scrobble_count()
    st["token_health"] = storage.get_token_health()
    st["adblock_extensions"] = len(spotify_worker.discover_extensions())
    return jsonify(st)


@app.route("/api/queue")
@login_required
def api_queue():
    return jsonify({"items": storage.list_queue(limit=50)})


@app.route("/api/history")
@login_required
def api_history():
    return jsonify({"items": storage.list_history(limit=50)})


@app.route("/api/queue/<int:item_id>/retry", methods=["POST"])
@login_required
def api_retry_queue(item_id: int):
    ok = storage.retry_queue_item(item_id)
    if ok:
        _queue_wakeup.set()
    return jsonify({"ok": ok})


@app.route("/api/queue/<int:item_id>", methods=["DELETE"])
@login_required
def api_delete_queue(item_id: int):
    ok = storage.delete_queue_item(item_id)
    return jsonify({"ok": ok})


@app.route("/api/queue/clear", methods=["POST"])
@login_required
def api_clear_queue():
    removed = storage.clear_pending_queue()
    return jsonify({"ok": True, "removed": removed})


@app.route("/api/settings", methods=["POST"])
@login_required
def api_save_settings():
    data = request.json or {}
    editable = (
        "source_mode",
        "apple_mode",
        "apple_auth_server",
        "apple_team_id",
        "apple_key_id",
        "apple_dev_token",
        "apple_user_token",
        "lastfm_api_key",
        "lastfm_username",
        "lastfm_catchup",
        "apple_to_lastfm",
        "listenbrainz_url",
        "listenbrainz_username",
        "listenbrainz_catchup",
        "apple_to_listenbrainz",
        "ignore_keywords",
        "quiet_hours_start",
        "quiet_hours_end",
        "spotify_sp_dc",
        "spotify_mode",
        "spotify_client_id",
        "playback_length",
        "min_stream_seconds",
        "poll_interval",
        "notify_webhook_url",
    )
    for key in editable:
        if key in data:
            storage.set_config(key, str(data[key]).strip())

    if data.get("apple_private_key"):
        storage.set_config("apple_private_key", str(data["apple_private_key"]).strip())
    if data.get("spotify_client_secret"):
        storage.set_config("spotify_client_secret", str(data["spotify_client_secret"]).strip())
    if data.get("lastfm_api_secret"):
        storage.set_config("lastfm_api_secret", str(data["lastfm_api_secret"]).strip())
    if data.get("listenbrainz_token"):
        storage.set_config("listenbrainz_token", str(data["listenbrainz_token"]).strip())
    if data.get("regenerate_webhook_token"):
        storage.set_config("webhook_token", secrets.token_hex(20))

    signal_restart()
    return jsonify(
        {
            "ok": True,
            "configured": storage.is_configured(),
            "webhook_token": storage.get_config("webhook_token"),
        }
    )


@app.route("/api/apple/dev-token")
@login_required
def api_apple_dev_token():
    cfg = storage.get_all_config()
    try:
        token = _apple_client.get_developer_token(cfg)
        return jsonify({"ok": True, "token": token})
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400


@app.route("/api/test-apple", methods=["POST"])
@login_required
def api_test_apple():
    data = request.json or {}
    cfg = storage.get_all_config()
    for key in ("apple_mode", "apple_auth_server", "apple_team_id", "apple_key_id", "apple_private_key", "apple_dev_token", "apple_user_token"):
        if data.get(key):
            cfg[key] = str(data[key]).strip()
    result = _apple_client.test_connection(cfg)
    storage.set_token_health(
        "apple_music",
        bool(result.get("ok")),
        result.get("latest") if result.get("ok") else result.get("error", "Connection failed"),
    )
    return jsonify(result)


@app.route("/api/test-lastfm", methods=["POST"])
@login_required
def api_test_lastfm():
    data = request.json or {}
    api_key = str(data.get("api_key", "")).strip() or storage.get_config("lastfm_api_key")
    username = str(data.get("username", "")).strip() or storage.get_config("lastfm_username")
    auth_server = storage.get_config("apple_auth_server")
    return jsonify(_lastfm_client.test_connection(api_key, username, auth_server=auth_server))


@app.route("/api/lastfm/auth-url")
@login_required
def api_lastfm_auth_url():
    api_key = storage.get_config("lastfm_api_key")
    api_secret = storage.get_config("lastfm_api_secret")
    if not api_key or not api_secret:
        return jsonify({"ok": False, "error": "Save your Last.fm API Key and Shared Secret first."}), 400
    cb_url = url_for("api_lastfm_callback", _external=True)
    return jsonify({"ok": True, "url": _lastfm_client.get_auth_url(api_key, cb_url)})


@app.route("/api/lastfm/callback")
@login_required
def api_lastfm_callback():
    token = request.args.get("token", "").strip()
    api_key = storage.get_config("lastfm_api_key")
    api_secret = storage.get_config("lastfm_api_secret")
    if not token or not api_key or not api_secret:
        return redirect(url_for("settings_page", lastfm_error="Missing Last.fm token or credentials."))
    try:
        res = _lastfm_client.exchange_token(api_key, api_secret, token)
        storage.set_config("lastfm_session_key", res["session_key"])
        if res.get("username"):
            storage.set_config("lastfm_username", res["username"])
        storage.set_config("apple_to_lastfm", "1")
        storage.set_token_health("lastfm", True, "Connected")
        signal_restart()
        return redirect(url_for("settings_page", lastfm_connected="1"))
    except Exception as exc:
        return redirect(url_for("settings_page", lastfm_error=str(exc)))


@app.route("/api/lastfm/disconnect", methods=["POST"])
@login_required
def api_lastfm_disconnect():
    storage.set_config("lastfm_session_key", "")
    storage.set_config("apple_to_lastfm", "0")
    signal_restart()
    return jsonify({"ok": True})


@app.route("/api/test-listenbrainz", methods=["POST"])
@login_required
def api_test_listenbrainz():
    data = request.json or {}
    base_url = str(data.get("listenbrainz_url", "")).strip() or storage.get_config("listenbrainz_url")
    user = str(data.get("listenbrainz_username", "")).strip() or storage.get_config("listenbrainz_username")
    tok = str(data.get("listenbrainz_token", "")).strip() or storage.get_config("listenbrainz_token")
    return jsonify(_listenbrainz_client.test_connection(username=user, token=tok, base_url=base_url))


@app.route("/api/insights")
@login_required
def api_insights():
    try:
        days = int(request.args.get("days", "30"))
    except ValueError:
        days = 30
    return jsonify(storage.get_insights(days=days))


@app.route("/api/export")
@login_required
def api_export():
    fmt = request.args.get("format", "json").lower()
    rows = storage.export_history(limit=5000)
    if fmt == "csv":
        buf = io.StringIO()
        fields = ["id", "source", "track", "artist", "album", "status", "spotify_uri", "created_at"]
        writer = csv.DictWriter(buf, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
        return Response(
            buf.getvalue(),
            mimetype="text/csv",
            headers={"Content-Disposition": "attachment; filename=airscrobble-history.csv"},
        )
    return jsonify({"count": len(rows), "items": rows})


@app.route("/api/convert", methods=["POST"])
def api_convert():
    if not session.get("authed"):
        expected = storage.get_config("webhook_token")
        auth_header = request.headers.get("Authorization", "")
        provided = auth_header.removeprefix("Bearer ").strip() if auth_header.startswith("Bearer ") else ""
        if not expected or not hmac.compare_digest(provided, expected):
            return jsonify({"error": "unauthorized"}), 401

    data = request.json or {}
    raw_url = str(data.get("url", "")).strip()
    if not raw_url:
        return jsonify({"ok": False, "error": "Paste a Spotify or Apple Music track URL."}), 400

    cfg = storage.get_all_config()
    sp_track_id = spotify_worker.parse_track_id(raw_url)
    if sp_track_id:
        sp = _spotify_player.fetch_track_by_id(sp_track_id)
        if not sp:
            return jsonify({"ok": False, "error": "Could not load track from Spotify."}), 404
        storefront = _apple_client.get_storefront(cfg)
        apple_id = None
        if sp.get("isrc"):
            try:
                isrc_res = _apple_client.lookup_isrc_batch(cfg, storefront, [sp["isrc"]])
                apple_id = isrc_res.get(sp["isrc"])
            except Exception:
                apple_id = None
        if not apple_id:
            try:
                apple_id = _apple_client.search_catalog_song(cfg, storefront, sp["track"], sp["artist"])
            except Exception:
                apple_id = None
        apple_url = (
            f"https://music.apple.com/{storefront}/song/{apple_id}"
            if apple_id
            else f"https://music.apple.com/search?term={sp['artist']} {sp['track']}"
        )
        return jsonify(
            {
                "ok": True,
                "from": "spotify",
                "track": sp["track"],
                "artist": sp["artist"],
                "album": sp["album"],
                "artwork": sp["artwork"],
                "spotify_url": sp["spotify_url"],
                "apple_url": apple_url,
                "ytmusic_url": f"https://music.youtube.com/search?q={urllib.parse.quote(sp['artist'] + ' ' + sp['track'])}",
                "soundcloud_url": f"https://soundcloud.com/search/sounds?q={urllib.parse.quote(sp['artist'] + ' ' + sp['track'])}",
                "exact": bool(apple_id),
            }
        )

    apple_parsed = sources.parse_apple_song_url(raw_url)
    if apple_parsed:
        storefront, song_id = apple_parsed
        try:
            am = sources.fetch_apple_song_by_id(_apple_client, cfg, storefront, song_id)
        except Exception as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400
        if not am:
            return jsonify({"ok": False, "error": "Could not load track from Apple Music."}), 404
        match = None
        if am.get("isrc"):
            match = _spotify_player.search_by_isrc(am["isrc"])
        if not match:
            match = _spotify_player.search_track(am["track"], am["artist"])
        spotify_url = f"https://open.spotify.com/track/{match[0]}" if match else ""
    return jsonify(
        {
            "ok": True,
            "from": "apple_music",
            "track": am["track"],
            "artist": am["artist"],
            "album": am["album"],
            "artwork": am["artwork"],
            "apple_url": am["apple_url"],
            "spotify_url": spotify_url,
            "ytmusic_url": f"https://music.youtube.com/search?q={urllib.parse.quote(am['artist'] + ' ' + am['track'])}",
            "soundcloud_url": f"https://soundcloud.com/search/sounds?q={urllib.parse.quote(am['artist'] + ' ' + am['track'])}",
            "exact": bool(match),
        }
    )

    if "youtube.com" in raw_url.lower() or "youtu.be" in raw_url.lower():
        yt = _ytmusic_client.fetch_track_metadata(raw_url)
        if not yt:
            return jsonify({"ok": False, "error": "Could not load track from YouTube Music."}), 404
        sp_match = _spotify_player.search_track(yt["track"], yt["artist"])
        storefront = _apple_client.get_storefront(cfg)
        try:
            am_id = _apple_client.search_catalog_song(cfg, storefront, yt["track"], yt["artist"])
        except Exception:
            am_id = None
        return jsonify(
            {
                "ok": True,
                "from": "ytmusic",
                "track": yt["track"],
                "artist": yt["artist"],
                "album": "",
                "artwork": yt["artwork"],
                "ytmusic_url": yt["ytmusic_url"],
                "spotify_url": f"https://open.spotify.com/track/{sp_match[0]}" if sp_match else "",
                "apple_url": f"https://music.apple.com/{storefront}/song/{am_id}" if am_id else f"https://music.apple.com/search?term={urllib.parse.quote(yt['artist'] + ' ' + yt['track'])}",
                "soundcloud_url": f"https://soundcloud.com/search/sounds?q={urllib.parse.quote(yt['artist'] + ' ' + yt['track'])}",
                "exact": bool(sp_match or am_id),
            }
        )

    if "soundcloud.com" in raw_url.lower():
        try:
            sc = _soundcloud_client.resolve_url(raw_url)
        except Exception as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400
        if not sc or not sc.get("title"):
            return jsonify({"ok": False, "error": "Could not load track from SoundCloud."}), 404
        title = (sc.get("title") or "").strip()
        artist = ((sc.get("user") or {}).get("username") or "").strip()
        if " - " in title:
            parts = title.split(" - ", 1)
            artist = parts[0].strip() or artist
            title = parts[1].strip() or title
        sp_match = _spotify_player.search_track(title, artist)
        storefront = _apple_client.get_storefront(cfg)
        try:
            am_id = _apple_client.search_catalog_song(cfg, storefront, title, artist)
        except Exception:
            am_id = None
        return jsonify(
            {
                "ok": True,
                "from": "soundcloud",
                "track": title,
                "artist": artist,
                "album": "",
                "artwork": (sc.get("artwork_url") or "").replace("-large", "-t500x500"),
                "soundcloud_url": sc.get("permalink_url") or raw_url,
                "spotify_url": f"https://open.spotify.com/track/{sp_match[0]}" if sp_match else "",
                "apple_url": f"https://music.apple.com/{storefront}/song/{am_id}" if am_id else f"https://music.apple.com/search?term={urllib.parse.quote(artist + ' ' + title)}",
                "ytmusic_url": f"https://music.youtube.com/search?q={urllib.parse.quote(artist + ' ' + title)}",
                "exact": bool(sp_match or am_id),
            }
        )

    return jsonify({"ok": False, "error": "Unsupported link. Paste a Spotify, Apple Music, YouTube Music, or SoundCloud track URL."}), 400


@app.route("/api/test-spotify", methods=["POST"])
@login_required
def api_test_spotify():
    data = request.json or {}
    sp_dc = str(data.get("spotify_sp_dc", "")).strip() or storage.get_config("spotify_sp_dc")
    return jsonify(_spotify_player.test_session(sp_dc))


@app.route("/api/blends", methods=["GET", "POST"])
@login_required
def api_blends():
    if request.method == "GET":
        return jsonify({"items": storage.list_blends()})

    data = request.json or {}
    raw_url = str(data.get("url", "")).strip()
    blend_id = spotify_worker.parse_playlist_id(raw_url)
    if not blend_id:
        return jsonify({"ok": False, "error": "Enter a valid Spotify Blend URL, URI, or 22-character ID."}), 400

    canonical_url = f"https://open.spotify.com/playlist/{blend_id}"
    try:
        fetched = _spotify_player.fetch_playlist(blend_id)
        storage.upsert_blend(blend_id, canonical_url, fetched["name"], fetched["tracks"], error=None)
        return jsonify({"ok": True, "id": blend_id, "name": fetched["name"], "track_count": len(fetched["tracks"])})
    except Exception as exc:
        storage.upsert_blend(blend_id, canonical_url, "Spotify Blend", [], error=str(exc))
        return jsonify({"ok": True, "id": blend_id, "warning": str(exc)})


@app.route("/api/blends/<blend_id>/refresh", methods=["POST"])
@login_required
def api_refresh_blend(blend_id: str):
    clean_id = spotify_worker.parse_playlist_id(blend_id)
    if not clean_id:
        return jsonify({"ok": False, "error": "Invalid playlist ID."}), 400
    canonical_url = f"https://open.spotify.com/playlist/{clean_id}"
    try:
        fetched = _spotify_player.fetch_playlist(clean_id)
        storage.upsert_blend(clean_id, canonical_url, fetched["name"], fetched["tracks"], error=None)
        return jsonify({"ok": True, "name": fetched["name"], "track_count": len(fetched["tracks"])})
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400


@app.route("/api/blends/<blend_id>", methods=["DELETE"])
@login_required
def api_delete_blend(blend_id: str):
    return jsonify({"ok": storage.delete_blend(blend_id)})


def _run_playlist_sync(playlist_id: str, force: bool = False) -> dict:
    clean_id = spotify_worker.parse_playlist_id(playlist_id)
    if not clean_id:
        raise RuntimeError("Enter a valid Spotify playlist URL, URI, or 22-character ID.")
    cfg = storage.get_all_config()
    if not storage.has_apple_configured(cfg):
        raise RuntimeError("Connect Apple Music in Settings before syncing playlists.")

    canonical_url = f"https://open.spotify.com/playlist/{clean_id}"
    existing = storage.get_playlist_sync(clean_id)
    auto_sync = existing["auto_sync"] if existing else True
    existing_apple_id = existing["apple_playlist_id"] if existing else ""

    if not force and existing and existing.get("spotify_snapshot_id") and existing_apple_id:
        snap = _spotify_player.fetch_playlist_snapshot(clean_id)
        if snap["snapshot_id"] and snap["snapshot_id"] == existing["spotify_snapshot_id"]:
            return {
                "ok": True,
                "id": clean_id,
                "name": snap["name"],
                "unchanged": True,
                "matched_count": existing["matched_count"],
                "total_count": existing["total_count"],
            }

    fetched = _spotify_player.fetch_playlist(clean_id)
    result = _apple_client.sync_spotify_playlist(cfg, fetched, existing_apple_id=existing_apple_id)
    storage.upsert_playlist_sync(
        clean_id,
        canonical_url,
        name=fetched["name"],
        description=fetched["description"],
        cover_url=fetched["cover_url"],
        spotify_snapshot_id=fetched["snapshot_id"],
        apple_playlist_id=result["apple_playlist_id"],
        auto_sync=auto_sync,
        matched_count=result["matched_count"],
        total_count=len(fetched["tracks"]),
        error=None,
    )
    return {
        "ok": True,
        "id": clean_id,
        "name": fetched["name"],
        "apple_playlist_id": result["apple_playlist_id"],
        "matched_count": result["matched_count"],
        "added_count": result["added_count"],
        "total_count": len(fetched["tracks"]),
    }


@app.route("/api/playlists", methods=["GET", "POST"])
@login_required
def api_playlists():
    if request.method == "GET":
        return jsonify({"items": storage.list_playlist_syncs()})

    data = request.json or {}
    raw_url = str(data.get("url", "")).strip()
    clean_id = spotify_worker.parse_playlist_id(raw_url)
    if not clean_id:
        return jsonify({"ok": False, "error": "Enter a valid Spotify playlist URL, URI, or 22-character ID."}), 400

    canonical_url = f"https://open.spotify.com/playlist/{clean_id}"
    try:
        return jsonify(_run_playlist_sync(clean_id, force=True))
    except Exception as exc:
        storage.upsert_playlist_sync(clean_id, canonical_url, error=str(exc))
        return jsonify({"ok": False, "id": clean_id, "error": str(exc)}), 400


@app.route("/api/playlists/<playlist_id>/sync", methods=["POST"])
@login_required
def api_sync_playlist(playlist_id: str):
    try:
        return jsonify(_run_playlist_sync(playlist_id, force=True))
    except Exception as exc:
        existing = storage.get_playlist_sync(playlist_id)
        if existing:
            storage.upsert_playlist_sync(
                playlist_id,
                existing["spotify_url"],
                name=existing["name"],
                description=existing["description"],
                cover_url=existing["cover_url"],
                spotify_snapshot_id=existing["spotify_snapshot_id"],
                apple_playlist_id=existing["apple_playlist_id"],
                auto_sync=existing["auto_sync"],
                matched_count=existing["matched_count"],
                total_count=existing["total_count"],
                error=str(exc),
            )
        return jsonify({"ok": False, "error": str(exc)}), 400


@app.route("/api/playlists/<playlist_id>/rebuild", methods=["POST"])
@login_required
def api_rebuild_playlist(playlist_id: str):
    storage.clear_playlist_apple_id(playlist_id)
    try:
        return jsonify(_run_playlist_sync(playlist_id, force=True))
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400


@app.route("/api/playlists/<playlist_id>/toggle", methods=["POST"])
@login_required
def api_toggle_playlist(playlist_id: str):
    data = request.json or {}
    enabled = bool(data.get("auto_sync", True))
    return jsonify({"ok": storage.set_playlist_auto_sync(playlist_id, enabled), "auto_sync": enabled})


@app.route("/api/playlists/<playlist_id>", methods=["DELETE"])
@login_required
def api_delete_playlist(playlist_id: str):
    return jsonify({"ok": storage.delete_playlist_sync(playlist_id)})


@app.route("/api/library")
@login_required
def api_library():
    flt = request.args.get("filter", "all")
    q = request.args.get("q", "")
    sort = request.args.get("sort", "recent")
    try:
        limit = min(1000, max(10, int(request.args.get("limit", "300"))))
    except ValueError:
        limit = 300
    return jsonify(
        {
            "stats": storage.library_stats(),
            "items": storage.list_library_tracks(platform_filter=flt, query=q, sort=sort, limit=limit),
        }
    )


@app.route("/api/library/queue", methods=["POST"])
@login_required
def api_library_queue():
    data = request.json or {}
    nkey = str(data.get("norm_key", "")).strip()
    row = storage.get_library_track(nkey)
    if not row:
        return jsonify({"ok": False, "error": "Track not found."}), 404
    item_id = storage.enqueue_track(
        source="apple_music" if row["in_apple"] else "webhook",
        track=row["track"],
        artist=row["artist"],
        album=row["album"],
        artwork=row["artwork"],
        dedupe_key=f"lib:{int(time.time() // 30)}:{nkey}",
    )
    if item_id:
        _queue_wakeup.set()
    return jsonify({"ok": True, "queued": bool(item_id)})


@app.route("/api/library/enrich-art", methods=["POST"])
@login_required
def api_library_enrich_art():
    rows = storage.list_library_tracks(platform_filter="all", limit=500)
    missing = [r for r in rows if not r.get("artwork")][:25]
    updated = 0
    for r in missing:
        art = sources.lookup_itunes_artwork(r["artist"], r["track"])
        if art:
            storage.update_library_artwork(r["norm_key"], art)
            updated += 1
    return jsonify({"ok": True, "updated": updated})


@app.route("/api/library/import", methods=["POST"])
@login_required
def api_library_import():
    cfg = storage.get_all_config()
    imported_apple = 0
    imported_spotify = 0
    warnings: list[str] = []

    if storage.has_apple_configured(cfg):
        try:
            am_songs = _apple_client.fetch_library_songs(cfg, max_pages=10)
            imported_apple = storage.upsert_library_tracks(am_songs, "apple_music")
        except Exception as exc:
            warnings.append(f"Apple Music: {exc}")
    else:
        warnings.append("Apple Music not connected")

    if cfg.get("spotify_sp_dc"):
        try:
            sp_songs = _spotify_player.fetch_liked_tracks(max_pages=10)
            for s in sp_songs:
                s["norm_key"] = sources.normalize_scrobble_key(s["artist"], s["track"])
            imported_spotify = storage.upsert_library_tracks(sp_songs, "spotify")
        except Exception as exc:
            warnings.append(f"Spotify: {exc}")
    else:
        warnings.append("Spotify not connected")

    return jsonify(
        {
            "ok": True,
            "imported_apple": imported_apple,
            "imported_spotify": imported_spotify,
            "warnings": warnings,
            "stats": storage.library_stats(),
        }
    )


@app.route("/api/library/import-external", methods=["POST"])
@login_required
def api_library_import_external():
    data = request.json or {}
    platform = str(data.get("platform", "")).strip()
    target = str(data.get("target", "")).strip()
    try:
        if platform == "soundcloud":
            tracks = _soundcloud_client.fetch_user_likes(target)
            count = storage.upsert_library_tracks(tracks, "soundcloud")
            return jsonify({"ok": True, "imported": count, "stats": storage.library_stats()})
        if platform == "ytmusic":
            tracks = _ytmusic_client.fetch_public_playlist(target)
            count = storage.upsert_library_tracks(tracks, "ytmusic")
            return jsonify({"ok": True, "imported": count, "stats": storage.library_stats()})
        return jsonify({"ok": False, "error": "Unsupported platform."}), 400
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400


@app.route("/api/library/sync", methods=["POST"])
@login_required
def api_library_sync():
    data = request.json or {}
    direction = str(data.get("direction", "")).strip()
    single_key = str(data.get("norm_key", "")).strip()
    cfg = storage.get_all_config()

    if direction == "to_apple":
        if not storage.has_apple_configured(cfg):
            return jsonify({"ok": False, "error": "Connect Apple Music in Settings first."}), 400
        if single_key:
            row = storage.get_library_track(single_key)
            candidates = [row] if row and not row["in_apple"] else []
        else:
            candidates = storage.list_library_tracks(platform_filter="spotify_only", limit=50)
        if not candidates:
            return jsonify({"ok": True, "synced": 0, "stats": storage.library_stats()})
        try:
            storefront = _apple_client.get_storefront(cfg)
            isrcs = [c["isrc"] for c in candidates if c.get("isrc")]
            isrc_map = _apple_client.lookup_isrc_batch(cfg, storefront, isrcs) if isrcs else {}
            to_add_ids: list[str] = []
            matched_rows: list[tuple[str, str]] = []
            for c in candidates:
                aid = (isrc_map.get(c["isrc"]) if c.get("isrc") else None) or _apple_client.search_catalog_song(
                    cfg, storefront, c["track"], c["artist"]
                )
                if aid:
                    to_add_ids.append(aid)
                    matched_rows.append((c["norm_key"], aid))
            if to_add_ids:
                _apple_client.add_songs_to_library(cfg, to_add_ids)
                for nkey, aid in matched_rows:
                    storage.mark_library_track_platform(nkey, "apple_music", aid)
            return jsonify({"ok": True, "synced": len(matched_rows), "stats": storage.library_stats()})
        except Exception as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400

    if direction == "to_spotify":
        if single_key:
            row = storage.get_library_track(single_key)
            candidates = [row] if row and not row["in_spotify"] else []
        else:
            candidates = storage.list_library_tracks(platform_filter="apple_only", limit=50)
        if not candidates:
            return jsonify({"ok": True, "synced": 0, "stats": storage.library_stats()})
        try:
            to_save_ids: list[str] = []
            matched_rows: list[tuple[str, str]] = []
            for c in candidates:
                match = (_spotify_player.search_by_isrc(c["isrc"]) if c.get("isrc") else None) or _spotify_player.search_track(
                    c["track"], c["artist"]
                )
                if match:
                    to_save_ids.append(match[0])
                    matched_rows.append((c["norm_key"], match[0]))
            if to_save_ids:
                _spotify_player.save_tracks_to_library(to_save_ids)
                for nkey, sid in matched_rows:
                    storage.mark_library_track_platform(nkey, "spotify", sid)
            return jsonify({"ok": True, "synced": len(matched_rows), "stats": storage.library_stats()})
        except Exception as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400

    return jsonify({"ok": False, "error": "direction must be 'to_apple' or 'to_spotify'"}), 400


@app.route("/api/library/export")
@login_required
def api_library_export():
    fmt = request.args.get("format", "json").lower()
    rows = storage.list_library_tracks(platform_filter="all", limit=5000)
    if fmt == "csv":
        buf = io.StringIO()
        fields = ["track", "artist", "album", "isrc", "in_apple", "in_spotify", "apple_id", "spotify_id"]
        writer = csv.DictWriter(buf, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
        return Response(
            buf.getvalue(),
            mimetype="text/csv",
            headers={"Content-Disposition": "attachment; filename=airscrobble-library.csv"},
        )
    return jsonify({"count": len(rows), "items": rows})


@app.route("/api/scrobble", methods=["POST"])
def api_scrobble():
    expected = storage.get_config("webhook_token")
    auth_header = request.headers.get("Authorization", "")
    provided = auth_header.removeprefix("Bearer ").strip() if auth_header.startswith("Bearer ") else ""
    if not provided:
        provided = (request.json or {}).get("token", "")
    if not expected or not hmac.compare_digest(provided, expected):
        return jsonify({"error": "unauthorized"}), 401

    data = request.json or {}
    track = str(data.get("track", "")).strip()
    artist = str(data.get("artist", "")).strip()
    if not track or not artist:
        return jsonify({"ok": False, "error": "track and artist are required"}), 400

    album = str(data.get("album", "")).strip()
    artwork = str(data.get("artwork", "")).strip()
    source_name = str(data.get("source", "webhook")).strip() or "webhook"
    item_id = storage.enqueue_track(
        source=source_name,
        track=track,
        artist=artist,
        album=album,
        artwork=artwork,
        dedupe_key=f"wh:{int(time.time() // 30)}:{artist.lower()}:{track.lower()}",
    )
    if item_id:
        _queue_wakeup.set()
    return jsonify({"ok": True, "queued": bool(item_id), "id": item_id})


def source_poller_loop() -> None:
    while True:
        cfg = storage.get_all_config()
        if not storage.is_configured(cfg):
            _restart_event.wait(timeout=10)
            continue

        try:
            interval = min(300, max(5, int(cfg.get("poll_interval", "15"))))
        except ValueError:
            interval = 15

        mode = cfg.get("source_mode", "apple_music")
        notify_url = cfg.get("notify_webhook_url", "")
        ignore_keywords = cfg.get("ignore_keywords", "")
        added = 0

        if mode in ("apple_music", "both", "all") and storage.has_apple_configured(cfg):
            try:
                tracks = _apple_client.poll_new_tracks(cfg)
                storage.set_token_health("apple_music", True, "Connected")
                can_scrobble_lfm = (
                    cfg.get("apple_to_lastfm") == "1"
                    and bool(cfg.get("lastfm_api_key"))
                    and bool(cfg.get("lastfm_api_secret"))
                    and bool(cfg.get("lastfm_session_key"))
                )
                can_scrobble_lb = (
                    cfg.get("apple_to_listenbrainz") == "1"
                    and bool(cfg.get("listenbrainz_token"))
                )
                for idx, t in enumerate(tracks):
                    if sources.is_ignored_track(t.artist, t.track, ignore_keywords):
                        log.info("Ignored track by filter: %s — %s", t.track, t.artist)
                        continue
                    if storage.enqueue_track(
                        source=t.source,
                        track=t.track,
                        artist=t.artist,
                        album=t.album,
                        artwork=t.artwork,
                        dedupe_key=t.dedupe_key,
                    ):
                        added += 1
                    ts = int(time.time()) - max(0, (len(tracks) - 1 - idx) * 60)
                    if can_scrobble_lfm:
                        ok_scr, scr_msg = _lastfm_client.scrobble_track(
                            api_key=cfg["lastfm_api_key"],
                            api_secret=cfg["lastfm_api_secret"],
                            session_key=cfg["lastfm_session_key"],
                            username=cfg.get("lastfm_username", ""),
                            artist=t.artist,
                            track=t.track,
                            album=t.album,
                            dedupe_key=t.dedupe_key,
                            timestamp=ts,
                        )
                        if ok_scr:
                            log.info("Scrobbled to Last.fm: %s — %s", t.track, t.artist)
                        else:
                            log.info("Skipped Last.fm scrobble (%s): %s — %s", scr_msg, t.track, t.artist)
                    if can_scrobble_lb:
                        ok_lb, lb_msg = _listenbrainz_client.submit_listen(
                            token=cfg["listenbrainz_token"],
                            artist=t.artist,
                            track=t.track,
                            album=t.album,
                            timestamp=ts,
                            base_url=cfg.get("listenbrainz_url", ""),
                        )
                        if ok_lb:
                            log.info("Submitted to ListenBrainz: %s — %s", t.track, t.artist)
                        else:
                            log.warning("ListenBrainz submit failed (%s): %s — %s", lb_msg, t.track, t.artist)
            except sources.TokenExpiredError as exc:
                log.warning("Apple Music auth error: %s", exc)
                storage.set_token_health("apple_music", False, str(exc))
                sources.send_expiry_alert(notify_url, "Apple Music", str(exc))
            except Exception as exc:
                log.warning("Apple Music poll failed: %s", exc)

        if mode in ("lastfm", "both", "all") and storage.has_lastfm_configured(cfg):
            try:
                catchup = cfg.get("lastfm_catchup", "1") != "0"
                tracks = _lastfm_client.poll_tracks(
                    cfg["lastfm_api_key"],
                    cfg["lastfm_username"],
                    catchup=catchup,
                    auth_server=cfg.get("apple_auth_server", ""),
                )
                storage.set_token_health("lastfm", True, "Connected")
                for t in tracks:
                    if sources.is_ignored_track(t.artist, t.track, ignore_keywords):
                        continue
                    if storage.enqueue_track(
                        source=t.source,
                        track=t.track,
                        artist=t.artist,
                        album=t.album,
                        artwork=t.artwork,
                        dedupe_key=t.dedupe_key,
                    ):
                        added += 1
            except Exception as exc:
                log.warning("Last.fm poll failed: %s", exc)

        if mode in ("listenbrainz", "both", "all") and storage.has_listenbrainz_configured(cfg):
            try:
                lb_catchup = cfg.get("listenbrainz_catchup", "1") != "0"
                tracks = _listenbrainz_client.poll_tracks(
                    cfg["listenbrainz_username"],
                    catchup=lb_catchup,
                    base_url=cfg.get("listenbrainz_url", ""),
                    token=cfg.get("listenbrainz_token", ""),
                )
                storage.set_token_health("listenbrainz", True, "Connected")
                for t in tracks:
                    if sources.is_ignored_track(t.artist, t.track, ignore_keywords):
                        continue
                    if storage.enqueue_track(
                        source=t.source,
                        track=t.track,
                        artist=t.artist,
                        album=t.album,
                        artwork=t.artwork,
                        dedupe_key=t.dedupe_key,
                    ):
                        added += 1
            except Exception as exc:
                log.warning("ListenBrainz poll failed: %s", exc)

        if added > 0:
            log.info("Queued %d new track(s).", added)
            _queue_wakeup.set()

        _restart_event.wait(timeout=interval)


def playback_worker_loop() -> None:
    backoff = 5
    while True:
        _restart_event.clear()
        cfg = storage.get_all_config()
        if not storage.is_configured(cfg):
            storage.db_set_status("not_configured", detail="Configure a music source and Spotify in Settings.")
            _restart_event.wait()
            continue

        storage.reset_stale_playing()
        spotify_mode = cfg.get("spotify_mode", "free_web")
        full_track = cfg.get("playback_length", "full") != "fast"
        notify_url = cfg.get("notify_webhook_url", "")
        try:
            target_sec = min(180, max(30, int(cfg.get("min_stream_seconds", "42"))))
        except ValueError:
            target_sec = 42

        try:
            storage.db_set_status("starting", detail="Launching Spotify web session...")
            _spotify_player.launch()
            if not _spotify_player.is_alive():
                msg = "Spotify session is logged out. Refresh sp_dc in Settings."
                storage.db_set_status("error", error=msg)
                sources.send_expiry_alert(notify_url, "Spotify", msg)
                _restart_event.wait(timeout=60)
                continue

            backoff = 5
            storage.db_set_status("idle", detail="Listening for new tracks", target=target_sec)

            while not _restart_event.is_set():
                if not _spotify_player.is_alive():
                    storage.db_set_status("error", error="Spotify browser session closed. Restarting...")
                    break

                if sources.in_quiet_hours(cfg.get("quiet_hours_start", ""), cfg.get("quiet_hours_end", "")):
                    _spotify_player.pause()
                    storage.db_set_status("idle", detail="Paused during quiet hours", target=target_sec)
                    _restart_event.wait(timeout=30)
                    continue

                item = storage.claim_next_pending()
                if not item:
                    _queue_wakeup.wait(timeout=4)
                    _queue_wakeup.clear()
                    continue

                track = item["track"]
                artist = item["artist"]
                source = item["source"]
                storage.db_set_status(
                    "syncing",
                    source=source,
                    track=track,
                    artist=artist,
                    album=item.get("album"),
                    artwork=item.get("artwork"),
                    detail="Matching on Spotify...",
                    elapsed=0,
                    target=target_sec,
                )

                match = _spotify_player.search_track(track, artist)
                if not match:
                    log.info("No Spotify match for %s — %s", track, artist)
                    storage.finish_queue_item(item["id"], "skipped", error="No close match on Spotify")
                    storage.db_set_status("idle", detail="Listening for new tracks", target=target_sec)
                    continue

                track_id, track_uri = match
                ok = False

                if spotify_mode == "premium_api":
                    ok = _spotify_player.play_track_premium_api(track_uri)
                    if ok:
                        storage.db_set_status(
                            "syncing",
                            source=source,
                            track=track,
                            artist=artist,
                            album=item.get("album"),
                            artwork=item.get("artwork"),
                            spotify_uri=track_uri,
                            detail="Playing on Spotify Premium",
                            elapsed=target_sec,
                            target=target_sec,
                        )
                        _restart_event.wait(timeout=target_sec)

                if not ok:
                    def on_progress(sec: int, goal: int, detail: str) -> None:
                        storage.db_set_status(
                            "syncing",
                            source=source,
                            track=track,
                            artist=artist,
                            album=item.get("album"),
                            artwork=item.get("artwork"),
                            spotify_uri=track_uri,
                            detail=detail,
                            elapsed=sec,
                            target=goal,
                        )

                    ok = _spotify_player.play_track_free(
                        track_id=track_id,
                        target_seconds=target_sec,
                        stop_event=_restart_event,
                        on_progress=on_progress,
                        full_track=full_track,
                        has_next_fn=storage.has_pending_tracks,
                    )

                if ok:
                    storage.finish_queue_item(item["id"], "synced", spotify_uri=track_uri)
                    log.info("Synced: %s — %s (%s)", track, artist, track_uri)
                else:
                    storage.finish_queue_item(
                        item["id"],
                        "failed",
                        spotify_uri=track_uri,
                        error="Playback did not reach minimum stream duration",
                    )

                if not storage.list_queue(limit=1):
                    _spotify_player.pause()
                    storage.db_set_status("idle", detail="Listening for new tracks", target=target_sec)

        except Exception as exc:
            log.error("Playback worker error: %s", exc)
            storage.db_set_status("error", error=str(exc))
        finally:
            _spotify_player.shutdown()

        if not _restart_event.is_set():
            _restart_event.wait(timeout=backoff)
            backoff = min(backoff * 2, 120)


def playlist_sync_loop() -> None:
    while True:
        time.sleep(1800)
        cfg = storage.get_all_config()
        if not storage.has_apple_configured(cfg) or not cfg.get("spotify_sp_dc"):
            continue
        for item in storage.list_playlist_syncs():
            if not item.get("auto_sync"):
                continue
            try:
                res = _run_playlist_sync(item["id"], force=False)
                if not res.get("unchanged"):
                    log.info("Auto-synced playlist %s (%d/%d tracks).", res.get("name"), res.get("matched_count", 0), res.get("total_count", 0))
            except Exception as exc:
                log.warning("Auto playlist sync failed for %s: %s", item["id"], exc)


def main() -> None:
    storage.db_init()
    threading.Thread(target=source_poller_loop, daemon=True, name="poller").start()
    threading.Thread(target=playback_worker_loop, daemon=True, name="player").start()
    threading.Thread(target=playlist_sync_loop, daemon=True, name="playlists").start()
    log.info("AirScrobble listening on http://0.0.0.0:5000")
    app.run(host="0.0.0.0", port=5000, debug=False)


if __name__ == "__main__":
    main()
