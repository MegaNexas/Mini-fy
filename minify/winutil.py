"""Small Windows-only helpers. Every function is safe to call on other systems, so the UI stays testable elsewhere."""
import ctypes
import os
import sys
from ctypes import wintypes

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
# A lot of Win32 just to ask "you alive, pal?"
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


# -_-_-_-_-_-_-_-_-_-_-_-_-_-   Fullscreen detector   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

class MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT),
                ("dwFlags", wintypes.DWORD)]


# A private copy of user32, so the argument types set here cannot trip up anyone else using ctypes.windll.
def _user32():
    u = ctypes.WinDLL("user32")
    H = wintypes.HWND
    u.GetForegroundWindow.restype = H
    u.MonitorFromWindow.restype = wintypes.HANDLE
    u.MonitorFromWindow.argtypes = [H, wintypes.DWORD]
    u.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.POINTER(MONITORINFO)]
    u.GetWindowRect.argtypes = [H, ctypes.POINTER(wintypes.RECT)]
    u.GetClassNameW.argtypes = [H, wintypes.LPWSTR, ctypes.c_int]
    u.GetWindowLongW.argtypes = [H, ctypes.c_int]
    u.GetWindowThreadProcessId.argtypes = [H, ctypes.POINTER(wintypes.DWORD)]
    u.IsZoomed.argtypes = u.IsIconic.argtypes = u.IsWindowVisible.argtypes = [H]
    return u


# The monitor a window is on (2 = "the nearest one, I guess").
def monitor_of(hwnd):
    return _user32().MonitorFromWindow(hwnd, 2) if WIN else None


# Does this window swallow its whole monitor, taskbar and all? A merely maximized window with a title bar does not
# count, even when an auto-hiding taskbar makes it LOOK that greedy. The desktop is fullscreen too, but it is not a movie.
def _covers_monitor(u, hwnd):
    if not u.IsWindowVisible(hwnd) or u.IsIconic(hwnd):
        return False
    name = ctypes.create_unicode_buffer(64)
    u.GetClassNameW(hwnd, name, 64)
    if name.value in ("Progman", "WorkerW", "Shell_TrayWnd"):
        return False
    if u.IsZoomed(hwnd) and u.GetWindowLongW(hwnd, -16) & 0x00C00000 == 0x00C00000:
        return False
    r, info = wintypes.RECT(), MONITORINFO(cbSize=ctypes.sizeof(MONITORINFO))
    u.GetWindowRect(hwnd, ctypes.byref(r))
    u.GetMonitorInfoW(u.MonitorFromWindow(hwnd, 2), ctypes.byref(info))
    m = info.rcMonitor
    return r.left <= m.left and r.top <= m.top and r.right >= m.right and r.bottom >= m.bottom


# Returns the window that is hogging the panel's monitor, or None. "last" is the previous answer: clicking something
# on a second monitor must not make us think the movie on the first one ended. Our own menu getting focus changes nothing.
def fullscreen_window(monitor, last=None):
    if not WIN:
        return None
    try:
        u = _user32()
        hwnd = u.GetForegroundWindow()
        pid = wintypes.DWORD()
        u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value == os.getpid():
            return last
        here = not monitor or u.MonitorFromWindow(hwnd, 2) == monitor
        if here:
            return hwnd if _covers_monitor(u, hwnd) else None
        return last if last and _covers_monitor(u, last) else None
    except Exception:
        return None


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
# Windows forgets, so we remind it.
def set_topmost(widget):
    if not WIN or not widget.isVisible():
        return
    try:
        ctypes.windll.user32.SetWindowPos(ctypes.c_void_p(int(widget.winId())), ctypes.c_void_p(-1),
                                          0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)
    except Exception:
        pass
