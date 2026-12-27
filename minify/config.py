"""App constants, file paths and the saved settings (~/.minify.json)."""
import json
import os

# -_-_-_-_-_-_-_-_-_-_-_-_-_-   Identity   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

# The version is also sent to LRCLIB as the User-Agent, so bump it here and nowhere else.
APP_NAME = "Mini-fy"
VERSION = "1.2.00"

# -_-_-_-_-_-_-_-_-_-_-_-_-_-   Paths   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

# Everything inside the project folder is found relative to this file, so the folder can be moved or renamed freely.
# ENTRY is what the Windows startup entry launches.
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENTRY = os.path.join(BASE_DIR, "mini_fy.py")
FONT_DIR = os.path.join(BASE_DIR, "fonts")
LOGO = os.path.join(BASE_DIR, "assets", "logo.png")

# Settings and the crash log live in the user's home folder, not in the project folder, so replacing the project with a
# newer version never wipes them.
HOME = os.path.expanduser("~")
CONFIG = os.path.join(HOME, ".minify.json")
LOG = os.path.join(HOME, ".minify_error.log")

# -_-_-_-_-_-_-_-_-_-_-_-_-_-   Saved settings   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

# Every setting with its default. A key missing from the user's file simply falls back to the value here, which is what
# lets old settings files keep working after an update.
#   side / dock / screen: where the panel lives. "dock" is one of the 8 snap spots, "side" is the legacy left/right value
#                         and "screen" is the monitor name the dock belongs to (None = primary monitor).
#   autostart: the "Start Mini-fy with Windows" tick. None means "never saved", then the overlay reads the real Windows
#              startup entry once so people updating from 1.0.x keep their choice.
#   hotkeys / hide_fullscreen: both start OFF. Opt-in only, no surprise key stealing and no vanishing acts.
#   romanize: the sing-along switch. Off until you ask, so nobody's kanji gets rearranged behind their back.
DEFAULTS = {"side": "right", "dock": None, "screen": None, "snow": True, "fireworks": True, "fireworks_mode": "show", "auto_open": True, "autostart": None,
            "design": "newyear", "scale": 1.0, "opacity": 100, "locked": False,
            "hotkeys": False, "hide_fullscreen": False,
            "romanize": False}


# Read the settings file and lay it over the defaults. A missing or broken file is not an error, it just means defaults.
# Someone will hand-edit this JSON. Probably me.
def load_cfg():
    try:
        with open(CONFIG) as f:
            return {**DEFAULTS, **json.load(f)}
    except Exception:
        return dict(DEFAULTS)


# Merge the given values into the saved file. Failing silently is fine here, the worst case is one forgotten setting.
def save_cfg(**values):
    try:
        with open(CONFIG, "w") as f:
            json.dump({**load_cfg(), **values}, f)
    except Exception:
        pass
