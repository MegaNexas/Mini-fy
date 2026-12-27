<p align="center"><img src="assets/logo-animated.svg" width="140" alt="Mini-fy logo"></p>

<h1 align="center">Mini-fy</h1>

<p align="center">An always-on-top mini player for the Spotify desktop app on Windows 10/11.<br>
No API keys. No login. Synced lyrics included.</p>

<p align="center"><b>Version 1.2.00</b></p>

## Preview

<p align="center">
  <img src="assets/showcase/Mini-fy-1.png" width="380" alt="Mini-fy in the 2K Player Design">
  <br><sub><b>2K Player Design</b>: the cover art becomes the backdrop and the accent colour of the panel</sub>
</p>

<p align="center">
  <img src="assets/showcase/Mini-fy-4.gif" width="520" alt="Mini-fy in the New Year's 2027 Design floating above YouTube"></a>
  <br><sub><b>New Year's 2027 Design</b>: the live countdown, fireworks and demonstration of the Drag feature</sub>
</p>

<p align="center">
  <img src="assets/showcase/Mini-fy-2.gif" width="460" alt="Mini-fy in the Christmas Holiday Design"></a>
  <br><sub><b>Christmas Holiday Design</b>: synced lyrics, candy-cane progress bar and the countdown to Christmas</sub>
</p>

<p align="center">
  <img src="assets/showcase/Mini-fy-3.gif" width="720" alt="Mini-fy floating above a Word document"></a>
  <br><sub><b>Always on top</b>: the panel floats above your other apps (here a Word document) while you keep working</sub>
</p>

## Features

- Reads Spotify through Windows' own media session (SMTC), so there is nothing to sign in to
- Stays on top of apps and the desktop, slides in when Spotify starts and out when it closes
- Opens Mini-fy when Spotify starts, and can start with Windows 10/11 (both are options in the menu)
- Synced, scrolling lyrics from [LRCLIB](https://lrclib.net)
- Switch between lyric versions, or show Japanese, Korean, Chinese and Cyrillic lyrics in Latin letters
- **Drag the panel anywhere** and let go: it snaps to the closest side or corner of the screen. Double-click it to jump to the opposite top corner
- Cover art, progress bar (click or drag to seek), play / pause / next / previous
- Dynamic Per-app volume dial that only touches Spotify, never your master volume (scroll anywhere on the panel)
- Different Panel Designs: **2K Player** and **Christmas Holiday** (more to come)
- **New Year's 2027** counts down to the New Year. (and a special celebration scene awaits on January 1, 2027!)
- Optional global hotkeys for play / pause, next, previous and show / hide
- Optionally hides itself while a video, game or app is fullscreen on its screen
- Sleep timer that pauses Spotify after 15 to 90 minutes
- Hold right-click on the panel to hide it, click the tray icon to bring it back

## What's new in 1.2.00

- **Headline Feature: New Year's 2027 Design** It is found under Design in the new menu and for now the default. It comes with a live countdown and fireworks. A New Year's Special is waiting for you at the dawn of 2027!
- **New**: **Lyrics version** menu to switch between the different LRCLIB uploads of a song, including Romaji ones when someone has posted them.
- **New**: **Sing-along letters** shows Japanese, Korean, Chinese and Cyrillic lyrics as Romaji, romanized Korean, Pinyin or Latin letters. It converts on your PC and may not be exact.
- **New**: **Click the lyrics** on the panel to choose an LRCLIB upload or the version converted on your PC.
- **New**: The Japanese and Chinese dictionaries are **optional**. The first start asks, and you can download them later from the menu, the lyrics list or `start_minify.bat dictionaries`.
- **New**: Songs that only have plain (untimed) lyrics on LRCLIB now scroll with estimated timing.
- **New**: **Hold right-click** on the panel to tuck it away. A quick right-click still opens the menu.
- **New**: **Left-click the tray icon** to bring the player back, even if it's sitting under Windows' hidden icons.
- **New**: **Global hotkeys** that work while another app has focus: `Ctrl+Alt+P` for play / pause, `Ctrl+Alt+N` for next, `Ctrl+Alt+B` for previous and `Ctrl+Alt+H` to show or hide. They're off by default.
- **New**: **Hide during fullscreen** moves the panel out of the way while a video, game or app fills its screen, then brings it back afterwards. It's also off by default.
- **New**: **Sleep timer** that pauses Spotify after 15, 30, 60 or 90 minutes, for anyone who dozes off with music on.
- **New**: More control from the menu, with panel size (small / normal / large), an opacity slider, a lyrics timing nudge and a position lock.
- **Changed**: A three-dot button replaces the left / right arrow. It opens the same menu you get from right-clicking the panel or the tray icon.
- **Changed**: The menu has a cleaner look, grouped into Design, Panel and Behaviour, with lined-up controls and tooltips in the same font.
- **Changed**: Mini-fy now runs on **Python 3.14**. An older `.venv` is rebuilt automatically.
- **Changed**: The Windows media session is read through the `winrt` packages, which replace `winsdk`.
- **Changed**: Mini-fy now runs on PySide6 (LGPL) instead of PyQt6 (GPL). The launcher installs it on the next start.
- **Changed**: The Christmas Holiday Design now stays on its Christmas Day look. The countdown clock and the Christmas Eve scene are retired.

<sub>This update is pretty big, so I hope you enjoy it and Happy New Year to everybody!</sub>

## Changelog for 1.1.00

- **Main Feature: Panel Drag** Hold the left mouse button on an empty spot, drag, and let go: the panel glides to the closest side or corner (8 spots: the four corners and the middle of each edge) and overshoots and rebounds as it lands, with a puff of snow or sparks. Flick it towards a spot to throw it there. Works across several monitors and remembers where you left it.
- **New**: `start_minify.bat` offers to download and install Python 3.12 on the first start if it is missing. It asks first and needs no admin rights.
- **Changed**: The arrow button now keeps the current row when it flips the panel to the other side.
- **Changed**: "Open Spotify" moved to the right-click and tray menu.
- **Changed**: The click ripple is now a single, softer ripple.
- **Changed**: "Open Panel when Spotify starts" is now **"Open Mini-fy when Spotify starts"**.
- **Fixed**: "Open Mini-fy when Spotify starts" no longer needs "Start Mini-fy with Windows" to be ticked as well. It keeps Mini-fy waiting in the tray from login.
- **Fixed**: The Windows startup entry is repaired on every launch, so moving the project folder or updating to a new version folder no longer breaks it.
- **Removed**: Hold to open Spotify.

Older version changelogs (1.0.02 and earlier) are in [CHANGELOG.md](CHANGELOG.md).

## Install

1. Double-click **`start_minify.bat`**. The first run creates a `.venv` and installs the requirements, later runs start instantly.
2. If Python 3.14 is not on your PC, the first run asks if it may download it (about 30 MB from python.org) and installs it just for your user account. Answer **Y** and wait for it, there is nothing else to set up. You can still install [Python 3.14](https://www.python.org/downloads/release/python-31411/) yourself if you prefer.
3. The first start also asks whether to download the Japanese and Chinese dictionaries (yes or no).
4. To install only Python 3.14, run `start_minify.bat python`.
5. Optional: run `start_minify.bat shortcut` for a desktop shortcut with the Mini-fy logo.

## Using it

- Hold the left mouse button on an empty spot and drag --> Move the panel, it snaps to the closest side or corner when you let go
- Double-click an empty spot --> Jump to the opposite top corner (top-left <-> top-right)
- Click the three dots (top right of the panel) --> Open the menu
- Scroll, or hover the bell --> Open the volume dial
- With global hotkeys enabled: Ctrl+Alt+P play / pause, Ctrl+Alt+N next, Ctrl+Alt+B previous, Ctrl+Alt+H show / hide
- Hold the right mouse button on the panel --> Hide it
- Left-click the tray icon (it may sit under Windows' hidden icons) --> Show it again
- Quick right-click on the panel (or right-click the tray icon) --> The same menu: design, size, opacity, lyrics timing, position, effects, hotkeys, fullscreen hiding, sleep timer, startup options, hide & quit

Launch options: `pythonw mini_fy.py --left` or `--right` forces a top corner for that run.

## Troubleshooting

- **Panel says "Install winrt"**: the requirements did not install. Run `start_minify.bat debug` to see why.
- **"Open Spotify" in the menu does nothing**: Mini-fy opens it through the `spotify:` link that the Spotify installer registers. If Spotify is not installed (or its link was removed), nothing happens.
- **Mini-fy does not show up after logging in**: tick "Start Mini-fy with Windows" or "Open Mini-fy when Spotify starts" in the right-click menu.
- **Crashes** are written to `%USERPROFILE%\.minify_error.log`. Settings live in `%USERPROFILE%\.minify.json`.

## Project layout

```
CHANGELOG.md      release notes for 1.0.02 and earlier
mini_fy.py        entry point (crash log, single instance, --date preview clock, start-up)
start_minify.bat  launcher (first-run Python 3.14 download, .venv, requirements, shortcut)
minify/
  config.py       constants, paths, saved settings, version
  gfx.py          palette, per-design layout, fonts, drawing helpers, the (fakeable) clock
  winutil.py      Windows bits: Spotify process check, open Spotify, autostart, always-on-top
  bridges.py      background threads: Spotify (SMTC), lyrics lookups, volume (pycaw)
  lyrics.py       LRCLIB lookup, version matching and romanization
  extras.py       the optional dictionary download
  overlay.py      the panel window: state, animation, drag + snap motion, mouse input, menu, tray
  menu.py         the menu, its look and the settings it changes
  hotkeys.py      global hotkeys (off until you switch them on)
  paint.py        everything that gets drawn (incl. the holiday decorations)
fonts/            Oswald (SIL Open Font License, see fonts/OFL.txt)
assets/           logo.png, logo-animated.svg (the logo at the top of this README), logo-mark.png (transparent), mini-fy.ico
  showcase/       the screenshot, GIFs and videos used in this README
```

## Roadmap

- **YouTube Music** implementation: show and control what is playing there too, not only Spotify
- A unique dynamic circular audio spectrum orb displays when Mini-fy is minimized on the screen
- Shuffle and repeat buttons on the panel
- A standalone Mini-fy.exe, so Python does not need to be installed at all
- Choose your own hotkey combinations
- Remember the lyrics timing nudge for each song
- A compact one-line mode for when screen space is tight
- A heads-up in the menu when a new version is out

## Third-party software

| Component | Used for | Licence |
| --- | --- | --- |
| [PySide6 / Qt](https://doc.qt.io/qtforpython-6/) | window and drawing | LGPL-3.0 |
| [requests](https://github.com/psf/requests) | lyric lookups | Apache-2.0 |
| [winrt](https://github.com/pywinrt/pywinrt), [pycaw](https://github.com/AndreMiras/pycaw), comtypes | Windows media session and volume | MIT |
| [fugashi](https://github.com/polm/fugashi) (with MeCab) | Romaji (optional) | MIT, BSD-3-Clause |
| [unidic-lite](https://github.com/polm/unidic-lite) / UniDic | Japanese dictionary | MIT, BSD (UniDic is also offered as GPL / LGPL) |
| jaconv | Romaji spelling (optional) | MIT |
| [pypinyin](https://github.com/mozillazg/python-pinyin) | Pinyin | MIT |
| Oswald | font | SIL OFL 1.1 (see `fonts/OFL.txt`) |

Lyrics come from [LRCLIB](https://lrclib.net), a community database. Song lyrics remain the property of their copyright owners, and Mini-fy does not ship or license any. Mini-fy is not affiliated with or endorsed by Spotify.

## Credits
Developed by MegaNexas. Updates on Twitter/X: [@MegaNexas_](https://twitter.com/MegaNexas_)
