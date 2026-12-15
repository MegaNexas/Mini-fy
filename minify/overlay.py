"""The panel window: state, animation tick, mouse input, menu, tray icon. Painting lives in paint.py."""
import bisect
import math
import random
import time

from PyQt6.QtCore import QEasingCurve, QPoint, QPointF, QPropertyAnimation, Qt, QTimer
from PyQt6.QtGui import (QAction, QActionGroup, QColor, QIcon, QImage, QPainterPath, QPixmap)
from PyQt6.QtWidgets import QApplication, QMenu, QSystemTrayIcon, QWidget

from .config import APP_NAME, LOGO, load_cfg, save_cfg
from .gfx import (CLOCK_HOURS, GOLD, GREEN, H, LAYOUT, M, NEUTRAL, RED, W, clamp, days_to_xmas, font, mix,
                  secs_to_xmas)
from .paint import Painter
from .winutil import autostart_enabled, autostart_set, open_spotify, set_topmost

DESIGN_NAMES = {"regular": "2K Player Design", "christmas": "Christmas Holiday Design"}

HOLD_MS = 600            # hold the left button this long on empty space -> open Spotify
HOLD_SLOP = 14           # ...unless the pointer wanders more than this many px (then it's a drag, not a hold)
SNOW_FLAKES, EVE_FLAKES = 75, 190    # 75 is plenty on a normal day, Christmas Eve gets the blizzard
FLY_EVERY, FLY_SECS = 24.0, 6.5      # Eve only: Santa's team crosses the card for FLY_SECS every FLY_EVERY seconds


class Overlay(Painter, QWidget):
    def __init__(self, bridge, volume, side=None):
        super().__init__()
        self.bridge, self.volume = bridge, volume
        # frameless + always on top + Tool (no taskbar button) + never takes focus.
        # keep them together: dropping WindowDoesNotAcceptFocus makes clicks steal focus from the app underneath
        T = Qt.WindowType
        self.setWindowFlags(T.FramelessWindowHint | T.WindowStaysOnTopHint | T.Tool | T.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setMouseTracking(True)
        self.resize(W + 2 * M, H + 2 * M)

        cfg = load_cfg()
        self.side = side or cfg["side"]
        self.snow_on = cfg["snow"]
        self.auto_open = cfg["auto_open"]                  # slide in when Spotify launches, out when it closes
        self.design = cfg["design"] if cfg["design"] in LAYOUT else "christmas"
        self.spotify_up = None

        # --- playback state, filled by on_state()
        self.active = False
        self.key = None; self.title = "Nothing playing"; self.artist = "Open Spotify to begin"
        self.playing = False; self.ppos = 0.0; self.dur = 0.0
        self.pix = None; self.accent = QColor(RED); self.accent_cur = QColor(RED)
        self.bg_cur = self.bg_prev = None; self.bg_fade = 1.0     # blurred cover backdrop (2K Player), old one fades out
        self.lyr_t, self.lyr_s = [], []; self.lyr_status = "idle"; self.lyr_pos = -1.0
        self.lyr_idx = -2; self.line_pop = 0.0
        self.opt_until = 0.0                               # after a click, ignore Spotify's stale play/pause state for a moment
        self.dragging = False
        self.anim = None

        # --- volume dial state (the 'Jingle Bell' gimmick)
        self.vol = 0.5; self.muted = False; self.vol_known = False; self.vol_avail = False
        self.vol_lock = 0.0                                # after WE change the volume, ignore the session echo for 1s
        self.hud = 0.0; self.hud_until = 0.0; self.bell = 0.0
        self.vol_drag = False; self._ext = None
        self.wheel_until = 0.0; self._cursor_shape = None
        self.level = 0.0; self.level_t = 0.0               # live audio level, 0..1 after dB scaling

        # --- countdown scene (Christmas design only)
        self.xmas_days = days_to_xmas(); self.xmas_secs = secs_to_xmas(); self._xmas_chk = 0.0
        self.sled_p = 0.0; self.trail = []
        self.sky_trail = []                                # Eve: sparkles behind Santa's fly-by (drawn behind the UI)
        self.stars = [[random.uniform(6, W - 6), random.uniform(18, 250), random.uniform(0.5, 1.5),
                       random.uniform(0, 6.28), random.uniform(0.8, 2.6)] for _ in range(46)]   # Eve night sky, built ONCE

        # --- animation values, each one eased towards its target in tick()
        self.t = 0.0; self.last = time.perf_counter(); self.track_t0 = 0.0
        self.play_anim = 0.0; self.art_anim = 1.0; self.text_anim = 1.0; self.hover_prog = 0.0
        self.eq = [0.0] * 6
        self._apply_layout()
        self.hv = dict.fromkeys(self.btns, 0.0); self.pr = dict.fromkeys(self.btns, 0.0)   # hover / pressed per button
        self.hover_name = None; self.pressed = None; self.mouse = None
        self.ripples = []                                  # ripples on the buttons: [centre, progress]
        self.taps = []                                     # ripples on empty space: [pos, progress, size scale]
        self.hold_pos = None                               # where the left button went down on empty space (hold-to-open-Spotify)
        self.hold_timer = QTimer(self); self.hold_timer.setSingleShot(True); self.hold_timer.setInterval(HOLD_MS)
        self.hold_timer.timeout.connect(self._hold_fired)
        self.flakes = [self._new_flake(True) for _ in range(self._flake_goal())]    # more than 75 costs CPU, so only on Eve
        self.cap = self._make_cap()

        self._build_menu()
        self.timer = QTimer(self); self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.setInterval(16); self.timer.timeout.connect(self.tick)
        self.top_timer = QTimer(self); self.top_timer.setInterval(1500)       # keeps us above other windows
        self.top_timer.timeout.connect(self.keep_on_top)

        bridge.state.connect(self.on_state)
        bridge.lyrics_ready.connect(self.on_lyrics)
        bridge.spotify_proc.connect(self.on_spotify_proc)
        volume.changed.connect(self.on_volume)
        volume.level.connect(self.on_level)

    @property
    def is_xmas(self): return self.design == "christmas"

    @property
    def is_eve(self): return self.is_xmas and self.xmas_days == 1          # Dec 24 = Christmas Eve, the grand scene

    @property
    def clock_mode(self):
        """Last CLOCK_HOURS before Christmas: the gift tag counts down HH:MM:SS instead of showing days."""
        return self.is_xmas and 0 < self.xmas_secs <= CLOCK_HOURS * 3600

    def _flake_goal(self): return EVE_FLAKES if self.is_eve else SNOW_FLAKES

    # ---------------------------------------------------------------- Setup
    def _build_menu(self):
        """ONE menu for both right-click and the tray icon."""
        self.menu = m = QMenu()
        m.setFont(font(15, 400))
        m.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)         # otherwise it opens BEHIND the panel
        m.aboutToShow.connect(lambda: QTimer.singleShot(0, lambda: set_topmost(m)))
        m.aboutToHide.connect(lambda: QTimer.singleShot(80, self.keep_on_top))

        def check(label, on, slot):
            act = QAction(label, m, checkable=True); act.setChecked(on); act.toggled.connect(slot); m.addAction(act)
            return act

        m.addSection("Panel design")
        group = QActionGroup(m); self.design_acts = {}
        for key, label in DESIGN_NAMES.items():
            act = QAction(label, m, checkable=True); act.setChecked(key == self.design)
            act.triggered.connect(lambda _=False, k=key: self.set_design(k))
            group.addAction(act); m.addAction(act); self.design_acts[key] = act
        m.addSeparator()
        m.addAction("Move to top left", lambda: self.set_side("left"))
        m.addAction("Move to top right", lambda: self.set_side("right"))
        self.snow_act = check("Snow", self.snow_on, self.set_snow)
        self.snow_act.setEnabled(self.is_xmas)                            # snow only exists on the Christmas design
        m.addSeparator()
        check("Open panel when Spotify starts", self.auto_open, self.set_auto_open)
        check(f"Start {APP_NAME} with Windows", autostart_enabled(), autostart_set)
        m.addSeparator()
        m.addAction("Hide / show", self.toggle_visible)
        m.addAction("Quit", QApplication.quit)

        self.tray = QSystemTrayIcon(QIcon(LOGO), self)
        self.tray.setToolTip(APP_NAME); self.tray.setContextMenu(m); self.tray.show()

    def set_snow(self, on):
        self.snow_on = on; save_cfg(snow=on)

    def set_auto_open(self, on):
        self.auto_open = on; save_cfg(auto_open=on)

    def _apply_layout(self):
        """Copy the current design's coordinates out of LAYOUT. Call again whenever self.design changes."""
        L = LAYOUT[self.design]
        self.btns, self.art, self.art_r, self.hud_r = L["btns"], L["art"], L["art_r"], L["hud_r"]
        self.hud_c = self.art.center()                     # the dial is drawn over the cover
        self.prog_x0, self.prog_x1, self.prog_y = L["prog"]

    def set_design(self, key):
        """Switch design live. Also resets hover/drag state, so a stuck 'pressed' button can't fire."""
        for k, a in self.design_acts.items(): a.setChecked(k == key)
        if key not in LAYOUT or key == self.design: return
        self.design = key; self._apply_layout(); save_cfg(design=key)
        self.snow_act.setEnabled(self.is_xmas)
        self.hover_name = self.pressed = None; self.dragging = self.vol_drag = False
        self.art_anim = self.text_anim = 0.0               # replay the pop-in so the switch doesn't look like a glitch
        self.bg_fade = 1.0; self.bg_prev = None

    def _new_flake(self, anywhere=False):
        """[x, y, radius, fall speed, phase, sway freq, alpha, rotation, rot speed]. anywhere=True spreads them over the card.
        On Christmas Eve the pool also has big fluffy flakes and everything falls a bit faster."""
        eve = self.is_eve
        r = random.choice((1.2, 1.5, 1.8, 2.2, 2.8, 3.6, 4.4) + ((4.8, 5.4) if eve else ()))
        return [random.uniform(0, W), random.uniform(0, H) if anywhere else -8, r,
                random.uniform(16, 34) * (0.55 + r / 5) * (1.25 if eve else 1), random.uniform(0, 6.28), random.uniform(0.6, 1.6),
                random.randint(120, 230), random.uniform(0, 6.28), random.uniform(-1, 1)]

    @staticmethod
    def _make_cap():
        """Random wavy snow cap, built ONCE (not every frame) so it doesn't shimmer."""
        path = QPainterPath(); path.moveTo(-2, -2); path.lineTo(-2, 5)
        x = -2.0
        while x < W + 2:
            w = random.uniform(22, 44); h = random.uniform(5, 11)
            path.quadTo(x + w / 2, 5 + h * 1.7, x + w, 5); x += w
        path.lineTo(W + 2, -2); path.closeSubpath()
        return path

    # ---------------------------------------------------------------- Window placement
    def target_pos(self, side=None):
        """12px from the top and the chosen side. M is subtracted because the window is bigger than the card."""
        g = QApplication.primaryScreen().availableGeometry()
        x = g.left() + 12 - M if (side or self.side) == "left" else g.right() - self.width() + M - 12 + 1
        return QPoint(x, g.top() + 12 - M)

    def start(self):
        self.timer.start(); self.top_timer.start()
        if not self.auto_open:                             # with auto-open on, the panel waits for on_spotify_proc()
            self.open_panel()

    def is_open(self):
        """Visible AND not parked above the screen."""
        return self.isVisible() and self.y() > -self.height() + 5

    def slide_to(self, pt, ms=600, curve=QEasingCurve.Type.OutBack, done=None):
        """One reusable slide animation. OutBack = the little overshoot on the way in."""
        if self.anim is not None:                          # kill the old slide first, two animations on pos = jittery panel
            try: self.anim.finished.disconnect()
            except TypeError: pass
            self.anim.stop(); self.anim.deleteLater()
        self.anim = a = QPropertyAnimation(self, b"pos", self)
        a.setDuration(ms); a.setStartValue(self.pos()); a.setEndValue(pt); a.setEasingCurve(curve)
        if done: a.finished.connect(done)
        a.start()

    def open_panel(self):
        """Start above the screen, then slide down into place."""
        tp = self.target_pos()
        if not self.isVisible():
            self.move(tp.x(), -self.height()); self.show()
        self.sled_p = 0.0                                  # restart the sleigh flight every time the panel opens
        self.slide_to(tp, 900)
        self.keep_on_top()

    def close_panel(self):
        if self.isVisible():
            self.slide_to(QPoint(self.x(), -self.height()), 450, QEasingCurve.Type.InBack, self.hide)

    def set_side(self, side=None):
        """Flip left/right (arrow button, menu, double-click). No argument = the other side."""
        side = side or ("left" if self.side == "right" else "right")
        if side == self.side: return
        self.side = side; save_cfg(side=side)
        if self.isVisible(): self.slide_to(self.target_pos(), 700)

    def toggle_visible(self):
        self.close_panel() if self.is_open() else self.open_panel()

    def on_spotify_proc(self, running):
        """Spotify started/closed. Only acts when auto_open is on."""
        if running == self.spotify_up: return
        self.spotify_up = running
        if self.auto_open:
            self.open_panel() if running else self.close_panel()

    def keep_on_top(self):
        if self.isVisible() and not self.menu.isVisible():   # DON'T re-raise while the menu is open, that buried it before
            set_topmost(self)

    # ---------------------------------------------------------------- Data in
    def on_state(self, d):
        """New data from the media thread. A changed key = new song -> reset text + lyrics, ask LRCLIB.
        The cover arrives separately (thumb) and also sets the accent colour + the 2K Player backdrop."""
        if not d.get("active"):
            self.active = self.playing = False; self.key = None
            self.title = "Nothing playing"; self.artist = d.get("error") or "Open Spotify to begin"
            self.ppos = self.dur = 0; self.lyr_status = "idle"; self.lyr_t, self.lyr_s = [], []
            return
        self.active = True
        if d["key"] != self.key:
            self.key = d["key"]; self.title = d["title"] or "Unknown"; self.artist = d["artist"] or ""
            self.ppos = d["pos"]; self.dur = d["dur"]; self.track_t0 = self.t; self.text_anim = 0.0
            self.lyr_t, self.lyr_s = [], []; self.lyr_status = "loading"; self.lyr_pos = -1.0; self.lyr_idx = -2
            self.bridge.fetch_lyrics(self.key, d["title"] or "", d["artist"] or "", d["album"] or "", d["dur"])
        th = d.get("thumb")
        if th is not None:                                 # only ever the locked cover (or b"" = none)
            img = QImage.fromData(th) if th else QImage()
            if img.isNull():
                self.pix = None; self.accent = QColor(RED); self._set_backdrop(None)
            else:
                self.pix = QPixmap.fromImage(img); self.accent = self._accent_from(img); self.art_anim = 0.0
                self._set_backdrop(img)
        if d["dur"] > 0: self.dur = d["dur"]
        if time.time() > self.opt_until: self.playing = d["playing"]
        if not self.dragging and (abs(d["pos"] - self.ppos) > 1.2 or not d["playing"]):
            self.ppos = d["pos"]

    def _set_backdrop(self, img):
        """2K Player backdrop: shrink the cover to 10x10 (= average colours), then up to 60x55 so the stretch is smooth.
        bg_prev/bg_fade is the cross-fade between songs."""
        self.bg_prev = self.bg_cur; self.bg_fade = 0.0
        if img is None:
            self.bg_cur = None; return
        ignore, smooth = Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation
        self.bg_cur = QPixmap.fromImage(img.scaled(10, 10, ignore, smooth).scaled(60, 55, ignore, smooth))

    def on_lyrics(self, key, times, texts, status):
        if key == self.key:                                # ignore results for a song that is no longer playing
            self.lyr_t, self.lyr_s, self.lyr_status = times, texts, status

    def on_volume(self, vol, muted, avail):
        """Volume reported by the audio thread. Skipped while vol_lock is active (our own change echoing back)."""
        self.vol_avail = avail
        if not avail or time.time() < self.vol_lock: return
        differs = abs(vol - self.vol) > 0.015 or muted != self.muted
        if differs and self.vol_known and not self.vol_drag:
            seen = (round(vol, 2), muted)
            if self._ext != seen:                          # an outside change must show up twice in a row (filters flicker)
                self._ext = seen; return
        self._ext = None
        moved = self.vol_known and differs
        self.vol, self.muted, self.vol_known = vol, muted, True
        if moved:                                          # changed outside Mini-fy -> flash the dial so it feels connected
            self.hud_until = self.t + 1.3; self.bell = 0.8

    def on_level(self, peak):
        """Peak -> dBFS (-60..0) -> 0..1, so quiet music still moves the bars."""
        self.level_t = clamp((20 * math.log10(peak) + 60) / 60) if peak > 0.001 else 0.0

    @staticmethod
    def _accent_from(img):
        """Accent = average of a 16x16 copy, weighted towards saturated+bright pixels so grey covers don't give grey accents,
        then forced to >= 50% saturation / 80% brightness so it always pops on the dark panel."""
        small = img.scaled(16, 16, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
        r = g = b = wsum = 0.0
        for y in range(16):
            for x in range(16):
                c = small.pixelColor(x, y); _, s, v, _ = c.getHsvF()
                wt = (max(s, 0) * v) ** 2 + 0.01
                r += c.red() * wt; g += c.green() * wt; b += c.blue() * wt; wsum += wt
        h, s, v, _ = QColor(int(r / wsum), int(g / wsum), int(b / wsum)).getHsvF()
        return QColor.fromHsvF(max(h, 0), clamp(max(s, 0.5)), clamp(max(v, 0.8)))

    # ---------------------------------------------------------------- Volume dial
    def ring_pt(self, i, n, R):
        """i-th point on the dial ring. It starts at 135deg and sweeps 270deg clockwise (gap at the bottom)."""
        a = math.radians(135 + 270 * i / (n - 1))
        return QPointF(self.hud_c.x() + R * math.cos(a), self.hud_c.y() + R * math.sin(a))

    def _in_art(self, pt):
        return pt is not None and self.art.contains(pt)    # the dial sits on top of the cover

    def _dial_value(self, pt):
        """Pointer angle around the dial centre -> volume 0..1."""
        a = math.degrees(math.atan2(pt.y() - self.hud_c.y(), pt.x() - self.hud_c.x())) % 360
        if a < 135: a += 360
        if a > 405: a = 405 if a < 450 else 135            # the bottom gap snaps to whichever end is closer
        return (a - 135) / 270.0

    def _flash_dial(self, secs=1.6):
        self.vol_lock = time.time() + 1.0
        self.hud_until = self.t + secs; self.bell = 1.0

    def set_volume(self, v):
        """Round to 1%, unmute when going up, lock out echoes for 1s, show the dial."""
        v = round(clamp(v) * 100) / 100.0
        if self.muted and v > self.vol:
            self.muted = False; self.volume.set_mute(False)
        self.vol = v; self.volume.set_volume(v); self._flash_dial()

    def toggle_mute(self):
        self.muted = not self.muted; self.volume.set_mute(self.muted); self._flash_dial()

    def wheelEvent(self, e):
        """Mouse wheel anywhere on the panel = volume +-5% per notch."""
        dy = e.angleDelta().y()
        if not dy: return
        self.wheel_until = self.t + 1.0                    # keeps the hand cursor on for 1s after scrolling
        self.set_volume(self.vol + (0.05 if dy > 0 else -0.05) * max(1, abs(dy) // 120))
        e.accept()

    # ---------------------------------------------------------------- Tick (every 16 ms)
    def sled_target(self):
        """Where the sleigh should be on its route (0..1) for today's date."""
        d = self.xmas_days
        if self.clock_mode:                                # same value as the day formula at midnight, but creeps along with the clock
            return clamp((24 - self.xmas_secs / 86400.0) / 24.0)
        return 0.0 if d > 24 else (1.0 if d <= 0 else (24 - d) / 24.0)

    def tick(self):
        """Main loop. Order matters: move animation values first, update() last.
        k(s) = frame-rate independent 'ease towards target' factor, bigger s = snappier."""
        now = time.perf_counter(); dt = min(0.05, now - self.last); self.last = now
        if not self.isVisible(): return
        self.t += dt
        k = lambda s: 1 - math.exp(-dt * s)
        ease = lambda cur, target, s: cur + (target - cur) * k(s)
        if self.playing and not self.dragging and self.dur > 0:
            self.ppos = min(self.dur, self.ppos + dt)
        self.play_anim = ease(self.play_anim, float(self.playing), 12)
        self.art_anim = min(1.0, self.art_anim + dt * 2.0)
        self.text_anim = min(1.0, self.text_anim + dt * 2.6)
        for n in self.btns:
            self.hv[n] = ease(self.hv[n], float(n == self.hover_name), 14)
            self.pr[n] = ease(self.pr[n], float(n == self.pressed), 24)
        self.hover_prog = ease(self.hover_prog, float(self.dragging or self._in_prog(self.mouse)), 14)
        self.accent_cur = mix(self.accent_cur, self.accent if (self.is_xmas or self.pix is not None) else NEUTRAL, k(4))
        self.bg_fade = min(1.0, self.bg_fade + dt * 1.6)
        self.level = ease(self.level, self.level_t, 45 if self.level_t > self.level else 9)   # fast attack, slow fall = VU meter
        live = self.volume.supported and self.vol_avail
        for i in range(6):
            if live:    # real peak, but each bar wobbles on its own so they don't move as one block
                amp = clamp(self.level * (0.82 + 0.18 * math.sin(self.t * (5 + i * 1.3) + i * 1.9))) if self.level > 0.02 else 0.03
            elif self.playing:
                amp = 0.35 + 0.65 * abs(math.sin(self.t * (2.3 + i * 0.7) + i * 1.9) * math.sin(self.t * 1.1 + i))
            else:
                amp = 0.06
            self.eq[i] = ease(self.eq[i], amp, 30 if live else 10)
        # the dial stays open while the pointer is on it, and also opens by hovering the bell (not only by scrolling)
        if self.hover_name == "vol" or self.vol_drag or (self.hud > 0.5 and self._in_art(self.mouse)):
            self.hud_until = max(self.hud_until, self.t + 0.6)
        self.hud = ease(self.hud, float(self.t < self.hud_until), 14)
        self.bell = max(0.0, self.bell - dt * 1.6)
        if self.lyr_t:                                     # lyrics scroll: lyr_pos chases the current line index
            idx = bisect.bisect_right(self.lyr_t, self.ppos + 0.25) - 1
            if idx != self.lyr_idx: self.lyr_idx = idx; self.line_pop = 1.0
            self.lyr_pos += (idx - self.lyr_pos) * k(8)
        self.line_pop = max(0.0, self.line_pop - dt * 3.2)
        if self.is_xmas: self._tick_xmas(dt, now, k)
        for r in self.ripples: r[1] += dt * 1.8
        self.ripples = [r for r in self.ripples if r[1] < 1]
        for r in self.taps: r[1] += dt * 1.5               # ~0.7s from click to gone
        self.taps = [r for r in self.taps if r[1] < 1]
        self._update_cursor()
        self.update()

    def _tick_xmas(self, dt, now, k):
        """Christmas only (skipped on 2K Player to save CPU): date check, sleigh flight, sparkle trail, snow.
        Christmas Eve adds the blizzard + Santa's fly-by."""
        # date check: once a second normally, 10x a second in the last 48h so the clock digits flip on time
        if now - self._xmas_chk > (0.1 if 0 < self.xmas_days <= 2 else 1.0):
            self._xmas_chk = now; self.xmas_days = days_to_xmas(); self.xmas_secs = secs_to_xmas()
        gap = self.sled_target() - self.sled_p
        self.sled_p += gap * k(1.3)
        if self.xmas_days >= 0:
            sx, sy, _ = self.arc_pt(clamp(self.sled_p))
            if random.random() < dt * (10 + 60 * min(1.0, abs(gap) * 8)):
                self.trail.append([sx - 8, sy - 3, random.uniform(-26, -8), random.uniform(-8, 12), 0.0,
                                   random.uniform(0.6, 1.3), random.uniform(1.2, 2.6),
                                   random.choice((GOLD, QColor(255, 255, 255), GOLD, GREEN))])
        self._step_sparks(self.trail, dt, 80)
        if self.is_eve:
            fly = self.fly_pt()
            if fly and random.random() < dt * 90:          # sparkle dust falling off the team (behind the UI)
                fx, fy, _ = fly
                self.sky_trail.append([fx - 26 + random.uniform(-4, 4), fy + random.uniform(-4, 6), random.uniform(-30, -10),
                                       random.uniform(-6, 16), 0.0, random.uniform(0.7, 1.5), random.uniform(1.2, 2.8),
                                       random.choice((GOLD, QColor(255, 255, 255), GOLD, RED, GREEN))])
        self._step_sparks(self.sky_trail, dt, 120)
        if not self.snow_on: return
        goal = self._flake_goal()                          # Eve starts light and builds up into the blizzard, 3 new flakes per frame
        if len(self.flakes) < goal: self.flakes += [self._new_flake() for _ in range(min(3, goal - len(self.flakes)))]
        elif len(self.flakes) > goal: del self.flakes[goal:]
        wind = math.sin(self.t * 0.3) * 12                 # snow: sway + wind, flakes get shoved away from the mouse
        if self.is_eve: wind = math.sin(self.t * 0.3) * 20 + math.sin(self.t * 0.9 + 1) * 9    # gusty
        for f in self.flakes:
            f[1] += f[3] * dt
            f[0] += (math.sin(self.t * f[5] + f[4]) * 14 + wind) * dt * (0.5 + f[2] / 4)
            f[7] += f[8] * dt
            if self.mouse is not None:
                dx, dy = f[0] - self.mouse.x(), f[1] - self.mouse.y(); d2 = dx * dx + dy * dy
                if d2 < 4900:
                    dist = math.sqrt(d2) + 0.1; push = (1 - dist / 70) * 240 * dt
                    f[0] += dx / dist * push; f[1] += dy / dist * push * 0.6
            if f[1] > H + 8: f[:] = self._new_flake()
            if f[0] < -10: f[0] = W + 10
            elif f[0] > W + 10: f[0] = -10

    @staticmethod
    def _step_sparks(lst, dt, cap):
        """Sparkle particles [x, y, vx, vy, age, life, size, colour]: move, age, drop the dead ones, keep the newest `cap`."""
        for tr in lst:
            tr[4] += dt; tr[0] += tr[2] * dt; tr[1] += tr[3] * dt; tr[3] += 14 * dt
        lst[:] = [tr for tr in lst if tr[4] < tr[5]][-cap:]

    def fly_pt(self):
        """Eve only: Santa's team crosses the card every FLY_EVERY s. Returns (x, y, angle) or None while it is off stage.
        Climbs from lower-left to upper-right with a small bounce, angle = tangent of that path."""
        ph = self.t % FLY_EVERY
        if ph > FLY_SECS: return None
        u = ph / FLY_SECS
        dy = -58 + 81 * math.cos(u * 9); dx = W + 160
        return -80 + dx * u, 108 - 58 * u + 9 * math.sin(u * 9), math.degrees(math.atan2(dy, dx))

    # ---------------------------------------------------------------- Input
    def _pt(self, e):
        """Mouse position in CARD coords (window minus the glow margin M). All hit tests use this."""
        return QPointF(e.position().x() - M, e.position().y() - M)

    def _hit(self, pt):
        """Which button is under this point? +6px of slack so the small ones are easier to hit."""
        if pt is not None:
            for n, (c, r) in self.btns.items():
                if math.hypot(pt.x() - c.x(), pt.y() - c.y()) <= r + 6: return n

    def _in_prog(self, pt):
        """Generous hit area around the bar (+-16px tall) so it's easy to grab."""
        return (pt is not None and self.prog_y - 16 <= pt.y() <= self.prog_y + 16
                and self.prog_x0 - 10 <= pt.x() <= self.prog_x1 + 10)

    def _prog_value(self, pt):
        return clamp((pt.x() - self.prog_x0) / (self.prog_x1 - self.prog_x0)) * self.dur

    def _on_dial(self, pt):
        return self.hud > 0.5 and self._in_art(pt)

    def _update_cursor(self):
        """Hand over buttons, the bar and the open dial (also while dragging / for 1s after scrolling). Arrow otherwise.
        Only calls setCursor when the shape really changes, since this runs every tick."""
        hand = bool(self.hover_name or self.dragging or self._in_prog(self.mouse) or self.vol_drag
                    or self.t < self.wheel_until or self._on_dial(self.mouse))
        shape = Qt.CursorShape.PointingHandCursor if hand else Qt.CursorShape.ArrowCursor
        if shape != self._cursor_shape:
            self._cursor_shape = shape; self.setCursor(shape)

    def _tap(self, pt, scale=1.0):
        """Ripple on empty space. Capped, so mashing the mouse can't pile up hundreds of them."""
        self.taps = self.taps[-7:] + [[QPointF(pt), 0.0, scale]]

    def _cancel_hold(self):
        self.hold_timer.stop(); self.hold_pos = None

    def _hold_fired(self):
        """Left button held on empty space for HOLD_MS -> Spotify to the front (starts it if it's closed).
        The bigger second ripple is the 'got it' feedback, Spotify can take a second to show up."""
        if self.hold_pos is None: return
        self._tap(self.hold_pos, 1.7); self.hold_pos = None
        open_spotify()

    def mouseMoveEvent(self, e):
        self.mouse = self._pt(e); self.hover_name = self._hit(self.mouse)
        if self.hold_pos is not None and math.hypot(self.mouse.x() - self.hold_pos.x(), self.mouse.y() - self.hold_pos.y()) > HOLD_SLOP:
            self._cancel_hold()                            # moved too far, that's a drag not a hold
        if self.dragging: self.ppos = self._prog_value(self.mouse)
        if self.vol_drag: self.set_volume(self._dial_value(self.mouse))
        self._update_cursor()

    def leaveEvent(self, e):
        self.mouse = self.hover_name = None
        self._cancel_hold()
        self._update_cursor()

    def mouseDoubleClickEvent(self, e):
        """Qt sends the 2nd press of a double-click here. On EMPTY space it flips the side; on a control it's a normal
        press, otherwise fast next/prev clicks would get eaten."""
        pt = self._pt(e)
        if e.button() == Qt.MouseButton.LeftButton and not (self._hit(pt) or self._in_prog(pt) or self._on_dial(pt)):
            self._tap(pt); self.set_side()                 # no hold timer here: the panel is about to slide away
        else:
            self.mousePressEvent(e)

    def mousePressEvent(self, e):
        """Order: open dial first (it covers the cover), then buttons, then the progress bar."""
        if e.button() != Qt.MouseButton.LeftButton: return
        pt = self._pt(e); n = self._hit(pt)
        if self._on_dial(pt):                              # middle of the dial = mute, anywhere else = set volume (and drag)
            if math.hypot(pt.x() - self.hud_c.x(), pt.y() - self.hud_c.y()) < 15: self.toggle_mute()
            else: self.vol_drag = True; self.set_volume(self._dial_value(pt))
        elif n:
            self.pressed = n; self.ripples.append([QPointF(self.btns[n][0]), 0.0])
        elif self._in_prog(pt):
            if self.dur > 0: self.dragging = True; self.ppos = self._prog_value(pt)
        else:                                              # EMPTY space: ripple, and start the 'hold to open Spotify' timer
            self._tap(pt); self.hold_pos = QPointF(pt); self.hold_timer.start()

    def mouseReleaseEvent(self, e):
        """Buttons fire on RELEASE, and only if the pointer is still on the same button."""
        if e.button() != Qt.MouseButton.LeftButton: return
        self._cancel_hold()                                # let go before HOLD_MS = just a click
        pt = self._pt(e)
        if self.vol_drag:
            self.vol_drag = False; return
        if self.dragging:
            self.dragging = False; self.bridge.cmd("seek", self._prog_value(pt))
        n, self.pressed = self.pressed, None
        if n and n == self._hit(pt):
            if n == "play":
                self.playing = not self.playing; self.opt_until = time.time() + 1.0
                self.bridge.cmd("toggle")
            elif n in ("next", "prev"): self.bridge.cmd(n)
            elif n == "vol": self.toggle_mute()
            elif n == "side": self.set_side()

    def contextMenuEvent(self, e):
        self.menu.popup(e.globalPos())                     # popup() not exec(): exec blocks and the menu ends up under the panel
        set_topmost(self.menu)
