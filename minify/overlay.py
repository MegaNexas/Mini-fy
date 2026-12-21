"""The panel window: state, the animation tick, drag-and-snap motion, mouse input, the menu and the tray icon.
All painting lives in paint.py (Painter), which is mixed into Overlay and reads the state that is created here."""
import bisect
import math
import random
import time

from PyQt6.QtCore import QEasingCurve, QPoint, QPointF, QPropertyAnimation, QRect, Qt, QTimer
from PyQt6.QtGui import QAction, QActionGroup, QColor, QIcon, QImage, QPainterPath, QPixmap
from PyQt6.QtWidgets import QApplication, QMenu, QSystemTrayIcon, QWidget

from .config import APP_NAME, LOGO, load_cfg, save_cfg
from .gfx import (wh, CLOCK_HOURS, GOLD, GREEN, H, LAYOUT, M, NEUTRAL, RED, W, clamp, days_to_xmas, font, mix,
                  secs_to_xmas)
from .paint import Painter
from .winutil import autostart_enabled, autostart_set, open_spotify, set_topmost

# -_-_-_-_-_-_-_-_-_-_-_-_-_-   Tuning values   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

DESIGN_NAMES = {"regular": "2K Player Design", "christmas": "Christmas Holiday Design"}

# Snow: 75 flakes is plenty on a normal day and more only costs CPU, so the big blizzard is saved for Christmas Eve.
# FLY_EVERY / FLY_SECS: on Eve Santa's team crosses the card for FLY_SECS seconds, once every FLY_EVERY seconds.
SNOW_FLAKES, EVE_FLAKES = 75, 190
FLY_EVERY, FLY_SECS = 24.0, 6.5

# The 8 places the panel can snap to, named "row-column": the four corners plus the middle of each screen edge. DOCK_GAP is
# the distance in px between the card and the screen edge once it is docked.
DOCKS = ("top-left", "top-center", "top-right", "middle-left", "middle-right",
         "bottom-left", "bottom-center", "bottom-right")
DOCK_GAP = 12

# Panel drag. DRAG_SLOP: how far (px) the pointer must move after pressing before it counts as a drag and not a click.
# THROW_TIME / THROW_MAX: on release the speed is projected this many seconds ahead (capped at THROW_MAX px) before the
# closest dock is picked, so a quick flick towards a corner lands in that corner even if the pointer stopped short.
DRAG_SLOP = 6
THROW_TIME, THROW_MAX = 0.16, 700

# The snap motion is a CRITICALLY damped spring, so it never oscillates. A drop does not use it: it follows one smooth
# curve (see _step_throw) that carries the throw past the dock once and eases back. TILT_MAX is the lean (degrees) while it moves fast.
SPRING_SNAP, SPRING_GLIDE = 150.0, 120.0
TILT_MAX = 4.0
# THROW_MIN / THROW_FULL: release speed (px/s) where the bounce starts and where it is biggest. SOFT_PEAK / OFFSCREEN:
# smallest overshoot (px), and how far past the physical screen edge the hardest throw goes. HELD_NEAR: an edge the card
# is released within this many px of does not bounce.
THROW_MIN, THROW_FULL, SOFT_PEAK, OFFSCREEN, HELD_NEAR = 300.0, 3500.0, 5.0, 28, 40

# Landing effect after a drop: how long it lasts (s), and how close (px) to the dock the panel is when it starts.
LAND_SECS, LAND_NEAR = 0.8, 8.0
# BACK_SECS: how long the glide back from the overshoot takes.
BACK_SECS = 0.42

# One click ripple lives for this many seconds.
TAP_SECS = 1.15


class Overlay(Painter, QWidget):
    # -_-_-_-_-_-_-_-_-_-_-_-_-_-   Setup   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

    # Builds the window and ALL state. The flags are one deliberate set: frameless, always on top, Tool (no taskbar button)
    # and never takes focus. Dropping WindowDoesNotAcceptFocus would make a click on the panel steal focus from the app
    # underneath. "side" is only an override from the --left / --right start options.
    def __init__(self, bridge, volume, side=None):
        super().__init__()
        self.bridge, self.volume = bridge, volume
        T = Qt.WindowType
        self.setWindowFlags(T.FramelessWindowHint | T.WindowStaysOnTopHint | T.Tool | T.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setMouseTracking(True)
        self.resize(W + 2 * M, H + 2 * M)

        # Saved settings. The dock is where the panel lives (one of DOCKS). Old settings files only know "side", which
        # becomes the matching top corner. self.side is always plain left / right, it also drives the arrow direction.
        cfg = load_cfg()
        self.dock = f"top-{side}" if side else (cfg["dock"] if cfg["dock"] in DOCKS else f"top-{cfg['side']}")
        self.screen_name = None if side else cfg["screen"]
        self.side = side or cfg["side"]
        if self.dock.split("-")[1] != "center":
            self.side = self.dock.split("-")[1]
        self.snow_on = cfg["snow"]
        self.auto_open = cfg["auto_open"]
        self.design = cfg["design"] if cfg["design"] in LAYOUT else "christmas"
        self.spotify_up = None

        # "Start with Windows" is its own saved tick. The very first run after updating from 1.0.x has no saved value yet,
        # so it is read once from the real Windows startup entry, that way nobody loses the choice they already made.
        if cfg["autostart"] is None:
            cfg["autostart"] = autostart_enabled()
            save_cfg(autostart=cfg["autostart"])
        self.autostart = bool(cfg["autostart"])

        # Playback state, filled in by on_state(). opt_until: right after a click on play / pause the stale state that
        # Spotify still reports is ignored for a moment, otherwise the button would flicker back.
        self.active = False
        self.key = None
        self.title = "Nothing playing"
        self.artist = "Open Spotify to begin"
        self.playing = False
        self.ppos = 0.0
        self.dur = 0.0
        self.pix = None
        self.accent = QColor(RED)
        self.accent_cur = QColor(RED)
        self.bg_cur = self.bg_prev = None
        self.bg_fade = 1.0
        self.lyr_t, self.lyr_s = [], []
        self.lyr_status = "idle"
        self.lyr_pos = -1.0
        self.lyr_idx = -2
        self.line_pop = 0.0
        self.opt_until = 0.0
        self.dragging = False
        self.anim = None

        # Volume dial state (the "Jingle Bell" gimmick). vol_lock: after WE change the volume, the echo that comes back
        # from the audio session is ignored for 1 second. level is the live output level after dB scaling.
        self.vol = 0.5
        self.muted = False
        self.vol_known = False
        self.vol_avail = False
        self.vol_lock = 0.0
        self.hud = 0.0
        self.hud_until = 0.0
        self.bell = 0.0
        self.vol_drag = False
        self._ext = None
        self.wheel_until = 0.0
        self._cursor_shape = None
        self.level = 0.0
        self.level_t = 0.0

        # Countdown scene (Christmas design only). The stars are the Eve night sky and are built ONCE, so they do not
        # jump around every frame. sky_trail is the sparkle dust behind Santa's Eve fly-by.
        self.xmas_days = days_to_xmas()
        self.xmas_secs = secs_to_xmas()
        self._xmas_chk = 0.0
        self.sled_p = 0.0
        self.trail = []
        self.sky_trail = []
        self.stars = [[random.uniform(6, W - 6), random.uniform(18, 250), random.uniform(0.5, 1.5),
                       random.uniform(0, 6.28), random.uniform(0.8, 2.6)] for _ in range(46)]

        # Animation values, each one eased towards its target in tick().
        self.t = 0.0
        self.last = time.perf_counter()
        self.track_t0 = 0.0
        self.play_anim = 0.0
        self.art_anim = 1.0
        self.text_anim = 1.0
        self.hover_prog = 0.0
        self.eq = [0.0] * 6
        self._apply_layout()
        self.hv = dict.fromkeys(self.btns, 0.0)
        self.pr = dict.fromkeys(self.btns, 0.0)
        self.hover_name = None
        self.pressed = None
        self.mouse = None

        # Ripples. "ripples" are the rings on the buttons, [centre, progress]. "taps" are the single soft ripples on empty
        # space, also [position, progress], and live TAP_SECS seconds.
        self.ripples = []
        self.taps = []

        # Panel drag and snap motion. opened: the panel is on screen (not parked off the edge). press_g: where the left
        # button went down on empty space, global coordinates, None when nothing is pressed. moving: a drag is running.
        # drag_off / drag_goal: where the pointer grabbed the window and where the window wants to be. pos_f / vel: the
        # window position as floats plus its speed in px/s, which is what the spring and the tilt work with. spring is
        # None or (target, stiffness, damping). lift / tilt / stretch_x / stretch_y are the visual side of it, read by
        # Painter.paintEvent.
        self.opened = False
        self.press_g = None
        self.moving = False
        self.drag_off = QPointF()
        self.drag_goal = QPointF()
        self.pos_f = QPointF()
        self.vel = QPointF()
        self.spring = None
        self.lift = 0.0
        self.tilt = 0.0
        self.stretch_x = 0.0
        self.stretch_y = 0.0
        # land_t: seconds since touchdown (None = no effect). land_power: 0.6..1, harder throws land harder.
        # throw: the drop motion, (start, start tangent, peak, target, out seconds), None when not running.
        self.throw = None
        self.throw_t = 0.0
        self.land_pending = False
        self.bouncing = False
        self.land_t = None
        self.land_power = 0.0
        self.land_dust = []

        self.flakes = [self._new_flake(True) for _ in range(self._flake_goal())]
        self.cap = self._make_cap()

        self._build_menu()
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.setInterval(16)
        self.timer.timeout.connect(self.tick)
        self.top_timer = QTimer(self)
        self.top_timer.setInterval(1500)
        self.top_timer.timeout.connect(self.keep_on_top)

        bridge.state.connect(self.on_state)
        bridge.lyrics_ready.connect(self.on_lyrics)
        bridge.spotify_proc.connect(self.on_spotify_proc)
        volume.changed.connect(self.on_volume)
        volume.level.connect(self.on_level)

    @property
    def is_xmas(self):
        return self.design == "christmas"

    # Dec 24 is Christmas Eve, the day the grand scene is on.
    @property
    def is_eve(self):
        return self.is_xmas and self.xmas_days == 1

    # In the last CLOCK_HOURS before Christmas the gift tag counts down HH:MM:SS instead of showing days.
    @property
    def clock_mode(self):
        return self.is_xmas and 0 < self.xmas_secs <= CLOCK_HOURS * 3600

    def _flake_goal(self):
        return EVE_FLAKES if self.is_eve else SNOW_FLAKES

    # -_-_-_-_-_-_-_-_-_-_-_-_-_-   Menu and tray   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

    # ONE menu serves both the right-click and the tray icon. It needs WindowStaysOnTopHint plus a set_topmost() right after
    # it opens, otherwise it shows up BEHIND the always-on-top panel. When it closes, the panel is re-raised a moment
    # later. The two startup ticks get tooltips because they interact: "Open Mini-fy when Spotify starts" can only work if
    # Mini-fy is already running, so ticking it also registers the Windows startup entry (see _sync_startup).
    def _build_menu(self):
        self.menu = m = QMenu()
        m.setFont(font(15, 400))
        m.setToolTipsVisible(True)
        m.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        m.aboutToShow.connect(lambda: QTimer.singleShot(0, lambda: set_topmost(m)))
        m.aboutToHide.connect(lambda: QTimer.singleShot(80, self.keep_on_top))

        def check(label, on, slot, tip=None):
            act = QAction(label, m, checkable=True)
            act.setChecked(on)
            act.toggled.connect(slot)
            if tip:
                act.setToolTip(tip)
            m.addAction(act)
            return act

        m.addSection("Panel design")
        group = QActionGroup(m)
        self.design_acts = {}
        for key, label in DESIGN_NAMES.items():
            act = QAction(label, m, checkable=True)
            act.setChecked(key == self.design)
            act.triggered.connect(lambda _=False, k=key: self.set_design(k))
            group.addAction(act)
            m.addAction(act)
            self.design_acts[key] = act
        m.addSeparator()
        m.addAction("Open Spotify", open_spotify)
        m.addAction("Move to top left", lambda: self.set_dock("top-left"))
        m.addAction("Move to top right", lambda: self.set_dock("top-right"))
        self.snow_act = check("Snow", self.snow_on, self.set_snow)
        self.snow_act.setEnabled(self.is_xmas)
        m.addSeparator()
        check("Open Mini-fy when Spotify starts", self.auto_open, self.set_auto_open,
              "The panel slides in when Spotify starts and out when it closes. Keeps Mini-fy running in the tray from login.")
        check(f"Start {APP_NAME} with Windows", self.autostart, self.set_autostart,
              "Starts Mini-fy when you log in to Windows.")
        m.addSeparator()
        m.addAction("Hide / show", self.toggle_visible)
        m.addAction("Quit", QApplication.quit)

        self.tray = QSystemTrayIcon(QIcon(LOGO), self)
        self.tray.setToolTip(APP_NAME)
        self.tray.setContextMenu(m)
        self.tray.show()

    def set_snow(self, on):
        self.snow_on = on
        save_cfg(snow=on)

    # Both startup ticks are independent settings, and the Windows startup entry is derived from them. Mini-fy has to be
    # running at login for EITHER of them to do anything: "Start with Windows" needs it to start, and "Open Mini-fy when
    # Spotify starts" needs it to be there to notice Spotify. So the entry exists when at least one tick is on.
    def _sync_startup(self):
        autostart_set(self.autostart or self.auto_open)

    def set_autostart(self, on):
        self.autostart = on
        save_cfg(autostart=on)
        self._sync_startup()

    # Takes effect immediately. Turning it ON while Spotify is already running shows the panel right away. Turning it OFF
    # while the panel is hidden (it was waiting for Spotify) shows it too, otherwise it would stay invisible with nothing
    # left that could ever open it except the tray icon.
    def set_auto_open(self, on):
        self.auto_open = on
        save_cfg(auto_open=on)
        self._sync_startup()
        if not self.opened and (self.spotify_up if on else True):
            self.open_panel()

    # Copy the current design's coordinates out of LAYOUT. Has to be called again whenever self.design changes. The volume
    # dial is drawn over the cover, so its centre is the centre of the cover rect.
    def _apply_layout(self):
        L = LAYOUT[self.design]
        self.btns, self.art, self.art_r, self.hud_r = L["btns"], L["art"], L["art_r"], L["hud_r"]
        self.hud_c = self.art.center()
        self.prog_x0, self.prog_x1, self.prog_y = L["prog"]

    # Switch design live. Hover and drag state are reset too, so a button that was "pressed" in the old layout cannot
    # fire in the new one, and the cover / text pop-in replays so the switch does not look like a glitch.
    def set_design(self, key):
        for k, a in self.design_acts.items():
            a.setChecked(k == key)
        if key not in LAYOUT or key == self.design:
            return
        self.design = key
        self._apply_layout()
        save_cfg(design=key)
        self.snow_act.setEnabled(self.is_xmas)
        self.hover_name = self.pressed = None
        self.dragging = self.vol_drag = False
        self.press_g = None
        self.art_anim = self.text_anim = 0.0
        self.bg_fade = 1.0
        self.bg_prev = None

    # -_-_-_-_-_-_-_-_-_-_-_-_-_-   Snow and snow cap   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

    # One flake is [x, y, radius, fall speed, phase, sway frequency, alpha, rotation, rotation speed]. anywhere=True spreads
    # it over the whole card (used for the first batch), otherwise it starts just above the top edge. On Christmas Eve the
    # size pool also has big fluffy flakes and everything falls a bit faster.
    def _new_flake(self, anywhere=False):
        eve = self.is_eve
        r = random.choice((1.2, 1.5, 1.8, 2.2, 2.8, 3.6, 4.4) + ((4.8, 5.4) if eve else ()))
        return [random.uniform(0, W), random.uniform(0, H) if anywhere else -8, r,
                random.uniform(16, 34) * (0.55 + r / 5) * (1.25 if eve else 1), random.uniform(0, 6.28),
                random.uniform(0.6, 1.6), random.randint(120, 230), random.uniform(0, 6.28), random.uniform(-1, 1)]

    # The wavy snow cap on the top edge. Built ONCE with random wave sizes (not every frame), otherwise it would shimmer.
    @staticmethod
    def _make_cap():
        path = QPainterPath()
        path.moveTo(-2, -2)
        path.lineTo(-2, 5)
        x = -2.0
        while x < W + 2:
            w = random.uniform(22, 44)
            h = random.uniform(5, 11)
            path.quadTo(x + w / 2, 5 + h * 1.7, x + w, 5)
            x += w
        path.lineTo(W + 2, -2)
        path.closeSubpath()
        return path

    # -_-_-_-_-_-_-_-_-_-_-_-_-_-   Docks (where the panel lives)   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

    # The monitor the saved dock belongs to, matched by name. If it is gone (monitor unplugged) the primary one is used.
    def _dock_screen(self):
        for s in QApplication.screens():
            if s.name() == self.screen_name:
                return s
        return QApplication.primaryScreen()

    # The monitor under a global point. A point outside every monitor (a hard throw) falls back to the dock's monitor.
    def _screen_at(self, pt):
        return QApplication.screenAt(QPoint(int(pt.x()), int(pt.y()))) or self._dock_screen()

    # Window position (top-left of the WINDOW, not the card) for a dock on a given monitor. The card sits DOCK_GAP from the
    # edges of the usable area (taskbar excluded). M is subtracted because the window is bigger than the card by that
    # margin on every side. "middle" and "center" centre the card on that axis.
    def dock_window_pos(self, dock, scr):
        g = scr.availableGeometry()
        row, col = dock.split("-")
        x = {"left": g.left() + DOCK_GAP, "right": g.right() + 1 - DOCK_GAP - W,
             "center": g.left() + (g.width() - W) / 2}[col]
        y = {"top": g.top() + DOCK_GAP, "bottom": g.bottom() + 1 - DOCK_GAP - H,
             "middle": g.top() + (g.height() - H) / 2}[row]
        return QPointF(x - M, y - M)

    # Where the middle of the CARD currently is, in global coordinates. While the panel is being dragged the float position
    # is the truth, otherwise the real window position is.
    def _card_center(self):
        origin = self.pos_f if (self.moving or self.spring is not None or self.throw is not None) else QPointF(self.pos())
        return QPointF(origin.x() + M + W / 2, origin.y() + M + H / 2)

    # The dock whose docked card centre is closest to a point. Because it measures real distances, a drop in the middle of
    # the screen simply picks the nearest edge, and a drop near a corner picks that corner.
    def nearest_dock(self, pt, scr):
        def dist2(d):
            o = self.dock_window_pos(d, scr)
            return (o.x() + M + W / 2 - pt.x()) ** 2 + (o.y() + M + H / 2 - pt.y()) ** 2
        return min(DOCKS, key=dist2)

    # Allowed range for the window position, so the CARD can never leave the usable area of the screens. It is the union of
    # every monitor, which is what makes dragging between monitors work. Returns (min x, min y, max x, max y).
    def _limits(self):
        r = QRect()
        for s in QApplication.screens():
            r = r.united(s.availableGeometry())
        return r.left() - M, r.top() - M, r.right() + 1 - W - M, r.bottom() + 1 - H - M

    # Where the window is parked for a dock when it is "closed": just outside the screen edge the dock is nearest to
    # (top docks above the screen, bottom docks below it, the two middle docks to the left / right). target is the docked
    # position, the coordinate along the edge is kept so the panel slides straight in and out.
    def offscreen_pos(self, dock, scr, target):
        g = scr.geometry()
        row, col = dock.split("-")
        if row == "middle":
            return QPoint(g.left() - self.width() if col == "left" else g.right() + 1, target.y())
        return QPoint(target.x(), g.bottom() + 1 if row == "bottom" else g.top() - self.height())

    # Move to another dock. The dock, its side and its monitor are saved. If the panel is on screen it glides there on the
    # spring: after a drop (keep_vel=True) with the release speed and the SNAP stiffness, otherwise (menu, arrow,
    # double-click) from a standstill with the softer GLIDE stiffness. If it is already (almost) there nothing moves, it
    # simply stays where it is. A hidden panel just remembers the dock for the next time it opens.
    def set_dock(self, dock, scr=None, keep_vel=False):
        scr = scr or self._dock_screen()
        self.dock = dock
        self.screen_name = scr.name()
        col = dock.split("-")[1]
        if col != "center":
            self.side = col
        save_cfg(dock=dock, side=self.side, screen=self.screen_name)
        if not (self.isVisible() and self.opened):
            return
        target = self.dock_window_pos(dock, scr)
        here = QPointF(self.pos())
        if math.hypot(here.x() - target.x(), here.y() - target.y()) < 2 and not keep_vel:
            self._stop_motion()
            return
        self._spring_to(target, SPRING_SNAP if keep_vel else SPRING_GLIDE, keep_vel)

    # Double-click: jump to the top corner on the OPPOSITE side of the screen, so top-left goes to top-right and the other
    # way round, whatever row the panel was in before (it always ends up in the top row). Which side the panel is on is
    # read from where the card really is right now (its centre against the middle of its own monitor), not from the saved
    # dock, so it is also right while the panel is still gliding somewhere. Dead centre of the screen (top-center /
    # bottom-center dock) has no side of its own, so it falls back to the last known side. The panel stays on its monitor.
    def go_opposite(self):
        c = self._card_center()
        scr = self._screen_at(c)
        mid = scr.availableGeometry().center().x()
        side = self.side if abs(c.x() - mid) < 4 else ("left" if c.x() < mid else "right")
        self.set_dock(f"top-{'right' if side == 'left' else 'left'}", scr)

    # The arrow button: mirror the panel to the other side but stay in the same row, so a panel parked at the bottom stays at
    # the bottom. A centered dock has no mirror image, so it goes to the corner opposite to the last known side.
    def flip_side(self):
        row, col = self.dock.split("-")
        new = ("left" if self.side == "right" else "right") if col == "center" else ("left" if col == "right" else "right")
        self.set_dock(f"{row}-{new}")

    # -_-_-_-_-_-_-_-_-_-_-_-_-_-   Window motion   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

    # Stop whatever is moving the window: the slide animation used for opening / closing and the snap spring. The old
    # animation is disconnected first so its "finished" callback (for example hide()) can never fire late.
    def _stop_motion(self):
        if self.anim is not None:
            try:
                self.anim.finished.disconnect()
            except TypeError:
                pass
            self.anim.stop()
            self.anim.deleteLater()
            self.anim = None
        self.spring = None
        self.throw = None
        self.land_pending = self.bouncing = False

    # The reusable slide used for opening and closing the panel. Two animations on the same property make the panel
    # jitter, which is why the old one is always stopped first. OutBack gives the little overshoot on the way in.
    def slide_to(self, pt, ms=600, curve=QEasingCurve.Type.OutBack, done=None):
        self._stop_motion()
        self.anim = a = QPropertyAnimation(self, b"pos", self)
        a.setDuration(ms)
        a.setStartValue(self.pos())
        a.setEndValue(pt)
        a.setEasingCurve(curve)
        if done:
            a.finished.connect(done)
        a.start()

    # Start the snap spring towards a window position. The float position is re-read from the real window, because a
    # slide animation may have moved it. With keep_vel (a drop) the release speed is kept and the spring is under-damped,
    # so it bounces. Without it the panel starts from a standstill and is critically damped.
    def _spring_to(self, target, stiffness, keep_vel=False):
        self._stop_motion()
        self.pos_f = QPointF(self.pos())
        w = math.sqrt(stiffness)
        if keep_vel:
            # Capped so the release speed alone can never carry the card past its dock.
            def capped(v, d):
                return math.copysign(min(abs(v), w * abs(d)), v) if v * d < 0 else v
            self.vel = QPointF(capped(self.vel.x(), self.pos_f.x() - target.x()),
                               capped(self.vel.y(), self.pos_f.y() - target.y()))
        else:
            self.vel = QPointF()
        self.spring = (QPointF(target), stiffness, 2 * w)

    # Put the window on the float position, rounded to whole pixels, and only when it really changed.
    def _place(self):
        ix, iy = round(self.pos_f.x()), round(self.pos_f.y())
        if (ix, iy) != (self.x(), self.y()):
            self.move(ix, iy)

    # Open: start parked outside the edge of the dock's monitor, then slide in. The sleigh flight restarts every time the
    # panel opens.
    def open_panel(self):
        scr = self._dock_screen()
        target = self.dock_window_pos(self.dock, scr).toPoint()
        self._stop_motion()
        if not self.isVisible():
            self.move(self.offscreen_pos(self.dock, scr, target))
            self.show()
        self.opened = True
        self.sled_p = 0.0
        self.slide_to(target, 900)
        self.keep_on_top()

    # Close: slide out through the nearest edge and hide when the slide ends.
    def close_panel(self):
        if not self.isVisible():
            return
        self.opened = False
        self.moving = False
        self.press_g = None
        out = self.offscreen_pos(self.dock, self._dock_screen(), QPoint(self.x(), self.y()))
        self.slide_to(out, 450, QEasingCurve.Type.InBack, self.hide)

    def toggle_visible(self):
        self.close_panel() if self.opened else self.open_panel()

    # Spotify started or closed. Only acts when "Open Mini-fy when Spotify starts" is on. The same state coming in twice is
    # ignored, so the panel does not re-slide on every poll.
    def on_spotify_proc(self, running):
        if running == self.spotify_up:
            return
        self.spotify_up = running
        if self.auto_open:
            self.open_panel() if running else self.close_panel()

    # Re-assert always-on-top, but NOT while the menu is open: re-raising the panel then buried the menu before.
    def keep_on_top(self):
        if self.isVisible() and not self.menu.isVisible():
            set_topmost(self)

    # Starts the timers. With "Open Mini-fy when Spotify starts" on, the panel waits for on_spotify_proc() instead of
    # opening right away. If a Windows startup entry already exists it is rewritten, which repairs it after the project
    # folder was moved or renamed (updating to a new version folder does exactly that).
    def start(self):
        self.timer.start()
        self.top_timer.start()
        if autostart_enabled():
            self._sync_startup()
        if not self.auto_open:
            self.open_panel()

    # -_-_-_-_-_-_-_-_-_-_-_-_-_-   Data coming in   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

    # New data from the media thread. A changed key means a new song: reset the text and the lyrics and ask LRCLIB. The
    # cover arrives separately (thumb) and also sets the accent colour and the 2K Player backdrop. The position only
    # jumps to Spotify's value when it differs by more than 1.2 s (or while paused), so the bar stays smooth.
    def on_state(self, d):
        if not d.get("active"):
            self.active = self.playing = False
            self.key = None
            self.title = "Nothing playing"
            self.artist = d.get("error") or "Open Spotify to begin"
            self.ppos = self.dur = 0
            self.lyr_status = "idle"
            self.lyr_t, self.lyr_s = [], []
            return
        self.active = True
        if d["key"] != self.key:
            self.key = d["key"]
            self.title = d["title"] or "Unknown"
            self.artist = d["artist"] or ""
            self.ppos = d["pos"]
            self.dur = d["dur"]
            self.track_t0 = self.t
            self.text_anim = 0.0
            self.lyr_t, self.lyr_s = [], []
            self.lyr_status = "loading"
            self.lyr_pos = -1.0
            self.lyr_idx = -2
            self.bridge.fetch_lyrics(self.key, d["title"] or "", d["artist"] or "", d["album"] or "", d["dur"])
        th = d.get("thumb")
        if th is not None:
            img = QImage.fromData(th) if th else QImage()
            if img.isNull():
                self.pix = None
                self.accent = QColor(RED)
                self._set_backdrop(None)
            else:
                self.pix = QPixmap.fromImage(img)
                self.accent = self._accent_from(img)
                self.art_anim = 0.0
                self._set_backdrop(img)
        if d["dur"] > 0:
            self.dur = d["dur"]
        if time.time() > self.opt_until:
            self.playing = d["playing"]
        if not self.dragging and (abs(d["pos"] - self.ppos) > 1.2 or not d["playing"]):
            self.ppos = d["pos"]

    # The 2K Player backdrop: shrink the cover to 10x10 (which averages the colours), then stretch it up to 60x55 so the
    # enlargement is smooth. bg_prev / bg_fade is the cross-fade between two songs.
    def _set_backdrop(self, img):
        self.bg_prev = self.bg_cur
        self.bg_fade = 0.0
        if img is None:
            self.bg_cur = None
            return
        ignore, smooth = Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation
        self.bg_cur = QPixmap.fromImage(img.scaled(10, 10, ignore, smooth).scaled(60, 55, ignore, smooth))

    # Lyrics results for a song that is no longer playing are ignored, the key tells which song they belong to.
    def on_lyrics(self, key, times, texts, status):
        if key == self.key:
            self.lyr_t, self.lyr_s, self.lyr_status = times, texts, status

    # Volume reported by the audio thread. Skipped while vol_lock is active (that is our own change echoing back). A
    # change that came from OUTSIDE Mini-fy must show up twice in a row before it is believed, which filters flicker, and
    # then flashes the dial so the panel feels connected to the system mixer.
    def on_volume(self, vol, muted, avail):
        self.vol_avail = avail
        if not avail or time.time() < self.vol_lock:
            return
        differs = abs(vol - self.vol) > 0.015 or muted != self.muted
        if differs and self.vol_known and not self.vol_drag:
            seen = (round(vol, 2), muted)
            if self._ext != seen:
                self._ext = seen
                return
        self._ext = None
        moved = self.vol_known and differs
        self.vol, self.muted, self.vol_known = vol, muted, True
        if moved:
            self.hud_until = self.t + 1.3
            self.bell = 0.8

    # Peak -> dBFS (-60..0) -> 0..1, so quiet music still moves the equalizer bars.
    def on_level(self, peak):
        self.level_t = clamp((20 * math.log10(peak) + 60) / 60) if peak > 0.001 else 0.0

    # The accent colour from a cover: the average of a 16x16 copy, weighted towards saturated and bright pixels so a grey
    # cover does not give a grey accent, then forced to at least 50% saturation and 80% brightness so it always pops on the
    # dark panel.
    @staticmethod
    def _accent_from(img):
        small = img.scaled(16, 16, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
        r = g = b = wsum = 0.0
        for y in range(16):
            for x in range(16):
                c = small.pixelColor(x, y)
                _, s, v, _ = c.getHsvF()
                wt = (max(s, 0) * v) ** 2 + 0.01
                r += c.red() * wt
                g += c.green() * wt
                b += c.blue() * wt
                wsum += wt
        h, s, v, _ = QColor(int(r / wsum), int(g / wsum), int(b / wsum)).getHsvF()
        return QColor.fromHsvF(max(h, 0), clamp(max(s, 0.5)), clamp(max(v, 0.8)))

    # -_-_-_-_-_-_-_-_-_-_-_-_-_-   Volume dial   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

    # The i-th of n points on the dial ring. It starts at 135 degrees and sweeps 270 degrees clockwise, leaving the gap at
    # the bottom.
    def ring_pt(self, i, n, R):
        a = math.radians(135 + 270 * i / (n - 1))
        return QPointF(self.hud_c.x() + R * math.cos(a), self.hud_c.y() + R * math.sin(a))

    # The dial sits on top of the cover, so "on the dial" is "inside the cover rect".
    def _in_art(self, pt):
        return pt is not None and self.art.contains(pt)

    # Pointer angle around the dial centre -> volume 0..1. The gap at the bottom snaps to whichever end is closer.
    def _dial_value(self, pt):
        a = math.degrees(math.atan2(pt.y() - self.hud_c.y(), pt.x() - self.hud_c.x())) % 360
        if a < 135:
            a += 360
        if a > 405:
            a = 405 if a < 450 else 135
        return (a - 135) / 270.0

    # Show the dial for a moment and lock out the echo from the audio session for 1 second.
    def _flash_dial(self, secs=1.6):
        self.vol_lock = time.time() + 1.0
        self.hud_until = self.t + secs
        self.bell = 1.0

    # Set the volume: rounded to 1%, unmuting when going up, then lock out echoes and show the dial.
    def set_volume(self, v):
        v = round(clamp(v) * 100) / 100.0
        if self.muted and v > self.vol:
            self.muted = False
            self.volume.set_mute(False)
        self.vol = v
        self.volume.set_volume(v)
        self._flash_dial()

    def toggle_mute(self):
        self.muted = not self.muted
        self.volume.set_mute(self.muted)
        self._flash_dial()

    # The mouse wheel anywhere on the panel changes the volume by 5% per notch. wheel_until keeps the hand cursor on for a
    # second after scrolling, so the dial feels interactive.
    def wheelEvent(self, e):
        dy = e.angleDelta().y()
        if not dy:
            return
        self.wheel_until = self.t + 1.0
        self.set_volume(self.vol + (0.05 if dy > 0 else -0.05) * max(1, abs(dy) // 120))
        e.accept()

    # -_-_-_-_-_-_-_-_-_-_-_-_-_-   Tick (every 16 ms)   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

    # Where the sleigh should be on its route (0..1) for the current date. In the last 48 hours it follows the clock
    # continuously, using a formula that gives the same value as the per-day one at midnight, so there is no jump when
    # the clock mode starts.
    def sled_target(self):
        d = self.xmas_days
        if self.clock_mode:
            return clamp((24 - self.xmas_secs / 86400.0) / 24.0)
        return 0.0 if d > 24 else (1.0 if d <= 0 else (24 - d) / 24.0)

    # The main loop. The order matters: move all animation values first and call update() last. k(s) is a frame-rate
    # independent "ease towards the target" factor (bigger s = snappier), so the animations look the same at any frame
    # rate. dt is capped at 50 ms, so a hiccup cannot make things jump. Nothing runs while the panel is hidden.
    def tick(self):
        now = time.perf_counter()
        dt = min(0.05, now - self.last)
        self.last = now
        if not self.isVisible():
            return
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

        # Equalizer: fast attack and slow fall make it behave like a VU meter. With a live audio level every bar follows
        # the real peak but wobbles on its own phase, so the bars do not move as one block. Without it a fake wave is used
        # while playing, and a flat idle line otherwise.
        self.level = ease(self.level, self.level_t, 45 if self.level_t > self.level else 9)
        live = self.volume.supported and self.vol_avail
        for i in range(6):
            if live:
                amp = clamp(self.level * (0.82 + 0.18 * math.sin(self.t * (5 + i * 1.3) + i * 1.9))) if self.level > 0.02 else 0.03
            elif self.playing:
                amp = 0.35 + 0.65 * abs(math.sin(self.t * (2.3 + i * 0.7) + i * 1.9) * math.sin(self.t * 1.1 + i))
            else:
                amp = 0.06
            self.eq[i] = ease(self.eq[i], amp, 30 if live else 10)

        # The dial stays open while the pointer is on it, and also opens by hovering the bell, not only by scrolling.
        if self.hover_name == "vol" or self.vol_drag or (self.hud > 0.5 and self._in_art(self.mouse)):
            self.hud_until = max(self.hud_until, self.t + 0.6)
        self.hud = ease(self.hud, float(self.t < self.hud_until), 14)
        self.bell = max(0.0, self.bell - dt * 1.6)

        # Lyrics scroll: lyr_pos chases the index of the current line, and line_pop is the little bump when a new line
        # becomes current.
        if self.lyr_t:
            idx = bisect.bisect_right(self.lyr_t, self.ppos + 0.25) - 1
            if idx != self.lyr_idx:
                self.lyr_idx = idx
                self.line_pop = 1.0
            self.lyr_pos += (idx - self.lyr_pos) * k(8)
        self.line_pop = max(0.0, self.line_pop - dt * 3.2)

        if self.is_xmas:
            self._tick_xmas(dt, now, k)
        for r in self.ripples:
            r[1] += dt * 1.8
        self.ripples = [r for r in self.ripples if r[1] < 1]
        for r in self.taps:
            r[1] += dt / TAP_SECS
        self.taps = [r for r in self.taps if r[1] < 1]
        self._tick_motion(dt, k, ease)
        if self.land_t is not None:
            self.land_t += dt
            self._step_sparks(self.land_dust, dt, 40)
            if self.land_t >= LAND_SECS:
                self.land_t = None
                self.land_dust = []
        self._update_cursor()
        self.update()

    # The window itself: follow the pointer while dragging, run the spring after a drop, and let the speed fade out when
    # nothing moves. Then the visual side is eased: lift (the card grows a little while held) and tilt and stretch (from
    # the speed). See Painter.paintEvent for how those get applied.
    def _tick_motion(self, dt, k, ease):
        # While the window is moving, draw at the monitor's refresh rate (120 / 144 Hz screens), otherwise 60 fps.
        ms = 16
        if self.moving or self.spring is not None or self.throw is not None:
            ms = max(4, min(16, int(1000 / max(self.screen().refreshRate(), 60.0))))
        if self.timer.interval() != ms:
            self.timer.setInterval(ms)
        if self.moving:
            f = k(38)
            nx = self.pos_f.x() + (self.drag_goal.x() - self.pos_f.x()) * f
            ny = self.pos_f.y() + (self.drag_goal.y() - self.pos_f.y()) * f
            if dt > 0:
                m = k(22)
                self.vel = QPointF(self.vel.x() + ((nx - self.pos_f.x()) / dt - self.vel.x()) * m,
                                   self.vel.y() + ((ny - self.pos_f.y()) / dt - self.vel.y()) * m)
            self.pos_f = QPointF(nx, ny)
            self._place()
        elif self.throw is not None:
            self._step_throw(dt)
        elif self.spring is not None:
            self._step_spring(dt)
        else:
            fade = math.exp(-dt * 12)
            self.vel = QPointF(self.vel.x() * fade, self.vel.y() * fade)

        self.lift = ease(self.lift, 1.0 if self.moving else 0.0, 14)
        # No lean or stretch during the bounce, flipping them on the way back looks like shaking.
        vel = QPointF() if self.bouncing else self.vel
        self.tilt = ease(self.tilt, clamp(vel.x() / 900.0, -1.0, 1.0) * TILT_MAX, 12)
        self.stretch_x = ease(self.stretch_x, clamp(abs(vel.x()) / 3500.0), 10)
        self.stretch_y = ease(self.stretch_y, clamp(abs(vel.y()) / 3500.0), 10)

    # One frame of the snap spring, split into small steps so it stays stable even if a frame took long. Each step pulls
    # the position towards the target (stiffness) and slows it down (damping). There is no edge stop, so the card can
    # overshoot off the screen. The spring ends once the card is basically there and basically still.
    def _step_spring(self, dt):
        tgt, kk, cc = self.spring
        steps = max(1, int(dt / 0.008) + 1)
        h = dt / steps
        px, py, vx, vy = self.pos_f.x(), self.pos_f.y(), self.vel.x(), self.vel.y()
        for _ in range(steps):
            vx += (-kk * (px - tgt.x()) - cc * vx) * h
            vy += (-kk * (py - tgt.y()) - cc * vy) * h
            px += vx * h
            py += vy * h
        dist = math.hypot(px - tgt.x(), py - tgt.y())
        speed = math.hypot(vx, vy)
        if dist < 0.6 and speed < 8:
            px, py, vx, vy = tgt.x(), tgt.y(), 0.0, 0.0
            self.spring = None
        self.pos_f = QPointF(px, py)
        self.vel = QPointF(vx, vy)
        self._place()

    # Touchdown: start the effect and throw particles out from every screen edge the panel is docked against.
    def _land(self):
        self.land_pending = False
        self.land_t = 0.0
        cols = (wh(), wh(), QColor(200, 225, 255)) if self.is_xmas else (wh(), self.accent_cur.lighter(150))
        edges = self.land_edges()
        for edge in edges:
            for _ in range(int(8 + 28 * self.land_power) // len(edges)):
                u, out, side = random.random(), random.uniform(10, 45), random.uniform(-90, 90)
                if edge in ("top", "bottom"):
                    y, d = (0, 1) if edge == "top" else (H, -1)
                    x, y, vx, vy = u * W, y, side, d * out
                else:
                    x, d = (0, 1) if edge == "left" else (W, -1)
                    x, y, vx, vy = x, u * H, d * out, side
                self.land_dust.append([x, y, vx, vy, 0.0, random.uniform(0.35, LAND_SECS),
                                       random.uniform(1.4, 3.2), random.choice(cols)])

    # The screen edges the current dock touches, for example ["bottom", "right"].
    def land_edges(self):
        return [e for e in self.dock.split("-") if e not in ("middle", "center")]

    # Christmas only (skipped on 2K Player to save CPU): the date check, the sleigh flight, the sparkle trail and the
    # snow. Christmas Eve adds the blizzard and Santa's fly-by. The date is checked once a second normally but ten times a
    # second in the last 48 hours, so the clock digits flip right on time.
    def _tick_xmas(self, dt, now, k):
        if now - self._xmas_chk > (0.1 if 0 < self.xmas_days <= 2 else 1.0):
            self._xmas_chk = now
            self.xmas_days = days_to_xmas()
            self.xmas_secs = secs_to_xmas()
        gap = self.sled_target() - self.sled_p
        self.sled_p += gap * k(1.3)
        if self.xmas_days >= 0:
            sx, sy, _ = self.arc_pt(clamp(self.sled_p))
            if random.random() < dt * (10 + 60 * min(1.0, abs(gap) * 8)):
                self.trail.append([sx - 8, sy - 3, random.uniform(-26, -8), random.uniform(-8, 12), 0.0,
                                   random.uniform(0.6, 1.3), random.uniform(1.2, 2.6),
                                   random.choice((GOLD, QColor(255, 255, 255), GOLD, GREEN))])
        self._step_sparks(self.trail, dt, 80)

        # Eve only: sparkle dust falling off Santa's team while it crosses the card. It is drawn BEHIND the UI.
        if self.is_eve:
            fly = self.fly_pt()
            if fly and random.random() < dt * 90:
                fx, fy, _ = fly
                self.sky_trail.append([fx - 26 + random.uniform(-4, 4), fy + random.uniform(-4, 6), random.uniform(-30, -10),
                                       random.uniform(-6, 16), 0.0, random.uniform(0.7, 1.5), random.uniform(1.2, 2.8),
                                       random.choice((GOLD, QColor(255, 255, 255), GOLD, RED, GREEN))])
        self._step_sparks(self.sky_trail, dt, 120)
        if not self.snow_on:
            return

        # Snow. Eve starts light and builds up into the blizzard, three new flakes per frame. Every flake sways, drifts with
        # the wind (gustier on Eve), gets shoved away from the mouse pointer and wraps around the sides.
        goal = self._flake_goal()
        if len(self.flakes) < goal:
            self.flakes += [self._new_flake() for _ in range(min(3, goal - len(self.flakes)))]
        elif len(self.flakes) > goal:
            del self.flakes[goal:]
        wind = math.sin(self.t * 0.3) * 12
        if self.is_eve:
            wind = math.sin(self.t * 0.3) * 20 + math.sin(self.t * 0.9 + 1) * 9
        for f in self.flakes:
            f[1] += f[3] * dt
            f[0] += (math.sin(self.t * f[5] + f[4]) * 14 + wind) * dt * (0.5 + f[2] / 4)
            f[7] += f[8] * dt
            if self.mouse is not None:
                dx, dy = f[0] - self.mouse.x(), f[1] - self.mouse.y()
                d2 = dx * dx + dy * dy
                if d2 < 4900:
                    dist = math.sqrt(d2) + 0.1
                    push = (1 - dist / 70) * 240 * dt
                    f[0] += dx / dist * push
                    f[1] += dy / dist * push * 0.6
            if f[1] > H + 8:
                f[:] = self._new_flake()
            if f[0] < -10:
                f[0] = W + 10
            elif f[0] > W + 10:
                f[0] = -10

    # Sparkle particles are [x, y, vx, vy, age, life, size, colour]: move them, age them, drop the dead ones and keep only
    # the newest `cap`.
    @staticmethod
    def _step_sparks(lst, dt, cap):
        for tr in lst:
            tr[4] += dt
            tr[0] += tr[2] * dt
            tr[1] += tr[3] * dt
            tr[3] += 14 * dt
        lst[:] = [tr for tr in lst if tr[4] < tr[5]][-cap:]

    # Eve only: Santa's team crosses the card every FLY_EVERY seconds. Returns (x, y, angle) while it is on stage and None
    # while it is off. The path climbs from lower-left to upper-right with a small bounce, the angle is the tangent.
    def fly_pt(self):
        ph = self.t % FLY_EVERY
        if ph > FLY_SECS:
            return None
        u = ph / FLY_SECS
        dy = -58 + 81 * math.cos(u * 9)
        dx = W + 160
        return -80 + dx * u, 108 - 58 * u + 9 * math.sin(u * 9), math.degrees(math.atan2(dy, dx))

    # -_-_-_-_-_-_-_-_-_-_-_-_-_-   Mouse input   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

    # Mouse position in CARD coordinates (window minus the margin M). Every hit test uses this.
    def _pt(self, e):
        return QPointF(e.position().x() - M, e.position().y() - M)

    # Which button is under this point, if any. Each button gets 6 px of slack so the small ones are easy to hit.
    def _hit(self, pt):
        if pt is not None:
            for n, (c, r) in self.btns.items():
                if math.hypot(pt.x() - c.x(), pt.y() - c.y()) <= r + 6:
                    return n

    # Generous hit area around the progress bar (16 px up and down) so it is easy to grab.
    def _in_prog(self, pt):
        return (pt is not None and self.prog_y - 16 <= pt.y() <= self.prog_y + 16
                and self.prog_x0 - 10 <= pt.x() <= self.prog_x1 + 10)

    def _prog_value(self, pt):
        return clamp((pt.x() - self.prog_x0) / (self.prog_x1 - self.prog_x0)) * self.dur

    def _on_dial(self, pt):
        return self.hud > 0.5 and self._in_art(pt)

    # "Empty space" is everything that is not a button, the progress bar or the open dial. Clicking it makes a ripple,
    # dragging it moves the whole panel and double-clicking it sends the panel to the opposite top corner.
    def _is_empty(self, pt):
        return not (self._hit(pt) or self._in_prog(pt) or self._on_dial(pt))

    # Cursor: closed hand while the panel is being dragged, pointing hand over buttons, the bar and the open dial (also
    # while seeking / for 1 second after scrolling), arrow everywhere else. It runs every tick, so setCursor is only
    # called when the shape really changes.
    def _update_cursor(self):
        hand = bool(self.hover_name or self.dragging or self._in_prog(self.mouse) or self.vol_drag
                    or self.t < self.wheel_until or self._on_dial(self.mouse))
        if self.moving:
            shape = Qt.CursorShape.ClosedHandCursor
        else:
            shape = Qt.CursorShape.PointingHandCursor if hand else Qt.CursorShape.ArrowCursor
        if shape != self._cursor_shape:
            self._cursor_shape = shape
            self.setCursor(shape)

    # A click on empty space starts one ripple. The list is capped so mashing the mouse cannot pile up hundreds of them.
    def _tap(self, pt):
        self.taps = self.taps[-5:] + [[QPointF(pt), 0.0]]

    # Start dragging the panel. g is the global point where the button went down, so the panel does not jump under the
    # pointer. The ripple of the press is thrown away, a drag should not leave one behind.
    def _begin_drag(self, g):
        self._stop_motion()
        self.pos_f = QPointF(self.pos())
        self.vel = QPointF()
        self.drag_off = QPointF(g.x() - self.pos_f.x(), g.y() - self.pos_f.y())
        self.drag_goal = QPointF(self.pos_f)
        self.moving = True
        self.taps.clear()
        self.land_t = None
        self.land_dust = []

    # While dragging, only the GOAL is set here. tick() eases the window towards it, which is what makes the movement
    # smooth and gives the speed that tilt and throw are measured from. Clamped, so the card cannot leave the screens.
    def _drag_to(self, g):
        x0, y0, x1, y1 = self._limits()
        self.drag_goal = QPointF(clamp(g.x() - self.drag_off.x(), x0, x1), clamp(g.y() - self.drag_off.y(), y0, y1))

    # Let go. The release speed is projected THROW_TIME seconds ahead (capped), the closest dock to THAT point is chosen and
    # the spring takes over with the same speed, so the panel keeps flying in the direction it was thrown, and glides
    # into the dock without bouncing.
    def _end_drag(self):
        self.moving = False
        speed = math.hypot(self.vel.x(), self.vel.y())
        power = clamp((speed - THROW_MIN) / (THROW_FULL - THROW_MIN))
        start, v0 = QPointF(self.pos_f), QPointF(self.vel)
        c = self._card_center()
        tx, ty = self.vel.x() * THROW_TIME, self.vel.y() * THROW_TIME
        mag = math.hypot(tx, ty)
        if mag > THROW_MAX:
            tx, ty = tx / mag * THROW_MAX, ty / mag * THROW_MAX
        proj = QPointF(c.x() + tx, c.y() + ty)
        scr = QApplication.screenAt(QPoint(int(proj.x()), int(proj.y()))) or self._screen_at(c)
        self.set_dock(self.nearest_dock(proj, scr), scr, keep_vel=True)
        self.land_power = power
        if self.spring is not None:
            self._start_throw(start, v0, self.spring[0], speed)

    # Turn a drop into one curve: out to the peak (the dock, or a bit past it on the edges that bounce), then back. An
    # edge the card was released close to does not bounce. The start speed is never pointed away from the peak, so the
    # panel cannot wind up, and never so high that it would overshoot further than the peak.
    def _start_throw(self, start, v0, tgt, speed):
        scr = self._dock_screen()
        full, free = scr.geometry(), scr.availableGeometry()
        gaps = {"left": free.left() - full.left(), "right": full.right() - free.right(),
                "top": free.top() - full.top(), "bottom": full.bottom() - free.bottom()}
        px, py = tgt.x(), tgt.y()
        for edge in self.land_edges():
            flat = edge in ("left", "right")
            away = start.x() - tgt.x() if flat else start.y() - tgt.y()
            if speed > THROW_MIN and abs(away) > HELD_NEAR:
                over = SOFT_PEAK + (DOCK_GAP + gaps[edge] + OFFSCREEN - SOFT_PEAK) * self.land_power
                over = -over if edge in ("left", "top") else over
                px, py = (px + over, py) if flat else (px, py + over)
        secs = clamp(2.2 * math.hypot(px - start.x(), py - start.y()) / max(speed, 1.0), 0.26, 0.46)

        def tangent(v, d):
            return math.copysign(min(abs(v) * secs, 2.5 * abs(d)), d) if v * d > 0 else 0.0
        m = QPointF(tangent(v0.x(), px - start.x()), tangent(v0.y(), py - start.y()))
        self.spring = None
        self.throw = (start, m, QPointF(px, py), QPointF(tgt), secs)
        self.throw_t = 0.0
        self.pos_f = QPointF(start)
        self.land_pending = True

    # One frame of the drop curve: a quintic from the release point (with the release speed) to the peak, then another
    # from the peak back into the dock. Speed AND acceleration match where they join, so the turn has no jolt.
    def _step_throw(self, dt):
        start, m, peak, tgt, secs = self.throw
        self.throw_t += dt
        old = self.pos_f
        # turn: how sharply the return leaves the peak (acceleration as a multiple of the overshoot).
        over, turn = peak - tgt, -8.0
        if self.throw_t < secs:
            u = self.throw_t / secs
            h0 = 1 - 10 * u ** 3 + 15 * u ** 4 - 6 * u ** 5
            h1 = u - 6 * u ** 3 + 8 * u ** 4 - 3 * u ** 5
            h2 = 0.5 * u ** 3 - u ** 4 + 0.5 * u ** 5
            new = start * h0 + m * h1 + peak * (1 - h0) + over * (turn * (secs / BACK_SECS) ** 2 * h2)
        else:
            self.bouncing = True
            u = min(1.0, (self.throw_t - secs) / BACK_SECS)
            h0 = 1 - 10 * u ** 3 + 15 * u ** 4 - 6 * u ** 5
            h2 = 0.5 * u ** 2 - 1.5 * u ** 3 + 1.5 * u ** 4 - 0.5 * u ** 5
            new = tgt + over * (h0 + turn * h2)
            if u >= 1.0 or peak == tgt:
                new = QPointF(tgt)
                self.throw = None
        if dt > 0:
            self.vel = (new - old) / dt
        self.pos_f = new
        if self.land_pending and (math.hypot(new.x() - tgt.x(), new.y() - tgt.y()) < LAND_NEAR or self.bouncing):
            self._land()
        self._place()

    # Hover tracking, the progress / dial drags and, once the pointer moved far enough after a press on empty space, the
    # start of a panel drag.
    def mouseMoveEvent(self, e):
        self.mouse = self._pt(e)
        self.hover_name = self._hit(self.mouse)
        g = e.globalPosition()
        if self.press_g is not None and not self.moving:
            if math.hypot(g.x() - self.press_g.x(), g.y() - self.press_g.y()) > DRAG_SLOP:
                self._begin_drag(self.press_g)
        if self.moving:
            self._drag_to(g)
        if self.dragging:
            self.ppos = self._prog_value(self.mouse)
        if self.vol_drag:
            self.set_volume(self._dial_value(self.mouse))
        self._update_cursor()

    def leaveEvent(self, e):
        self.mouse = self.hover_name = None
        self._update_cursor()

    # Qt delivers the SECOND press of a double-click here. On empty space it sends the panel to the top corner on the
    # opposite side (see go_opposite). On a control it is handled as a normal press instead, otherwise quick repeated
    # clicks on next / prev would get eaten.
    def mouseDoubleClickEvent(self, e):
        pt = self._pt(e)
        if e.button() == Qt.MouseButton.LeftButton and self._is_empty(pt):
            self.press_g = None
            self._tap(pt)
            self.go_opposite()
        else:
            self.mousePressEvent(e)

    # Press order: the open dial first (it covers the cover), then the buttons, then the progress bar, and what is left is
    # empty space. On empty space the ripple starts and the press is remembered (press_g) so mouseMoveEvent can turn it
    # into a drag.
    def mousePressEvent(self, e):
        if e.button() != Qt.MouseButton.LeftButton:
            return
        pt = self._pt(e)
        n = self._hit(pt)
        if self._on_dial(pt):
            if math.hypot(pt.x() - self.hud_c.x(), pt.y() - self.hud_c.y()) < 15:
                self.toggle_mute()
            else:
                self.vol_drag = True
                self.set_volume(self._dial_value(pt))
        elif n:
            self.pressed = n
            self.ripples.append([QPointF(self.btns[n][0]), 0.0])
        elif self._in_prog(pt):
            if self.dur > 0:
                self.dragging = True
                self.ppos = self._prog_value(pt)
        else:
            self._tap(pt)
            self.press_g = QPointF(e.globalPosition())

    # Buttons fire on RELEASE, and only if the pointer is still on the same button, so pressing a button and sliding away
    # cancels it. Releasing after a panel drag hands over to _end_drag instead.
    def mouseReleaseEvent(self, e):
        if e.button() != Qt.MouseButton.LeftButton:
            return
        self.press_g = None
        if self.moving:
            self._end_drag()
            return
        pt = self._pt(e)
        if self.vol_drag:
            self.vol_drag = False
            return
        if self.dragging:
            self.dragging = False
            self.bridge.cmd("seek", self._prog_value(pt))
        n, self.pressed = self.pressed, None
        if n and n == self._hit(pt):
            if n == "play":
                self.playing = not self.playing
                self.opt_until = time.time() + 1.0
                self.bridge.cmd("toggle")
            elif n in ("next", "prev"):
                self.bridge.cmd(n)
            elif n == "vol":
                self.toggle_mute()
            elif n == "side":
                self.flip_side()

    # popup() and not exec(): exec() blocks, and the menu would end up underneath the always-on-top panel.
    def contextMenuEvent(self, e):
        self.menu.popup(e.globalPos())
        set_topmost(self.menu)
