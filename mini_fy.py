"""
Mini-fy - always-on-top mini player for Spotify on Windows 10/11.

* Reads the Spotify desktop app through Windows' media session (SMTC): no API keys, no login
* Synced lyrics come from LRCLIB (free, no key)
* Stays on top of apps and the desktop, and keeps working while Spotify is minimized
* Drag the panel anywhere and let go: it snaps to the closest side or corner of the screen
* Double-click an empty spot to jump to the opposite top corner (top-left <-> top-right), click the three dots for the menu
* Click an empty spot for a ripple
* Right-click the panel or the tray icon for more options (design, size, opacity, startup, quit)
* Hold the right button on the panel to hide it, click the tray icon to show it again

Run:  pythonw mini_fy.py        (add --left or --right to force a top corner)
Preview the New Year countdown any time of year:  mini_fy.py --date=2026-12-31T23:59:40   (fake clock, it keeps ticking)
Developed by MegaNexas - updates on Twitter/X (@MegaNexas_)
"""
import faulthandler
import sys
import traceback
from datetime import datetime

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from minify.bridges import MediaBridge, VolumeBridge
from minify.config import LOG, LOGO
from minify.gfx import font, load_fonts, set_fake_now
from minify.overlay import Overlay
from minify.winutil import single_instance


# pythonw has no console, so a crash would vanish without a trace. Everything goes to ~/.minify_error.log instead:
# faulthandler catches the hard crashes inside Qt and the excepthook catches the normal Python exceptions. The hook still
# forwards to the default one when a real stderr exists (the "debug" launcher mode).
def install_crash_log():
    log = open(LOG, "a", buffering=1, encoding="utf-8")
    faulthandler.enable(log)

    # The last words of a dying program, timestamped and filed.
    def hook(kind, value, tb):
        log.write(f"\n--- {datetime.now():%Y-%m-%d %H:%M:%S} ---\n" + "".join(traceback.format_exception(kind, value, tb)))
        if sys.__stderr__:
            sys.__excepthook__(kind, value, tb)
    sys.excepthook = hook


# --date=YYYY-MM-DD or --date=YYYY-MM-DDTHH:MM:SS makes the holiday scenes read a fake "now", so the New Year countdown
# and fireworks can be checked in July. It has to run before the panel exists, because the panel reads the date while it
# is being built. A .bat file splits "--date=<value>" at the "=" when it passes the argument on in debug mode, so
# "--date <value>" is accepted too. A typo just means the real clock is used. Time travel on a budget.
def apply_fake_clock():
    args = sys.argv[1:]
    for i, a in enumerate(args):
        val = a[7:] if a.startswith("--date=") else (args[i + 1] if a == "--date" and i + 1 < len(args) else None)
        if val:
            try:
                set_fake_now(datetime.fromisoformat(val))
            except ValueError:
                pass


# Startup order matters: crash log first, then the single-instance check, then Qt, then the fonts (they need the app),
# then the fake clock (it has to exist before the Overlay reads the date), and last the two background bridges plus the
# panel. setQuitOnLastWindowClosed(False) is what keeps the app alive in the tray while the panel is hidden.
# Order matters. Shuffle it and nothing works, nice and quietly.
def main():
    install_crash_log()
    if not single_instance():
        return
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(QIcon(LOGO))
    load_fonts()
    app.setFont(font(14, 400))
    app.setFont(font(15, 400), "QMenu")
    apply_fake_clock()
    side = "left" if "--left" in sys.argv else ("right" if "--right" in sys.argv else None)
    bridge, volume = MediaBridge(), VolumeBridge()
    panel = Overlay(bridge, volume, side)
    bridge.start()
    volume.start()
    panel.start()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
