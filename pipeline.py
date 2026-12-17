from __future__ import annotations

import logging
import re
import time
from typing import Any, Optional

import sources
import storage

log = logging.getLogger("airscrobble.pipeline")

_RE_VIDEO_TAGS = re.compile(
    r"\s*[\(\[]\s*(?:official\s+(?:music\s+)?video|official\s+audio|official\s+lyric\s+video|lyric\s+video|lyrics|audio|hd|4k|hq)\s*[\)\]]",
    re.IGNORECASE,
)
_RE_REMASTER = re.compile(
    r"\s*[\(\[]\s*(?:\d{4}\s+)?(?:remaster(?:ed)?(?:\s+\d{4})?|deluxe(?:\s+edition)?|bonus\s+track|explicit|anniversary\s+edition|expanded\s+edition)\s*[\)\]]",
    re.IGNORECASE,
)
_RE_FEAT_PARENS = re.compile(
    r"\s*[\(\[]\s*(?:feat\.?|ft\.?|featuring)\s+[^\)\]]+[\)\]]",
    re.IGNORECASE,
)
_RE_FEAT_TAIL = re.compile(
    r"\s+(?:feat\.?|ft\.?|featuring)\s+.*$",
    re.IGNORECASE,
)


def apply_transformers(
    track: str,
    artist: str,
    album: str = "",
    cfg: Optional[dict[str, str]] = None,
    rules: Optional[list[dict[str, Any]]] = None,
) -> tuple[str, str, str]:
    c = cfg if cfg is not None else storage.get_all_config()
    t = (track or "").strip()
    a = (artist or "").strip()
    al = (album or "").strip()

    if c.get("tf_strip_video_tags", "1") == "1":
        t = _RE_VIDEO_TAGS.sub("", t).strip()
    if c.get("tf_strip_remaster", "0") == "1":
        t = _RE_REMASTER.sub("", t).strip()
        al = _RE_REMASTER.sub("", al).strip()
    if c.get("tf_strip_feat", "0") == "1":
        t = _RE_FEAT_PARENS.sub("", t).strip()
        t = _RE_FEAT_TAIL.sub("", t).strip()

    active_rules = rules if rules is not None else storage.list_transformers()
    for rule in active_rules:
        if not rule.get("enabled", True):
            continue
        pat = rule.get("pattern") or ""
        repl = rule.get("replacement") or ""
        field = rule.get("field") or "track"
        if not pat:
            continue
        try:
            rx = re.compile(pat, re.IGNORECASE)
        except re.error:
            continue
        if field in ("track", "all"):
            t = rx.sub(repl, t).strip()
        if field in ("artist", "all"):
            a = rx.sub(repl, a).strip()
        if field in ("album", "all"):
            al = rx.sub(repl, al).strip()

    return (t or track.strip()), (a or artist.strip()), al


def _deliver_to_client(
    client_name: str,
    track: str,
    artist: str,
    album: str,
    source_name: str,
    dedupe_key: str,
    ts: int,
    cfg: dict[str, str],
    lastfm_client: sources.LastFmClient,
    listenbrainz_client: sources.ListenBrainzClient,
    maloja_client: sources.MalojaClient,
) -> tuple[bool, str, bool]:
    if client_name == "lastfm":
        if not storage.has_lastfm_scrobbler_configured(cfg):
            return False, "Last.fm scrobbler not configured", False
        ok, msg = lastfm_client.scrobble_track(
            api_key=cfg["lastfm_api_key"],
            api_secret=cfg["lastfm_api_secret"],
            session_key=cfg["lastfm_session_key"],
            username=cfg["lastfm_username"],
            artist=artist,
            track=track,
            album=album,
            dedupe_key=dedupe_key,
            timestamp=ts,
        )
        if not ok and any(k in msg.lower() for k in ("duplicate", "already", "loop")):
            return True, msg, False
        return ok, msg, not ok

    if client_name == "listenbrainz":
        token = cfg.get("listenbrainz_token", "")
        if not token:
            return False, "ListenBrainz token not configured", False
        ok, msg = listenbrainz_client.submit_listen(
            token=token,
            artist=artist,
            track=track,
            album=album,
            timestamp=ts,
            base_url=cfg.get("listenbrainz_url", ""),
        )
        return ok, msg, not ok

    if client_name == "maloja":
        if not storage.has_maloja_configured(cfg):
            return False, "Maloja not configured", False
        ok, msg = maloja_client.submit_scrobble(
            url=cfg["maloja_url"],
            api_key=cfg["maloja_api_key"],
            artist=artist,
            track=track,
            album=album,
            timestamp=ts,
        )
        return ok, msg, not ok

    return False, f"Unknown client: {client_name}", False


def dispatch_track(
    item: sources.SourceTrack,
    cfg: dict[str, str],
    lastfm_client: sources.LastFmClient,
    listenbrainz_client: sources.ListenBrainzClient,
    maloja_client: sources.MalojaClient,
    timestamp: Optional[int] = None,
) -> dict[str, Any]:
    ignore_keywords = cfg.get("ignore_keywords", "")
    track, artist, album = apply_transformers(item.track, item.artist, item.album, cfg=cfg)
    if sources.is_ignored_track(artist, track, ignore_keywords):
        return {"queued_spotify": False, "ignored": True, "clients": {}}

    source_base = (item.source or "unknown").split(":")[0].lower()
    ts = int(timestamp or time.time())
    storage.record_endpoint_stat(
        "source",
        source_base,
        status="active",
        detail=f"{track} — {artist}",
        captured_delta=1,
        last_event=f"{track} — {artist}",
    )

    queued_spotify = False
    if cfg.get("client_spotify_enabled", "1") != "0":
        queued_spotify = storage.enqueue_track(
            source=item.source,
            track=track,
            artist=artist,
            album=album,
            artwork=item.artwork,
            dedupe_key=item.dedupe_key,
            isrc=item.isrc,
        )
        if queued_spotify:
            storage.record_endpoint_stat(
                "client",
                "spotify",
                status="active",
                detail=f"Queued: {track}",
                delivered_delta=1,
                last_event=f"{track} — {artist}",
            )

    fanout_results: dict[str, str] = {}
    targets: list[str] = []

    if (cfg.get("client_lastfm_enabled") == "1" or cfg.get("apple_to_lastfm") == "1") and source_base != "lastfm":
        if storage.has_lastfm_scrobbler_configured(cfg):
            targets.append("lastfm")

    if (cfg.get("client_listenbrainz_enabled") == "1" or cfg.get("apple_to_listenbrainz") == "1") and source_base != "listenbrainz":
        if cfg.get("listenbrainz_token"):
            targets.append("listenbrainz")

    if (cfg.get("client_maloja_enabled") == "1" or cfg.get("maloja_enabled") == "1") and source_base != "maloja":
        if storage.has_maloja_configured(cfg):
            targets.append("maloja")

    for client_name in targets:
        ok, msg, should_dlq = _deliver_to_client(
            client_name=client_name,
            track=track,
            artist=artist,
            album=album,
            source_name=item.source,
            dedupe_key=item.dedupe_key,
            ts=ts,
            cfg=cfg,
            lastfm_client=lastfm_client,
            listenbrainz_client=listenbrainz_client,
            maloja_client=maloja_client,
        )
        fanout_results[client_name] = msg
        if ok:
            storage.record_endpoint_stat(
                "client",
                client_name,
                status="active",
                detail=f"Scrobbled: {track}",
                delivered_delta=1,
                last_event=f"{track} — {artist}",
            )
            log.info("Scrobbled to %s: %s — %s", client_name, track, artist)
        elif should_dlq:
            storage.dlq_enqueue(
                client=client_name,
                source=item.source,
                track=track,
                artist=artist,
                album=album,
                artwork=item.artwork,
                isrc=item.isrc,
                played_at=ts,
                error=msg,
            )
            storage.record_endpoint_stat(
                "client",
                client_name,
                status="error",
                detail=msg,
                failed_delta=1,
            )
            log.warning("Queued to DLQ (%s): %s — %s (%s)", client_name, track, artist, msg)

    return {
        "queued_spotify": queued_spotify,
        "ignored": False,
        "track": track,
        "artist": artist,
        "album": album,
        "clients": fanout_results,
    }


def retry_dlq_item(
    entry: dict[str, Any],
    cfg: dict[str, str],
    lastfm_client: sources.LastFmClient,
    listenbrainz_client: sources.ListenBrainzClient,
    maloja_client: sources.MalojaClient,
) -> tuple[bool, str]:
    client_name = entry["client"]
    if client_name == "spotify":
        storage.enqueue_track(
            source=entry.get("source") or "dlq",
            track=entry["track"],
            artist=entry["artist"],
            album=entry.get("album", ""),
            artwork=entry.get("artwork", ""),
            dedupe_key=f"dlq-retry:{entry['id']}:{int(time.time())}",
            isrc=entry.get("isrc", ""),
            force=True,
        )
        storage.dlq_remove(entry["id"])
        return True, "Re-queued for Spotify playback"

    ok, msg, _ = _deliver_to_client(
        client_name=client_name,
        track=entry["track"],
        artist=entry["artist"],
        album=entry.get("album", ""),
        source_name=entry.get("source", "dlq"),
        dedupe_key=f"dlq:{entry['id']}",
        ts=int(entry.get("played_at") or time.time()),
        cfg=cfg,
        lastfm_client=lastfm_client,
        listenbrainz_client=listenbrainz_client,
        maloja_client=maloja_client,
    )
    if ok:
        storage.dlq_remove(entry["id"])
        storage.record_endpoint_stat(
            "client",
            client_name,
            status="active",
            detail=f"DLQ recovered: {entry['track']}",
            delivered_delta=1,
            last_event=f"{entry['track']} — {entry['artist']}",
        )
        return True, msg
    storage.dlq_mark_retry_failed(entry["id"], msg)
    storage.record_endpoint_stat("client", client_name, status="error", detail=msg, failed_delta=1)
    return False, msg


def process_due_dlq(
    cfg: dict[str, str],
    lastfm_client: sources.LastFmClient,
    listenbrainz_client: sources.ListenBrainzClient,
    maloja_client: sources.MalojaClient,
) -> int:
    due = storage.dlq_due(int(time.time()), limit=20)
    recovered = 0
    for entry in due:
        ok, _ = retry_dlq_item(entry, cfg, lastfm_client, listenbrainz_client, maloja_client)
        if ok:
            recovered += 1
    return recovered
