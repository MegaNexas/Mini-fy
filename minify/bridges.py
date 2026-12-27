"""Background threads: Spotify through the Windows media session (SMTC), lyrics lookups and per-app volume (pycaw).
Nothing in here may touch Qt widgets. The threads only emit signals, and Qt queues those onto the UI thread."""
import asyncio
import hashlib
import threading
import time
from datetime import datetime, timezone

import requests
from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QImage

from . import extras, lyrics
from .gfx import clamp
from .sources import pick_session
from .winutil import spotify_running

# winrt is the bridge to Windows' media session. If it is missing the panel still opens, it just cannot read Spotify,
# and MediaBridge._poll shows a hint on the panel instead of crashing.
try:
    from winrt.windows.media.control import (
        GlobalSystemMediaTransportControlsSessionManager as SMTC,
        GlobalSystemMediaTransportControlsSessionPlaybackStatus as PBS)
    from winrt.windows.storage.streams import Buffer, InputStreamOptions
except Exception:
    SMTC = None

# pycaw gives per-app volume, so only Spotify's own volume is ever touched and never the master volume. Without it the
# volume dial just reports "needs pycaw".
try:
    import comtypes
    from pycaw.pycaw import AudioUtilities, IAudioMeterInformation
except Exception:
    AudioUtilities = None


# -_-_-_-_-_-_-_-_-_-_-_-_-_-   Spotify, lyrics and process watching   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

# One object, four jobs: poll the media session twice a second, fetch lyrics on request, download the optional
# dictionaries and watch whether Spotify.exe is alive. Signals: state = one dict per poll, lyrics_ready = (track key,
# lyric versions, status) where the key lets the UI drop lyrics that arrive after the song already changed, extras_done
# = did the download work, spotify_proc = Spotify.exe started / closed. Busy little fellow.
class MediaBridge(QObject):
    state = Signal(dict)
    lyrics_ready = Signal(str, list, str)
    spotify_proc = Signal(bool)
    extras_done = Signal(bool)

    # ART_GIVE_UP: seconds to wait for a real cover before showing the note icon. ART_STALE_WAIT: SMTC keeps serving the
    # OLD cover for a moment after a skip, so an identical image is ignored for this long.
    ART_GIVE_UP = 8.0
    ART_STALE_WAIT = 4.0

    # The cover lock: the first square cover wins per track and then nothing can replace it. That is what stops video
    # frames (Spotify canvas clips) from flashing in as the cover. The _art_* values are the bookkeeping for that.
    def __init__(self):
        super().__init__()
        self.loop = asyncio.new_event_loop()
        self._session = None
        self._last_key = None
        self._art_locked = False
        self._art_t0 = 0.0
        self._art_next = 0.0
        self._art_hash = None
        self._art_album = ""
        self._cur_album = ""

    # Start the two worker threads. Both are daemons, so they die with the app.
    def start(self):
        threading.Thread(target=self._run, daemon=True).start()
        threading.Thread(target=self._proc_loop, daemon=True).start()

    # The media thread: its own asyncio loop, because the winrt calls are all async.
    def _run(self):
        asyncio.set_event_loop(self.loop)
        self.loop.create_task(self._poll())
        self.loop.run_forever()

    # Watches Spotify.exe once a second. Debounced: Spotify has to be gone for 3 checks in a row before "closed" is
    # reported, so a quick restart does not flicker the panel. "Running" is reported immediately.
    # 3 strikes before we believe it. Spotify likes to skip town and stroll back in.
    def _proc_loop(self):
        last = None
        miss = 0
        while True:
            miss = 0 if spotify_running() else miss + 1
            st = True if miss == 0 else (False if miss >= 3 else last)
            if st is not None and st != last:
                last = st
                self.spotify_proc.emit(st)
            time.sleep(1.0)

    # The poll loop, twice a second. Any error is shown on the panel instead of killing the loop. Without winrt it just
    # keeps reporting that it is missing.
    async def _poll(self):
        if SMTC is None:
            while True:
                self.state.emit({"active": False, "error": "Install winrt (Windows only)"})
                await asyncio.sleep(2)
        mgr = await SMTC.request_async()
        while True:
            try:
                await self._tick(mgr)
            except Exception as e:
                self.state.emit({"active": False, "error": str(e)[:60]})
            await asyncio.sleep(0.5)

    # Cover bytes from the SMTC thumbnail stream, or b"" on any failure.
    async def _read_thumb(self, ref):
        try:
            stream = await ref.open_read_async()
            buf = Buffer(stream.size)
            await stream.read_async(buf, buf.capacity, InputStreamOptions.READ_AHEAD)
            return bytes(memoryview(buf))
        except Exception:
            return b""

    # Decide whether an image may become the cover. Only square-ish images pass (16:9 video frames are skipped) and
    # never the previous song's stale cover: the same hash as before, on a different album, within ART_STALE_WAIT
    # seconds of the track change, is treated as stale and rejected.
    # Bouncer for album art. Video frames with fake IDs stay out.
    def _accept_art(self, data, now):
        img = QImage.fromData(data) if data else QImage()
        if img.isNull() or min(img.width(), img.height()) < 64:
            return False
        if not 0.9 <= img.width() / max(1, img.height()) <= 1.1:
            return False
        digest = hashlib.md5(data).hexdigest()
        same_album = bool(self._cur_album) and self._cur_album == self._art_album
        if digest == self._art_hash and not same_album and now - self._art_t0 < self.ART_STALE_WAIT:
            return False
        self._art_hash = digest
        self._art_album = self._cur_album
        return True

    # One poll. Find the Spotify session, read title / artist / timeline, run the cover lock and emit ONE state dict.
    # The position is extrapolated from the time of the last update, so the bar moves smoothly between polls. In "thumb"
    # None means nothing new, bytes means a new cover and b"" means give up and show the placeholder.
    async def _tick(self, mgr):
        # Who counts as a music player is decided in sources.py. Today the guest list says: Spotify.
        s, _ = pick_session(mgr.get_sessions(), is_playing=lambda c: c.get_playback_info().playback_status == PBS.PLAYING)
        self._session = s
        if s is None:
            self._last_key = None
            return self.state.emit({"active": False})
        props = await s.try_get_media_properties_async()
        tl = s.get_timeline_properties()
        playing = s.get_playback_info().playback_status == PBS.PLAYING
        dur = (tl.end_time - tl.start_time).total_seconds()
        pos = tl.position.total_seconds()
        if playing:
            try:
                delta = (datetime.now(timezone.utc) - tl.last_updated_time).total_seconds()
                if 0 <= delta < 3600:
                    pos += delta
            except Exception:
                pass
        if dur > 0:
            pos = clamp(pos, 0, dur)
        key = f"{props.artist}|{props.title}"
        now = time.time()
        thumb = None
        if key != self._last_key:
            self._last_key = key
            self._art_locked = False
            self._art_t0 = now
            self._art_next = 0.0
            self._cur_album = props.album_title or ""
        if not self._art_locked and now >= self._art_next:
            self._art_next = now + 0.6
            data = await self._read_thumb(props.thumbnail) if props.thumbnail else b""
            if self._accept_art(data, now):
                thumb = data
                self._art_locked = True
            elif now - self._art_t0 > self.ART_GIVE_UP:
                thumb = b""
                self._art_locked = True
        self.state.emit({"active": True, "key": key, "title": props.title, "artist": props.artist,
                         "album": props.album_title, "playing": playing, "pos": pos, "dur": dur, "thumb": thumb})

    # -_-_-_-_-_-_-_-_-_-_-_-_-_-   Commands to Spotify   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

    # The thread-safe entry point for the UI: toggle / pause / next / prev / seek. It only schedules the coroutine on the media
    # thread's loop and returns immediately.
    def cmd(self, name, arg=None):
        asyncio.run_coroutine_threadsafe(self._cmd(name, arg), self.loop)

    # Runs on the media thread. Seeking takes 100 ns ticks, hence the 10_000_000 per second. Errors are swallowed, a
    # command that fails is not worth interrupting the music for.
    async def _cmd(self, name, arg):
        s = self._session
        if not s:
            return
        try:
            if name == "toggle":
                await s.try_toggle_play_pause_async()
            elif name == "pause":
                await s.try_pause_async()
            elif name == "next":
                await s.try_skip_next_async()
            elif name == "prev":
                await s.try_skip_previous_async()
            elif name == "seek":
                await s.try_change_playback_position_async(int(arg * 10_000_000))
        except Exception:
            pass

    # -_-_-_-_-_-_-_-_-_-_-_-_-_-   Lyrics (see lyrics.py)   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

    # The optional dictionaries download in the background, the music does not wait.
    def install_extras(self):
        threading.Thread(target=lambda: self.extras_done.emit(extras.install()), daemon=True).start()

    # Each lookup gets its own thread, so a slow request can never freeze the panel.
    def fetch_lyrics(self, key, title, artist, album, dur):
        threading.Thread(target=self._lyrics_worker, args=(key, title, artist, album, dur), daemon=True).start()

    # The result goes out through lyrics_ready, always with the original key.
    def _lyrics_worker(self, key, title, artist, album, dur):
        try:
            lyrics.find(title, artist, album, dur,
                        lambda versions, status: self.lyrics_ready.emit(key, versions, status))
        except Exception:
            self.lyrics_ready.emit(key, [], "none")


# -_-_-_-_-_-_-_-_-_-_-_-_-_-   Spotify's volume   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

# Controls ONLY Spotify's volume through the Windows per-app mixer, on its own COM thread. Signals: changed = (volume
# 0..1, muted, is there a Spotify audio session) and level = the real output peak 0..1, which drives the equalizer bars.
class VolumeBridge(QObject):
    changed = Signal(float, bool, bool)
    level = Signal(float)

    # _vol / _mute hold the value the UI wants applied (None = nothing pending), guarded by _lock. _wake lets the loop
    # react right away instead of waiting for its next scan. _last is the last volume that was read back.
    def __init__(self):
        super().__init__()
        self.supported = AudioUtilities is not None
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._vol = None
        self._mute = None
        self._last = (0.5, False)

    # VolumeBridge clocks in. Daemon thread, so it never holds up closing time.
    def start(self):
        threading.Thread(target=self._run, daemon=True).start()

    # UI -> thread: store the wanted value, the loop applies it on its next wake.
    def set_volume(self, v):
        with self._lock:
            self._vol = float(clamp(v))
        self._wake.set()

    def set_mute(self, m):
        with self._lock:
            self._mute = bool(m)
        self._wake.set()

    # Every audio session that belongs to spotify.exe. There can be more than one, and all of them have to be set or the
    # volume change does not stick.
    @staticmethod
    def _spotify_sessions():
        out = []
        for s in AudioUtilities.GetAllSessions():
            try:
                if s.Process is not None and s.Process.name().lower() == "spotify.exe":
                    out.append(s)
            except Exception:
                continue
        return out

    # The audio thread: apply the pending volume / mute, report the current state and emit the peak level. The session
    # scan is the slow part, so it runs about once a second (four times a second right after a change), while the cheap
    # peak meter runs 20 times a second. hold_v keeps re-applying our volume for 3 seconds, because Spotify sometimes
    # snaps it back on its own.
    def _run(self):
        if not self.supported:
            return self.changed.emit(0.5, False, False)
        try:
            comtypes.CoInitialize()
        except Exception:
            pass
        hold_v = None
        hold_until = 0.0
        next_scan = 0.0
        meters = []
        while True:
            now = time.time()
            try:
                if now >= next_scan or self._wake.is_set():
                    self._wake.clear()
                    next_scan = now + (0.25 if now < hold_until else 1.0)
                    sess = self._spotify_sessions()
                    meters = []
                    if not sess:
                        self.changed.emit(*self._last, False)
                    else:
                        with self._lock:
                            tv, tm = self._vol, self._mute
                            self._vol = self._mute = None
                        if tv is not None:
                            hold_v = tv
                            hold_until = now + 3.0
                        pick = None
                        for s in sess:
                            try:
                                v = s.SimpleAudioVolume
                                if hold_v is not None and now < hold_until and abs(v.GetMasterVolume() - hold_v) > 0.004:
                                    v.SetMasterVolume(hold_v, None)
                                if tm is not None:
                                    v.SetMute(1 if tm else 0, None)
                                if pick is None or getattr(s, "State", 0) == 1:
                                    pick = v
                                try:
                                    meters.append(s._ctl.QueryInterface(IAudioMeterInformation))
                                except Exception:
                                    pass
                            except Exception:
                                continue
                        if pick is None:
                            raise RuntimeError("no usable session")
                        self._last = (float(pick.GetMasterVolume()), bool(pick.GetMute()))
                        self.changed.emit(*self._last, True)
                peak = 0.0
                for m in meters:
                    try:
                        peak = max(peak, float(m.GetPeakValue()))
                    except Exception:
                        pass
                self.level.emit(peak)
            except Exception:
                meters = []
                next_scan = 0.0
                self.changed.emit(*self._last, False)
                self.level.emit(0.0)
            self._wake.wait(0.05)
