"""Small Windows-only helpers. Every function is safe to call on other systems, so the UI stays testable elsewhere."""
import ctypes
import os
import sys

# winreg only exists on Windows. The startup helpers catch the resulting errors, so a missing module is harmless.
try:
    import winreg
except ImportError:
    winreg = None

from .config import APP_NAME, ENTRY

WIN = sys.platform == "win32"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


# -_-_-_-_-_-_-_-_-_-_-_-_-_-   Is Spotify running   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

# Win32 struct that CreateToolhelp32Snapshot fills in, one entry per running process. Only szExeFile (the exe name) is
# used, the other fields have to exist so the struct has the right size and layout.
class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [("dwSize", ctypes.c_uint32), ("cntUsage", ctypes.c_uint32),
                ("th32ProcessID", ctypes.c_uint32), ("th32DefaultHeapID", ctypes.c_size_t),
                ("th32ModuleID", ctypes.c_uint32), ("cntThreads", ctypes.c_uint32),
                ("th32ParentProcessID", ctypes.c_uint32), ("pcPriClassBase", ctypes.c_int32),
                ("dwFlags", ctypes.c_uint32), ("szExeFile", ctypes.c_wchar * 260)]


# Cheap "is Spotify.exe alive" check: take a snapshot of the process list and look for the name. On other systems it
# answers True so the panel can be tested without Spotify. 0x2 is TH32CS_SNAPPROCESS, and the snapshot handle is always
# closed again in the finally block.
def spotify_running():
    if not WIN:
        return True
    try:
        k = ctypes.windll.kernel32
        P = ctypes.POINTER(PROCESSENTRY32W)
        k.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
        k.CreateToolhelp32Snapshot.argtypes = [ctypes.c_uint32, ctypes.c_uint32]
        k.Process32FirstW.argtypes = k.Process32NextW.argtypes = [ctypes.c_void_p, P]
        k.CloseHandle.argtypes = [ctypes.c_void_p]
        snap = k.CreateToolhelp32Snapshot(0x2, 0)
        if snap is None or snap == ctypes.c_void_p(-1).value:
            return False
        try:
            e = PROCESSENTRY32W()
            e.dwSize = ctypes.sizeof(e)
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


# -_-_-_-_-_-_-_-_-_-_-_-_-_-   Open the Spotify app   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

# Used by the "Open Spotify" entry of the right-click menu. The spotify: link is registered by both the classic installer
# and the Microsoft Store version, so one call brings either one to the front (restoring it if it is minimized, starting
# it if it is closed). If the link is not registered, fall back to the classic exe in %APPDATA%. Returns False when
# nothing could be launched.
def open_spotify():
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


# -_-_-_-_-_-_-_-_-_-_-_-_-_-   Start with Windows   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

# Is there a Run-key entry for Mini-fy? It lives in HKEY_CURRENT_USER, so no admin rights are needed. The overlay uses
# this once to migrate old settings and to repair a stale entry, the menu tick itself comes from the saved settings.
def autostart_enabled():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, APP_NAME)
            return True
    except Exception:
        return False


# Add or remove the startup entry. pythonw.exe is used instead of python.exe so no console window pops up at login. The
# paths are rewritten on every "on", which is also how a stale entry (project folder moved or renamed) gets repaired.
def autostart_set(on):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
            if on:
                exe = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
                if not os.path.exists(exe):
                    exe = sys.executable
                winreg.SetValueEx(k, APP_NAME, 0, winreg.REG_SZ, f'"{exe}" "{ENTRY}"')
            else:
                try:
                    winreg.DeleteValue(k, APP_NAME)
                except FileNotFoundError:
                    pass
    except Exception:
        pass


# -_-_-_-_-_-_-_-_-_-_-_-_-_-   Window helpers   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

# Named mutex so a manual launch plus the startup entry can never open two panels. The handle is kept in a module
# variable on purpose: Windows frees the mutex when the process dies, and dropping the reference earlier would free it
# too soon. Error 183 is ERROR_ALREADY_EXISTS, meaning another copy already owns the mutex.
_mutex = None


def single_instance():
    global _mutex
    if not WIN:
        return True
    try:
        _mutex = ctypes.windll.kernel32.CreateMutexW(None, False, "Local\\MiniFy_SingleInstance")
        return ctypes.windll.kernel32.GetLastError() != 183
    except Exception:
        return True


# Force the window to HWND_TOPMOST (-1). Qt's always-on-top flag alone gets lost behind some fullscreen-ish apps. The
# flags 0x1 | 0x2 | 0x10 mean no move, no resize, no activate, so this never steals focus from the app underneath.
def set_topmost(widget):
    if not WIN or not widget.isVisible():
        return
    try:
        ctypes.windll.user32.SetWindowPos(ctypes.c_void_p(int(widget.winId())), ctypes.c_void_p(-1),
                                          0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)
    except Exception:
        pass
