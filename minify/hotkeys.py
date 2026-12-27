"""Global hotkeys, so the music obeys even while another app has the keyboard. Windows only, a polite no-op elsewhere."""
import ctypes
from ctypes import wintypes

from PySide6.QtCore import QAbstractNativeEventFilter
from PySide6.QtWidgets import QApplication

from .winutil import WIN

# -_-_-_-_-_-_-_-_-_-_-_-_-_-   The keys   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

# (action, menu name, key). All of them are Ctrl+Alt+something. Letters on purpose: Ctrl+Alt+arrows flips the whole
# screen sideways on some laptops, and nobody wants to skip a song and then read their monitor with a tilted head.
KEYS = (("play", "Play / pause", "P"), ("next", "Next", "N"), ("prev", "Previous", "B"), ("show", "Show / hide", "H"))
MODS = 0x0001 | 0x0002 | 0x4000
WM_HOTKEY = 0x0312


# Note: Windows posts WM_HOTKEY to the thread that registered the key, so we eavesdrop on Qt's native events.
# MODS is Alt + Ctrl + "no auto-repeat", otherwise leaning on Next would skip the whole playlist.
class Hotkeys(QAbstractNativeEventFilter):
    # Remember what each key should do and start listening in on Windows' mail.
    def __init__(self, actions):
        super().__init__()
        self.actions = actions
        self.ids = {}
        self.taken = []
        QApplication.instance().installNativeEventFilter(self)

    # Claim the keys or hand them back. Returns the ones some other app grabbed first (first come, first served).
    def enable(self, on):
        self.taken = []
        if not WIN:
            return self.taken
        user32 = ctypes.windll.user32
        for i in self.ids:
            user32.UnregisterHotKey(None, i)
        self.ids = {}
        if on:
            for i, (action, _, key) in enumerate(KEYS, 1):
                if user32.RegisterHotKey(None, i, MODS, ord(key)):
                    self.ids[i] = action
                else:
                    self.taken.append(action)
        return self.taken

    # Every native message walks past here. We only care about our own hotkeys, the rest may carry on.
    def nativeEventFilter(self, kind, message):
        if self.ids and bytes(kind) in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == WM_HOTKEY and msg.wParam in self.ids:
                self.actions[self.ids[msg.wParam]]()
                return True, 0
        return False, 0
