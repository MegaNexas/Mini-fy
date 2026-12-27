"""The optional Japanese and Chinese dictionaries: are they here, and fetching them later. No Qt in here.
Korean and Cyrillic are converted by plain code in lyrics.py and need no download."""
import importlib
import importlib.util
import os
import subprocess
import sys

from .config import BASE_DIR, LOG

# The shopping list, and the module names that prove the shopping got done.
REQUIREMENTS = os.path.join(BASE_DIR, "requirements-romaji.txt")
MODULES = ("fugashi", "unidic_lite", "jaconv", "pypinyin")


# All of them or nothing. Half a dictionary is just a very confident guess.
def installed():
    return all(importlib.util.find_spec(m) is not None for m in MODULES)


# pip into the environment Mini-fy is running from. Blocking, so call it from a thread. True when it worked.
def install():
    # pythonw has nowhere to print to, python.exe next to it does the job without opening a window
    exe = os.path.join(os.path.dirname(sys.executable), "python.exe")
    exe = exe if os.path.exists(exe) else sys.executable
    try:
        with open(LOG, "a", encoding="utf-8") as log:
            done = subprocess.run([exe, "-m", "pip", "install", "-r", REQUIREMENTS], stdout=log, stderr=log,
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), timeout=900)
    except Exception:
        return False
    importlib.invalidate_caches()
    return done.returncode == 0 and installed()
