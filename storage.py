from __future__ import annotations

import json
import os
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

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
    "webhook_token": "WEBHOOK_TOKEN",
    "notify_webhook_url": "NOTIFY_WEBHOOK_URL",
}

DEFAULTS = {
    "source_mode": "apple_music",
    "apple_mode": "portal",
    "apple_auth_server": "https://airscrobble.pages.dev",
    "lastfm_catchup": "1",
    "apple_to_lastfm": "0",
    "listenbrainz_catchup": "1",
    "apple_to_listenbrainz": "0",
    "spotify_mode": "free_web",
    "playback_length": "full",
    "min_stream_seconds": "42",
    "poll_interval": "15",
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
        existing_token = conn.execute(
            "SELECT value FROM config WHERE key = 'webhook_token'"
        ).fetchone()
        if not existing_token or not existing_token["value"]:
            token = os.getenv("WEBHOOK_TOKEN") or secrets.token_hex(20)
            conn.execute(
                "INSERT INTO config (key, value) VALUES ('webhook_token', ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (token,),
            )


def get_config(key: str, default: str = "") -> str:
    with connect_db() as conn:
        row = conn.execute(
            "SELECT value FROM config WHERE key = ?", (key,)
        ).fetchone()
        if row and row["value"]:
            return row["value"]
    env_key = ENV_MAP.get(key)
    if env_key:
        val = os.getenv(env_key, "")
        if val:
            return val
    return default or DEFAULTS.get(key, "")


def set_config(key: str, value: str) -> None:
    with connect_db() as conn:
        conn.execute(
            "INSERT INTO config (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )


def get_all_config() -> dict[str, str]:
    with connect_db() as conn:
        stored = dict(conn.execute("SELECT key, value FROM config"))
    result: dict[str, str] = {}
    for key, env in ENV_MAP.items():
        val = stored.get(key) or os.getenv(env) or DEFAULTS.get(key, "")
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
            INSERT INTO queue (source, track, artist, album, artwork, dedupe_key, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, 'pending', ?, ?)
            """,
            (source, track, artist, album.strip(), artwork.strip(), dedupe_key, now, now),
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
            "SELECT * FROM queue WHERE status IN ('synced', 'skipped', 'failed') "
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
