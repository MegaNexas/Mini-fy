"""Shared drawing bits: palette, per-design layout, fonts and tiny paint helpers."""
import math
import os
from datetime import date, datetime, timedelta

from PyQt6.QtCore import Qt, QPointF, QRectF
from PyQt6.QtGui import QBrush, QColor, QFont, QFontDatabase, QPainterPath, QPen, QPolygonF, QRadialGradient

from .config import FONT_DIR

# short names for the long Qt enums used all over the painting code
NOPEN, NOBRUSH = Qt.PenStyle.NoPen, Qt.BrushStyle.NoBrush
CENTER = Qt.AlignmentFlag.AlignCenter
LEFT = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
RIGHT = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
CLIP = Qt.ClipOperation.IntersectClip

# --- Layout: card size + the margin around it (that margin is where the outer glow gets painted)
W, H, M = 380, 350, 16

# --- Palette. XMAS is the cycle the bulbs/lights use (red, green, gold, blue)
RED, GREEN, GOLD = QColor(230, 57, 70), QColor(46, 196, 110), QColor(255, 200, 87)
XMAS = [RED, GREEN, GOLD, QColor(90, 170, 255)]
NEUTRAL = QColor(104, 118, 150)      # accent when a song has no cover (otherwise it would go christmas red)

# sleigh route for the countdown: x start/end, base y, arc height. TREE_X = the little tree at its end
ARC_X0, ARC_X1, ARC_Y, ARC_A = 254.0, 316.0, 145.0, 17.0
TREE_X = 350.0


def _layout(art, art_r, prog_x, prog_y, btn_y, dx, play_r, side, hud_r):
    """Everything that differs between designs. Drawing AND hit-testing read this, so never hardcode coords elsewhere.
    art = cover rect, prog = (x0, x1, y) of the bar, btns = name -> (centre, radius)."""
    c = W / 2
    return dict(art=art, art_r=art_r, prog=(prog_x, W - prog_x, prog_y), hud_r=hud_r, btns={
        "prev": (QPointF(c - dx, btn_y), 18), "play": (QPointF(c, btn_y), play_r),
        "next": (QPointF(c + dx, btn_y), 18), "vol": (QPointF(44, btn_y), 16),
        "side": (QPointF(*side), 12)})


LAYOUT = {
    "christmas": _layout(QRectF(18, 56, 96, 96), 14, 18.0, 176.0, 236, 74, 27, (W - 28, 36), 37.0),
    "regular": _layout(QRectF((W - 112) / 2, 22, 112, 112), 20, 36.0, 208.0, 252, 70, 26, (W - 26, 26), 40.0),
}

# ---------------------------------------------------------------- Fonts (Oswald, bundled, nothing to install)
OSWALD = {400: "Oswald-Regular.ttf", 500: "Oswald-Medium.ttf", 600: "Oswald-SemiBold.ttf", 700: "Oswald-Bold.ttf"}
_family = {}                  # weight -> family name Qt gave us for that .ttf
FALLBACK_FONT = "Segoe UI"    # only used if /fonts got deleted


def load_fonts():
    for weight, name in OSWALD.items():
        fid = QFontDatabase.addApplicationFont(os.path.join(FONT_DIR, name))
        fams = QFontDatabase.applicationFontFamilies(fid) if fid >= 0 else []
        if fams:
            _family[weight] = fams[0]


def font(px, weight=400, spacing=None):
    """The one place that builds a QFont. weight snaps to the nearest bundled Oswald file,
    spacing = extra letter spacing in px (keeps small condensed text readable)."""
    if _family:
        weight = min(_family, key=lambda k: abs(k - weight))
        f = QFont(_family[weight])
        if _family[weight] == "Oswald":           # Qt hands back ONE family name for all files -> set the weight by hand
            f.setWeight(QFont.Weight(weight))
    else:
        f = QFont(FALLBACK_FONT); f.setWeight(QFont.Weight(weight))
    f.setPixelSize(round(px))
    f.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
    if spacing is not None:
        f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, spacing)
    return f


# ---------------------------------------------------------------- Helpers
def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def fmt(s): s = int(max(0, s)); return f"{s // 60}:{s % 60:02d}"
def wh(a=255): return QColor(255, 255, 255, int(clamp(a, 0, 255)))


def ease_out_back(t):
    """Overshoot easing, gives the pop-in on cover and text."""
    return 1 + 2.70158 * (t - 1) ** 3 + 1.70158 * (t - 1) ** 2


def qc(c, a=None):
    """Copy of a colour with a new alpha (0-255), clamped so it never throws."""
    c = QColor(c)
    if a is not None: c.setAlpha(int(clamp(a, 0, 255)))
    return c


def mix(a, b, t):
    """Blend colour a -> b by t, alpha included."""
    return QColor(*[int(x + (y - x) * t) for x, y in
                    ((a.red(), b.red()), (a.green(), b.green()), (a.blue(), b.blue()), (a.alpha(), b.alpha()))])


def pen(color, w=1.0, round_=False):
    return QPen(color, w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin) if round_ \
        else QPen(color, w)


def fill(p, brush):
    """No outline, just a fill. Used before nearly every shape."""
    p.setPen(NOPEN); p.setBrush(brush)


def glow(p, c, r, color, a):
    """Soft radial glow: colour at alpha a in the middle, fading to nothing at radius r."""
    rg = QRadialGradient(c, r); rg.setColorAt(0, qc(color, a)); rg.setColorAt(1, qc(color, 0))
    fill(p, QBrush(rg)); p.drawEllipse(c, r, r)


def poly(*pts): return QPolygonF([QPointF(x, y) for x, y in pts])


# --- The clock. Everything Christmas reads the time through clock_now() so `--date=...` can fake it for previews
CLOCK_HOURS = 48          # inside the last 48h before Dec 25 00:00 the gift tag shows a live HH:MM:SS instead of "N DAYS"
_clock_shift = timedelta(0)


def set_fake_now(dt):
    """Pretend it is `dt` right now. The fake clock keeps ticking, so the seconds still count down."""
    global _clock_shift
    _clock_shift = dt - datetime.now()


def clock_now():
    return datetime.now() + _clock_shift


def days_to_xmas():
    """Days until Dec 25 of THIS year, negative after Christmas (scene switches to 'happy holidays').
    Exactly 1 = Dec 24 = Christmas Eve, that's what turns the grand Eve scene on."""
    today = clock_now().date()
    return (date(today.year, 12, 25) - today).days


def secs_to_xmas():
    """Seconds until Dec 25 00:00 (local time). Negative once Christmas Day has started."""
    n = clock_now()
    return (datetime(n.year, 12, 25) - n).total_seconds()


def star_poly(cx, cy, ro, ri, n=5):
    """n-point star, used for the tree topper and the gift tag."""
    return QPolygonF([QPointF(cx + (ro if i % 2 == 0 else ri) * math.cos(-math.pi / 2 + i * math.pi / n),
                              cy + (ro if i % 2 == 0 else ri) * math.sin(-math.pi / 2 + i * math.pi / n))
                      for i in range(n * 2)])


def vol_waves(vol, quiet):
    """How many sound arcs the bell shows: 0 (muted) to 3."""
    return 0 if quiet else (1 if vol <= 0.34 else (2 if vol <= 0.67 else 3))


def draw_bell(p, s, color, waves=0, quiet=False):
    """Bell icon, origin = centre. waves = 0..3 sound arcs, quiet = red slash for mute."""
    p.save()
    k = lambda *v: [x * s for x in v]
    body = QPainterPath(); body.moveTo(*k(-0.9, 0.55))
    body.cubicTo(*k(-0.55, 0.35, -0.6, -0.1, -0.5, -0.35))
    body.cubicTo(*k(-0.4, -0.78, 0.4, -0.78, 0.5, -0.35))
    body.cubicTo(*k(0.6, -0.1, 0.55, 0.35, 0.9, 0.55))
    body.closeSubpath()
    fill(p, color); p.drawPath(body)
    p.drawEllipse(QPointF(0, 0.8 * s), 0.2 * s, 0.2 * s)
    p.drawEllipse(QPointF(0, -0.9 * s), 0.13 * s, 0.13 * s)
    if waves and not quiet:
        p.setBrush(NOBRUSH); p.setPen(pen(qc(color, color.alpha() * 0.8), max(1.0, s * 0.15), True))
        for i in range(waves):
            r = s * (1.15 + 0.38 * i); box = QRectF(-r, -r, 2 * r, 2 * r)
            p.drawArc(box, -35 * 16, 70 * 16); p.drawArc(box, 145 * 16, 70 * 16)
    if quiet:
        p.setPen(pen(RED, max(1.4, s * 0.2), True))
        p.drawLine(QPointF(-1.05 * s, -s), QPointF(1.05 * s, s))
    p.restore()
