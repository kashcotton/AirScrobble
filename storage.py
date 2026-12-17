from __future__ import annotations

import json
import os
import secrets
import sqlite3
import tempfile
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import security

DB_PATH = Path("data/airscrobble.db")

ENV_MAP = {
    "source_mode": "SOURCE_MODE",
    "apple_mode": "APPLE_MODE",
    "apple_auth_server": "APPLE_AUTH_SERVER",
    "apple_team_id": "APPLE_TEAM_ID",
    "apple_key_id": "APPLE_KEY_ID",
    "apple_private_key": "APPLE_PRIVATE_KEY",
    "apple_dev_token": "APPLE_DEV_TOKEN",
    "apple_user_token": "APPLE_USER_TOKEN",
    "lastfm_api_key": "LASTFM_API_KEY",
    "lastfm_api_secret": "LASTFM_API_SECRET",
    "lastfm_session_key": "LASTFM_SESSION_KEY",
    "lastfm_username": "LASTFM_USERNAME",
    "lastfm_catchup": "LASTFM_CATCHUP",
    "apple_to_lastfm": "APPLE_TO_LASTFM",
    "listenbrainz_url": "LISTENBRAINZ_URL",
    "listenbrainz_username": "LISTENBRAINZ_USERNAME",
    "listenbrainz_token": "LISTENBRAINZ_TOKEN",
    "listenbrainz_catchup": "LISTENBRAINZ_CATCHUP",
    "apple_to_listenbrainz": "APPLE_TO_LISTENBRAINZ",
    "ignore_keywords": "IGNORE_KEYWORDS",
    "quiet_hours_start": "QUIET_HOURS_START",
    "quiet_hours_end": "QUIET_HOURS_END",
    "spotify_sp_dc": "SPOTIFY_SP_DC",
    "spotify_mode": "SPOTIFY_MODE",
    "spotify_client_id": "SPOTIFY_CLIENT_ID",
    "spotify_client_secret": "SPOTIFY_CLIENT_SECRET",
    "playback_length": "PLAYBACK_LENGTH",
    "min_stream_seconds": "MIN_STREAM_SECONDS",
    "poll_interval": "POLL_INTERVAL_SECONDS",
    "idle_sleep_minutes": "IDLE_SLEEP_MINUTES",
    "sync_paused": "SYNC_PAUSED",
    "webhook_token": "WEBHOOK_TOKEN",
    "badge_token": "BADGE_TOKEN",
    "notify_webhook_url": "NOTIFY_WEBHOOK_URL",
    "plex_url": "PLEX_URL",
    "plex_token": "PLEX_TOKEN",
    "plex_user": "PLEX_USER",
    "plex_enabled": "PLEX_ENABLED",
    "jellyfin_url": "JELLYFIN_URL",
    "jellyfin_api_key": "JELLYFIN_API_KEY",
    "jellyfin_user": "JELLYFIN_USER",
    "jellyfin_enabled": "JELLYFIN_ENABLED",
    "subsonic_url": "SUBSONIC_URL",
    "subsonic_user": "SUBSONIC_USER",
    "subsonic_password": "SUBSONIC_PASSWORD",
    "subsonic_enabled": "SUBSONIC_ENABLED",
    "maloja_url": "MALOJA_URL",
    "maloja_api_key": "MALOJA_API_KEY",
    "maloja_enabled": "MALOJA_ENABLED",
    "client_spotify_enabled": "CLIENT_SPOTIFY_ENABLED",
    "client_lastfm_enabled": "CLIENT_LASTFM_ENABLED",
    "client_listenbrainz_enabled": "CLIENT_LISTENBRAINZ_ENABLED",
    "client_maloja_enabled": "CLIENT_MALOJA_ENABLED",
    "tf_strip_remaster": "TF_STRIP_REMASTER",
    "tf_strip_feat": "TF_STRIP_FEAT",
    "tf_strip_video_tags": "TF_STRIP_VIDEO_TAGS",
    "discord_rpc_enabled": "DISCORD_RPC_ENABLED",
    "discord_client_id": "DISCORD_CLIENT_ID",
    "discord_display_mode": "DISCORD_DISPLAY_MODE",
    "discord_button1_enabled": "DISCORD_BUTTON1_ENABLED",
    "discord_button1_label": "DISCORD_BUTTON1_LABEL",
    "discord_button1_platform": "DISCORD_BUTTON1_PLATFORM",
    "discord_button2_enabled": "DISCORD_BUTTON2_ENABLED",
    "discord_button2_label": "DISCORD_BUTTON2_LABEL",
    "discord_button2_url": "DISCORD_BUTTON2_URL",
}

DEFAULTS = {
    "source_mode": "apple_music",
    "apple_mode": "portal",
    "apple_auth_server": "https://airscrobble.pages.dev",
    "lastfm_catchup": "1",
    "apple_to_lastfm": "0",
    "listenbrainz_url": "https://api.listenbrainz.org/1",
    "listenbrainz_catchup": "1",
    "apple_to_listenbrainz": "0",
    "spotify_mode": "free_web",
    "playback_length": "full",
    "min_stream_seconds": "42",
    "poll_interval": "5",
    "idle_sleep_minutes": "20",
    "sync_paused": "0",
    "plex_enabled": "0",
    "jellyfin_enabled": "0",
    "subsonic_enabled": "0",
    "maloja_enabled": "0",
    "client_spotify_enabled": "1",
    "client_lastfm_enabled": "0",
    "client_listenbrainz_enabled": "0",
    "client_maloja_enabled": "0",
    "tf_strip_remaster": "0",
    "tf_strip_feat": "0",
    "tf_strip_video_tags": "1",
    "discord_rpc_enabled": "0",
    "discord_client_id": "",
    "discord_display_mode": "artist",
    "discord_button1_enabled": "1",
    "discord_button1_label": "Listen to Track",
    "discord_button1_platform": "spotify",
    "discord_button2_enabled": "1",
    "discord_button2_label": "AirScrobble on GitHub",
    "discord_button2_url": "https://github.com/kashcotton/AirScrobble",
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def connect_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), timeout=10)
    try:
        conn.row_factory = sqlite3.Row
        with conn:
            yield conn
    finally:
        conn.close()


def db_init() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with connect_db() as conn:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS config (
                key   TEXT PRIMARY KEY,
                value TEXT NOT NULL DEFAULT ''
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS status (
                id          INTEGER PRIMARY KEY CHECK (id = 1),
                state       TEXT NOT NULL DEFAULT 'idle',
                source      TEXT,
                track       TEXT,
                artist      TEXT,
                album       TEXT,
                artwork     TEXT,
                spotify_uri TEXT,
                detail      TEXT,
                elapsed     INTEGER NOT NULL DEFAULT 0,
                target      INTEGER NOT NULL DEFAULT 42,
                error       TEXT,
                updated     TEXT NOT NULL
            )
            """
        )
        cols = {row["name"] for row in conn.execute("PRAGMA table_info(status)")}
        migrations = {
            "source": "ALTER TABLE status ADD COLUMN source TEXT",
            "spotify_uri": "ALTER TABLE status ADD COLUMN spotify_uri TEXT",
            "detail": "ALTER TABLE status ADD COLUMN detail TEXT",
            "elapsed": "ALTER TABLE status ADD COLUMN elapsed INTEGER NOT NULL DEFAULT 0",
            "target": "ALTER TABLE status ADD COLUMN target INTEGER NOT NULL DEFAULT 42",
        }
        for col, ddl in migrations.items():
            if col not in cols:
                conn.execute(ddl)

        conn.execute(
            "INSERT OR IGNORE INTO status (id, state, updated) VALUES (1, 'idle', ?)",
            (utc_now(),),
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS queue (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                source      TEXT NOT NULL,
                track       TEXT NOT NULL,
                artist      TEXT NOT NULL,
                album       TEXT NOT NULL DEFAULT '',
                artwork     TEXT NOT NULL DEFAULT '',
                isrc        TEXT NOT NULL DEFAULT '',
                dedupe_key  TEXT NOT NULL DEFAULT '',
                status      TEXT NOT NULL DEFAULT 'pending',
                spotify_uri TEXT,
                error       TEXT,
                created_at  TEXT NOT NULL,
                updated_at  TEXT NOT NULL
            )
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_queue_status ON queue(status, id)"
        )
        q_cols = {row["name"] for row in conn.execute("PRAGMA table_info(queue)")}
        if "isrc" not in q_cols:
            conn.execute("ALTER TABLE queue ADD COLUMN isrc TEXT NOT NULL DEFAULT ''")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS spotify_cache (
                cache_key   TEXT PRIMARY KEY,
                spotify_id  TEXT NOT NULL,
                spotify_uri TEXT NOT NULL,
                is_manual   INTEGER NOT NULL DEFAULT 0,
                updated_at  TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS seen_tracks (
                source     TEXT NOT NULL,
                dedupe_key TEXT NOT NULL,
                first_seen TEXT NOT NULL,
                PRIMARY KEY (source, dedupe_key)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS blends (
                id           TEXT PRIMARY KEY,
                name         TEXT NOT NULL DEFAULT 'Spotify Blend',
                url          TEXT NOT NULL,
                tracks_json  TEXT NOT NULL DEFAULT '[]',
                track_count  INTEGER NOT NULL DEFAULT 0,
                last_checked TEXT,
                error        TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS token_health (
                service TEXT PRIMARY KEY,
                ok      INTEGER NOT NULL DEFAULT 1,
                message TEXT NOT NULL DEFAULT '',
                updated TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS scrobble_log (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                dedupe_key   TEXT NOT NULL DEFAULT '',
                norm_key     TEXT NOT NULL,
                track        TEXT NOT NULL,
                artist       TEXT NOT NULL,
                status       TEXT NOT NULL,
                detail       TEXT NOT NULL DEFAULT '',
                scrobbled_at INTEGER NOT NULL,
                created_at   TEXT NOT NULL
            )
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_scrobble_norm ON scrobble_log(norm_key, scrobbled_at)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_scrobble_dedupe ON scrobble_log(dedupe_key)"
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS playlist_syncs (
                id                  TEXT PRIMARY KEY,
                name                TEXT NOT NULL DEFAULT 'Spotify Playlist',
                description         TEXT NOT NULL DEFAULT '',
                cover_url           TEXT NOT NULL DEFAULT '',
                spotify_url         TEXT NOT NULL,
                spotify_snapshot_id TEXT NOT NULL DEFAULT '',
                apple_playlist_id   TEXT NOT NULL DEFAULT '',
                auto_sync           INTEGER NOT NULL DEFAULT 1,
                matched_count       INTEGER NOT NULL DEFAULT 0,
                total_count         INTEGER NOT NULL DEFAULT 0,
                last_synced         TEXT,
                error               TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS track_map (
                spotify_id TEXT PRIMARY KEY,
                apple_id   TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS library_tracks (
                norm_key       TEXT PRIMARY KEY,
                track          TEXT NOT NULL,
                artist         TEXT NOT NULL,
                album          TEXT NOT NULL DEFAULT '',
                artwork        TEXT NOT NULL DEFAULT '',
                isrc           TEXT NOT NULL DEFAULT '',
                spotify_id     TEXT NOT NULL DEFAULT '',
                apple_id       TEXT NOT NULL DEFAULT '',
                ytmusic_id     TEXT NOT NULL DEFAULT '',
                soundcloud_url TEXT NOT NULL DEFAULT '',
                in_spotify     INTEGER NOT NULL DEFAULT 0,
                in_apple       INTEGER NOT NULL DEFAULT 0,
                in_ytmusic     INTEGER NOT NULL DEFAULT 0,
                in_soundcloud  INTEGER NOT NULL DEFAULT 0,
                updated_at     TEXT NOT NULL
            )
            """
        )
        lib_cols = {row["name"] for row in conn.execute("PRAGMA table_info(library_tracks)")}
        for col, ddl in {
            "ytmusic_id": "ALTER TABLE library_tracks ADD COLUMN ytmusic_id TEXT NOT NULL DEFAULT ''",
            "soundcloud_url": "ALTER TABLE library_tracks ADD COLUMN soundcloud_url TEXT NOT NULL DEFAULT ''",
            "in_ytmusic": "ALTER TABLE library_tracks ADD COLUMN in_ytmusic INTEGER NOT NULL DEFAULT 0",
            "in_soundcloud": "ALTER TABLE library_tracks ADD COLUMN in_soundcloud INTEGER NOT NULL DEFAULT 0",
        }.items():
            if col not in lib_cols:
                conn.execute(ddl)
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_library_flags ON library_tracks(in_spotify, in_apple)"
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                username        TEXT UNIQUE NOT NULL,
                password_hash   TEXT NOT NULL,
                role            TEXT NOT NULL DEFAULT 'user',
                session_version INTEGER NOT NULL DEFAULT 1,
                created_at      TEXT NOT NULL,
                last_login      TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS transformers (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                name        TEXT NOT NULL,
                field       TEXT NOT NULL DEFAULT 'track',
                pattern     TEXT NOT NULL,
                replacement TEXT NOT NULL DEFAULT '',
                enabled     INTEGER NOT NULL DEFAULT 1,
                priority    INTEGER NOT NULL DEFAULT 100,
                created_at  TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS dead_letter_queue (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                client        TEXT NOT NULL,
                source        TEXT NOT NULL DEFAULT '',
                track         TEXT NOT NULL,
                artist        TEXT NOT NULL,
                album         TEXT NOT NULL DEFAULT '',
                artwork       TEXT NOT NULL DEFAULT '',
                isrc          TEXT NOT NULL DEFAULT '',
                played_at     INTEGER NOT NULL,
                error         TEXT NOT NULL DEFAULT '',
                attempts      INTEGER NOT NULL DEFAULT 1,
                next_retry_at INTEGER NOT NULL,
                created_at    TEXT NOT NULL
            )
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_dlq_retry ON dead_letter_queue(next_retry_at, client)"
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS endpoint_stats (
                kind            TEXT NOT NULL,
                name            TEXT NOT NULL,
                status          TEXT NOT NULL DEFAULT 'idle',
                detail          TEXT NOT NULL DEFAULT '',
                captured_count  INTEGER NOT NULL DEFAULT 0,
                delivered_count INTEGER NOT NULL DEFAULT 0,
                failed_count    INTEGER NOT NULL DEFAULT 0,
                last_event      TEXT,
                updated_at      TEXT NOT NULL,
                PRIMARY KEY (kind, name)
            )
            """
        )
        for token_key, env_name in (("webhook_token", "WEBHOOK_TOKEN"), ("badge_token", "BADGE_TOKEN")):
            existing_token = conn.execute(
                "SELECT value FROM config WHERE key = ?", (token_key,)
            ).fetchone()
            if not existing_token or not existing_token["value"]:
                token = os.getenv(env_name) or secrets.token_hex(20)
                stored_tok = security.encrypt_value(token, DB_PATH.parent)
                conn.execute(
                    "INSERT INTO config (key, value) VALUES (?, ?) "
                    "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                    (token_key, stored_tok),
                )

        for row in conn.execute("SELECT key, value FROM config").fetchall():
            k, v = row["key"], row["value"]
            if k in security.SENSITIVE_KEYS and v and not v.startswith(security.ENC_PREFIX):
                enc = security.encrypt_value(v, DB_PATH.parent)
                conn.execute("UPDATE config SET value = ? WHERE key = ?", (enc, k))


def get_config(key: str, default: str = "") -> str:
    with connect_db() as conn:
        row = conn.execute(
            "SELECT value FROM config WHERE key = ?", (key,)
        ).fetchone()
        if row and row["value"]:
            raw = row["value"]
            if key in security.SENSITIVE_KEYS:
                return security.decrypt_value(raw, DB_PATH.parent)
            return raw
    env_key = ENV_MAP.get(key)
    if env_key:
        val = os.getenv(env_key, "")
        if val:
            return val
    return default or DEFAULTS.get(key, "")


def set_config(key: str, value: str) -> None:
    stored = (
        security.encrypt_value(value, DB_PATH.parent)
        if key in security.SENSITIVE_KEYS and value
        else value
    )
    with connect_db() as conn:
        conn.execute(
            "INSERT INTO config (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, stored),
        )


def get_all_config() -> dict[str, str]:
    with connect_db() as conn:
        stored = dict(conn.execute("SELECT key, value FROM config"))
    result: dict[str, str] = {}
    for key, env in ENV_MAP.items():
        raw = stored.get(key)
        if raw and key in security.SENSITIVE_KEYS:
            val = security.decrypt_value(raw, DB_PATH.parent)
        else:
            val = raw or os.getenv(env) or DEFAULTS.get(key, "")
        result[key] = val
    return result


def has_apple_configured(cfg: dict[str, str]) -> bool:
    if not cfg.get("apple_user_token"):
        return False
    mode = cfg.get("apple_mode", "portal")
    if mode == "portal":
        return bool(cfg.get("apple_auth_server"))
    if mode == "musickit":
        has_key = bool(
            cfg.get("apple_team_id")
            and cfg.get("apple_key_id")
            and cfg.get("apple_private_key")
        )
        return has_key or bool(cfg.get("apple_dev_token"))
    return True


def has_lastfm_configured(cfg: dict[str, str]) -> bool:
    return bool(cfg.get("lastfm_username")) and bool(
        cfg.get("lastfm_api_key") or cfg.get("apple_auth_server")
    )


def has_listenbrainz_configured(cfg: dict[str, str]) -> bool:
    return bool(cfg.get("listenbrainz_username"))


def is_configured(cfg: Optional[dict[str, str]] = None) -> bool:
    if cfg is None:
        cfg = get_all_config()
    if not cfg.get("spotify_sp_dc"):
        return False
    mode = cfg.get("source_mode", "apple_music")
    if mode == "apple_music":
        return has_apple_configured(cfg)
    if mode == "lastfm":
        return has_lastfm_configured(cfg)
    if mode == "listenbrainz":
        return has_listenbrainz_configured(cfg)
    return has_apple_configured(cfg) or has_lastfm_configured(cfg) or has_listenbrainz_configured(cfg)


def db_set_status(
    state: str,
    *,
    source: Optional[str] = None,
    track: Optional[str] = None,
    artist: Optional[str] = None,
    album: Optional[str] = None,
    artwork: Optional[str] = None,
    spotify_uri: Optional[str] = None,
    detail: Optional[str] = None,
    elapsed: int = 0,
    target: int = 42,
    error: Optional[str] = None,
) -> None:
    with connect_db() as conn:
        conn.execute(
            """
            UPDATE status
            SET state=?, source=?, track=?, artist=?, album=?, artwork=?,
                spotify_uri=?, detail=?, elapsed=?, target=?, error=?, updated=?
            WHERE id=1
            """,
            (
                state,
                source,
                track,
                artist,
                album,
                artwork,
                spotify_uri,
                detail,
                elapsed,
                target,
                error,
                utc_now(),
            ),
        )


def db_get_status() -> dict[str, Any]:
    with connect_db() as conn:
        row = conn.execute("SELECT * FROM status WHERE id = 1").fetchone()
        return dict(row) if row else {"state": "unknown"}


def set_token_health(service: str, ok: bool, message: str = "") -> None:
    with connect_db() as conn:
        conn.execute(
            """
            INSERT INTO token_health (service, ok, message, updated)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(service) DO UPDATE SET
                ok = excluded.ok,
                message = excluded.message,
                updated = excluded.updated
            """,
            (service, 1 if ok else 0, message, utc_now()),
        )


def get_token_health() -> dict[str, dict[str, Any]]:
    with connect_db() as conn:
        rows = conn.execute("SELECT * FROM token_health").fetchall()
    return {
        row["service"]: {
            "ok": bool(row["ok"]),
            "message": row["message"],
            "updated": row["updated"],
        }
        for row in rows
    }


def is_seen(source: str, dedupe_key: str) -> bool:
    with connect_db() as conn:
        row = conn.execute(
            "SELECT 1 FROM seen_tracks WHERE source = ? AND dedupe_key = ?",
            (source, dedupe_key),
        ).fetchone()
        return row is not None


def mark_seen(source: str, dedupe_keys: list[str]) -> None:
    if not dedupe_keys:
        return
    now = utc_now()
    with connect_db() as conn:
        conn.executemany(
            "INSERT OR IGNORE INTO seen_tracks (source, dedupe_key, first_seen) VALUES (?, ?, ?)",
            [(source, key, now) for key in dedupe_keys],
        )


def seen_count(source: str) -> int:
    with connect_db() as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS cnt FROM seen_tracks WHERE source = ?",
            (source,),
        ).fetchone()
        return int(row["cnt"]) if row else 0


def enqueue_track(
    source: str,
    track: str,
    artist: str,
    album: str = "",
    artwork: str = "",
    dedupe_key: str = "",
    isrc: str = "",
) -> Optional[int]:
    track = track.strip()
    artist = artist.strip()
    if not track or not artist:
        return None
    now = utc_now()
    with connect_db() as conn:
        if dedupe_key:
            existing = conn.execute(
                "SELECT id FROM queue WHERE dedupe_key = ? AND status IN ('pending', 'playing')",
                (dedupe_key,),
            ).fetchone()
            if existing:
                return None
        cur = conn.execute(
            """
            INSERT INTO queue (source, track, artist, album, artwork, isrc, dedupe_key, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', ?, ?)
            """,
            (source, track, artist, album.strip(), artwork.strip(), isrc.strip().upper(), dedupe_key, now, now),
        )
        return int(cur.lastrowid)


def claim_next_pending() -> Optional[dict[str, Any]]:
    with connect_db() as conn:
        row = conn.execute(
            "SELECT * FROM queue WHERE status = 'pending' ORDER BY id ASC LIMIT 1"
        ).fetchone()
        if not row:
            return None
        conn.execute(
            "UPDATE queue SET status = 'playing', updated_at = ? WHERE id = ?",
            (utc_now(), row["id"]),
        )
        item = dict(row)
        item["status"] = "playing"
        return item


def claim_latest_pending() -> Optional[dict[str, Any]]:
    now = utc_now()
    with connect_db() as conn:
        row = conn.execute(
            "SELECT * FROM queue WHERE status = 'pending' ORDER BY id DESC LIMIT 1"
        ).fetchone()
        if not row:
            return None
        conn.execute(
            "UPDATE queue SET status = 'skipped', error = 'Superseded by newer track', updated_at = ? "
            "WHERE status = 'pending' AND id < ?",
            (now, row["id"]),
        )
        conn.execute(
            "UPDATE queue SET status = 'playing', updated_at = ? WHERE id = ?",
            (now, row["id"]),
        )
        item = dict(row)
        item["status"] = "playing"
        return item


def reset_stale_playing() -> None:
    with connect_db() as conn:
        conn.execute(
            "UPDATE queue SET status = 'pending', updated_at = ? WHERE status = 'playing'",
            (utc_now(),),
        )


def finish_queue_item(
    item_id: int,
    status: str,
    spotify_uri: Optional[str] = None,
    error: Optional[str] = None,
) -> None:
    with connect_db() as conn:
        conn.execute(
            "UPDATE queue SET status = ?, spotify_uri = ?, error = ?, updated_at = ? WHERE id = ?",
            (status, spotify_uri, error, utc_now(), item_id),
        )


def retry_queue_item(item_id: int) -> bool:
    with connect_db() as conn:
        cur = conn.execute(
            "UPDATE queue SET status = 'pending', error = NULL, updated_at = ? WHERE id = ?",
            (utc_now(), item_id),
        )
        return cur.rowcount > 0


def delete_queue_item(item_id: int) -> bool:
    with connect_db() as conn:
        cur = conn.execute("DELETE FROM queue WHERE id = ?", (item_id,))
        return cur.rowcount > 0


def clear_pending_queue() -> int:
    with connect_db() as conn:
        cur = conn.execute("DELETE FROM queue WHERE status = 'pending'")
        return cur.rowcount


def has_pending_tracks() -> bool:
    with connect_db() as conn:
        row = conn.execute(
            "SELECT 1 FROM queue WHERE status = 'pending' LIMIT 1"
        ).fetchone()
        return row is not None


def list_queue(limit: int = 50) -> list[dict[str, Any]]:
    with connect_db() as conn:
        rows = conn.execute(
            "SELECT * FROM queue WHERE status IN ('playing', 'pending') ORDER BY "
            "CASE status WHEN 'playing' THEN 0 ELSE 1 END, id ASC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def list_history(limit: int = 40) -> list[dict[str, Any]]:
    with connect_db() as conn:
        rows = conn.execute(
            "SELECT * FROM queue WHERE status IN ('synced', 'skipped', 'unreleased', 'failed') "
            "ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def queue_stats() -> dict[str, int]:
    with connect_db() as conn:
        rows = conn.execute(
            "SELECT status, COUNT(*) AS cnt FROM queue GROUP BY status"
        ).fetchall()
    counts = {r["status"]: int(r["cnt"]) for r in rows}
    return {
        "pending": counts.get("pending", 0),
        "playing": counts.get("playing", 0),
        "synced": counts.get("synced", 0),
        "failed": counts.get("failed", 0),
        "skipped": counts.get("skipped", 0),
    }


def upsert_blend(
    blend_id: str,
    url: str,
    name: str = "Spotify Blend",
    tracks: Optional[list[dict[str, str]]] = None,
    error: Optional[str] = None,
) -> None:
    tracks = tracks or []
    with connect_db() as conn:
        conn.execute(
            """
            INSERT INTO blends (id, name, url, tracks_json, track_count, last_checked, error)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                name = excluded.name,
                url = excluded.url,
                tracks_json = excluded.tracks_json,
                track_count = excluded.track_count,
                last_checked = excluded.last_checked,
                error = excluded.error
            """,
            (
                blend_id,
                name,
                url,
                json.dumps(tracks),
                len(tracks),
                utc_now(),
                error,
            ),
        )


def list_blends() -> list[dict[str, Any]]:
    with connect_db() as conn:
        rows = conn.execute("SELECT * FROM blends ORDER BY name ASC").fetchall()
    out: list[dict[str, Any]] = []
    for r in rows:
        item = dict(r)
        try:
            item["tracks"] = json.loads(item.pop("tracks_json", "[]"))
        except Exception:
            item["tracks"] = []
        out.append(item)
    return out


def delete_blend(blend_id: str) -> bool:
    with connect_db() as conn:
        cur = conn.execute("DELETE FROM blends WHERE id = ?", (blend_id,))
        return cur.rowcount > 0


def has_scrobbled_dedupe_key(dedupe_key: str) -> bool:
    if not dedupe_key:
        return False
    with connect_db() as conn:
        row = conn.execute(
            "SELECT 1 FROM scrobble_log WHERE dedupe_key = ? AND status IN ('scrobbled', 'duplicate') LIMIT 1",
            (dedupe_key,),
        ).fetchone()
        return row is not None


def was_recently_scrobbled(norm_key: str, window_seconds: int = 900) -> bool:
    if not norm_key:
        return False
    cutoff = int(datetime.now(timezone.utc).timestamp()) - window_seconds
    with connect_db() as conn:
        row = conn.execute(
            "SELECT 1 FROM scrobble_log WHERE norm_key = ? AND scrobbled_at >= ? AND status IN ('scrobbled', 'duplicate', 'lb_scrobbled') LIMIT 1",
            (norm_key, cutoff),
        ).fetchone()
        return row is not None


def record_scrobble(
    dedupe_key: str,
    norm_key: str,
    track: str,
    artist: str,
    status: str,
    detail: str = "",
    scrobbled_at: Optional[int] = None,
) -> None:
    ts = scrobbled_at if scrobbled_at is not None else int(datetime.now(timezone.utc).timestamp())
    with connect_db() as conn:
        conn.execute(
            """
            INSERT INTO scrobble_log (dedupe_key, norm_key, track, artist, status, detail, scrobbled_at, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (dedupe_key, norm_key, track, artist, status, detail, ts, utc_now()),
        )


def scrobble_count() -> int:
    with connect_db() as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS cnt FROM scrobble_log WHERE status = 'scrobbled'"
        ).fetchone()
        return int(row["cnt"]) if row else 0


def upsert_playlist_sync(
    playlist_id: str,
    spotify_url: str,
    *,
    name: str = "Spotify Playlist",
    description: str = "",
    cover_url: str = "",
    spotify_snapshot_id: str = "",
    apple_playlist_id: str = "",
    auto_sync: bool = True,
    matched_count: int = 0,
    total_count: int = 0,
    error: Optional[str] = None,
) -> None:
    with connect_db() as conn:
        conn.execute(
            """
            INSERT INTO playlist_syncs (
                id, name, description, cover_url, spotify_url, spotify_snapshot_id,
                apple_playlist_id, auto_sync, matched_count, total_count, last_synced, error
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                name = excluded.name,
                description = excluded.description,
                cover_url = excluded.cover_url,
                spotify_url = excluded.spotify_url,
                spotify_snapshot_id = excluded.spotify_snapshot_id,
                apple_playlist_id = CASE WHEN excluded.apple_playlist_id != '' THEN excluded.apple_playlist_id ELSE playlist_syncs.apple_playlist_id END,
                auto_sync = excluded.auto_sync,
                matched_count = excluded.matched_count,
                total_count = excluded.total_count,
                last_synced = excluded.last_synced,
                error = excluded.error
            """,
            (
                playlist_id,
                name,
                description,
                cover_url,
                spotify_url,
                spotify_snapshot_id,
                apple_playlist_id,
                1 if auto_sync else 0,
                matched_count,
                total_count,
                utc_now(),
                error,
            ),
        )


def set_playlist_auto_sync(playlist_id: str, enabled: bool) -> bool:
    with connect_db() as conn:
        cur = conn.execute(
            "UPDATE playlist_syncs SET auto_sync = ? WHERE id = ?",
            (1 if enabled else 0, playlist_id),
        )
        return cur.rowcount > 0


def clear_playlist_apple_id(playlist_id: str) -> None:
    with connect_db() as conn:
        conn.execute(
            "UPDATE playlist_syncs SET apple_playlist_id = '', spotify_snapshot_id = '' WHERE id = ?",
            (playlist_id,),
        )


def list_playlist_syncs() -> list[dict[str, Any]]:
    with connect_db() as conn:
        rows = conn.execute("SELECT * FROM playlist_syncs ORDER BY name ASC").fetchall()
    out: list[dict[str, Any]] = []
    for r in rows:
        d = dict(r)
        d["auto_sync"] = bool(d.get("auto_sync"))
        out.append(d)
    return out


def get_playlist_sync(playlist_id: str) -> Optional[dict[str, Any]]:
    with connect_db() as conn:
        row = conn.execute("SELECT * FROM playlist_syncs WHERE id = ?", (playlist_id,)).fetchone()
    if not row:
        return None
    d = dict(row)
    d["auto_sync"] = bool(d.get("auto_sync"))
    return d


def delete_playlist_sync(playlist_id: str) -> bool:
    with connect_db() as conn:
        cur = conn.execute("DELETE FROM playlist_syncs WHERE id = ?", (playlist_id,))
        return cur.rowcount > 0


def get_cached_apple_ids(spotify_ids: list[str]) -> dict[str, str]:
    clean = [s for s in set(spotify_ids) if s]
    if not clean:
        return {}
    placeholders = ",".join("?" for _ in clean)
    with connect_db() as conn:
        rows = conn.execute(
            f"SELECT spotify_id, apple_id FROM track_map WHERE spotify_id IN ({placeholders})",
            clean,
        ).fetchall()
    return {r["spotify_id"]: r["apple_id"] for r in rows}


def save_cached_apple_ids(mapping: dict[str, str]) -> None:
    if not mapping:
        return
    now = utc_now()
    with connect_db() as conn:
        conn.executemany(
            "INSERT INTO track_map (spotify_id, apple_id, updated_at) VALUES (?, ?, ?) "
            "ON CONFLICT(spotify_id) DO UPDATE SET apple_id = excluded.apple_id, updated_at = excluded.updated_at",
            [(k, v, now) for k, v in mapping.items() if k and v],
        )


def get_insights(days: int = 30) -> dict[str, Any]:
    with connect_db() as conn:
        if days > 0:
            cutoff = datetime.fromtimestamp(
                datetime.now(timezone.utc).timestamp() - days * 86400, tz=timezone.utc
            ).isoformat()
            where = "WHERE status = 'synced' AND created_at >= ?"
            params: tuple[Any, ...] = (cutoff,)
            all_where = "WHERE created_at >= ?"
        else:
            where = "WHERE status = 'synced'"
            params = ()
            all_where = ""

        total_synced = conn.execute(f"SELECT COUNT(*) AS c FROM queue {where}", params).fetchone()["c"]
        total_attempted = conn.execute(
            f"SELECT COUNT(*) AS c FROM queue {all_where}" + (" AND" if all_where else " WHERE") + " status IN ('synced', 'skipped', 'failed')",
            params,
        ).fetchone()["c"]

        top_artists = [
            {"artist": r["artist"], "plays": r["plays"]}
            for r in conn.execute(
                f"SELECT artist, COUNT(*) AS plays FROM queue {where} GROUP BY artist ORDER BY plays DESC LIMIT 10",
                params,
            ).fetchall()
        ]
        top_tracks = [
            {"track": r["track"], "artist": r["artist"], "plays": r["plays"]}
            for r in conn.execute(
                f"SELECT track, artist, COUNT(*) AS plays FROM queue {where} GROUP BY track, artist ORDER BY plays DESC LIMIT 10",
                params,
            ).fetchall()
        ]
        by_source = {
            r["source"]: r["cnt"]
            for r in conn.execute(
                f"SELECT source, COUNT(*) AS cnt FROM queue {where} GROUP BY source",
                params,
            ).fetchall()
        }
        day_rows = conn.execute(
            "SELECT DISTINCT substr(created_at, 1, 10) AS d FROM queue WHERE status = 'synced' ORDER BY d DESC LIMIT 90"
        ).fetchall()

    streak = 0
    if day_rows:
        today = datetime.now(timezone.utc).date()
        dates = []
        for r in day_rows:
            try:
                dates.append(datetime.fromisoformat(r["d"]).date())
            except ValueError:
                continue
        if dates and (today - dates[0]).days <= 1:
            cursor = dates[0]
            date_set = set(dates)
            while cursor in date_set:
                streak += 1
                cursor = datetime.fromtimestamp(
                    datetime(cursor.year, cursor.month, cursor.day, tzinfo=timezone.utc).timestamp() - 86400,
                    tz=timezone.utc,
                ).date()

    match_rate = round((total_synced / total_attempted) * 100, 1) if total_attempted else 100.0
    return {
        "days": days,
        "total_synced": int(total_synced),
        "match_rate": match_rate,
        "streak_days": streak,
        "scrobbled_lastfm": scrobble_count(),
        "by_source": by_source,
        "top_artists": top_artists,
        "top_tracks": top_tracks,
    }


def export_history(limit: int = 5000) -> list[dict[str, Any]]:
    with connect_db() as conn:
        rows = conn.execute(
            "SELECT id, source, track, artist, album, status, spotify_uri, created_at FROM queue ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def upsert_library_tracks(tracks: list[dict[str, Any]], platform: str) -> int:
    if not tracks:
        return 0
    now = utc_now()
    in_sp = 1 if platform == "spotify" else 0
    in_am = 1 if platform == "apple_music" else 0
    in_yt = 1 if platform == "ytmusic" else 0
    in_sc = 1 if platform == "soundcloud" else 0
    with connect_db() as conn:
        for t in tracks:
            nkey = t.get("norm_key", "")
            if not nkey:
                continue
            conn.execute(
                """
                INSERT INTO library_tracks (
                    norm_key, track, artist, album, artwork, isrc,
                    spotify_id, apple_id, ytmusic_id, soundcloud_url,
                    in_spotify, in_apple, in_ytmusic, in_soundcloud, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(norm_key) DO UPDATE SET
                    album = CASE WHEN excluded.album != '' THEN excluded.album ELSE library_tracks.album END,
                    artwork = CASE WHEN excluded.artwork != '' THEN excluded.artwork ELSE library_tracks.artwork END,
                    isrc = CASE WHEN excluded.isrc != '' THEN excluded.isrc ELSE library_tracks.isrc END,
                    spotify_id = CASE WHEN excluded.spotify_id != '' THEN excluded.spotify_id ELSE library_tracks.spotify_id END,
                    apple_id = CASE WHEN excluded.apple_id != '' THEN excluded.apple_id ELSE library_tracks.apple_id END,
                    ytmusic_id = CASE WHEN excluded.ytmusic_id != '' THEN excluded.ytmusic_id ELSE library_tracks.ytmusic_id END,
                    soundcloud_url = CASE WHEN excluded.soundcloud_url != '' THEN excluded.soundcloud_url ELSE library_tracks.soundcloud_url END,
                    in_spotify = MAX(library_tracks.in_spotify, excluded.in_spotify),
                    in_apple = MAX(library_tracks.in_apple, excluded.in_apple),
                    in_ytmusic = MAX(library_tracks.in_ytmusic, excluded.in_ytmusic),
                    in_soundcloud = MAX(library_tracks.in_soundcloud, excluded.in_soundcloud),
                    updated_at = excluded.updated_at
                """,
                (
                    nkey,
                    t.get("track", ""),
                    t.get("artist", ""),
                    t.get("album", ""),
                    t.get("artwork", ""),
                    t.get("isrc", ""),
                    t.get("spotify_id", ""),
                    t.get("apple_id", ""),
                    t.get("ytmusic_id", ""),
                    t.get("soundcloud_url", ""),
                    in_sp,
                    in_am,
                    in_yt,
                    in_sc,
                    now,
                ),
            )
    return len(tracks)


def mark_library_track_platform(norm_key: str, platform: str, platform_id: str) -> None:
    now = utc_now()
    with connect_db() as conn:
        if platform == "apple_music":
            conn.execute(
                "UPDATE library_tracks SET in_apple = 1, apple_id = ?, updated_at = ? WHERE norm_key = ?",
                (platform_id, now, norm_key),
            )
        elif platform == "spotify":
            conn.execute(
                "UPDATE library_tracks SET in_spotify = 1, spotify_id = ?, updated_at = ? WHERE norm_key = ?",
                (platform_id, now, norm_key),
            )


def list_library_tracks(
    platform_filter: str = "all",
    query: str = "",
    sort: str = "recent",
    limit: int = 300,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if platform_filter == "both":
        clauses.append("in_spotify = 1 AND in_apple = 1")
    elif platform_filter == "spotify_only":
        clauses.append("in_spotify = 1 AND in_apple = 0")
    elif platform_filter == "apple_only":
        clauses.append("in_apple = 1 AND in_spotify = 0")
    elif platform_filter == "ytmusic":
        clauses.append("in_ytmusic = 1")
    elif platform_filter == "soundcloud":
        clauses.append("in_soundcloud = 1")

    q = (query or "").strip().lower()
    if q:
        clauses.append("(lower(track) LIKE ? OR lower(artist) LIKE ? OR lower(album) LIKE ?)")
        like = f"%{q}%"
        params.extend([like, like, like])

    order_map = {
        "artist": "lower(artist) ASC, lower(album) ASC, lower(track) ASC",
        "title": "lower(track) ASC, lower(artist) ASC",
        "album": "lower(album) ASC, lower(artist) ASC, lower(track) ASC",
        "recent": "updated_at DESC, lower(artist) ASC, lower(track) ASC",
    }
    order_by = order_map.get(sort, order_map["recent"])

    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    params.append(limit)
    with connect_db() as conn:
        rows = conn.execute(
            f"SELECT * FROM library_tracks {where} ORDER BY {order_by} LIMIT ?",
            params,
        ).fetchall()
    out: list[dict[str, Any]] = []
    for r in rows:
        d = dict(r)
        d["in_spotify"] = bool(d["in_spotify"])
        d["in_apple"] = bool(d["in_apple"])
        d["in_ytmusic"] = bool(d.get("in_ytmusic"))
        d["in_soundcloud"] = bool(d.get("in_soundcloud"))
        out.append(d)
    return out


def update_library_artwork(norm_key: str, artwork_url: str) -> None:
    if not norm_key or not artwork_url:
        return
    with connect_db() as conn:
        conn.execute(
            "UPDATE library_tracks SET artwork = ? WHERE norm_key = ? AND artwork = ''",
            (artwork_url, norm_key),
        )


def get_spotify_cache(keys: list[str]) -> Optional[tuple[str, str]]:
    clean = [k for k in keys if k]
    if not clean:
        return None
    with connect_db() as conn:
        for k in clean:
            row = conn.execute(
                "SELECT spotify_id, spotify_uri FROM spotify_cache WHERE cache_key = ?",
                (k,),
            ).fetchone()
            if row:
                return str(row["spotify_id"]), str(row["spotify_uri"])
    return None


def save_spotify_cache(
    cache_key: str,
    spotify_id: str,
    spotify_uri: str,
    is_manual: bool = False,
) -> None:
    if not cache_key or not spotify_id or not spotify_uri:
        return
    with connect_db() as conn:
        conn.execute(
            """
            INSERT INTO spotify_cache (cache_key, spotify_id, spotify_uri, is_manual, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(cache_key) DO UPDATE SET
                spotify_id = excluded.spotify_id,
                spotify_uri = excluded.spotify_uri,
                is_manual = MAX(spotify_cache.is_manual, excluded.is_manual),
                updated_at = excluded.updated_at
            """,
            (cache_key, spotify_id, spotify_uri, 1 if is_manual else 0, utc_now()),
        )


def prune_old_records(days: int = 90) -> int:
    cutoff = datetime.fromtimestamp(
        datetime.now(timezone.utc).timestamp() - days * 86400, tz=timezone.utc
    ).isoformat()
    with connect_db() as conn:
        cur1 = conn.execute("DELETE FROM seen_tracks WHERE first_seen < ?", (cutoff,))
        cur2 = conn.execute("DELETE FROM scrobble_log WHERE created_at < ?", (cutoff,))
        return int(cur1.rowcount + cur2.rowcount)


def create_backup_bytes() -> bytes:
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tmp:
        tmp_path = Path(tmp.name)
    try:
        src = sqlite3.connect(str(DB_PATH), timeout=10)
        dst = sqlite3.connect(str(tmp_path))
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()
        return tmp_path.read_bytes()
    finally:
        try:
            tmp_path.unlink()
        except OSError:
            pass


def ensure_default_admin(username: str, password: str) -> None:
    with connect_db() as conn:
        count = conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"]
        if count == 0:
            conn.execute(
                "INSERT INTO users (username, password_hash, role, session_version, created_at) "
                "VALUES (?, ?, 'admin', 1, ?)",
                (username.strip() or "admin", security.hash_password(password), utc_now()),
            )


def authenticate_user(username: str, password: str) -> Optional[dict[str, Any]]:
    clean = (username or "").strip()
    if not clean or not password:
        return None
    with connect_db() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE lower(username) = lower(?)", (clean,)
        ).fetchone()
        if not row or not security.verify_password(password, row["password_hash"]):
            return None
        conn.execute("UPDATE users SET last_login = ? WHERE id = ?", (utc_now(), row["id"]))
        return {
            "id": row["id"],
            "username": row["username"],
            "role": row["role"],
            "session_version": row["session_version"],
        }


def get_user_by_id(user_id: int) -> Optional[dict[str, Any]]:
    with connect_db() as conn:
        row = conn.execute(
            "SELECT id, username, role, session_version, created_at, last_login FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    return dict(row) if row else None


def verify_user_password(user_id: int, password: str) -> bool:
    with connect_db() as conn:
        row = conn.execute("SELECT password_hash FROM users WHERE id = ?", (user_id,)).fetchone()
    return bool(row and security.verify_password(password, row["password_hash"]))


def list_users() -> list[dict[str, Any]]:
    with connect_db() as conn:
        rows = conn.execute(
            "SELECT id, username, role, created_at, last_login FROM users ORDER BY id ASC"
        ).fetchall()
    return [dict(r) for r in rows]


def create_user(username: str, password: str, role: str = "user") -> dict[str, Any]:
    clean = (username or "").strip()
    if len(clean) < 2 or len(clean) > 48:
        raise ValueError("Username must be between 2 and 48 characters.")
    if len(password or "") < 8:
        raise ValueError("Password must be at least 8 characters.")
    role_val = "admin" if role == "admin" else "user"
    with connect_db() as conn:
        existing = conn.execute(
            "SELECT 1 FROM users WHERE lower(username) = lower(?)", (clean,)
        ).fetchone()
        if existing:
            raise ValueError("Username already exists.")
        cur = conn.execute(
            "INSERT INTO users (username, password_hash, role, session_version, created_at) "
            "VALUES (?, ?, ?, 1, ?)",
            (clean, security.hash_password(password), role_val, utc_now()),
        )
        return {"id": int(cur.lastrowid), "username": clean, "role": role_val}


def update_username(user_id: int, new_username: str) -> str:
    clean = (new_username or "").strip()
    if len(clean) < 2 or len(clean) > 48:
        raise ValueError("Username must be between 2 and 48 characters.")
    with connect_db() as conn:
        existing = conn.execute(
            "SELECT id FROM users WHERE lower(username) = lower(?) AND id != ?", (clean, user_id)
        ).fetchone()
        if existing:
            raise ValueError("Username is already taken.")
        conn.execute("UPDATE users SET username = ? WHERE id = ?", (clean, user_id))
    return clean


def update_password(user_id: int, new_password: str) -> int:
    if len(new_password or "") < 8:
        raise ValueError("Password must be at least 8 characters.")
    with connect_db() as conn:
        conn.execute(
            "UPDATE users SET password_hash = ?, session_version = session_version + 1 WHERE id = ?",
            (security.hash_password(new_password), user_id),
        )
        row = conn.execute("SELECT session_version FROM users WHERE id = ?", (user_id,)).fetchone()
    return int(row["session_version"]) if row else 1


def update_user_role(user_id: int, role: str) -> None:
    role_val = "admin" if role == "admin" else "user"
    with connect_db() as conn:
        if role_val != "admin":
            admins = conn.execute(
                "SELECT COUNT(*) AS c FROM users WHERE role = 'admin' AND id != ?", (user_id,)
            ).fetchone()["c"]
            if admins == 0:
                raise ValueError("Cannot demote the last admin account.")
        conn.execute(
            "UPDATE users SET role = ?, session_version = session_version + 1 WHERE id = ?",
            (role_val, user_id),
        )


def delete_user(user_id: int) -> None:
    with connect_db() as conn:
        row = conn.execute("SELECT role FROM users WHERE id = ?", (user_id,)).fetchone()
        if not row:
            raise ValueError("User not found.")
        if row["role"] == "admin":
            admins = conn.execute(
                "SELECT COUNT(*) AS c FROM users WHERE role = 'admin' AND id != ?", (user_id,)
            ).fetchone()["c"]
            if admins == 0:
                raise ValueError("Cannot delete the last admin account.")
        conn.execute("DELETE FROM users WHERE id = ?", (user_id,))


def library_stats() -> dict[str, int]:
    with connect_db() as conn:
        row = conn.execute(
            """
            SELECT
                COUNT(*) AS total,
                SUM(CASE WHEN in_spotify = 1 AND in_apple = 1 THEN 1 ELSE 0 END) AS both_count,
                SUM(CASE WHEN in_spotify = 1 AND in_apple = 0 THEN 1 ELSE 0 END) AS spotify_only,
                SUM(CASE WHEN in_apple = 1 AND in_spotify = 0 THEN 1 ELSE 0 END) AS apple_only,
                SUM(CASE WHEN in_ytmusic = 1 THEN 1 ELSE 0 END) AS ytmusic_count,
                SUM(CASE WHEN in_soundcloud = 1 THEN 1 ELSE 0 END) AS soundcloud_count
            FROM library_tracks
            """
        ).fetchone()
    return {
        "total": int(row["total"] or 0),
        "both": int(row["both_count"] or 0),
        "spotify_only": int(row["spotify_only"] or 0),
        "apple_only": int(row["apple_only"] or 0),
        "ytmusic": int(row["ytmusic_count"] or 0),
        "soundcloud": int(row["soundcloud_count"] or 0),
    }


def get_library_track(norm_key: str) -> Optional[dict[str, Any]]:
    with connect_db() as conn:
        row = conn.execute(
            "SELECT * FROM library_tracks WHERE norm_key = ?", (norm_key,)
        ).fetchone()
    if not row:
        return None
    d = dict(row)
    d["in_spotify"] = bool(d["in_spotify"])
    d["in_apple"] = bool(d["in_apple"])
    return d


def has_plex_configured(cfg: dict[str, str]) -> bool:
    return cfg.get("plex_enabled") == "1" and bool(cfg.get("plex_url") and cfg.get("plex_token"))


def has_jellyfin_configured(cfg: dict[str, str]) -> bool:
    return cfg.get("jellyfin_enabled") == "1" and bool(cfg.get("jellyfin_url") and cfg.get("jellyfin_api_key"))


def has_subsonic_configured(cfg: dict[str, str]) -> bool:
    return cfg.get("subsonic_enabled") == "1" and bool(
        cfg.get("subsonic_url") and cfg.get("subsonic_user") and cfg.get("subsonic_password")
    )


def has_maloja_configured(cfg: dict[str, str]) -> bool:
    return bool(cfg.get("maloja_url") and cfg.get("maloja_api_key"))


def list_transformers() -> list[dict[str, Any]]:
    with connect_db() as conn:
        rows = conn.execute(
            "SELECT * FROM transformers ORDER BY priority ASC, id ASC"
        ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["enabled"] = bool(d["enabled"])
        out.append(d)
    return out


def add_transformer(
    name: str,
    field: str,
    pattern: str,
    replacement: str = "",
    priority: int = 100,
) -> int:
    clean_field = field if field in ("track", "artist", "album", "all") else "track"
    with connect_db() as conn:
        cur = conn.execute(
            """
            INSERT INTO transformers (name, field, pattern, replacement, enabled, priority, created_at)
            VALUES (?, ?, ?, ?, 1, ?, ?)
            """,
            (name.strip() or "Custom Rule", clean_field, pattern, replacement, int(priority), utc_now()),
        )
        return int(cur.lastrowid)


def toggle_transformer(rule_id: int, enabled: bool) -> None:
    with connect_db() as conn:
        conn.execute(
            "UPDATE transformers SET enabled = ? WHERE id = ?",
            (1 if enabled else 0, int(rule_id)),
        )


def delete_transformer(rule_id: int) -> None:
    with connect_db() as conn:
        conn.execute("DELETE FROM transformers WHERE id = ?", (int(rule_id),))


def dlq_enqueue(
    client: str,
    source: str,
    track: str,
    artist: str,
    album: str = "",
    artwork: str = "",
    isrc: str = "",
    played_at: Optional[int] = None,
    error: str = "",
) -> int:
    import time as _t

    now_ts = int(_t.time())
    ts = int(played_at or now_ts)
    with connect_db() as conn:
        existing = conn.execute(
            """
            SELECT id, attempts FROM dead_letter_queue
            WHERE client = ? AND LOWER(track) = LOWER(?) AND LOWER(artist) = LOWER(?)
              AND ABS(played_at - ?) <= 120
            LIMIT 1
            """,
            (client, track, artist, ts),
        ).fetchone()
        if existing:
            attempts = int(existing["attempts"]) + 1
            delay = min(3600, 60 * (2 ** min(attempts, 6)))
            conn.execute(
                "UPDATE dead_letter_queue SET error = ?, attempts = ?, next_retry_at = ? WHERE id = ?",
                ((error or "")[:300], attempts, now_ts + delay, existing["id"]),
            )
            return int(existing["id"])
        cur = conn.execute(
            """
            INSERT INTO dead_letter_queue
                (client, source, track, artist, album, artwork, isrc, played_at, error, attempts, next_retry_at, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
            """,
            (client, source, track, artist, album, artwork, isrc, ts, (error or "")[:300], now_ts + 60, utc_now()),
        )
        return int(cur.lastrowid)


def dlq_list(limit: int = 100) -> list[dict[str, Any]]:
    with connect_db() as conn:
        rows = conn.execute(
            "SELECT * FROM dead_letter_queue ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(r) for r in rows]


def dlq_get(item_id: int) -> Optional[dict[str, Any]]:
    with connect_db() as conn:
        row = conn.execute(
            "SELECT * FROM dead_letter_queue WHERE id = ?", (int(item_id),)
        ).fetchone()
    return dict(row) if row else None


def dlq_due(now_ts: int, limit: int = 20) -> list[dict[str, Any]]:
    with connect_db() as conn:
        rows = conn.execute(
            """
            SELECT * FROM dead_letter_queue
            WHERE next_retry_at <= ? AND attempts < 10
            ORDER BY next_retry_at ASC LIMIT ?
            """,
            (int(now_ts), limit),
        ).fetchall()
    return [dict(r) for r in rows]


def dlq_mark_retry_failed(item_id: int, error: str) -> None:
    import time as _t

    now_ts = int(_t.time())
    with connect_db() as conn:
        row = conn.execute(
            "SELECT attempts FROM dead_letter_queue WHERE id = ?", (int(item_id),)
        ).fetchone()
        if not row:
            return
        attempts = int(row["attempts"]) + 1
        delay = min(3600, 60 * (2 ** min(attempts, 6)))
        conn.execute(
            "UPDATE dead_letter_queue SET error = ?, attempts = ?, next_retry_at = ? WHERE id = ?",
            ((error or "")[:300], attempts, now_ts + delay, int(item_id)),
        )


def dlq_remove(item_id: int) -> None:
    with connect_db() as conn:
        conn.execute("DELETE FROM dead_letter_queue WHERE id = ?", (int(item_id),))


def dlq_clear() -> None:
    with connect_db() as conn:
        conn.execute("DELETE FROM dead_letter_queue")


def dlq_count() -> int:
    with connect_db() as conn:
        row = conn.execute("SELECT COUNT(*) AS c FROM dead_letter_queue").fetchone()
    return int(row["c"] or 0)


def record_endpoint_stat(
    kind: str,
    name: str,
    status: str = "active",
    detail: str = "",
    captured_delta: int = 0,
    delivered_delta: int = 0,
    failed_delta: int = 0,
    last_event: Optional[str] = None,
) -> None:
    now = utc_now()
    with connect_db() as conn:
        conn.execute(
            """
            INSERT INTO endpoint_stats
                (kind, name, status, detail, captured_count, delivered_count, failed_count, last_event, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(kind, name) DO UPDATE SET
                status = excluded.status,
                detail = excluded.detail,
                captured_count = endpoint_stats.captured_count + excluded.captured_count,
                delivered_count = endpoint_stats.delivered_count + excluded.delivered_count,
                failed_count = endpoint_stats.failed_count + excluded.failed_count,
                last_event = COALESCE(excluded.last_event, endpoint_stats.last_event),
                updated_at = excluded.updated_at
            """,
            (
                kind,
                name,
                status,
                (detail or "")[:200],
                int(captured_delta),
                int(delivered_delta),
                int(failed_delta),
                last_event,
                now,
            ),
        )


def list_endpoint_stats() -> dict[str, dict[str, Any]]:
    with connect_db() as conn:
        rows = conn.execute("SELECT * FROM endpoint_stats").fetchall()
    return {f"{r['kind']}:{r['name']}": dict(r) for r in rows}
