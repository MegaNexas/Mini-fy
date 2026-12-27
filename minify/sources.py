"""Music sources: who Mini-fy listens to. Only Spotify is switched on, YouTube Music is waiting backstage for its patch."""
import re
from dataclasses import dataclass

from PySide6.QtCore import QRect

# -_-_-_-_-_-_-_-_-_-_-_-_-_-   The line-up   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-


# One player. ids: bits to look for in the media session's app id. exe: for the process check and the volume mixer.
# link: what "Open ..." will launch.
@dataclass(frozen=True)
class Source:
    name: str
    ids: tuple
    exe: str
    link: str
    enabled: bool = False


SPOTIFY = Source("Spotify", ("spotify",), "spotify.exe", "spotify:", True)

# Next patch. This covers the desktop app Pear Desktop (app id com.github.th-ch.youtube-music). YouTube Music inside a
# normal browser reports the BROWSER's id, so it looks exactly like a cat video. That puzzle is still unsolved.
# Not on the guest list yet. Flip it early and enjoy the dumpster fire.
YT_MUSIC = Source("YouTube Music", ("th-ch.youtube-music",), "youtube music.exe", "https://music.youtube.com")

SOURCES = (SPOTIFY, YT_MUSIC)


# -_-_-_-_-_-_-_-_-_-_-_-_-_-   Picking a session   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

# Which of Windows' media sessions is ours? Returns (session, source) or (None, None). A source that is actually
# playing beats a paused one, then the order of SOURCES settles the argument.
def pick_session(sessions, sources=SOURCES, is_playing=lambda s: False):
    found = []
    for rank, source in enumerate(sources):
        if not source.enabled:
            continue
        for s in sessions:
            app = (s.source_app_user_model_id or "").lower()
            if any(i in app for i in source.ids):
                found.append((not is_playing(s), rank, len(found), s, source))
    if not found:
        return None, None
    best = min(found, key=lambda f: f[:3])
    return best[3], best[4]


# -_-_-_-_-_-_-_-_-_-_-_-_-_-   YouTube Music clean-up crew (not used yet)   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

# YouTube titles love to shout "(Official Video)" at us, and lyric searches do not appreciate it. Returns
# (title, artist) fit for LRCLIB. "Artist - Title" is only split when the channel name agrees with the left half.
def clean_track(title, artist):
    artist = re.sub(r"\s*-\s*Topic$|VEVO$", "", artist or "").strip()
    title = re.sub(r"\s*[\(\[][^\)\]]*(official|video|audio|lyrics?|visuali[sz]er)[^\)\]]*[\)\]]", "", title or "",
                   flags=re.I).strip()
    left, dash, right = title.partition(" - ")
    if dash and left.replace(" ", "").lower() == artist.replace(" ", "").lower():
        title = right.strip()
    return title, artist


# Video thumbnails are 16:9 and the cover lock only likes squares, so take the middle and pretend it was always square.
def center_square(img):
    side = min(img.width(), img.height())
    return img.copy(QRect((img.width() - side) // 2, (img.height() - side) // 2, side, side))
