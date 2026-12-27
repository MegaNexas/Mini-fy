"""The menu (three-dot button, right-click and tray icon), its look, and the settings it changes. Mixed into Overlay."""
from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QAction, QActionGroup, QIcon
from PySide6.QtWidgets import (QApplication, QHBoxLayout, QLabel, QMenu, QPushButton, QSlider, QSystemTrayIcon, QToolTip,
                             QWidget, QWidgetAction)

from . import lyrics
from .config import APP_NAME, LOGO, save_cfg
from .gfx import M, RED, font
from .hotkeys import KEYS
from .newyear import HEAVY_SECS, NY_VIOLET, secs_to_ny
from .winutil import autostart_set, open_spotify, set_topmost

DESIGN_NAMES = {"regular": "2K Player Design", "christmas": "Christmas Holiday Design",
                "newyear": "New Year's 2027 Design"}
SIZES = (("Small", 0.85), ("Normal", 1.0), ("Large", 1.2))

# One flat dark style for every design. Only the highlight colour (ACCENT) follows the panel.
STYLE = """
QWidget { font-family: "FAMILY"; }
QToolTip { background: #24222e; color: #ecebf2; border: 1px solid #35333f; padding: 4px 6px; }
QLabel#head { color: HEAD; }
QMenu { background: #17161f; color: #ecebf2; border: 1px solid #35333f; border-radius: 12px; padding: 6px; }
QMenu::item { padding: 4px 18px 4px 26px; border-radius: 6px; }
QMenu::item:selected { background: #2a2835; }
QMenu::item:disabled { color: #6f6d7a; }
QMenu::separator { height: 1px; background: #2f2d39; margin: 5px 8px; }
QMenu::indicator { width: 8px; height: 8px; left: 10px; border-radius: 4px; }
QMenu::indicator:checked { background: ACCENT; }
QLabel { color: #9f9cad; background: transparent; }
QPushButton { background: #24222e; color: #ecebf2; border: none; border-radius: 6px; padding: 3px 9px; }
QPushButton:hover { background: #33303f; }
QPushButton:checked { background: ACCENT; color: #ffffff; }
QSlider::groove:horizontal { height: 4px; background: #33303f; border-radius: 2px; }
QSlider::sub-page:horizontal { background: ACCENT; border-radius: 2px; }
QSlider::handle:horizontal { width: 12px; margin: -4px 0; border-radius: 6px; background: #ffffff; }
"""


# Everything behind the three dots. Small button, big ambitions.
class MenuMixin:
    # -_-_-_-_-_-_-_-_-_-_-_-_-_-   Menu and tray   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

    # ONE menu serves both the right-click and the tray icon. It needs WindowStaysOnTopHint plus a set_topmost() right after
    # it opens, otherwise it shows up BEHIND the always-on-top panel. When it closes, the panel is re-raised a moment
    # later. The rows with buttons or a slider are real widgets inside the menu, so using them does not close it.
    # Layout, for future me: Design, Panel, Behaviour, then the "do something now" buttons at the bottom.
    # Qt menus are moody. These flags are the therapy.
    def _build_menu(self):
        self.menu = m = QMenu()
        self._dress(m)
        m.aboutToShow.connect(self._refresh_menu)
        m.aboutToHide.connect(lambda: QTimer.singleShot(80, self.keep_on_top))
        # Tooltips love to sneak back to the system font. Nope.
        QToolTip.setFont(font(13, 400))

        def check(label, on, slot, tip=None, menu=m):
            act = QAction(label, menu, checkable=True)
            act.setChecked(on)
            act.toggled.connect(slot)
            if tip:
                act.setToolTip(tip)
            menu.addAction(act)
            return act

        self._heading("Design")
        group = QActionGroup(m)
        self.design_acts = {}
        for key, label in DESIGN_NAMES.items():
            act = QAction(label, m, checkable=True)
            act.setChecked(key == self.design)
            act.triggered.connect(lambda _=False, k=key: self.set_design(k))
            group.addAction(act)
            m.addAction(act)
            self.design_acts[key] = act
        # The holiday effect belongs with the designs. From midnight on, "Fireworks" splits into two (see _sync_effect).
        self.snow_act = check("Snow", self.snow_on, self.set_snow)
        self.fw_acts = {}
        for mode, label in (("show", "Fireworks show"), ("lite", "Fireworks lite")):
            act = QAction(label, m, checkable=True)
            act.triggered.connect(lambda on, k=mode: self.set_fireworks_mode(k, on))
            m.addAction(act)
            self.fw_acts[mode] = act
        m.addSeparator()

        self._heading("Panel")
        sizes = self._row("Size", [self._button(name, lambda _=False, s=s: self.set_scale(s)) for name, s in SIZES])
        self.size_btns = dict(zip((s for _, s in SIZES), sizes))
        for button in sizes:
            button.setCheckable(True)

        # Never below 40%, a fully see-through panel could not be found again
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(40, 100)
        slider.setValue(self.opacity)
        percent = QLabel(f"{self.opacity}%")
        percent.setFixedWidth(36)
        percent.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        slider.valueChanged.connect(lambda v: (percent.setText(f"{v}%"), self.set_opacity(v)))
        slider.sliderReleased.connect(lambda: save_cfg(opacity=self.opacity))
        self._row("Opacity", [slider, percent])

        self.offset_label = QLabel()
        self.offset_label.setFixedWidth(44)
        self.offset_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._row("Lyrics", [self._button("Later", lambda: self.nudge_lyrics(-0.5)), self.offset_label,
                             self._button("Sooner", lambda: self.nudge_lyrics(0.5))])
        # Every version found for this song. Filled in by _sync_lyrics, because it changes with the music.
        self.lyrics_menu = QMenu(m)
        self._dress(self.lyrics_menu)
        m.addMenu(self.lyrics_menu)
        self.lyrics_menu.aboutToShow.connect(self._sync_lyrics)
        # The same list again, opened by clicking the lyrics on the panel itself
        self.lyric_popup = QMenu(m)
        self._dress(self.lyric_popup)
        self.lyric_popup.aboutToHide.connect(lambda: QTimer.singleShot(80, self.keep_on_top))
        self.roman_act = check("Sing-along letters (Romaji, Pinyin...)", self.romanize_on, self.set_romanize,
                               "Japanese, Korean, Chinese and Cyrillic lyrics in Latin letters. Converted on your PC, may not be exact.")
        self.extras_act = m.addAction("", self.download_extras)
        self._row("Move", [self._button("Left", lambda: self.set_dock("top-left")),
                           self._button("Right", lambda: self.set_dock("top-right"))])
        check("Lock position", self.locked, self.set_locked, "No dragging or double-click jumps.")
        m.addSeparator()

        self._heading("Behaviour")
        # Hotkeys get their own little side room, so four key combos do not crowd the main menu.
        self.keys_menu = sub = QMenu(m)
        self._dress(sub)
        m.addMenu(sub)
        check("Enable global hotkeys", self.hotkeys_on, self.set_hotkeys, menu=sub)
        sub.addSeparator()
        self.key_acts = {}
        for action, label, key in KEYS:
            self.key_acts[action] = act = sub.addAction("")
            act.setEnabled(False)
        check("Hide during fullscreen", self.hide_fullscreen, self.set_hide_fullscreen,
              "Tucks the panel away while a video, game or app fills its screen.")
        check("Open Mini-fy when Spotify starts", self.auto_open, self.set_auto_open,
              "The panel slides in when Spotify starts and out when it closes. Keeps Mini-fy running in the tray from login.")
        check(f"Start {APP_NAME} with Windows", self.autostart, self.set_autostart,
              "Starts Mini-fy when you log in to Windows.")
        # Sleep timer, for "one more song" people who doze off and let the playlist party alone until sunrise.
        self.sleep_menu = nap = QMenu(m)
        self._dress(nap)
        m.addMenu(nap)
        naps = QActionGroup(nap)
        self.sleep_acts = {}
        for minutes in (0, 15, 30, 60, 90):
            act = QAction(f"{minutes} minutes" if minutes else "Off", nap, checkable=True)
            act.triggered.connect(lambda _=False, v=minutes: self.set_sleep(v))
            naps.addAction(act)
            nap.addAction(act)
            self.sleep_acts[minutes] = act
        m.addSeparator()
        m.addAction("Open Spotify", open_spotify)
        m.addAction("Hide / show", self.toggle_visible)
        m.addAction("Quit", QApplication.quit)
        self._refresh_menu()

        self.tray = QSystemTrayIcon(QIcon(LOGO), self)
        self.tray.setToolTip(APP_NAME)
        self.tray.setContextMenu(m)
        self.tray.activated.connect(self.on_tray)
        self.tray.show()

    # Every menu's outfit: our font, round corners, and permission to sit above the panel.
    def _dress(self, menu):
        menu.setFont(font(14, 400))
        menu.setToolTipsVisible(True)
        flags = Qt.WindowType
        menu.setWindowFlags(menu.windowFlags() | flags.WindowStaysOnTopHint | flags.FramelessWindowHint |
                            flags.NoDropShadowWindowHint)
        menu.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        menu.aboutToShow.connect(lambda: QTimer.singleShot(0, lambda: set_topmost(menu)))

    # A section title. Just a label dressed as an action, so no clicking.
    def _heading(self, text, menu=None):
        menu = self.menu if menu is None else menu
        label = QLabel(text)
        label.setObjectName("head")
        label.setFont(font(13, 600, 0.6))
        label.setContentsMargins(12, 3, 8, 1)
        action = QWidgetAction(menu)
        action.setDefaultWidget(label)
        action.setEnabled(False)
        menu.addAction(action)

    # A flat button for the widget rows.
    def _button(self, text, slot):
        button = QPushButton(text)
        button.setFont(font(13, 400))
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.clicked.connect(slot)
        return button

    # One "name ... controls" row. Every row has the same two columns, so nothing zigzags. Returns the controls.
    def _row(self, name, controls):
        box = QWidget()
        row = QHBoxLayout(box)
        row.setContentsMargins(26, 2, 8, 2)
        row.setSpacing(8)
        label = QLabel(name)
        label.setFont(font(14, 400))
        label.setFixedWidth(52)
        row.addWidget(label)
        row.addStretch()
        column = QWidget()
        column.setFixedWidth(176)
        inner = QHBoxLayout(column)
        inner.setContentsMargins(0, 0, 0, 0)
        inner.setSpacing(4)
        for control in controls:
            stretchy = isinstance(control, (QPushButton, QSlider))
            inner.addWidget(control, 1 if stretchy else 0)
        row.addWidget(column)
        action = QWidgetAction(self.menu)
        action.setDefaultWidget(box)
        self.menu.addAction(action)
        return controls

    # Everything that can change while the menu is closed. The clock may have passed midnight since the last time.
    def _refresh_menu(self):
        accent = RED if self.is_xmas else NY_VIOLET if self.is_ny else self.accent_cur.darker(135)
        style = STYLE.replace("ACCENT", accent.name()).replace("HEAD", accent.lighter(140).name())
        self.menu.setStyleSheet(style.replace("FAMILY", font(14).family()))
        self._sync_hotkeys()
        self._sync_sleep()
        for scale, button in self.size_btns.items():
            button.setChecked(scale == self.scale)
        self.offset_label.setText(f"{self.lyr_offset:+.1f}s" if self.lyr_offset else "0s")
        self._sync_effect()
        self._sync_lyrics()

    # Open the menu under the three-dot button, lined up with the right edge of the button.
    def show_menu(self):
        c, r = self.btns["menu"]
        corner = self.mapToGlobal(QPoint(round((M + c.x() + r) * self.scale), round((M + c.y() + r + 4) * self.scale)))
        self.menu.popup(corner - QPoint(self.menu.sizeHint().width(), 0))
        set_topmost(self.menu)

    # Small, Normal or Large. Saved straight away, then the panel tries on its new size.
    def set_scale(self, scale):
        self.scale = scale
        save_cfg(scale=scale)
        self._apply_size()
        self._refresh_menu()

    # How ghostly the panel is, in percent. Saving waits until you let go of the slider.
    def set_opacity(self, percent):
        self.opacity = percent
        self.setWindowOpacity(percent / 100)

    # Shift the lyrics of the current song, 0.5 s per click, up to 5 s either way. A new song starts at 0 again.
    def nudge_lyrics(self, step):
        self.lyr_offset = max(-5.0, min(5.0, self.lyr_offset + step))
        self._refresh_menu()

    # Refresh the lyric bits of the main menu: the download entry (hidden once the dictionaries have moved in) and the
    # version list.
    def _sync_lyrics(self):
        shown = self.lyr_shown
        self.extras_act.setVisible(self.extras_state != "ready")
        self.extras_act.setEnabled(self.extras_state != "busy")
        self.extras_act.setText({"busy": "Downloading dictionaries…", "failed": "Dictionary download failed, try again"}
                                .get(self.extras_state, "Download Japanese && Chinese dictionaries (about 50 MB)"))
        self.lyrics_menu.setEnabled(bool(shown))
        title = "none" if not shown else "LRCLIB" + ("" if shown["synced"] else " (timing estimated)")
        self.lyrics_menu.setTitle(f"Lyrics version: {title}")
        self._fill_lyrics(self.lyrics_menu)

    # Both lyric lists: the LRCLIB uploads first, then the conversion made on this PC.
    def _fill_lyrics(self, menu):
        menu.clear()

        def entry(text, vid=None, slot=None):
            # "&" would turn into a keyboard shortcut
            act = QAction(text.replace("&", "&&"), menu, checkable=bool(vid), enabled=bool(vid or slot))
            if vid:
                act.setChecked(vid == self.lyr_shown["id"])
                act.triggered.connect(lambda _=False: self.pick_lyrics(vid))
            elif slot:
                act.triggered.connect(lambda _=False: slot())
            menu.addAction(act)

        if not self.lyr_versions:
            entry("Finding lyrics…" if self.lyr_status == "loading" else "No lyrics found for this song")
            return
        self._heading("From LRCLIB", menu)
        for v in self.lyr_versions:
            entry(lyrics.menu_label(v), v["id"])
        # convert the upload on screen if it needs it, otherwise the first one that does
        shown = self.lyr_shown["id"].removesuffix(":roman")
        foreign = [v for v in self.lyr_versions if v["script"] in lyrics.ROMAN_NAMES]
        base = next((v for v in foreign if v["id"] == shown), foreign[0] if foreign else None)
        if not base:
            return
        menu.addSeparator()
        self._heading("Converted on this PC", menu)
        name = lyrics.ROMAN_NAMES[base["script"]]
        if base["script"] in ("ko", "cyr") or self.extras_state == "ready":
            entry(f"{name} (may not be exact)", base["id"] + ":roman")
        elif self.extras_state == "busy":
            entry("Downloading dictionaries…")
        else:
            retry = " (failed, try again)" if self.extras_state == "failed" else " (about 50 MB)"
            entry(f"Download dictionaries for {name}{retry}", slot=self.download_extras)

    # Clicking the lyrics on the panel
    def show_lyric_popup(self, pos):
        self._refresh_menu()
        self._fill_lyrics(self.lyric_popup)
        self.lyric_popup.popup(pos)
        set_topmost(self.lyric_popup)

    # Start the dictionary download. One at a time, impatient double-clicks get politely ignored.
    def download_extras(self):
        if self.extras_state in ("busy", "ready"):
            return
        self.extras_state = "busy"
        self.bridge.install_extras()
        self._sync_lyrics()

    # The download is back. Redraw the lyrics and tell the tray, good news or bad.
    def on_extras(self, ok):
        self.extras_state = "ready" if ok else "failed"
        self.show_lyrics()
        self._sync_lyrics()
        self.tray.showMessage(APP_NAME, "Dictionaries are ready." if ok else
                              "The download failed. Details are in .minify_error.log")

    # Picking a version by hand, shown exactly as picked
    def pick_lyrics(self, vid):
        self.lyr_pick = vid
        self.show_lyrics()
        self._refresh_menu()

    # The switch is the automatic choice, so flipping it drops any hand pick
    def set_romanize(self, on):
        self.romanize_on = on
        save_cfg(romanize=on)
        self.lyr_pick = None
        self.show_lyrics()
        self._refresh_menu()

    # Nail the panel to its spot. Cats, elbows and stray drags are no longer a threat.
    def set_locked(self, on):
        self.locked = on
        save_cfg(locked=on)

    # One menu tick serves both holiday designs: "Snow" for Christmas, "Fireworks" for New Year
    def _sync_effect(self):
        a = self.snow_act
        a.blockSignals(True)
        a.setText("Fireworks" if self.is_ny else "Snow")
        a.setChecked(self.fireworks_on if self.is_ny else self.snow_on)
        a.setEnabled(self.is_festive)
        a.blockSignals(False)

        since = -secs_to_ny()
        after = self.is_ny and since >= 0
        # the first hour is always the main event
        forced = after and since < HEAVY_SECS
        a.setVisible(not after)
        for mode, act in self.fw_acts.items():
            act.setVisible(after)
            act.setEnabled(not forced)
            act.setChecked(mode == "show" if forced else self.fireworks_on and mode == self.fireworks_mode)

    # Show and lite are exclusive. Unticking the active one turns the fireworks off.
    def set_fireworks_mode(self, mode, on):
        self.fireworks_on = on
        if on:
            self.fireworks_mode = mode
        self.ny_next = 0.0
        save_cfg(fireworks=on, fireworks_mode=self.fireworks_mode)
        self._sync_effect()

    # One tick, two jobs: it drives fireworks on New Year and snow on Christmas.
    def set_snow(self, on):
        if self.is_ny:
            self.fireworks_on = on
            save_cfg(fireworks=on)
            return
        self.snow_on = on
        save_cfg(snow=on)

    # The submenu title says on / off at a glance, and owns up when another app already took a combo.
    def _sync_hotkeys(self):
        self.keys_menu.setTitle(f"Global hotkeys: {'on' if self.hotkeys_on else 'off'}")
        for action, label, key in KEYS:
            note = "taken by another app" if action in self.hotkeys.taken else f"Ctrl+Alt+{key}"
            self.key_acts[action].setText(f"{label}\t{note}")

    # Hand out the keys or take them back, and update the menu to match.
    def set_hotkeys(self, on):
        self.hotkeys_on = on
        save_cfg(hotkeys=on)
        self.hotkeys.enable(on)
        self._sync_hotkeys()

    # Switching it off while the panel is in hiding brings it right back, nobody gets left behind.
    def set_hide_fullscreen(self, on):
        self.hide_fullscreen = on
        save_cfg(hide_fullscreen=on)
        if on:
            self.fs_timer.start()
            return
        self.fs_timer.stop()
        self.fs_window = None
        if self.fs_hidden:
            self.fs_hidden = False
            self.open_panel()

    # The title counts down, rounded up, so it never claims "0 min left" while the music is still going.
    def _sync_sleep(self):
        left = min(self.sleep_minutes, -(-self.sleep_timer.remainingTime() // 60000)) if self.sleep_timer.isActive() else 0
        self.sleep_menu.setTitle(f"Sleep timer: {f'{left} min left' if left else 'off'}")
        self.sleep_acts[self.sleep_minutes].setChecked(True)

    # Picking a new time restarts the countdown, "Off" cancels it.
    def set_sleep(self, minutes):
        self.sleep_minutes = minutes
        self.sleep_timer.stop()
        if minutes:
            self.sleep_timer.start(minutes * 60000)
        self._sync_sleep()

    # Lights out. A real "pause", not a toggle, otherwise a paused Spotify would burst into song at 2 a.m.
    def fall_asleep(self):
        self.bridge.cmd("pause")
        self.set_sleep(0)

    # Both startup ticks are independent settings, and the Windows startup entry is derived from them. Mini-fy has to be
    # running at login for EITHER of them to do anything: "Start with Windows" needs it to start, and "Open Mini-fy when
    # Spotify starts" needs it to be there to notice Spotify. So the entry exists when at least one tick is on.
    def _sync_startup(self):
        autostart_set(self.autostart or self.auto_open)

    # The "Start with Windows" tick. The startup entry itself is sorted out by _sync_startup.
    def set_autostart(self, on):
        self.autostart = on
        save_cfg(autostart=on)
        self._sync_startup()

    # Takes effect immediately. Turning it ON while Spotify is already running shows the panel right away. Turning it OFF
    # while the panel is hidden (it was waiting for Spotify) shows it too, otherwise it would stay invisible with nothing
    # left that could ever open it except the tray icon.
    # Otherwise the panel ends up in witness protection.
    def set_auto_open(self, on):
        self.auto_open = on
        save_cfg(auto_open=on)
        self._sync_startup()
        if not self.opened and (self.spotify_up if on else True):
            self.open_panel()
