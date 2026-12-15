"""App constants, paths and the saved settings (~/.minify.json)."""
import json
import os

APP_NAME = "Mini-fy"
VERSION = "1.0.02"

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # project root
ENTRY = os.path.join(BASE_DIR, "mini_fy.py")
FONT_DIR = os.path.join(BASE_DIR, "fonts")
LOGO = os.path.join(BASE_DIR, "assets", "logo.png")

# settings + crash log live in the user's home folder, so updating the app never wipes them
HOME = os.path.expanduser("~")
CONFIG = os.path.join(HOME, ".minify.json")
LOG = os.path.join(HOME, ".minify_error.log")

DEFAULTS = {"side": "right", "snow": True, "auto_open": True, "design": "christmas"}


def load_cfg():
    try:
        with open(CONFIG) as f:
            return {**DEFAULTS, **json.load(f)}
    except Exception:
        return dict(DEFAULTS)


def save_cfg(**values):
    try:
        with open(CONFIG, "w") as f:
            json.dump({**load_cfg(), **values}, f)
    except Exception:
        pass   # failing silently is fine, it only costs a remembered setting
