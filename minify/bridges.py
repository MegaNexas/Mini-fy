"""Background threads: Spotify via the Windows media session (SMTC), lyrics from LRCLIB, per-app volume (pycaw).
Never touch Qt widgets in here, only emit signals (Qt queues them onto the UI thread)."""
import asyncio
import hashlib
import re
import threading
import time
from datetime import datetime, timezone

import requests
from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtGui import QImage

from .config import VERSION
from .gfx import clamp
from .winutil import spotify_running

# winsdk = the bridge to Windows' media session. If it's missing the panel still opens, it just can't read Spotify
try:
    from winsdk.windows.media.control import (
        GlobalSystemMediaTransportControlsSessionManager as SMTC,
        GlobalSystemMediaTransportControlsSessionPlaybackStatus as PBS)
    from winsdk.windows.storage.streams import Buffer, InputStreamOptions
except Exception:
    SMTC = None

# pycaw = per-app volume, so we only ever touch Spotify and never the master volume
try:
    import comtypes
    from pycaw.pycaw import AudioUtilities, IAudioMeterInformation
except Exception:
    AudioUtilities = None


class MediaBridge(QObject):
    state = pyqtSignal(dict)
    lyrics_ready = pyqtSignal(str, list, list, str)   # (track key, line times, line texts, status). The key lets us drop late lyrics
    spotify_proc = pyqtSignal(bool)                   # Spotify.exe started / closed

    ART_GIVE_UP = 8.0      # seconds to wait for a real cover before showing the note icon
    ART_STALE_WAIT = 4.0   # SMTC keeps serving the OLD cover for a bit after a skip, ignore it this long

    def __init__(self):
        super().__init__()
        self.loop = asyncio.new_event_loop()
        self._session = None
        self._last_key = None
        # cover lock: the first square cover wins per track, then nothing can replace it (stops video frames flashing in)
        self._art_locked = False; self._art_t0 = 0.0; self._art_next = 0.0
        self._art_hash = None; self._art_album = ""; self._cur_album = ""

    def start(self):
        threading.Thread(target=self._run, daemon=True).start()
        threading.Thread(target=self._proc_loop, daemon=True).start()

    def _run(self):
        asyncio.set_event_loop(self.loop)
        self.loop.create_task(self._poll())
        self.loop.run_forever()

    def _proc_loop(self):
        """Debounced: Spotify must be gone for 3 checks in a row before we say 'closed', so restarts don't flicker."""
        last = None; miss = 0
        while True:
            miss = 0 if spotify_running() else miss + 1
            st = True if miss == 0 else (False if miss >= 3 else last)
            if st is not None and st != last:
                last = st; self.spotify_proc.emit(st)
            time.sleep(1.0)

    async def _poll(self):
        """Twice a second. Any error is shown on the panel instead of killing the loop."""
        if SMTC is None:
            while True:
                self.state.emit({"active": False, "error": "Install winsdk (Windows only)"})
                await asyncio.sleep(2)
        mgr = await SMTC.request_async()
        while True:
            try:
                await self._tick(mgr)
            except Exception as e:
                self.state.emit({"active": False, "error": str(e)[:60]})
            await asyncio.sleep(0.5)

    async def _read_thumb(self, ref):
        """Cover bytes from the SMTC thumbnail stream, b'' on any failure."""
        try:
            stream = await ref.open_read_async()
            buf = Buffer(stream.size)
            await stream.read_async(buf, buf.capacity, InputStreamOptions.READ_AHEAD)
            return bytes(memoryview(buf))
        except Exception:
            return b""

    def _accept_art(self, data, now):
        """Only square-ish covers (16:9 video frames are skipped) and never the previous song's stale one."""
        img = QImage.fromData(data) if data else QImage()
        if img.isNull() or min(img.width(), img.height()) < 64: return False
        if not 0.9 <= img.width() / max(1, img.height()) <= 1.1: return False
        digest = hashlib.md5(data).hexdigest()
        same_album = bool(self._cur_album) and self._cur_album == self._art_album
        if digest == self._art_hash and not same_album and now - self._art_t0 < self.ART_STALE_WAIT:
            return False                                   # same image as the last song -> stale, keep waiting
        self._art_hash = digest; self._art_album = self._cur_album
        return True

    async def _tick(self, mgr):
        """One poll: find the Spotify session, read title/artist/timeline, handle the cover lock, emit one state dict."""
        s = next((c for c in mgr.get_sessions() if "spotify" in (c.source_app_user_model_id or "").lower()), None)
        self._session = s
        if s is None:
            self._last_key = None
            return self.state.emit({"active": False})
        props = await s.try_get_media_properties_async()
        tl = s.get_timeline_properties()
        playing = s.get_playback_info().playback_status == PBS.PLAYING
        dur = (tl.end_time - tl.start_time).total_seconds()
        pos = tl.position.total_seconds()
        if playing:                                        # extrapolate so the bar moves smoothly between polls
            try:
                delta = (datetime.now(timezone.utc) - tl.last_updated_time).total_seconds()
                if 0 <= delta < 3600: pos += delta
            except Exception: pass
        if dur > 0: pos = clamp(pos, 0, dur)
        key = f"{props.artist}|{props.title}"
        now = time.time()
        thumb = None                                       # None = nothing new, bytes = new cover, b"" = give up -> placeholder
        if key != self._last_key:
            self._last_key = key
            self._art_locked = False; self._art_t0 = now; self._art_next = 0.0
            self._cur_album = props.album_title or ""
        if not self._art_locked and now >= self._art_next:
            self._art_next = now + 0.6
            data = await self._read_thumb(props.thumbnail) if props.thumbnail else b""
            if self._accept_art(data, now):
                thumb = data; self._art_locked = True
            elif now - self._art_t0 > self.ART_GIVE_UP:
                thumb = b""; self._art_locked = True
        self.state.emit({"active": True, "key": key, "title": props.title, "artist": props.artist,
                         "album": props.album_title, "playing": playing, "pos": pos, "dur": dur, "thumb": thumb})

    # ---------------------------------------------------------------- Commands to Spotify
    def cmd(self, name, arg=None):
        """Thread-safe entry point for the UI: toggle / next / prev / seek."""
        asyncio.run_coroutine_threadsafe(self._cmd(name, arg), self.loop)

    async def _cmd(self, name, arg):
        s = self._session
        if not s: return
        try:
            if name == "toggle": await s.try_toggle_play_pause_async()
            elif name == "next": await s.try_skip_next_async()
            elif name == "prev": await s.try_skip_previous_async()
            elif name == "seek": await s.try_change_playback_position_async(int(arg * 10_000_000))   # 100ns ticks
        except Exception:
            pass

    # ---------------------------------------------------------------- Lyrics (LRCLIB, free, no key)
    def fetch_lyrics(self, key, title, artist, album, dur):
        """Own thread, so a slow request never freezes the panel."""
        threading.Thread(target=self._lyrics_worker, args=(key, title, artist, album, dur), daemon=True).start()

    def _lyrics_worker(self, key, title, artist, album, dur):
        """Lookup order: exact match -> cleaned title + first artist -> search by closest duration.
        Only synced lyrics are used, plain ones are useless for the scrolling effect."""
        base, hdr = "https://lrclib.net/api/", {"User-Agent": f"Mini-fy/{VERSION}"}
        clean = re.sub(r"\s*(\(|\[|-\s).*$", "", title or "").strip() or title
        first = (artist or "").split(",")[0].strip()

        def get(path, **params):
            r = requests.get(base + path, params=params, headers=hdr, timeout=8)
            return r.json() if r.ok else None
        try:
            data = (get("get", artist_name=artist, track_name=title, album_name=album, duration=int(dur))
                    or get("get", artist_name=first, track_name=clean))
            if not data:
                found = [x for x in get("search", track_name=clean, artist_name=first) or [] if x.get("syncedLyrics")]
                data = min(found, key=lambda x: abs((x.get("duration") or 0) - dur), default=None)
        except Exception:
            data = None
        times, texts, status = [], [], "none"
        if data and data.get("instrumental"):
            status = "instrumental"
        elif data and data.get("syncedLyrics"):
            rows = []
            for line in data["syncedLyrics"].splitlines():
                text = re.sub(r"\[.*?\]", "", line).strip() or "♪"
                rows += [(int(m) * 60 + float(s), text) for m, s in re.findall(r"\[(\d+):(\d+(?:\.\d+)?)\]", line)]
            rows.sort()
            times, texts = [r[0] for r in rows], [r[1] for r in rows]
            status = "synced" if rows else "none"
        self.lyrics_ready.emit(key, times, texts, status)


class VolumeBridge(QObject):
    """Controls ONLY Spotify's volume through the Windows per-app mixer, on its own COM thread."""
    changed = pyqtSignal(float, bool, bool)        # (volume 0..1, muted, is there a Spotify audio session)
    level = pyqtSignal(float)                      # real output peak 0..1, drives the equalizer bars

    def __init__(self):
        super().__init__()
        self.supported = AudioUtilities is not None
        self._lock = threading.Lock(); self._wake = threading.Event()
        self._vol = None; self._mute = None
        self._last = (0.5, False)

    def start(self):
        threading.Thread(target=self._run, daemon=True).start()

    def set_volume(self, v):
        """UI -> thread: store the wanted value, the loop applies it on its next wake."""
        with self._lock: self._vol = float(clamp(v))
        self._wake.set()

    def set_mute(self, m):
        with self._lock: self._mute = bool(m)
        self._wake.set()

    @staticmethod
    def _spotify_sessions():
        """Every audio session that belongs to spotify.exe (there can be more than one)."""
        out = []
        for s in AudioUtilities.GetAllSessions():
            try:
                if s.Process is not None and s.Process.name().lower() == "spotify.exe": out.append(s)
            except Exception:
                continue
        return out

    def _run(self):
        """Apply pending volume/mute, report the current state, emit the peak level.
        hold_v keeps re-applying our volume for 3s because Spotify sometimes snaps it back."""
        if not self.supported:
            return self.changed.emit(0.5, False, False)
        try: comtypes.CoInitialize()
        except Exception: pass
        hold_v = None; hold_until = 0.0; next_scan = 0.0; meters = []
        while True:
            now = time.time()
            try:
                if now >= next_scan or self._wake.is_set():       # session scan is the slow part: ~1x/s (4x/s right after a change)
                    self._wake.clear()
                    next_scan = now + (0.25 if now < hold_until else 1.0)
                    sess = self._spotify_sessions(); meters = []
                    if not sess:
                        self.changed.emit(*self._last, False)
                    else:
                        with self._lock:
                            tv, tm = self._vol, self._mute; self._vol = self._mute = None
                        if tv is not None: hold_v = tv; hold_until = now + 3.0
                        pick = None
                        for s in sess:                            # set ALL of Spotify's sessions or it won't stick
                            try:
                                v = s.SimpleAudioVolume
                                if hold_v is not None and now < hold_until and abs(v.GetMasterVolume() - hold_v) > 0.004:
                                    v.SetMasterVolume(hold_v, None)
                                if tm is not None: v.SetMute(1 if tm else 0, None)
                                if pick is None or getattr(s, "State", 0) == 1: pick = v
                                try: meters.append(s._ctl.QueryInterface(IAudioMeterInformation))
                                except Exception: pass
                            except Exception:
                                continue
                        if pick is None: raise RuntimeError("no usable session")
                        self._last = (float(pick.GetMasterVolume()), bool(pick.GetMute()))
                        self.changed.emit(*self._last, True)
                peak = 0.0                                        # the peak meter is cheap, so it runs 20x/s
                for m in meters:
                    try: peak = max(peak, float(m.GetPeakValue()))
                    except Exception: pass
                self.level.emit(peak)
            except Exception:
                meters = []; next_scan = 0.0
                self.changed.emit(*self._last, False); self.level.emit(0.0)
            self._wake.wait(0.05)
