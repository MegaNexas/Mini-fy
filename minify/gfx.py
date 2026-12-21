"""Shared drawing bits: palette, per-design layout, fonts, the Christmas clock and a few tiny paint helpers."""
import math
import os
from datetime import date, datetime, timedelta

from PyQt6.QtCore import Qt, QPointF, QRectF
from PyQt6.QtGui import QBrush, QColor, QFont, QFontDatabase, QPainterPath, QPen, QPolygonF, QRadialGradient

from .config import FONT_DIR

# -_-_-_-_-_-_-_-_-_-_-_-_-_-   Qt shortcuts   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

# Short names for the long Qt enums that the painting code uses all over the place.
NOPEN, NOBRUSH = Qt.PenStyle.NoPen, Qt.BrushStyle.NoBrush
CENTER = Qt.AlignmentFlag.AlignCenter
LEFT = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
RIGHT = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
CLIP = Qt.ClipOperation.IntersectClip

# -_-_-_-_-_-_-_-_-_-_-_-_-_-   Size and palette   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

# W x H is the card itself, M is the transparent margin the window keeps around it. The margin is where the outer glow
# lives AND where the card has room to tilt and grow while it is being dragged, so do not shrink it without checking the
# worst case in Painter.paintEvent (4 degrees of tilt plus a 5.5% bigger card needs roughly 23 px, and the glow wants a
# few more px on top of that).
W, H, M = 380, 350, 32

# RED / GREEN / GOLD are the Christmas colours, XMAS is the order the bulbs and tree lights cycle through. NEUTRAL is the
# accent used when a song has no cover, otherwise the panel would turn Christmas red for no reason.
RED, GREEN, GOLD = QColor(230, 57, 70), QColor(46, 196, 110), QColor(255, 200, 87)
XMAS = [RED, GREEN, GOLD, QColor(90, 170, 255)]
NEUTRAL = QColor(104, 118, 150)

# The sleigh route of the countdown: x start / x end, base y and the height of the arc. TREE_X is the little tree that
# sits at the end of the route.
ARC_X0, ARC_X1, ARC_Y, ARC_A = 254.0, 316.0, 145.0, 17.0
TREE_X = 350.0


# -_-_-_-_-_-_-_-_-_-_-_-_-_-   Layout   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

# Everything that differs between the two designs lives in one dict per design. Drawing AND hit-testing both read it, so
# never hardcode coordinates anywhere else. art = the cover rect, prog = (x start, x end, y) of the progress bar and
# btns = button name -> (centre, radius). The play button is always centred, prev / next sit dx away from it.
def _layout(art, art_r, prog_x, prog_y, btn_y, dx, play_r, side, hud_r):
    c = W / 2
    return dict(art=art, art_r=art_r, prog=(prog_x, W - prog_x, prog_y), hud_r=hud_r, btns={
        "prev": (QPointF(c - dx, btn_y), 18), "play": (QPointF(c, btn_y), play_r),
        "next": (QPointF(c + dx, btn_y), 18), "vol": (QPointF(44, btn_y), 16),
        "side": (QPointF(*side), 12)})


LAYOUT = {
    "christmas": _layout(QRectF(18, 56, 96, 96), 14, 18.0, 176.0, 236, 74, 27, (W - 28, 36), 37.0),
    "regular": _layout(QRectF((W - 112) / 2, 22, 112, 112), 20, 36.0, 208.0, 252, 70, 26, (W - 26, 26), 40.0),
}


# -_-_-_-_-_-_-_-_-_-_-_-_-_-   Fonts   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

# Oswald is bundled in /fonts so nothing has to be installed. _family remembers, per weight, the family name Qt gave
# back for that file. FALLBACK_FONT is only used if the fonts folder got deleted.
OSWALD = {400: "Oswald-Regular.ttf", 500: "Oswald-Medium.ttf", 600: "Oswald-SemiBold.ttf", 700: "Oswald-Bold.ttf"}
_family = {}
FALLBACK_FONT = "Segoe UI"


# Register every bundled Oswald file with Qt. Must run after the QApplication exists.
def load_fonts():
    for weight, name in OSWALD.items():
        fid = QFontDatabase.addApplicationFont(os.path.join(FONT_DIR, name))
        fams = QFontDatabase.applicationFontFamilies(fid) if fid >= 0 else []
        if fams:
            _family[weight] = fams[0]


# The one place that builds a QFont. The weight snaps to the nearest bundled file. Qt hands back a single family name
# ("Oswald") for all four files, so in that case the weight has to be set by hand. spacing is extra letter spacing in px,
# which keeps small condensed text readable.
def font(px, weight=400, spacing=None):
    if _family:
        weight = min(_family, key=lambda k: abs(k - weight))
        f = QFont(_family[weight])
        if _family[weight] == "Oswald":
            f.setWeight(QFont.Weight(weight))
    else:
        f = QFont(FALLBACK_FONT)
        f.setWeight(QFont.Weight(weight))
    f.setPixelSize(round(px))
    f.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
    if spacing is not None:
        f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, spacing)
    return f


# -_-_-_-_-_-_-_-_-_-_-_-_-_-   Small helpers   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

# Keep x between a and b (0..1 by default).
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


# Seconds -> "m:ss", never negative.
def fmt(s):
    s = int(max(0, s))
    return f"{s // 60}:{s % 60:02d}"


# White with a given alpha, clamped so a wild animation value can never throw.
def wh(a=255):
    return QColor(255, 255, 255, int(clamp(a, 0, 255)))


# Easing with a small overshoot at the end. This is the "pop-in" of the cover and the text.
def ease_out_back(t):
    return 1 + 2.70158 * (t - 1) ** 3 + 1.70158 * (t - 1) ** 2


# Copy of a colour with a new alpha (0-255).
def qc(c, a=None):
    c = QColor(c)
    if a is not None:
        c.setAlpha(int(clamp(a, 0, 255)))
    return c


# Blend colour a towards colour b by t (0..1), alpha included.
def mix(a, b, t):
    return QColor(*[int(x + (y - x) * t) for x, y in
                    ((a.red(), b.red()), (a.green(), b.green()), (a.blue(), b.blue()), (a.alpha(), b.alpha()))])


# Pen shortcut. round_=True gives round caps and joins, which is what every icon stroke wants.
def pen(color, w=1.0, round_=False):
    if round_:
        return QPen(color, w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    return QPen(color, w)


# No outline, just a fill. Used before nearly every shape.
def fill(p, brush):
    p.setPen(NOPEN)
    p.setBrush(brush)


# Soft radial glow: the colour at alpha a in the middle, fading to nothing at radius r.
def glow(p, c, r, color, a):
    rg = QRadialGradient(c, r)
    rg.setColorAt(0, qc(color, a))
    rg.setColorAt(1, qc(color, 0))
    fill(p, QBrush(rg))
    p.drawEllipse(c, r, r)


# Polygon from plain (x, y) tuples.
def poly(*pts):
    return QPolygonF([QPointF(x, y) for x, y in pts])


# n-point star, used for the tree topper and the gift tag.
def star_poly(cx, cy, ro, ri, n=5):
    return QPolygonF([QPointF(cx + (ro if i % 2 == 0 else ri) * math.cos(-math.pi / 2 + i * math.pi / n),
                              cy + (ro if i % 2 == 0 else ri) * math.sin(-math.pi / 2 + i * math.pi / n))
                      for i in range(n * 2)])


# -_-_-_-_-_-_-_-_-_-_-_-_-_-   Christmas clock   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

# Everything Christmas reads the time through clock_now(), never datetime.now() directly. That is what lets the
# --date=... start option fake the date to preview the countdown clock and the Christmas Eve scene any day of the year.
# CLOCK_HOURS is how long before Dec 25 00:00 the gift tag switches from "N DAYS" to a live HH:MM:SS.
CLOCK_HOURS = 48
_clock_shift = timedelta(0)


# Pretend it is `dt` right now. Only the offset is stored, so the fake clock keeps ticking and the seconds still count.
def set_fake_now(dt):
    global _clock_shift
    _clock_shift = dt - datetime.now()


def clock_now():
    return datetime.now() + _clock_shift


# Days until Dec 25 of THIS year, negative after Christmas (the scene then says "happy holidays"). Exactly 1 means it is
# Dec 24, Christmas Eve, which is what switches the grand Eve scene on.
def days_to_xmas():
    today = clock_now().date()
    return (date(today.year, 12, 25) - today).days


# Seconds until Dec 25 00:00 local time, negative once Christmas Day has started.
def secs_to_xmas():
    n = clock_now()
    return (datetime(n.year, 12, 25) - n).total_seconds()


# -_-_-_-_-_-_-_-_-_-_-_-_-_-   Bell icon   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

# How many sound arcs the bell shows for a volume: 0 when muted, then 1 to 3.
def vol_waves(vol, quiet):
    return 0 if quiet else (1 if vol <= 0.34 else (2 if vol <= 0.67 else 3))


# The bell icon, drawn around the origin so the caller can translate / rotate / scale freely. waves = 0..3 sound arcs on
# both sides, quiet = a red slash for mute. All coordinates are fractions of s, so the icon scales with it.
def draw_bell(p, s, color, waves=0, quiet=False):
    p.save()
    k = lambda *v: [x * s for x in v]
    body = QPainterPath()
    body.moveTo(*k(-0.9, 0.55))
    body.cubicTo(*k(-0.55, 0.35, -0.6, -0.1, -0.5, -0.35))
    body.cubicTo(*k(-0.4, -0.78, 0.4, -0.78, 0.5, -0.35))
    body.cubicTo(*k(0.6, -0.1, 0.55, 0.35, 0.9, 0.55))
    body.closeSubpath()
    fill(p, color)
    p.drawPath(body)
    p.drawEllipse(QPointF(0, 0.8 * s), 0.2 * s, 0.2 * s)
    p.drawEllipse(QPointF(0, -0.9 * s), 0.13 * s, 0.13 * s)
    if waves and not quiet:
        p.setBrush(NOBRUSH)
        p.setPen(pen(qc(color, color.alpha() * 0.8), max(1.0, s * 0.15), True))
        for i in range(waves):
            r = s * (1.15 + 0.38 * i)
            box = QRectF(-r, -r, 2 * r, 2 * r)
            p.drawArc(box, -35 * 16, 70 * 16)
            p.drawArc(box, 145 * 16, 70 * 16)
    if quiet:
        p.setPen(pen(RED, max(1.4, s * 0.2), True))
        p.drawLine(QPointF(-1.05 * s, -s), QPointF(1.05 * s, s))
    p.restore()
