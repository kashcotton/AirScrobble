from __future__ import annotations

import json
import os
import socket
import struct
import sys
import time
import urllib.parse
import uuid
from typing import Any, Optional

import sources

AIRSCROBBLE_ICON_URL = "https://airscrobble.pages.dev/apple-touch-icon.png"


def _spotify_id_from_uri(uri: str) -> str:
    val = (uri or "").strip()
    if val.startswith("spotify:track:"):
        return val.split("spotify:track:", 1)[1].strip()
    return ""


def build_track_link(platform: str, track: str, artist: str, spotify_uri: str = "") -> str:
    q = urllib.parse.quote(f"{track} {artist}".strip())
    sp_id = _spotify_id_from_uri(spotify_uri)
    p = (platform or "spotify").strip().lower()
    if p == "spotify":
        return f"https://open.spotify.com/track/{sp_id}" if sp_id else f"https://open.spotify.com/search/{q}"
    if p == "apple_music":
        return f"https://music.apple.com/search?term={q}"
    if p == "ytmusic":
        return f"https://music.youtube.com/search?q={q}"
    if p == "soundcloud":
        return f"https://soundcloud.com/search?q={q}"
    if p == "tidal":
        return f"https://listen.tidal.com/search?q={q}"
    if p == "lastfm":
        return f"https://www.last.fm/search?q={q}"
    if p == "songlink":
        return f"https://song.link/s/{sp_id}" if sp_id else f"https://open.spotify.com/search/{q}"
    return f"https://open.spotify.com/track/{sp_id}" if sp_id else f"https://open.spotify.com/search/{q}"


def build_activity_payload(st: dict[str, Any], cfg: dict[str, str]) -> Optional[dict[str, Any]]:
    if st.get("state") != "syncing" or not st.get("track"):
        return None

    track = str(st.get("track") or "").strip()
    artist = str(st.get("artist") or "").strip()
    album = str(st.get("album") or "").strip()
    artwork = str(st.get("artwork") or "").strip()
    spotify_uri = str(st.get("spotify_uri") or "").strip()
    elapsed = max(0, int(st.get("elapsed") or 0))
    target = max(1, int(st.get("target") or 42))

    if not artwork and artist and track:
        artwork = sources.lookup_itunes_artwork(artist, track)

    now = int(time.time())
    start_ts = max(0, now - elapsed)
    end_ts = start_ts + max(target, elapsed + 1)

    state_line = f"{artist} — {album}" if album else artist
    assets: dict[str, str] = {
        "large_image": artwork or AIRSCROBBLE_ICON_URL,
        "large_text": (album or track)[:128],
        "small_image": AIRSCROBBLE_ICON_URL,
        "small_text": "AirScrobble",
    }

    buttons: list[dict[str, str]] = []
    if cfg.get("discord_button1_enabled", "1") == "1":
        label1 = (cfg.get("discord_button1_label") or "Listen to Track").strip()[:32]
        plat1 = cfg.get("discord_button1_platform") or "spotify"
        url1 = build_track_link(plat1, track, artist, spotify_uri=spotify_uri)
        if label1 and url1.startswith(("http://", "https://")):
            buttons.append({"label": label1, "url": url1})

    if cfg.get("discord_button2_enabled", "1") == "1":
        label2 = (cfg.get("discord_button2_label") or "AirScrobble on GitHub").strip()[:32]
        url2 = (cfg.get("discord_button2_url") or "https://github.com/kashcotton/AirScrobble").strip()
        if label2 and url2.startswith(("http://", "https://")):
            buttons.append({"label": label2, "url": url2})

    display_map = {"app": 0, "artist": 1, "song": 2}
    display_type = display_map.get((cfg.get("discord_display_mode") or "artist").strip().lower(), 1)

    activity: dict[str, Any] = {
        "type": 2,
        "status_display_type": display_type,
        "details": track[:128],
        "state": (state_line or "AirScrobble")[:128],
        "timestamps": {"start": start_ts, "end": end_ts},
        "assets": assets,
    }
    if buttons:
        activity["buttons"] = buttons[:2]
    return activity


class DiscordIPCClient:
    def __init__(self) -> None:
        self._sock: Any = None
        self._client_id: str = ""
        self._last_sig: str = ""

    def _find_ipc_paths(self) -> list[str]:
        custom = os.environ.get("DISCORD_IPC_PATH", "").strip()
        if custom:
            return [custom]
        if sys.platform == "win32":
            return [rf"\\.\pipe\discord-ipc-{i}" for i in range(10)]
        bases = []
        for env_key in ("XDG_RUNTIME_DIR", "TMPDIR", "TMP", "TEMP"):
            val = os.environ.get(env_key)
            if val:
                bases.append(val)
        bases.extend(["/tmp", "/run/user/1000"])
        paths: list[str] = []
        for base in dict.fromkeys(bases):
            for sub in ("", "app/com.discordapp.Discord", "snap.discord"):
                root = os.path.join(base, sub) if sub else base
                for i in range(10):
                    paths.append(os.path.join(root, f"discord-ipc-{i}"))
        return paths

    def _send(self, op: int, payload: dict[str, Any]) -> None:
        data = json.dumps(payload).encode("utf-8")
        header = struct.pack("<II", op, len(data))
        if sys.platform == "win32":
            self._sock.write(header + data)
            self._sock.flush()
        else:
            self._sock.sendall(header + data)

    def _recv(self) -> Optional[dict[str, Any]]:
        if sys.platform == "win32":
            hdr = self._sock.read(8)
        else:
            hdr = self._sock.recv(8)
        if not hdr or len(hdr) < 8:
            return None
        _, length = struct.unpack("<II", hdr)
        if sys.platform == "win32":
            body = self._sock.read(length)
        else:
            body = self._sock.recv(length)
        return json.loads(body.decode("utf-8")) if body else None

    def close(self) -> None:
        if self._sock is not None:
            try:
                self._sock.close()
            except Exception:
                pass
        self._sock = None
        self._client_id = ""
        self._last_sig = ""

    def connect(self, client_id: str) -> bool:
        cid = (client_id or "").strip()
        if not cid:
            return False
        if self._sock is not None and self._client_id == cid:
            return True
        self.close()
        for path in self._find_ipc_paths():
            try:
                if sys.platform == "win32":
                    self._sock = open(path, "r+b", buffering=0)
                else:
                    if not os.path.exists(path):
                        continue
                    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                    s.settimeout(3.0)
                    s.connect(path)
                    self._sock = s
                self._send(0, {"v": 1, "client_id": cid})
                self._recv()
                self._client_id = cid
                return True
            except Exception:
                self.close()
        return False

    def set_activity(self, client_id: str, activity: Optional[dict[str, Any]]) -> bool:
        sig = json.dumps(
            {
                "d": (activity or {}).get("details"),
                "s": (activity or {}).get("state"),
                "b": (activity or {}).get("buttons"),
            },
            sort_keys=True,
        )
        if self._sock is not None and sig == self._last_sig:
            return True
        if not self.connect(client_id):
            return False
        try:
            self._send(
                1,
                {
                    "cmd": "SET_ACTIVITY",
                    "args": {"pid": os.getpid(), "activity": activity},
                    "nonce": str(uuid.uuid4()),
                },
            )
            self._recv()
            self._last_sig = sig
            return True
        except Exception:
            self.close()
            return False


def generate_companion_script(server_url: str, token: str, client_id: str) -> str:
    endpoint = f"{server_url.rstrip('/')}/api/discord/presence?token={urllib.parse.quote(token)}"
    return f'''#!/usr/bin/env python3
import json
import os
import socket
import struct
import sys
import time
import urllib.request
import uuid

ENDPOINT = {endpoint!r}
CLIENT_ID = {client_id!r}


def find_ipc():
    if sys.platform == "win32":
        return [r"\\\\.\\pipe\\discord-ipc-" + str(i) for i in range(10)]
    bases = [os.environ.get(k) for k in ("XDG_RUNTIME_DIR", "TMPDIR", "TMP", "TEMP") if os.environ.get(k)]
    bases.append("/tmp")
    out = []
    for b in dict.fromkeys(bases):
        for sub in ("", "app/com.discordapp.Discord", "snap.discord"):
            root = os.path.join(b, sub) if sub else b
            for i in range(10):
                out.append(os.path.join(root, "discord-ipc-" + str(i)))
    return out


class IPC:
    def __init__(self):
        self.sock = None
        self.cid = ""
        self.last = None

    def send(self, op, obj):
        b = json.dumps(obj).encode("utf-8")
        pkt = struct.pack("<II", op, len(b)) + b
        if sys.platform == "win32":
            self.sock.write(pkt)
            self.sock.flush()
        else:
            self.sock.sendall(pkt)

    def recv(self):
        hdr = self.sock.read(8) if sys.platform == "win32" else self.sock.recv(8)
        if not hdr or len(hdr) < 8:
            return None
        _, ln = struct.unpack("<II", hdr)
        body = self.sock.read(ln) if sys.platform == "win32" else self.sock.recv(ln)
        return json.loads(body.decode("utf-8")) if body else None

    def close(self):
        if self.sock:
            try:
                self.sock.close()
            except Exception:
                pass
        self.sock = None
        self.cid = ""
        self.last = None

    def connect(self, cid):
        if not cid:
            return False
        if self.sock and self.cid == cid:
            return True
        self.close()
        for p in find_ipc():
            try:
                if sys.platform == "win32":
                    self.sock = open(p, "r+b", buffering=0)
                else:
                    if not os.path.exists(p):
                        continue
                    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                    s.settimeout(3.0)
                    s.connect(p)
                    self.sock = s
                self.send(0, {{"v": 1, "client_id": cid}})
                self.recv()
                self.cid = cid
                print("Connected to Discord:", p)
                return True
            except Exception:
                self.close()
        return False

    def update(self, cid, activity):
        sig = json.dumps({{"d": (activity or {{}}).get("details"), "s": (activity or {{}}).get("state"), "b": (activity or {{}}).get("buttons")}}, sort_keys=True)
        if self.sock and sig == self.last:
            return
        if not self.connect(cid):
            return
        try:
            self.send(1, {{"cmd": "SET_ACTIVITY", "args": {{"pid": os.getpid(), "activity": activity}}, "nonce": str(uuid.uuid4())}})
            self.recv()
            self.last = sig
        except Exception:
            self.close()


def main():
    ipc = IPC()
    print("AirScrobble Discord Rich Presence running. Press Ctrl+C to stop.")
    while True:
        try:
            req = urllib.request.Request(ENDPOINT, headers={{"User-Agent": "AirScrobble-RPC/1.0"}})
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            cid = data.get("client_id") or CLIENT_ID
            if data.get("enabled") and cid:
                ipc.update(cid, data.get("activity"))
            elif ipc.sock:
                ipc.update(ipc.cid, None)
        except KeyboardInterrupt:
            ipc.close()
            break
        except Exception:
            pass
        time.sleep(3)


if __name__ == "__main__":
    main()
'''
