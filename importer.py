from __future__ import annotations

import logging
import threading
import time
import urllib.parse
from typing import Any, Callable, Optional

import requests

import sources
import storage

log = logging.getLogger("nowheard.importer")

_lock = threading.Lock()
_state: dict[str, Any] = {"running": False}
_cancel = threading.Event()


def status() -> dict[str, Any]:
    with _lock:
        return dict(_state)


def _update(**kw: Any) -> None:
    with _lock:
        _state.update(kw)


def cancel() -> None:
    _cancel.set()


def _row(track: str, artist: str, album: str, artwork: str, played_at: int, source: str, duration: int = 0) -> Optional[dict[str, Any]]:
    track = (track or "").strip()
    artist = (artist or "").strip()
    if not track or not artist or not played_at:
        return None
    return {
        "track": track,
        "artist": artist,
        "album": (album or "").strip(),
        "artwork": artwork or "",
        "played_at": int(played_at),
        "duration": int(duration or 0),
        "norm_key": sources.normalize_scrobble_key(artist, track),
        "source": source,
    }


def _get(http: requests.Session, url: str, params: dict[str, Any], headers: Optional[dict[str, str]] = None) -> dict[str, Any]:
    for attempt in range(5):
        r = http.get(url, params=params, headers=headers or {}, timeout=20)
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(min(30, 2 ** attempt * 2))
            continue
        r.raise_for_status()
        return r.json()
    raise RuntimeError("Service kept failing; try again later.")


def import_lastfm(api_key: str, username: str, http: Optional[requests.Session] = None, since: int = 0) -> None:
    http = http or requests.Session()
    page = 1
    total_pages = 1
    added = scanned = 0
    while page <= total_pages and not _cancel.is_set():
        params: dict[str, Any] = {
            "method": "user.getRecentTracks",
            "user": username,
            "api_key": api_key,
            "format": "json",
            "limit": 200,
            "page": page,
        }
        if since:
            params["from"] = since
        body = _get(http, sources.LASTFM_API_BASE, params)
        if "error" in body:
            raise RuntimeError(body.get("message") or "Last.fm error")
        rt = body.get("recenttracks") or {}
        attr = rt.get("@attr") or {}
        total_pages = int(attr.get("totalPages") or 1)
        raw = rt.get("track") or []
        items = raw if isinstance(raw, list) else [raw]
        rows = []
        for it in items:
            if (it.get("@attr") or {}).get("nowplaying") == "true":
                continue
            uts = (it.get("date") or {}).get("uts")
            art = ""
            for img in reversed(it.get("image") or []):
                if img.get("#text"):
                    art = img["#text"]
                    break
            row = _row(
                it.get("name", ""),
                (it.get("artist") or {}).get("#text", ""),
                (it.get("album") or {}).get("#text", ""),
                art,
                int(uts) if str(uts or "").isdigit() else 0,
                "import:lastfm",
            )
            if row:
                rows.append(row)
        scanned += len(rows)
        added += storage.import_plays(rows)
        _update(page=page, pages=total_pages, scanned=scanned, added=added)
        page += 1
        time.sleep(0.25)
    if not _cancel.is_set():
        _update(added=added, scanned=scanned)


def import_listenbrainz(username: str, token: str = "", base_url: str = "", http: Optional[requests.Session] = None, since: int = 0) -> None:
    http = http or requests.Session()
    base = sources.ListenBrainzClient().resolve_base(base_url)
    headers = {"Authorization": f"Token {token}"} if token else {}
    max_ts: Optional[int] = None
    added = scanned = 0
    page = 0
    total = 0
    try:
        count_body = _get(http, f"{base}/user/{urllib.parse.quote(username)}/listen-count", {}, headers)
        total = int((count_body.get("payload") or {}).get("count") or 0)
    except Exception:
        total = 0
    while not _cancel.is_set():
        params: dict[str, Any] = {"count": 1000}
        if max_ts:
            params["max_ts"] = max_ts
        if since:
            params["min_ts"] = since
        body = _get(http, f"{base}/user/{urllib.parse.quote(username)}/listens", params, headers)
        listens = (body.get("payload") or {}).get("listens") or []
        if not listens:
            break
        rows = []
        for item in listens:
            meta = item.get("track_metadata") or {}
            info = meta.get("additional_info") or {}
            dur_ms = info.get("duration_ms") or 0
            row = _row(
                meta.get("track_name", ""),
                meta.get("artist_name", ""),
                meta.get("release_name", ""),
                "",
                int(item.get("listened_at") or 0),
                "import:listenbrainz",
                int(dur_ms) // 1000 if str(dur_ms).isdigit() else 0,
            )
            if row:
                rows.append(row)
        oldest = min(int(i.get("listened_at") or 0) for i in listens)
        if max_ts is not None and oldest >= max_ts:
            break
        max_ts = oldest
        page += 1
        scanned += len(rows)
        added += storage.import_plays(rows)
        pages = max(page, (total + 999) // 1000) if total else page
        _update(page=page, pages=pages, scanned=scanned, added=added)
        time.sleep(0.25)


def start(kind: str, runner: Callable[[], None]) -> bool:
    with _lock:
        if _state.get("running"):
            return False
        _state.clear()
        _state.update(running=True, kind=kind, page=0, pages=0, scanned=0, added=0, error="", started=int(time.time()))
    _cancel.clear()

    def _run() -> None:
        try:
            runner()
            _update(running=False, done=True, cancelled=_cancel.is_set(), finished=int(time.time()))
            log.info("History import from %s finished: %s new plays.", kind, status().get("added"))
        except Exception as exc:
            log.warning("History import from %s failed: %s", kind, exc)
            _update(running=False, done=True, error=str(exc), finished=int(time.time()))

    threading.Thread(target=_run, daemon=True, name="importer").start()
    return True
