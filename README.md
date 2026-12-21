<p align="center"><img src="assets/logo-animated.svg" width="140" alt="Mini-fy logo"></p>

<h1 align="center">Mini-fy</h1>

<p align="center">An always-on-top mini player for the Spotify desktop app on Windows 10/11.<br>
No API keys. No login. Synced lyrics included.</p>

<p align="center"><b>Version 1.1.00</b></p>

## Preview

<p align="center">
  <img src="assets/showcase/Mini-fy-1.png" width="380" alt="Mini-fy in the 2K Player Design">
  <br><sub><b>2K Player Design</b>: the cover art becomes the backdrop and the accent colour of the panel</sub>
</p>

<p align="center">
  <a href="assets/showcase/Mini-fy-2.mp4"><img src="assets/showcase/Mini-fy-2.gif" width="460" alt="Mini-fy in the Christmas Holiday Design"></a>
  <br><sub><b>Christmas Holiday Design</b>: synced lyrics, candy-cane progress bar and the countdown to Christmas (<a href="assets/showcase/Mini-fy-2.mp4">full-quality video</a>)</sub>
</p>

<p align="center">
  <a href="assets/showcase/Mini-fy-3.mp4"><img src="assets/showcase/Mini-fy-3.gif" width="720" alt="Mini-fy floating above a Word document"></a>
  <br><sub><b>Always on top</b>: the panel floats above your other apps (here a Word document) while you keep working (<a href="assets/showcase/Mini-fy-3.mp4">full-quality video</a>)</sub>
</p>

## Features

- Reads Spotify through Windows' own media session (SMTC), so there is nothing to sign in to
- Stays on top of apps and the desktop, slides in when Spotify starts and out when it closes
- Opens Mini-fy when Spotify starts, and can start with Windows 10/11 (both are options in the right-click menu)
- Synced, scrolling lyrics from [LRCLIB](https://lrclib.net)
- **Drag the panel anywhere** and let go: it snaps to the closest side or corner of the screen. Double-click it to jump to the opposite top corner
- Cover art, progress bar (click or drag to seek), play / pause / next / previous
- Dynamic Per-app volume dial that only touches Spotify, never your master volume (scroll anywhere on the panel)
- Different Panel Designs: **2K Player** and **Christmas Holiday** (more to come)
- Christmas Holiday Design counts down to Christmas. (and a special **Christmas Eve** scene on December 24)

## What's new in 1.1.00

- **Main Feature: Panel Drag** Hold the left mouse button on an empty spot, drag, and let go: the panel glides to the closest side or corner (8 spots: the four corners and the middle of each edge) and overshoots and rebounds as it lands, with a puff of snow or sparks. Flick it towards a spot to throw it there. Works across several monitors and remembers where you left it.
- **New**: `start_minify.bat` offers to download and install Python 3.12 on the first start if it is missing. It asks first and needs no admin rights.
- **Changed**: The arrow button now keeps the current row when it flips the panel to the other side.
- **Changed**: "Open Spotify" moved to the right-click and tray menu.
- **Changed**: The click ripple is now a single, softer ripple.
- **Changed**: "Open Panel when Spotify starts" is now **"Open Mini-fy when Spotify starts"**.
- **Fixed**: "Open Mini-fy when Spotify starts" no longer needs "Start Mini-fy with Windows" to be ticked as well. It keeps Mini-fy waiting in the tray from login.
- **Fixed**: The Windows startup entry is repaired on every launch, so moving the project folder or updating to a new version folder no longer breaks it.
- **Removed**: Hold to open Spotify.

## Previous version changelog (v1.0.02)

- **Click ripple**: clicking an empty spot on the panel sends a soft ripple out from the pointer.
- **Hold to open Spotify**: hold the left mouse button on an empty spot for about 0.6 seconds and the Spotify app comes to the front (it is started if it was closed). A bigger ripple confirms it. Let go early or move the pointer away to cancel.
- **Countdown clock** (Christmas Holiday Design): in the last 48 hours before Christmas (from December 23) the gift tag swaps "N DAYS" for a live **HH:MM:SS** countdown to December 25 at 00:00.
- **Christmas Eve scene** (December 24): a grander, snowier design. See for yourself at Christmas Eve!

<sub>The Eve scene draws more than normal, so it uses a bit more CPU. Switch Snow off in the right-click menu if you want it lighter.</sub>

### Earlier versions

- **1.0.01**: first release.

## Install

1. Double-click **`start_minify.bat`**. The first run creates a `.venv` and installs the requirements, later runs start instantly.
2. If Python 3.12 is not on your PC, the first run asks if it may download it (about 26 MB from python.org) and installs it just for your user account. Answer **Y** and wait for it, there is nothing else to set up. You can still install [Python 3.12](https://www.python.org/downloads/release/python-3120/) yourself if you prefer.
3. Optional: run `start_minify.bat shortcut` for a desktop shortcut with the Mini-fy logo.

## Using it

- Hold the left mouse button on an empty spot and drag --> Move the panel, it snaps to the closest side or corner when you let go
- Double-click an empty spot --> Jump to the opposite top corner (top-left <-> top-right)
- Click the arrow (top right of the panel) --> Flip the panel to the other side of the screen
- Scroll, or hover the bell --> Open the volume dial
- Right-click the panel (or the tray icon) --> Design, Open Spotify, move to a top corner, snow, startup options, hide & quit

Launch options: `pythonw mini_fy.py --left` or `--right` forces a top corner for that run.

## Troubleshooting

- **Panel says "Install winsdk"**: the requirements did not install. Run `start_minify.bat debug` to see why.
- **"Open Spotify" in the menu does nothing**: Mini-fy opens it through the `spotify:` link that the Spotify installer registers. If Spotify is not installed (or its link was removed), nothing happens.
- **Mini-fy does not show up after logging in**: tick "Start Mini-fy with Windows" or "Open Mini-fy when Spotify starts" in the right-click menu.
- **Crashes** are written to `%USERPROFILE%\.minify_error.log`. Settings live in `%USERPROFILE%\.minify.json`.

## Project layout

```
mini_fy.py        entry point (crash log, single instance, --date preview clock, start-up)
start_minify.bat  launcher (first-run Python 3.12 download, .venv, requirements, shortcut)
minify/
  config.py       constants, paths, saved settings, version
  gfx.py          palette, per-design layout, fonts, drawing helpers, the (fakeable) Christmas clock
  winutil.py      Windows bits: Spotify process check, open Spotify, autostart, always-on-top
  bridges.py      background threads: Spotify (SMTC), lyrics (LRCLIB), volume (pycaw)
  overlay.py      the panel window: state, animation, drag + snap motion, mouse input, menu, tray
  paint.py        everything that gets drawn (incl. the Christmas Eve scene)
fonts/            Oswald (SIL Open Font License, see fonts/OFL.txt)
assets/           logo.png, logo-animated.svg (the logo at the top of this README), logo-mark.png (transparent), mini-fy.ico
  showcase/       the screenshot and videos used in this README
```

## Roadmap

- A special **New Year 2027** panel design
- **YouTube Music** implementation: show and control what is playing there too, not only Spotify
- A unique dynamic circular audio spectrum orb diplays when mini-fy is minimized on the screen
- Replace the left/right position button with a MORE button that holds every right-click option
- Shuffle and repeat buttons on the panel
- Choose the panel size (small / normal / large) and how see-through it is
- Global hotkeys for play / pause, next / previous and show / hide, even while another app has focus
- Lyrics sync nudge: shift the lyrics a little earlier or later when a song is slightly off
- Hide the panel automatically while a game or video is running fullscreen
- A standalone Mini-fy.exe, so Python does not need to be installed at all

## Credits
Developed by MegaNexas. Updates on Twitter/X: [@MegaNexas_](https://twitter.com/MegaNexas_)
