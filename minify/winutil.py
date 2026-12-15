"""Small Windows-only helpers (every function is safe to call on other systems)."""
import ctypes
import os
import sys

try:
    import winreg
except ImportError:
    winreg = None

from .config import APP_NAME, ENTRY

WIN = sys.platform == "win32"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


class PROCESSENTRY32W(ctypes.Structure):          # Win32 struct, needed for the process snapshot
    _fields_ = [("dwSize", ctypes.c_uint32), ("cntUsage", ctypes.c_uint32),
                ("th32ProcessID", ctypes.c_uint32), ("th32DefaultHeapID", ctypes.c_size_t),
                ("th32ModuleID", ctypes.c_uint32), ("cntThreads", ctypes.c_uint32),
                ("th32ParentProcessID", ctypes.c_uint32), ("pcPriClassBase", ctypes.c_int32),
                ("dwFlags", ctypes.c_uint32), ("szExeFile", ctypes.c_wchar * 260)]


def spotify_running():
    """Cheap 'is Spotify.exe alive' check via a process snapshot. Non-Windows -> True, so the UI is testable."""
    if not WIN:
        return True
    try:
        k = ctypes.windll.kernel32
        P = ctypes.POINTER(PROCESSENTRY32W)
        k.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
        k.CreateToolhelp32Snapshot.argtypes = [ctypes.c_uint32, ctypes.c_uint32]
        k.Process32FirstW.argtypes = k.Process32NextW.argtypes = [ctypes.c_void_p, P]
        k.CloseHandle.argtypes = [ctypes.c_void_p]
        snap = k.CreateToolhelp32Snapshot(0x2, 0)                   # 0x2 = TH32CS_SNAPPROCESS
        if snap is None or snap == ctypes.c_void_p(-1).value:
            return False
        try:
            e = PROCESSENTRY32W(); e.dwSize = ctypes.sizeof(e)
            ok = k.Process32FirstW(snap, ctypes.byref(e))
            while ok:
                if e.szExeFile.lower() == "spotify.exe":
                    return True
                ok = k.Process32NextW(snap, ctypes.byref(e))
            return False
        finally:
            k.CloseHandle(snap)
    except Exception:
        return False


def open_spotify():
    """Bring the Spotify app to the front, or start it if it's closed. The spotify: link is registered by the
    classic installer AND the Microsoft Store version, so it works for both and also restores a minimized window.
    Falls back to the classic exe if the link isn't registered. Returns False if nothing could be launched."""
    if not WIN:
        return False
    try:
        os.startfile("spotify:")
        return True
    except Exception:
        pass
    exe = os.path.join(os.environ.get("APPDATA", ""), "Spotify", "Spotify.exe")
    try:
        if os.path.exists(exe):
            os.startfile(exe)
            return True
    except Exception:
        pass
    return False


def autostart_enabled():
    """Is there a Run-key entry for us? (HKCU, no admin needed)"""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, APP_NAME)
            return True
    except Exception:
        return False


def autostart_set(on):
    """Add/remove the startup entry. Uses pythonw.exe so no console window pops up at boot."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
            if on:
                exe = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
                if not os.path.exists(exe):
                    exe = sys.executable
                winreg.SetValueEx(k, APP_NAME, 0, winreg.REG_SZ, f'"{exe}" "{ENTRY}"')
            else:
                try: winreg.DeleteValue(k, APP_NAME)
                except FileNotFoundError: pass
    except Exception:
        pass


_mutex = None   # kept alive on purpose, the mutex dies with the process


def single_instance():
    """Named mutex, so a manual launch + the startup entry can't open two panels."""
    global _mutex
    if not WIN:
        return True
    try:
        _mutex = ctypes.windll.kernel32.CreateMutexW(None, False, "Local\\MiniFy_SingleInstance")
        return ctypes.windll.kernel32.GetLastError() != 183         # 183 = ERROR_ALREADY_EXISTS
    except Exception:
        return True


def set_topmost(widget):
    """Force HWND_TOPMOST. Qt's flag alone gets lost behind fullscreen-ish apps sometimes."""
    if not WIN or not widget.isVisible():
        return
    try:   # -1 = HWND_TOPMOST, flags = NOMOVE | NOSIZE | NOACTIVATE (never steal focus)
        ctypes.windll.user32.SetWindowPos(ctypes.c_void_p(int(widget.winId())), ctypes.c_void_p(-1),
                                          0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)
    except Exception:
        pass
