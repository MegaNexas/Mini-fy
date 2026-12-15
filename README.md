<p align="center"><img src="assets/logo.png" width="140" alt="Mini-fy logo"></p>

<h1 align="center">Mini-fy</h1>

<p align="center">An always-on-top mini player for the Spotify desktop app on Windows 10/11.<br>
No API keys. No login. Synced lyrics included.</p>

<p align="center"><b>Version 1.0.02</b></p>

## Preview

<p align="center">
  <img src="assets/showcase/Mini-fy-1.png" width="380" alt="Mini-fy in the 2K Player Design">
  <br><sub><b>2K Player Design</b>: the cover art becomes the backdrop and the accent colour of the panel</sub>
</p>

<p align="center">
  <video src="assets/showcase/Mini-fy-2.mp4" poster="assets/showcase/Mini-fy-2-poster.jpg" controls muted loop playsinline width="720">
    <a href="assets/showcase/Mini-fy-2.mp4"><img src="assets/showcase/Mini-fy-2-poster.jpg" width="720" alt="Mini-fy in the Christmas Holiday Design (click to watch the video)"></a>
  </video>
  <br><sub><b>Christmas Holiday Design</b>: synced lyrics, candy-cane progress bar and the countdown to Christmas</sub>
</p>

<p align="center">
  <video src="assets/showcase/Mini-fy-3.mp4" poster="assets/showcase/Mini-fy-3-poster.jpg" controls muted loop playsinline width="720">
    <a href="assets/showcase/Mini-fy-3.mp4"><img src="assets/showcase/Mini-fy-3-poster.jpg" width="720" alt="Mini-fy floating above a Word document (click to watch the video)"></a>
  </video>
  <br><sub><b>Always on top</b>: the panel floats above your other apps (here a Word document) while you keep working</sub>
</p>

## Features

- Reads Spotify through Windows' own media session (SMTC), so there is nothing to sign in to
- Stays on top of apps and the desktop, slides in when Spotify starts and out when it closes
- Opens when Spotify starts and Windows 10/11 executes (enable on options)
- Move to the Top-Left or Top-Right of the screen with the corresponding button or left-clicking twice on the panel
- Cover art, progress bar (click or drag to seek), play / pause / next / previous
- Dynamic Per-app volume dial that only touches Spotify, never your master volume (scroll anywhere on the panel)
- Synced, scrolling lyrics from [LRCLIB](https://lrclib.net)
- Click anywhere empty for a ripple, hold the left mouse button there to open the Spotify app
- Different Panel Designs: **2K Player** and **Christmas Holiday** (more to come)
- Christmas Holiday Design counts down to Christmas: days at first, a live hours / minutes / seconds clock for the last 48 hours, and a special **Christmas Eve** scene on December 24

## What's new in 1.0.02

- **Click ripple**: clicking an empty spot on the panel sends a soft ripple out from the pointer.
- **Hold to open Spotify**: hold the left mouse button on an empty spot for about 0.6 seconds and the Spotify app comes to the front (it is started if it was closed). A bigger ripple confirms it. Let go early or move the pointer away to cancel.
- **Countdown clock** (Christmas Holiday Design): in the last 48 hours before Christmas (from December 23) the gift tag swaps "N DAYS" for a live **HH:MM:SS** countdown to December 25 at 00:00.
- **Christmas Eve scene** (December 24): a grander, snowier design. See for yourself at Christmas Eve!
- **Preview flag** `--date=`: try the Christmas scenes on any day of the year (see below).

<sub>The Eve scene draws more than normal, so it uses a bit more CPU. Switch Snow off in the right-click menu if you want it lighter.</sub>

### Earlier versions

- **1.0.01**: first release.

## Install

1. Install [Python 3.12](https://www.python.org/downloads/release/python-3120/) (or `winget install Python.Python.3.12`)
2. Double-click **`start_minify.bat`**. The first run creates a `.venv` and installs the requirements, later runs start instantly.
3. Optional: run `start_minify.bat shortcut` for a desktop shortcut with the Mini-fy logo.

## Using it

- Click the arrow (top right) or double-click an empty spot --> Flip the panel to the other side of the screen
- Click an empty spot --> A ripple
- Hold the left mouse button on an empty spot --> Open the Spotify app
- Scroll, or hover the bell --> Open the volume dial
- Right-click the panel --> Design, side, snow, start with Windows, hide & quit

Launch options: `pythonw mini_fy.py --left` or `--right` forces a side for that run.

## Troubleshooting

- **Panel says "Install winsdk"**: the requirements did not install. Run `start_minify.bat debug` to see why.
- **Hold-click does not bring Spotify up**: Mini-fy opens it through the `spotify:` link that the Spotify installer registers. If Spotify is not installed (or its link was removed), nothing happens.
- **Crashes** are written to `%USERPROFILE%\.minify_error.log`. Settings live in `%USERPROFILE%\.minify.json`.

## Project layout

```
mini_fy.py        entry point (crash log, single instance, --date preview clock, start-up)
minify/
  config.py       constants, paths, saved settings, version
  gfx.py          palette, per-design layout, fonts, drawing helpers, the (fakeable) Christmas clock
  winutil.py      Windows bits: Spotify process check, open Spotify, autostart, always-on-top
  bridges.py      background threads: Spotify (SMTC), lyrics (LRCLIB), volume (pycaw)
  overlay.py      the panel window: state, animation, mouse input (ripples, hold), menu, tray
  paint.py        everything that gets drawn (incl. the Christmas Eve scene)
fonts/            Oswald (SIL Open Font License, see fonts/OFL.txt)
assets/           logo.png, logo-mark.png (transparent), mini-fy.ico
  showcase/       the screenshot and videos used in this README
```

## Roadmap

- A special New Year 2027 panel design
- A unique dynamic circular audio spectrum orb diplays when mini-fy is minimized on the screen
- Replace the left/right position button with a MORE button that holds every right-click option

## Credits

Developed by MegaNexas. Updates on Twitter/X: [@MegaNexas_](https://twitter.com/MegaNexas_)
