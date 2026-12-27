"""New Year's 2027 Design: countdown, ball drop, the midnight transition and the fireworks."""
import math
import random
from datetime import datetime

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFontMetricsF, QLinearGradient, QPainterPath

from .gfx import star_poly, CENTER, H, NOBRUSH, W, clamp, clock_now, fill, font, glow, mix, pen, poly, qc, wh

TARGET = datetime(2027, 1, 1)
HEAVY_SECS = 3600
# the 2027 pop-up has the sky to itself until it has faded out
FIRE_DELAY = 10
# how long a counter digit takes to change, and how far it travels (share of the number area)
ROLL_SECS = .8
ROLL_DRIFT = .68
# depth of the soft edge: 1 fades all the way in to where a digit rests, 0 is a hard cut
MELT = .6
# length of the all-out opening that follows
BARRAGE_SECS = 15
# The whole New Year design uses only these: red, violet, blue and two near-whites. The song colour is not used.
NY_RED, NY_VIOLET, NY_BLUE = QColor(208, 98, 132), QColor(146, 120, 208), QColor(98, 136, 200)
NY_ICE, NY_LILAC = QColor(226, 224, 240), QColor(186, 176, 220)
# Fireworks stay brighter than the panel so the midnight show still pops
COLORS = [QColor(255, 82, 122), QColor(166, 112, 255), QColor(82, 148, 255), NY_ICE, QColor(255, 140, 190), QColor(130, 200, 255)]
# (second in the 30 s cycle, formation)
SHOW = ((0, "boom"), (1.5, "flock"), (3, "sweep"), (5, "flock"), (8.5, "small"), (11, "small"), (13, "giant"),
        (14.2, "boom"), (16.5, "hearts"), (18.5, "mirror"), (20.8, "small"), (22, "stars"), (23.5, "palms"),
        (25.5, "flock"), (26.5, "sweep"), (27.8, "boom"))


# Seconds left until 2027. Goes negative once the party has started.
def secs_to_ny():
    return (TARGET - clock_now()).total_seconds()


# The New Year design, mixed into the panel. Handle with sparklers.
class NewYear:
    # All the fireworks bookkeeping and the decorations, set out before the first guest arrives.
    def init_newyear(self):
        rnd = random.Random(2027)
        self.ny_secs = secs_to_ny()
        self.ny_next = 0.0
        self.ny_barrage = 0.0
        self.ny_rockets, self.ny_sparks, self.ny_prev = [], [], None
        self.ny_roll = {}
        self.ny_stars = [(rnd.uniform(0, W), rnd.uniform(4, 200), rnd.uniform(.5, 1.4), rnd.uniform(0, 6))
                         for _ in range(45)]
        # White blossoms around the edges: (x, y, radius, opacity, phase)
        self.ny_blooms = ((22, 250, 26, 17, 0), (362, 228, 19, 15, 2.1), (112, 24, 11, 14, 4.0), (366, 72, 13, 12, 1.2),
                          (10, 150, 10, 13, 3.1), (352, 348, 30, 15, 5.0), (40, 356, 15, 12, 2.6), (232, 252, 9, 11, .7))
        # The blossoms' party guests: (kind, x, y, radius, opacity, phase). Parked in the gaps the flowers left.
        self.ny_shapes = (("year", 325, 241, 17, 17, .5), ("clock", 16, 316, 11, 15, 3.3), ("toast", 192, 26, 10, 16, 5.2),
                          ("burst", 78, 236, 10, 13, .4), ("burst", 300, 98, 11, 13, 2.7), ("burst", 372, 152, 10, 14, 4.4),
                          ("bubble", 372, 292, 7, 14, .2), ("bubble", 360, 308, 4, 17, 1.9), ("bubble", 28, 204, 5, 13, 3.8))
        self.ny_confetti = [(rnd.uniform(0, W), rnd.uniform(0, H), rnd.uniform(14, 34), rnd.uniform(0, 6),
                             rnd.choice(COLORS)) for _ in range(34)]

    # Send up one rocket. Anything not specified (colour, kind) is left to fate.
    def _ny_launch(self, x, y, size=1.0, kind=None, col=None, delay=0.0):
        self.ny_rockets.append([x, H, random.uniform(-14, 14), y, -delay / .7, col or random.choice(COLORS),
                                random.randrange(4) if kind is None else kind, int(22 + 24 * size), size])

    # One formation of the show. "keep" thins it out after the first hour.
    def _ny_formation(self, name, keep):
        R = random.uniform
        if name == "flock":
            shots = [(R(30, 350), R(30, 220), R(.35, .65), None, None, R(0, 1.3)) for _ in range(10)]
        elif name == "boom":
            shots = [(x, y, 1.6, k, None, d) for x, y, k, d in ((90, 110, 0, 0), (290, 100, 1, .25), (190, 70, 2, .55))]
        elif name == "sweep":
            shots = [(35 + i * 52, 120 - 60 * math.sin(i / 6 * math.pi), .7, 0, COLORS[i % len(COLORS)], i * .2)
                     for i in range(7)]
        elif name == "mirror":
            shots = [(W / 2 + side * (165 - i * 45), 190 - i * 40, .8, 3 if i % 2 else 1, COLORS[i], i * .35)
                     for i in range(4) for side in (-1, 1)]
        elif name == "giant":
            shots = [(190, 100, 2.1, 6, NY_VIOLET, 0)]
            shots += [(190 + 140 * math.cos(i), 110 + 75 * math.sin(i), .4, 3, None, 1.0 + i * .08) for i in range(6)]
        elif name == "hearts":
            shots = [(x, y, 1.0, 4, NY_RED, d) for x, y, d in ((80, 120, 0), (300, 120, .2), (190, 80, .6))]
        elif name == "stars":
            shots = [(60 + i * 87, 70 + 70 * (i % 2), .9, 5, COLORS[i], i * .3) for i in range(4)]
        elif name == "palms":
            shots = [(x, 130, 1.2, 7, NY_RED, i * .3) for i, x in enumerate((70, 190, 310))]
        else:
            # single small one
            shots = [(R(50, 330), R(50, 200), R(.35, .6), None, None, 0)]
        for i, shot in enumerate(shots):
            if i % keep == 0:
                self._ny_launch(*shot)

    # ----- simulation -----
    def tick_newyear(self, dt):
        self.ny_secs = secs_to_ny()
        since = -self.ny_secs
        # the first hour plays regardless
        if not (self.fireworks_on or 0 <= since < HEAVY_SECS):
            self.ny_rockets, self.ny_sparks, self.ny_prev = [], [], None
            return
        # seconds since the fireworks began
        show = since - FIRE_DELAY
        if 0 <= since < FIRE_DELAY:
            self.ny_prev, self.ny_next, self.ny_barrage = -.001, 0.0, 0.0
        if 0 <= show < BARRAGE_SECS:
            self.ny_barrage -= dt
            if self.ny_barrage <= 0:
                self.ny_barrage = random.uniform(.14, .24)
                for _ in range(random.choice((2, 3))):
                    self._ny_launch(random.uniform(25, 355), random.uniform(30, 250), random.uniform(.8, 1.6),
                                    random.choice((0, 1, 3, 5, 6, 7)))
        if 0 <= show and since < HEAVY_SECS:
            # The big show takes turns: 30 s choreographed, then 30 s spontaneous.
            clock = show % 60
            if clock < 30:
                prev = self.ny_prev if self.ny_prev is not None else clock - .001
                self.ny_prev = clock
                for at, name in SHOW:
                    if prev < at <= clock:
                        self._ny_formation(name, 1)
            else:
                self.ny_prev = -.001
                self.ny_next -= dt
                if self.ny_next <= 0:
                    self.ny_next = random.uniform(.25, .9)
                    for _ in range(random.choice((1, 1, 2, 3))):
                        self._ny_launch(random.uniform(35, 345), random.uniform(35, 230), random.uniform(.5, 1.4))
        elif since >= HEAVY_SECS and self.fireworks_mode == "show":
            # After the hour: the main event's patterns, half as thick and well spaced, with a stack now and then.
            self.ny_next -= dt
            if self.ny_next <= 0:
                self._ny_formation(random.choice(SHOW)[1], 2)
                self.ny_next = random.uniform(.6, 1.2) if random.random() < .2 else random.uniform(3.5, 6)
        elif since < 0 or since >= HEAVY_SECS:
            # Light level ("lite" after the hour), before midnight and after the first hour: one small, faint burst now and then.
            self.ny_prev = -.001
            self.ny_next -= dt
            if self.ny_next <= 0:
                self.ny_next = random.uniform(1.4, 2.8)
                self._ny_launch(random.uniform(40, 340), random.uniform(40, 200), random.uniform(.35, .55),
                                random.choice((0, 0, 1, 5)))
        alive = []
        for r in self.ny_rockets:
            r[4] += dt / .7
            if r[4] < 1:
                alive.append(r)
            else:
                self._ny_burst(r[0] + r[2], r[3], r[5], r[6], r[7], r[8])
        self.ny_rockets = alive
        for p in self.ny_sparks:
            p[4] += dt
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[2] *= 1 - 1.3 * dt
            p[3] = p[3] * (1 - 1.3 * dt) + p[8] * dt
        self.ny_sparks = [p for p in self.ny_sparks if p[4] < p[5]][-(2600 if 0 <= show < BARRAGE_SECS else 1300):]

    # kind: 0 peony, 1 double ring, 2 willow, 3 crackle, 4 heart, 5 star, 6 spiral, 7 palm
    def _ny_burst(self, x, y, col, kind, n, sc):
        for i in range(n):
            a = i * math.tau / n
            v, life, c, grav = random.uniform(45, 130), random.uniform(1.3, 2.1), col, 40
            vx, vy = math.cos(a), math.sin(a)
            if kind == 1:
                v, c = (95, col) if i % 2 else (52, wh())
            elif kind == 2:
                v, life, c, grav = v * .7, life * 1.6, NY_VIOLET, 70
            elif kind == 3:
                life, c = random.uniform(.4, 1.1), random.choice(COLORS)
            elif kind == 4:
                v, life, grav = 100, 2.1, 10
                vx = math.sin(a) ** 3
                vy = -(13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a)) / 16
            elif kind == 5:
                v, life, grav = 65 + 55 * abs((a * 5 / math.tau) % 1 * 2 - 1), 2.0, 10
            elif kind == 6:
                a = i * .42
                vx, vy, v, c = math.cos(a), math.sin(a), 20 + 100 * i / n, mix(col, wh(), i / n)
            elif kind == 7:
                a = (i % 8) * math.tau / 8
                vx, vy, v, life, grav = math.cos(a), math.sin(a), 35 + 90 * (i // 8) / (n // 8 + 1), 1.8, 80
            v *= sc
            self.ny_sparks.append([x, y, vx * v, vy * v, 0.0, life, 1.3 + sc, c, grav])

    # ----- painting -----
    def paint_newyear(self, p, card, ac, breath):
        since = -self.ny_secs
        self._ny_sky(p)
        # light string
        for i in range(20):
            x = 10 + i * 19
            y = 8 + 6 * math.sin(math.pi * (i % 5) / 4)
            col = (NY_RED, NY_VIOLET, NY_BLUE)[i % 3]
            on = .5 + .5 * math.sin(self.t * 4 - i * .9)
            glow(p, QPointF(x, y), 9, col, 130 * on)
            fill(p, qc(col, 140 + 110 * on))
            p.drawEllipse(QPointF(x, y), 2.4, 3)
        for x, y, v, ph, col in self.ny_confetti[:0 if since < 0 else 16]:
            p.save()
            p.translate(x + 7 * math.sin(self.t + ph), (y + v * self.t) % H)
            p.rotate((self.t * 90 + ph * 60) % 360)
            fill(p, qc(col, 170))
            p.drawRect(QRectF(-2.5, -1.2, 5, 2.4))
            p.restore()
        for draw in (self.draw_header, self.draw_art, self.draw_text, self._ny_eq, self._ny_scene,
                     self.draw_progress, self.draw_controls, self._ny_lyric_bed, self.draw_lyrics, self.draw_taps):
            draw(p)
        self._ny_veil(p)
        p.save()
        if not 0 <= since < HEAVY_SECS:
            # both quieter levels sit further back
            p.setOpacity(.55 if since < 0 or self.fireworks_mode == "lite" else .8)
        # in front of the controls so no burst hides behind the cover
        self._ny_fireworks(p)
        p.restore()
        self._ny_overlay(p)

    # Paint the rockets on their way up and the bursts they turn into. Ooh, aah.
    def _ny_fireworks(self, p):
        for x, y0, dx, y1, u, col, _, _, _ in self.ny_rockets:
            if u < 0:
                continue
            e = 1 - (1 - u) ** 2
            head = QPointF(x + dx * e, y0 + (y1 - y0) * e)
            p.setPen(pen(qc(col, 130), 1.6, True))
            p.drawLine(head, head + QPointF(-dx * .08, 18 * (1 - u) + 3))
            fill(p, wh())
            p.drawEllipse(head, 1.8, 1.8)
        for x, y, vx, vy, age, life, size, col, _ in self.ny_sparks:
            a = clamp(1 - age / life)
            p.setPen(pen(qc(col, 255 * min(1, 1.7 * a)), size * (.6 + .4 * a), True))
            p.drawLine(QPointF(x, y), QPointF(x - vx * .16, y - vy * .16))
            fill(p, qc(col.lighter(135), 255 * min(1, 1.7 * a)))
            p.drawEllipse(QPointF(x, y), size * .65, size * .65)
            if age < .12:
                glow(p, QPointF(x, y), 9, col, 60)

    # Text for the New Year scene, placed by a point, for the labels and big numbers.
    def _ny_text(self, p, rect, text, px, col, weight=700, spacing=1.0):
        p.setFont(font(px, weight, spacing))
        p.setPen(col)
        p.drawText(rect, CENTER, text)

    # Right of the equaliser: countdown ticket and ball drop before midnight, the banner afterwards
    def _ny_scene(self, p):
        s = self.ny_secs
        # party hat on the cover
        p.save()
        p.translate(24, 60)
        p.rotate(-24)
        fill(p, NY_VIOLET)
        p.drawPolygon(poly((-13, 4), (13, 4), (0, -27)))
        p.setPen(pen(NY_RED, 3, True))
        p.drawLine(QPointF(-13, 4), QPointF(13, 4))
        p.drawLine(QPointF(-7, -9), QPointF(7, -12))
        glow(p, QPointF(0, -28), 9, NY_BLUE, 200)
        fill(p, NY_ICE)
        p.drawEllipse(QPointF(0, -28), 3.5, 3.5)
        p.restore()
        if s <= 0:
            self._ny_text(p, QRectF(130, 99, 226, 14), "HAPPY NEW YEAR", 11, wh(), 600, 3)
            for i, ch in enumerate("2027"):
                self._ny_tile(p, i, ch, "", 113, 30, True)
            days, caption = 31, "CHEERS TO 2027!"
        else:
            total = math.ceil(s)
            parts = (total // 86400, total // 3600 % 24, total // 60 % 60, total % 60)
            for i, (v, unit) in enumerate(zip(parts, ("DAYS", "HOURS", "MINS", "SECS"))):
                self._ny_tile(p, i, f"{v:02}", unit, 102, 40, False)
            days = clamp(31 - s / 86400, 0, 31)
            caption = "COUNTING DOWN TO 2027"
        # December track: one tick per day, the crystal ball marks where we are
        for i in range(31):
            lit = i < days
            fill(p, qc(mix(NY_BLUE, NY_RED, i / 30), 230) if lit else wh(45))
            p.drawRoundedRect(QRectF(132 + i * 7.35, 146, 2.4, 6 if i % 7 == 3 else 4), 1, 1)
        if s > 0:
            self._ny_rocket(p, QPointF(132 + clamp(days / 31) * 214, 148), 90)
        self._ny_text(p, QRectF(130, 154, 226, 12), caption, 8, NY_LILAC, 600, 2)
        # glasses clinking on both sides of the caption
        if 0 < s <= 86400:
            tilt = 12 + 7 * max(0.0, math.sin(self.t * 3))
            for x, side in ((140, 1), (152, -1), (334, 1), (346, -1)):
                p.save()
                p.translate(x, 162)
                p.rotate(side * tilt)
                fill(p, qc(NY_RED, 220))
                p.drawPolygon(poly((-3, -8), (3, -8), (1, -1), (-1, -1)))
                p.setPen(pen(NY_ICE, 1, True))
                p.drawLine(QPointF(0, -1), QPointF(0, 4))
                p.drawLine(QPointF(-3, 4), QPointF(3, 4))
                p.restore()

    # One glass tile of the counter. A changed digit drifts down into place.
    def _ny_tile(self, p, i, value, unit, y, h, gold):
        r = QRectF(130 + i * 57.5, y, 53, h)
        old, new, at = self.ny_roll.get(i, (value, value, -1))
        if new != value:
            old, new, at = new, value, self.t
        self.ny_roll[i] = (old, new, at)
        g = QLinearGradient(r.topLeft(), r.bottomLeft())
        g.setColorAt(0, qc(mix(QColor(58, 48, 100), self.accent_cur, .2), 190))
        g.setColorAt(1, qc(mix(QColor(28, 20, 52), self.accent_cur, .12), 215))
        # one gradient shared across all four tiles
        edge = QLinearGradient(130, y, 130 + 226, y)
        for at_, col_ in ((0, NY_RED), (.5, NY_VIOLET), (1, NY_BLUE)):
            edge.setColorAt(at_, qc(col_, 200 if gold else 115))
        p.setBrush(QBrush(g))
        p.setPen(pen(QBrush(edge), 1.2))
        p.drawRoundedRect(r, 9, 9)
        u = clamp((self.t - at) / ROLL_SECS)
        num = QRectF(r.x(), y, r.width(), h - (11 if unit else 0))
        p.save()
        p.setClipRect(num)
        col = mix(NY_LILAC, wh(), .5 + .5 * math.sin(self.t * 3 - i)) if gold else wh()
        self._ny_digits(p, num, old, new, u, 24 if gold else 22, col)
        p.restore()
        if unit:
            self._ny_text(p, QRectF(r.x(), y + h - 13, r.width(), 11), unit, 7, NY_LILAC, 600, 1.5)
        p.setPen(pen(wh(35), 1))
        p.drawLine(QPointF(r.x() + 8, y + 1.5), QPointF(r.right() - 8, y + 1.5))

    # The number in a tile. Only digits that changed move: the old one sinks and fades while the new one follows it in from
    # above. Every digit gets a cell of the same width, so the number never shifts sideways. Drawn as paths so the
    # slow movement lands between pixels instead of stepping from one to the next.
    def _ny_digits(self, p, rect, old, new, u, px, col):
        f = font(px, 700)
        fm = QFontMetricsF(f)
        cell = max(fm.horizontalAdvance(d) for d in "0123456789") + 1
        left = rect.center().x() - cell * len(new) / 2
        base = rect.center().y() + fm.capHeight() / 2
        drift = rect.height() * ROLL_DRIFT
        # sine ease: starts gently, lands gently
        e = .5 - .5 * math.cos(math.pi * u)
        # where a digit rests it is solid; towards the top and bottom edge it melts away instead of being cut off
        melt = max(0.0, (rect.height() - fm.capHeight()) / 2 / rect.height()) * MELT
        for k, ch in enumerate(new):
            was = old[k] if len(old) == len(new) else ch
            layers = ((ch, 0.0, 1.0),) if was == ch or u >= 1 else ((was, drift * e, 1 - e * e), (ch, drift * (e - 1), e * (2 - e)))
            for digit, dy, alpha in layers:
                path = QPainterPath()
                path.addText(left + cell * (k + .5) - fm.horizontalAdvance(digit) / 2, base + dy, f, digit)
                g = QLinearGradient(rect.topLeft(), rect.bottomLeft())
                for at, edge in ((0, 0), (melt, 1), (1 - melt, 1), (1, 0)):
                    g.setColorAt(at, qc(col, col.alpha() * alpha * edge))
                p.fillPath(path, QBrush(g))

    # Wide mirrored light-wave, loudest in the middle
    def _ny_eq(self, p):
        for i in range(34):
            d = abs(i - 16.5) / 16.5
            v = self.eq[int(d * 5.99)] * (.55 + .45 * abs(math.sin(i * 1.7 + self.t * 3)))
            h = 1.5 + v * 9 * (1 - .45 * d)
            x = 70 + i * 7.1
            col = mix(NY_RED, NY_VIOLET, i / 16.5) if i < 16.5 else mix(NY_VIOLET, NY_BLUE, i / 16.5 - 1)
            fill(p, qc(col, 215))
            p.drawRoundedRect(QRectF(x, 196 - h, 3, h), 1.5, 1.5)
            fill(p, qc(col, 80))
            p.drawRoundedRect(QRectF(x, 197.5, 3, h * .6), 1.5, 1.5)
            fill(p, wh(60 + 180 * v))
            p.drawEllipse(QPointF(x + 1.5, 193.5 - h), 1.1, 1.1)

    # Aurora: three see-through white curtains stretched wall to wall. Bright-ish at the sides, shy in the middle where
    # the song and buttons live. Each is painted three times, fat to thin, which makes soft edges on the cheap.
    def _ny_aurora(self, p):
        p.setPen(Qt.PenStyle.NoPen)
        for base, tall, alpha, speed, ph in ((70, 90, 18, .22, 0), (170, 110, 13, .16, 2.3), (285, 95, 11, .19, 4.1)):
            xs = [-10 + i * (W + 20) / 16 for i in range(17)]
            top = [QPointF(x, base + 22 * math.sin(x * .016 + self.t * speed + ph)
                           + 9 * math.sin(x * .041 - self.t * speed * 1.7)) for x in xs]
            g = QLinearGradient(0, 0, W, 0)
            for at, k in ((0, 1), (.5, .3), (1, 1)):
                g.setColorAt(at, wh(alpha * k / 2.4))
            p.setBrush(QBrush(g))
            for thick in (1.0, .66, .34):
                upper = [QPointF(q.x(), q.y() + tall * (1 - thick) * .3) for q in top]
                lower = [QPointF(q.x(), q.y() + tall * thick + 14 * math.sin(q.x() * .023 - self.t * speed + ph))
                         for q in upper]
                path = QPainterPath(upper[0])
                for q in upper[1:] + lower[::-1]:
                    path.lineTo(q)
                path.closeSubpath()
                p.drawPath(path)

    # The blossom is the boss of the style: faint fill, slightly clearer outline, bright dot in the middle. Everything
    # floating around it borrows the same three numbers, so change them here and the whole garden follows.
    def _ny_ink(self, p, alpha):
        p.setBrush(wh(alpha))
        p.setPen(pen(wh(alpha * 1.6), .8, True))

    # The number 2027, a clock close to midnight, two glasses, a firework made of petals, or a bubble.
    def _ny_shape(self, p, kind, x, y, r, turn, alpha):
        p.save()
        p.translate(x, y)
        self._ny_ink(p, alpha)
        dot = QPointF(0, 0)
        if kind == "year":
            p.setPen(wh(alpha * 3))
            p.setFont(font(11, 600))
            p.drawText(QRectF(-r, -r, r * 2, r * 2), Qt.AlignmentFlag.AlignCenter, "2027")
            dot = None
        elif kind == "clock":
            p.drawEllipse(dot, r, r)
            p.drawLine(dot, QPointF(0, -r * .68))
            p.drawLine(dot, QPointF(-r * .3, -r * .45))
        elif kind == "toast":
            # rounded bowls, leaning in for a clink
            for side in (-1, 1):
                p.save()
                p.translate(side * r * .65, 0)
                p.rotate(-side * (14 + 2 * math.sin(self.t * 1.4)))
                bowl = QPainterPath(QPointF(-r * .36, -r))
                bowl.lineTo(r * .36, -r)
                bowl.cubicTo(r * .42, -r * .2, r * .18, 0, 0, 0)
                bowl.cubicTo(-r * .18, 0, -r * .42, -r * .2, -r * .36, -r)
                p.drawPath(bowl)
                p.drawLine(QPointF(0, 0), QPointF(0, r * .7))
                p.drawLine(QPointF(-r * .3, r * .7), QPointF(r * .3, r * .7))
                p.restore()
            dot = QPointF(0, -r * 1.2)
        elif kind == "bubble":
            p.drawEllipse(dot, r, r)
            dot = QPointF(-r * .35, -r * .35)
        else:
            p.rotate(turn)
            petal = QPainterPath(QPointF(0, -r * .25))
            petal.cubicTo(-r * .3, -r * .6, -r * .2, -r, 0, -r)
            petal.cubicTo(r * .2, -r, r * .3, -r * .6, 0, -r * .25)
            for _ in range(8):
                p.drawPath(petal)
                p.rotate(45)
        if dot is not None:
            fill(p, wh(alpha * 2.4))
            p.drawEllipse(dot, r * .1, r * .1)
        p.restore()

    # Indigo night fading through violet to a deep wine red, with aurora, stars, blossoms and other drifting white things
    def _ny_sky(self, p):
        g = QLinearGradient(0, 0, W * .35, H)
        # the cover tints the night, as in the Christmas design
        ac = self.accent_cur
        g.setColorAt(0, mix(QColor(15, 17, 40), ac, .22))
        g.setColorAt(.55, mix(QColor(28, 20, 50), ac, .12))
        g.setColorAt(1, mix(QColor(46, 20, 44), ac, .08))
        p.fillRect(QRectF(0, 0, W, H), g)
        glow(p, QPointF(66, 104), 190, ac, 75)
        glow(p, QPointF(W - 20, H - 40), 200, NY_RED, 22)
        self._ny_aurora(p)
        for kind, x, y, r, a, ph in self.ny_shapes:
            self._ny_shape(p, kind, x + 2.5 * math.sin(self.t * .35 + ph), y + 3 * math.sin(self.t * .28 + ph * 2), r,
                           self.t * 3 + ph * 40, (a + 3 * math.sin(self.t * .7 + ph)) * .85)
        for x, y, r, a, ph in self.ny_blooms:
            self._ny_blossom(p, x + 2.5 * math.sin(self.t * .35 + ph), y + 3 * math.sin(self.t * .28 + ph * 2), r,
                             self.t * 3 + ph * 40, (a + 3 * math.sin(self.t * .7 + ph)) * .85)
        for x, y, r, ph in self.ny_stars[:24]:
            fill(p, wh(15 + 60 * abs(math.sin(self.t * .9 + ph))))
            if r > 1.2:
                p.drawPolygon(star_poly(x, y, r * 2.6, r * .6, 4))
            else:
                p.drawEllipse(QPointF(x, y), r * .7, r * .7)
        moon = QPointF(318, 36)
        glow(p, moon, 24, NY_LILAC, 50)
        shape, bite = QPainterPath(), QPainterPath()
        shape.addEllipse(moon, 10, 10)
        bite.addEllipse(moon + QPointF(5, -4), 9, 9)
        fill(p, NY_ICE)
        p.drawPath(shape.subtracted(bite))

    # A five-petal blossom: a faint fill with a slightly clearer outline
    def _ny_blossom(self, p, x, y, r, turn, alpha):
        petal = QPainterPath(QPointF(0, 0))
        petal.cubicTo(-r * .75, -r * .45, -r * .45, -r * 1.15, -r * .08, -r * .92)
        petal.lineTo(0, -r * .82)
        petal.lineTo(r * .08, -r * .92)
        petal.cubicTo(r * .45, -r * 1.15, r * .75, -r * .45, 0, 0)
        p.save()
        p.translate(x, y)
        p.rotate(turn)
        p.setBrush(wh(alpha))
        p.setPen(pen(wh(alpha * 1.6), .8))
        for _ in range(5):
            p.drawPath(petal)
            p.rotate(72)
        fill(p, wh(alpha * 2.4))
        p.drawEllipse(QPointF(0, 0), r * .1, r * .1)
        p.restore()

    # Progress marker: a small comet of light with a fading tail, in the colours of the track
    def _ny_rocket(self, p, at, turn):
        tail = QPainterPath(at + QPointF(0, -3.5))
        tail.quadTo(at + QPointF(-14, -2), at + QPointF(-30, 0))
        tail.quadTo(at + QPointF(-14, 2), at + QPointF(0, 3.5))
        g = QLinearGradient(at + QPointF(-30, 0), at)
        g.setColorAt(0, qc(NY_BLUE, 0))
        g.setColorAt(.6, qc(NY_VIOLET, 170))
        g.setColorAt(1, NY_RED)
        fill(p, QBrush(g))
        p.drawPath(tail)
        glow(p, at, 11, NY_RED, 170 + 60 * math.sin(self.t * 4))
        fill(p, wh())
        p.drawPolygon(star_poly(at.x(), at.y(), 6 + math.sin(self.t * 5), 2, 4))

    # The big 2027 badge. It only gets one entrance, so it makes it count.
    def _ny_emblem(self, p, cx, cy, k):
        p.save()
        p.translate(cx, cy)
        p.scale(k, k)
        g = QLinearGradient(0, -20, 0, 20)
        g.setColorAt(0, NY_ICE)
        g.setColorAt(1, NY_VIOLET)
        path = QPainterPath()
        for x in (-48, 20):
            path.moveTo(x + 2, -6)
            path.cubicTo(x + 3, -20, x + 28, -20, x + 27, -5)
            path.cubicTo(x + 26, 5, x + 4, 8, x, 17)
            path.lineTo(x + 22, 17)
        path.moveTo(37, -16)
        path.lineTo(62, -16)
        path.quadTo(49, 1, 45, 17)
        p.setBrush(NOBRUSH)
        p.setPen(pen(QBrush(g), 2.1, True))
        p.drawPath(path)
        p.setBrush(QColor(20, 14, 56, 235))
        p.drawEllipse(QPointF(0, 0), 21, 21)
        for i, word in enumerate(("HAPPY", "NEW", "YEAR")):
            self._ny_text(p, QRectF(-21, -12 + i * 8, 42, 8), word, 7, NY_LILAC, 500, 1.6)
        p.restore()



    # Glass plate for the lyrics, edged like the countdown tiles
    def _ny_lyric_bed(self, p):
        box = self.lyric_rect()
        fl = QLinearGradient(box.topLeft(), box.bottomLeft())
        fl.setColorAt(0, qc(mix(QColor(58, 48, 100), self.accent_cur, .2), 100))
        fl.setColorAt(1, qc(mix(QColor(26, 18, 50), self.accent_cur, .12), 170))
        edge = QLinearGradient(box.topLeft(), box.topRight())
        for at, col in ((0, NY_RED), (.5, NY_VIOLET), (1, NY_BLUE)):
            edge.setColorAt(at, qc(col, 95))
        p.setBrush(QBrush(fl))
        p.setPen(pen(QBrush(edge), 1.2))
        p.drawRoundedRect(box, 14, 14)

    # Volume dial drawn as a firework: rays light up red to violet to blue, a star rides the tip, a blossom turns inside
    def _ny_volume(self, p, ar):
        c, N = self.hud_c, 27
        path = QPainterPath()
        path.addRoundedRect(ar, self.art_r, self.art_r)
        p.save()
        p.setClipPath(path)
        p.setOpacity(self.hud)
        g = QLinearGradient(ar.topLeft(), ar.bottomLeft())
        g.setColorAt(0, qc(mix(QColor(34, 28, 68), self.accent_cur, .24), 240))
        g.setColorAt(1, QColor(22, 14, 36, 246))
        p.fillPath(path, g)
        frac = 0.0 if self.muted else self.vol
        glow(p, c, 30 + 16 * frac, NY_VIOLET, 40 + 50 * frac)
        self._ny_blossom(p, c.x(), c.y(), 27 + 1.5 * math.sin(self.t * 2), self.t * 14 + frac * 144, 17)
        lit = frac * N
        for i in range(N):
            u = i / (N - 1)
            a = math.radians(135 + 270 * u)
            d = QPointF(math.cos(a), math.sin(a))
            on = clamp(lit - i)
            col = mix(NY_RED, NY_VIOLET, u * 2) if u < .5 else mix(NY_VIOLET, NY_BLUE, u * 2 - 1)
            wave = .5 + .5 * math.sin(self.t * 5 - i * .55)
            end = 35 + on * (4 + 2.5 * wave)
            p.setPen(pen(mix(wh(34), col.lighter(112), on), 2.2, True))
            p.drawLine(c + d * 31, c + d * end)
            if on > .5:
                fill(p, wh(70 + 130 * wave))
                p.drawEllipse(c + d * (end + 3), 1, 1)
        a = math.radians(135 + 270 * frac)
        tip = c + QPointF(math.cos(a), math.sin(a)) * 36
        glow(p, tip, 11, NY_ICE, 150)
        fill(p, wh())
        p.drawPolygon(star_poly(tip.x(), tip.y(), 6.5 + math.sin(self.t * 6), 1.8, 4))
        quiet = self.muted or self.vol <= .001
        self._ny_text(p, QRectF(ar.x(), c.y() - 17, ar.width(), 28), "MUTE" if quiet else str(round(self.vol * 100)),
                      19 if quiet else 26, wh())
        self._ny_text(p, QRectF(ar.x(), c.y() + 10, ar.width(), 10), "VOLUME", 7, NY_LILAC, 600, 1.6)
        hint = "NEEDS PYCAW" if not self.volume.supported else ("CLICK / SCROLL" if self.vol_avail else "PLAY A SONG")
        self._ny_text(p, QRectF(ar.x(), ar.bottom() - 12, ar.width(), 10), hint, 6, wh(110), 500, 1.2)
        p.restore()

    # Speaker button with firework sparks instead of the Christmas bell
    def draw_ny_speaker(self, p, color, quiet):
        fill(p, color)
        p.drawPolygon(poly((-9, -3.5), (-5, -3.5), (1, -9), (1, 9), (-5, 3.5), (-9, 3.5)))
        if quiet:
            p.setPen(pen(NY_RED, 1.8, True))
            p.drawLine(QPointF(4, -4), QPointF(11, 4))
            p.drawLine(QPointF(4, 4), QPointF(11, -4))
            return
        for n, deg in enumerate((0, -35, 35)[:1 if self.vol <= .34 else 3]):
            a = math.radians(deg)
            d = QPointF(math.cos(a), math.sin(a))
            p.setPen(pen((NY_VIOLET, NY_BLUE, NY_RED)[n], 1.8, True))
            p.drawLine(QPointF(1, 0) + d * 4, QPointF(1, 0) + d * (9 if self.vol <= .67 else 11))

    # At zero the panel dims behind the show: flash, two shockwaves, rays, then the 2027 emblem springs in over the fireworks.
    def _ny_veil(self, p):
        s = self.ny_secs
        if -10 < s <= 0:
            k = clamp((10 + s) / 1.5)
        else:
            return
        p.fillRect(QRectF(0, 0, W, H), QColor(12, 9, 30, int(215 * k)))

    # The very top layer, painted last so nothing photobombs it.
    def _ny_overlay(self, p):
        s, c = self.ny_secs, QPointF(W / 2, 168)
        t = -s
        if not 0 <= t < 10:
            return
        p.save()
        fade = clamp((10 - t) / 1.5)
        p.setOpacity(fade)
        glow(p, c, 190, NY_VIOLET, 90)
        # slow rays behind the emblem
        for i in range(16):
            a = i * math.tau / 16 + t * .18
            p.setPen(pen(qc((NY_RED, NY_VIOLET, NY_BLUE, NY_ICE)[i % 4], 55 * clamp(t)), 2, True))
            p.drawLine(c + QPointF(math.cos(a), math.sin(a)) * 80, c + QPointF(math.cos(a), math.sin(a)) * 190)
        p.setBrush(NOBRUSH)
        for delay, col in ((0, NY_ICE), (.25, NY_RED), (.5, NY_BLUE)):
            u = (t - delay) / 1.2
            if 0 < u < 1:
                r = 20 + 260 * (1 - (1 - u) ** 3)
                p.setPen(pen(qc(col, 230 * (1 - u)), 4 * (1 - u) + 1))
                p.drawEllipse(c, r, r)
        k = clamp(t / .9)
        # ease out with a small overshoot
        spring = 1 + 2.7 * (k - 1) ** 3 + 1.7 * (k - 1) ** 2
        if spring > .05:
            self._ny_emblem(p, W / 2 - 16, c.y(), 2.3 * spring + .04 * math.sin(t * 3))
        p.setOpacity(fade * clamp((t - .8) / .6))
        self._ny_text(p, QRectF(0, c.y() + 68, W, 24), "CHEERS TO A NEW YEAR", 14, wh(), 600, 4)
        p.restore()
        if t < .7:
            p.fillRect(QRectF(0, 0, W, H), QColor(226, 220, 255, int(200 * (1 - t / .7) ** 2)))
