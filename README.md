<p align="center"><img src="assets/logo.png" width="140" alt="Mini-fy logo"></p>

<h1 align="center">Mini-fy</h1>

<p align="center">An always-on-top mini player for the Spotify desktop app on Windows 10/11.<br>
No API keys. No login. Synced lyrics included.</p>

## Features

- Reads Spotify through Windows' own media session (SMTC), so there is nothing to sign in to
- Stays on top of apps and the desktop, slides in when Spotify starts and out when it closes
- Opens when Spotify starts and Windows 10/11 executes (enable on options)
- Move to the Top-Left or Top-Right of the screen with the corresponding button or left-clicking twice on the panel
- Cover art, progress bar (click or drag to seek), play / pause / next / previous
- Dynamic Per-app volume dial that only touches Spotify, never your master volume (scroll anywhere on the panel)
- Synced, scrolling lyrics from [LRCLIB](https://lrclib.net)
- Different Panel Designs: **2K Player** and **Christmas Holiday** (more to come)

## Install

1. Install [Python 3.12](https://www.python.org/downloads/release/python-3120/) (or `winget install Python.Python.3.12`)
2. Double-click **`start_minify.bat`**. The first run creates a `.venv` and installs the requirements, later runs start instantly.
3. Optional: run `start_minify.bat shortcut` for a desktop shortcut with the Mini-fy logo.

## Using it

- Click the arrow (top right) or double-click an empty spot --> Flip the panel to the other side of the screen
- Scroll, or hover the bell --> Open the volume dial
- Right-click the panel --> Design, side, snow, start with Windows, hide & quit

Launch options: `pythonw mini_fy.py --left` or `--right` forces a side for that run.

## Troubleshooting

- **Panel says "Install winsdk"**: the requirements did not install. Run `start_minify.bat debug` to see why.
- **Crashes** are written to `%USERPROFILE%\.minify_error.log`. Settings live in `%USERPROFILE%\.minify.json`.

## Project layout

```
mini_fy.py        entry point (crash log, single instance, start-up)
minify/
  config.py       constants, paths, saved settings
  gfx.py          palette, per-design layout, fonts, drawing helpers
  winutil.py      Windows bits: Spotify process check, autostart, always-on-top
  bridges.py      background threads: Spotify (SMTC), lyrics (LRCLIB), volume (pycaw)
  overlay.py      the panel window: state, animation, mouse input, menu, tray
  paint.py        everything that gets drawn
fonts/            Oswald (SIL Open Font License, see fonts/OFL.txt)
assets/           logo.png, logo-mark.png (transparent), mini-fy.ico
```

## Roadmap

- A special New Year 2027 panel design
- Hold the left mouse button on the panel to open the Spotify app
- Replace the left/right position button with a MORE button that holds every right-click option
- Hold-click using left-mouse button on panel to open the Spotify app

## Credits

Developed by MegaNexas. Updates on Twitter/X: [@MegaNexas_](https://twitter.com/MegaNexas_)
