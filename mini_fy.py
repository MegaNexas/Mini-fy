"""
Mini-fy - always-on-top mini player for Spotify on Windows 10/11.

* Reads the Spotify desktop app through Windows' media session (SMTC): no API keys, no login
* Synced lyrics come from LRCLIB (free, no key)
* Stays on top of apps and the desktop, and keeps working while Spotify is minimized
* Click the arrow at the top-right of the panel (or double-click an empty spot) to flip it to the other side
* Click an empty spot for a ripple, hold the left mouse button on one to open the Spotify app
* Right-click the panel or use the tray icon for more options (design, side, snow, startup, quit)

Run:  pythonw mini_fy.py        (add --left or --right to force a side)
Preview the Christmas scenes any time of year:  mini_fy.py --date=2026-12-24T18:30:00   (fake clock, it keeps ticking)
Developed by MegaNexas - updates on Twitter/X (@MegaNexas_)
"""
import faulthandler
import sys
import traceback
from datetime import datetime

from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication

from minify.bridges import MediaBridge, VolumeBridge
from minify.config import LOG, LOGO
from minify.gfx import font, load_fonts, set_fake_now
from minify.overlay import Overlay
from minify.winutil import single_instance


def install_crash_log():
    """pythonw has no console, so crashes would vanish. Everything goes to ~/.minify_error.log instead."""
    log = open(LOG, "a", buffering=1, encoding="utf-8")
    faulthandler.enable(log)                                # also catches hard crashes inside Qt

    def hook(kind, value, tb):
        log.write(f"\n--- {datetime.now():%Y-%m-%d %H:%M:%S} ---\n" + "".join(traceback.format_exception(kind, value, tb)))
        if sys.__stderr__: sys.__excepthook__(kind, value, tb)
    sys.excepthook = hook


def apply_fake_clock():
    """--date=YYYY-MM-DD or --date=YYYY-MM-DDTHH:MM:SS: the Christmas scenes read this fake 'now' instead of the real one,
    so the countdown clock (Dec 23-24) and the Christmas Eve scene (Dec 24) can be checked in July. Must run before the panel exists."""
    args = sys.argv[1:]
    for i, a in enumerate(args):
        # also accept "--date <value>": a .bat file splits "--date=<value>" at the '=' when it passes it on in debug mode
        val = a[7:] if a.startswith("--date=") else (args[i + 1] if a == "--date" and i + 1 < len(args) else None)
        if val:
            try: set_fake_now(datetime.fromisoformat(val))
            except ValueError: pass                         # typo in the date = just use the real clock


def main():
    install_crash_log()
    if not single_instance():
        return
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)                    # the tray icon keeps the app alive when the panel is hidden
    app.setWindowIcon(QIcon(LOGO))
    load_fonts()
    app.setFont(font(14, 400)); app.setFont(font(15, 400), "QMenu")
    apply_fake_clock()
    side = "left" if "--left" in sys.argv else ("right" if "--right" in sys.argv else None)
    bridge, volume = MediaBridge(), VolumeBridge()
    panel = Overlay(bridge, volume, side)
    bridge.start(); volume.start(); panel.start()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
