"""All painting for the panel. Mixed into Overlay (overlay.py), which owns the state these methods read.
Two designs share the same pieces: 'christmas' (Christmas Holiday Design) and 'regular' (2K Player Design)."""
import math

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (QBrush, QColor, QConicalGradient, QFontMetrics, QLinearGradient, QPainter, QPainterPath,
                         QPixmap, QRadialGradient)

from .gfx import (ARC_A, ARC_X0, ARC_X1, ARC_Y, CENTER, CLIP, GOLD, GREEN, H, LEFT, M, NOBRUSH, NOPEN, RED,
                  RIGHT, TREE_X, W, XMAS, clamp, draw_bell, ease_out_back, fill, fmt, font, glow, mix, pen,
                  poly, qc, star_poly, vol_waves, wh)

SANTA_RED = QColor(204, 32, 48)
CLOCK_TAG_X0, CLOCK_TAG_W = 196, 68                  # the gift tag when it shows HH:MM:SS (the days tag is 42 wide at x=198)
CLOCK_TAG_X1 = CLOCK_TAG_X0 + CLOCK_TAG_W


class Painter:
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing |
                         QPainter.RenderHint.SmoothPixmapTransform)
        ac = self.accent_cur
        eve = self.is_eve
        breath = 0.5 + 0.5 * math.sin(self.t * 2.2) if self.playing else 0.25   # glow pulses while playing
        glow_c = mix(ac, GOLD, 0.55) if eve else ac                              # Christmas Eve: warm golden halo
        p.setBrush(NOBRUSH)
        for i in range(1, 8):                                                    # outer glow, painted in the margin
            p.setPen(pen(qc(glow_c, (34 - 4 * i) * (0.6 + 0.8 * breath) * (1.3 if eve else 1)), 2))
            p.drawRoundedRect(QRectF(M - i * 2, M - i * 2, W + 4 * i, H + 4 * i), 22 + 2 * i, 22 + 2 * i)

        p.translate(M, M)
        card = QPainterPath(); card.addRoundedRect(QRectF(0, 0, W, H), 22, 22)
        p.save(); p.setClipPath(card)
        (self._paint_christmas if self.is_xmas else self._paint_regular)(p, card, ac, breath)
        p.restore()

        p.setBrush(NOBRUSH)
        if self.is_xmas:                                   # spinning red/gold/green border (Eve: thicker, more gold, white glints)
            cg = QConicalGradient(QPointF(W / 2, H / 2), (self.t * (60 if eve else 45)) % 360)
            stops = ((0, RED), (0.17, GOLD), (0.33, wh()), (0.5, GREEN), (0.67, GOLD), (0.83, wh()), (1, RED)) if eve \
                else ((0, RED), (0.25, GOLD), (0.5, GREEN), (0.75, GOLD), (1, RED))
            for pos, col in stops:
                cg.setColorAt(pos, qc(col, 230 if eve else 210))
            p.setPen(pen(QBrush(cg), 3 if eve else 2))
            p.drawRoundedRect(QRectF(1.5, 1.5, W - 3, H - 3) if eve else QRectF(1, 1, W - 2, H - 2), 21, 21)
        else:
            p.setPen(pen(qc(ac.lighter(135), 95), 1.2)); p.drawRoundedRect(QRectF(0.6, 0.6, W - 1.2, H - 1.2), 21.4, 21.4)

    def _paint_christmas(self, p, card, ac, breath):
        eve = self.is_eve
        bg = QLinearGradient(0, 0, 0, H)
        if eve:                                            # Christmas Eve: deep midnight blue at the top, warm burgundy at the bottom
            bg.setColorAt(0, mix(QColor(8, 14, 40, 244), ac, 0.14))
            bg.setColorAt(0.55, QColor(24, 12, 38, 244)); bg.setColorAt(1, QColor(96, 14, 30, 246))
        else:
            bg.setColorAt(0, mix(QColor(14, 22, 30, 238), ac, 0.26))
            bg.setColorAt(1, mix(QColor(9, 11, 17, 242), QColor(120, 16, 28, 242), 0.22))
        p.fillPath(card, bg)
        g = QRadialGradient(QPointF(66, 104), 190)
        g.setColorAt(0, qc(ac, 85 * (0.7 + 0.3 * breath))); g.setColorAt(1, qc(ac, 0))
        p.fillRect(QRectF(0, 0, W, H), g)

        if eve: self.draw_eve_sky(p); self.draw_garland(p)
        self.draw_lights(p)
        if self.snow_on: self.draw_snow(p)
        if eve: self.draw_drift(p)
        for draw in (self.draw_header, self.draw_art, self.draw_text, self.draw_eq, self.draw_xmas,
                     self.draw_progress, self.draw_controls, self.draw_lyrics, self.draw_taps):
            draw(p)
        fill(p, QBrush(self._snow_cap_gradient())); p.drawPath(self.cap)         # snow cap on the top edge

    @staticmethod
    def _snow_cap_gradient():
        g = QLinearGradient(0, -2, 0, 16)
        g.setColorAt(0, wh(250)); g.setColorAt(1, QColor(214, 230, 246, 245))
        return g

    def _paint_regular(self, p, card, ac, breath):
        base = QLinearGradient(0, 0, 0, H)
        base.setColorAt(0, mix(QColor(14, 16, 24), ac, 0.40)); base.setColorAt(1, mix(QColor(8, 9, 14), ac, 0.12))
        p.fillPath(card, base)
        for pm, a in ((self.bg_prev, 1.0 - self.bg_fade), (self.bg_cur, self.bg_fade)):    # cross-fade between songs
            if pm is not None and a > 0.01:
                p.setOpacity(a); p.drawPixmap(QRectF(0, 0, W, H), pm, QRectF(pm.rect()))
        p.setOpacity(1.0)
        shade = QLinearGradient(0, 0, 0, H)                # dark shade so white text stays readable on bright covers
        shade.setColorAt(0, QColor(8, 10, 16, 105)); shade.setColorAt(0.5, QColor(8, 10, 16, 150))
        shade.setColorAt(1, QColor(6, 8, 12, 205))
        p.fillRect(QRectF(0, 0, W, H), shade)
        c = self.art.center()
        g = QRadialGradient(QPointF(c.x(), c.y() + 10), 210)
        g.setColorAt(0, qc(ac, 90 * (0.75 + 0.25 * breath))); g.setColorAt(1, qc(ac, 0))
        p.fillRect(QRectF(0, 0, W, H), g)

        for draw in (self.draw_header, self.draw_art, self.draw_text, self.draw_progress, self.draw_eq,
                     self.draw_controls, self.draw_lyrics, self.draw_taps):
            draw(p)

    # ---------------------------------------------------------------- Shared pieces
    def draw_lights(self, p):
        """String of bulbs along the top, each one twinkles with its own phase."""
        segs, y0 = 6, 9; sw = W / segs
        wire = QPainterPath(); wire.moveTo(0, y0)
        for i in range(segs): wire.quadTo(i * sw + sw / 2, y0 + 16, (i + 1) * sw, y0)
        p.setPen(pen(QColor(10, 40, 24, 230), 1.6)); p.setBrush(NOBRUSH); p.drawPath(wire)
        for n in range(segs * 3):
            i, tt = n // 3, (0.2, 0.5, 0.8)[n % 3]
            x0, x1 = i * sw, (i + 1) * sw
            bx = (1 - tt) ** 2 * x0 + 2 * (1 - tt) * tt * (x0 + sw / 2) + tt ** 2 * x1             # point on the wire's curve
            by = (1 - tt) ** 2 * y0 + 2 * (1 - tt) * tt * (y0 + 16) + tt ** 2 * y0
            col = XMAS[n % 4]; tw = 0.55 + 0.45 * math.sin(self.t * 3 + n * 1.3)
            glow(p, QPointF(bx, by + 6), 12, col, 150 * tw)
            p.setBrush(QColor(30, 30, 30)); p.drawRect(QRectF(bx - 1.5, by, 3, 3))
            p.setBrush(mix(col.darker(160), col.lighter(130), tw)); p.drawEllipse(QPointF(bx, by + 7), 3.2, 4.2)

    def draw_eve_sky(self, p):
        """Christmas Eve backdrop, all BEHIND the UI: slow aurora glows, twinkling stars, a big soft moon and
        Santa's team crossing every FLY_EVERY seconds (see fly_pt in overlay.py)."""
        t = self.t
        glow(p, QPointF(70 + 40 * math.sin(t * 0.22), 40), 170, GREEN, 40)
        glow(p, QPointF(310 + 30 * math.sin(t * 0.17 + 2), 70), 150, GOLD, 34)
        glow(p, QPointF(190 + 50 * math.sin(t * 0.13 + 4), H - 10), 200, RED, 52)
        mc = QPointF(300, 64)                              # kept faint on purpose: the title text sits right on top of it
        glow(p, mc, 58, QColor(205, 222, 255), 62)
        fill(p, QColor(244, 246, 255, 78)); p.drawEllipse(mc, 17, 17)
        fill(p, QColor(120, 140, 190, 40))
        for dx, dy, r in ((-5, -4, 4.5), (4, 3, 3.2), (-2, 8, 2.4)): p.drawEllipse(QPointF(mc.x() + dx, mc.y() + dy), r, r)
        for x, y, r, ph, sp in self.stars:
            a = 55 + 120 * (0.5 + 0.5 * math.sin(t * sp + ph))
            fill(p, wh(a)); p.drawEllipse(QPointF(x, y), r, r)
            if r > 1.25:                                   # the bigger ones get a little cross sparkle
                p.setPen(pen(wh(a * 0.55), 0.8))
                p.drawLine(QPointF(x - r * 2.6, y), QPointF(x + r * 2.6, y)); p.drawLine(QPointF(x, y - r * 2.6), QPointF(x, y + r * 2.6))
        self._draw_sparks(p, self.sky_trail)
        fly = self.fly_pt()
        if fly:
            x, y, ang = fly
            self._draw_sleigh(p, x, y, ang, True, deer=3, scale=1.55)

    def draw_garland(self, p):
        """Eve: the garland never moves, so it is painted once into a pixmap (at the screen's pixel ratio, so it stays sharp
        on scaled displays) and then just blitted every frame. Saves ~1.3 ms per frame."""
        dpr = p.device().devicePixelRatioF()
        pm = getattr(self, "_garland_pm", None)
        if pm is None or pm.devicePixelRatio() != dpr:
            pm = QPixmap(int(W * dpr), int(34 * dpr)); pm.setDevicePixelRatio(dpr); pm.fill(Qt.GlobalColor.transparent)
            q = QPainter(pm); q.setRenderHints(QPainter.RenderHint.Antialiasing)
            self._paint_garland(q); q.end()
            self._garland_pm = pm
        p.drawPixmap(0, 0, pm)

    def _paint_garland(self, p):
        """The actual garland: pine rope on the same sagging curve as the bulb wire (draw_lights), with berries and red bows at
        the pins. The snow cap is drawn last, so the pins end up half buried in snow, which looks right."""
        segs, y0 = 6, 9; sw = W / segs
        wire = QPainterPath(); wire.moveTo(0, y0)
        for i in range(segs): wire.quadTo(i * sw + sw / 2, y0 + 16, (i + 1) * sw, y0)
        p.setBrush(NOBRUSH)
        p.setPen(pen(QColor(10, 58, 36, 245), 7.5, True)); p.drawPath(wire)
        p.setPen(pen(QColor(30, 124, 72, 240), 4.6, True)); p.drawPath(wire)
        pt = lambda i, tt: ((1 - tt) ** 2 * i * sw + 2 * (1 - tt) * tt * (i * sw + sw / 2) + tt ** 2 * (i + 1) * sw,
                            (1 - tt) ** 2 * y0 + 2 * (1 - tt) * tt * (y0 + 16) + tt ** 2 * y0)
        p.setPen(pen(QColor(58, 168, 98, 225), 1.2, True))     # needles: little ticks fanning down both ways along the curve
        for i in range(segs):
            for n in range(1, 16):
                bx, by = pt(i, n / 16.0); sg = 1 if n % 2 else -1
                p.drawLine(QPointF(bx, by + 1), QPointF(bx + sg * 4.2, by + 5.2))
        fill(p, QColor(224, 36, 52))
        for i in range(segs):                                  # berries
            for tt in (0.3, 0.7):
                bx, by = pt(i, tt); p.drawEllipse(QPointF(bx, by + 1.5), 1.9, 1.9)
        for i in range(1, segs):                               # bows on the pins
            bx = i * sw
            fill(p, QColor(214, 30, 46))
            for sg in (-1, 1):
                p.save(); p.translate(bx, y0 + 1); p.rotate(sg * 24)
                p.drawEllipse(QPointF(sg * 5.2, 0), 5.2, 2.9); p.restore()
            fill(p, GOLD); p.drawEllipse(QPointF(bx, y0 + 1), 2.3, 2.3)

    def draw_drift(self, p):
        """Eve: snow piled along the bottom edge, with a few glints. Static shape, only the glints move."""
        d = QPainterPath(); d.moveTo(-2, H + 2); d.lineTo(-2, H - 7)
        for i in range(11):
            x = i * 38 - 2; d.quadTo(x + 19, H - 7 - (14, 6, 16, 8)[i % 4], x + 38, H - 7)
        d.lineTo(W + 2, H + 2); d.closeSubpath()
        g = QLinearGradient(0, H - 22, 0, H)
        g.setColorAt(0, wh(250)); g.setColorAt(1, QColor(196, 214, 238, 250))
        fill(p, QBrush(g)); p.drawPath(d)
        for k in range(9):
            x, y = 18 + k * 43, H - 6 - (k % 3) * 2.5; a = 70 + 150 * abs(math.sin(self.t * 2 + k * 1.7))
            p.setPen(pen(qc(QColor(255, 236, 190), a), 1)); p.drawLine(QPointF(x - 2.4, y), QPointF(x + 2.4, y)); p.drawLine(QPointF(x, y - 2.4), QPointF(x, y + 2.4))

    def draw_taps(self, p):
        """Click ripples on empty space (drawn last, so they sit above the lyrics too): a soft disc + two rings that
        expand and fade. Colour = white pulled a little towards the song colour."""
        col = mix(wh(), self.accent_cur.lighter(140), 0.35)
        for pos, t, sc in self.taps:
            e = 1 - (1 - t) ** 3; fade = (1 - t) ** 1.4      # fast start that settles, fades out over the whole life
            r = (12 + 72 * e) * sc
            glow(p, pos, r, col, 70 * fade)
            p.setBrush(NOBRUSH); p.setPen(pen(qc(col, 200 * fade), 2.2 - 1.2 * t)); p.drawEllipse(pos, r, r)
            if t > 0.16:                                       # a second, smaller ring that trails the first one
                u = (t - 0.16) / 0.84; r2 = (12 + 72 * (1 - (1 - u) ** 3)) * sc * 0.62
                p.setPen(pen(qc(col, 130 * fade), 1.4)); p.drawEllipse(pos, r2, r2)

    def draw_snow(self, p):
        """Small flakes = dots, big flakes = little rotating 6-arm stars."""
        for x, y, r, _, _, _, a, rot, _ in self.flakes:
            if r < 3:
                fill(p, wh(a)); p.drawEllipse(QPointF(x, y), r, r)
            else:
                p.setPen(pen(wh(a), 1.1)); p.setBrush(NOBRUSH)
                for k in range(3):
                    ang = rot + k * math.pi / 3
                    dx, dy = math.cos(ang) * r * 1.5, math.sin(ang) * r * 1.5
                    p.drawLine(QPointF(x - dx, y - dy), QPointF(x + dx, y + dy))

    def draw_header(self, p):
        """'NOW PLAYING' label (Christmas only) + the arrow button that flips the side (points where the panel will go)."""
        if self.is_xmas:
            p.setFont(font(9, 600, 1.8)); p.setPen(wh(130))
            label = "NOW PLAYING" if self.playing else ("PAUSED" if self.active else "SPOTIFY")
            if self.is_eve:                                    # gold "CHRISTMAS EVE" first, the usual label after it
                fnt = font(9, 600, 1.8); p.setFont(fnt); eve = "CHRISTMAS EVE"
                p.setPen(qc(GOLD, 245)); p.drawText(QRectF(128, 28, 200, 16), LEFT, eve)
                p.setPen(wh(130)); p.drawText(QRectF(128 + QFontMetrics(fnt).horizontalAdvance(eve) + 7, 28, 200, 16), LEFT, "·  " + label)
            else:
                p.drawText(QRectF(128, 28, 200, 16), LEFT, label)
        c, r = self.btns["side"]; h = self.hv["side"]
        fill(p, wh(40 * h)); p.drawEllipse(c, r + 2 * h, r + 2 * h)
        d = -1 if self.side == "right" else 1
        p.setPen(pen(wh(150 + 100 * h), 2, True))
        ox = d * 2 * math.sin(self.t * 4) * h
        p.drawPolyline(poly((c.x() - d * 2 + ox, c.y() - 5), (c.x() + d * 3 + ox, c.y()), (c.x() - d * 2 + ox, c.y() + 5)))

    def draw_art(self, p):
        """Cover with pop-in scale, a tiny 'breathing' while playing, rounded clip, the dial on top. Note icon if no cover."""
        ar, rr = self.art, self.art_r
        s = (0.86 + 0.14 * ease_out_back(self.art_anim)) * (1 + 0.012 * math.sin(self.t * 3) * self.play_anim)
        p.save()
        c = ar.center(); p.translate(c); p.scale(s, s); p.translate(-c.x(), -c.y())
        p.setOpacity(clamp(self.art_anim * 1.6))
        if not self.is_xmas:                                   # fake drop shadow under the cover (2K Player only)
            fill(p, QColor(0, 0, 0, 20))
            for i in range(1, 6):
                p.drawRoundedRect(ar.adjusted(-i * 2, i * 1.2 + 2, i * 2, i * 2.4 + 2), rr + i * 2, rr + i * 2)
        path = QPainterPath(); path.addRoundedRect(ar, rr, rr)
        p.setClipPath(path, CLIP)
        if self.pix:
            pw, ph = self.pix.width(), self.pix.height(); side = min(pw, ph)    # not square? crop from the centre
            p.drawPixmap(ar, self.pix, QRectF((pw - side) / 2, (ph - side) / 2, side, side))
        else:
            g = QLinearGradient(ar.topLeft(), ar.bottomRight())
            g.setColorAt(0, QColor(60, 66, 80)); g.setColorAt(1, QColor(26, 30, 40)); p.fillPath(path, g)
            p.setPen(wh(120)); p.setFont(font(44, 600)); p.drawText(ar, CENTER, "♪")
        p.restore()
        p.setPen(pen(wh(50))); p.setBrush(NOBRUSH); p.drawRoundedRect(ar, rr, rr)
        self.draw_volume_hud(p, ar)
        if not self.is_xmas: return
        p.save(); p.translate(14, 64); p.rotate(-10); p.scale(0.85, 0.85)               # Santa hat on the cover corner
        hat = QPainterPath(); hat.moveTo(2, -4); hat.quadTo(8, -42, 44, -37); hat.quadTo(58, -34, 62, -17)
        hat.lineTo(58, -4); hat.closeSubpath()
        fill(p, SANTA_RED); p.drawPath(hat)
        p.setBrush(QColor(250, 250, 252)); p.drawRoundedRect(QRectF(-3, -7, 66, 14), 7, 7)
        p.drawEllipse(QPointF(62, -15 + math.sin(self.t * 3) * 1.5), 7, 7)
        p.restore()

    def draw_volume_hud(self, p, ar):
        """The volume dial: dark scrim over the cover, ring (bulbs or arc), swinging bell, number.
        Opens on hover of the bell button / scroll / click, closes by itself after the hud timeout."""
        h = self.hud
        if h < 0.01: return
        N, R, c = 24, self.hud_r, self.hud_c
        path = QPainterPath(); path.addRoundedRect(ar, self.art_r, self.art_r)
        p.save(); p.setClipPath(path, CLIP); p.setOpacity(h)
        p.fillPath(path, QColor(8, 12, 20, 208))
        ring = QRectF(c.x() - R, c.y() - R, 2 * R, 2 * R)
        p.setBrush(NOBRUSH)
        if self.is_xmas:                                       # wire first, bulbs drawn on top of it
            p.setPen(pen(QColor(16, 70, 40, 220), 1.4)); p.drawArc(ring, -135 * 16, -270 * 16)
            lit = 0.0 if self.muted else self.vol * N
            for i in range(N):
                pt = self.ring_pt(i, N, R); col = XMAS[i % 4]; on = clamp(lit - i)
                if on > 0: glow(p, pt, 9, col, 170 * on * (0.75 + 0.25 * math.sin(self.t * 6 + i * 1.7)))
                fill(p, mix(wh(34), col.lighter(125), on)); p.drawEllipse(pt, 2.6 + 1.3 * on, 2.6 + 1.3 * on)
        else:                                                  # thin track + arc in the song colour, sweeps 270deg clockwise
            p.setPen(pen(wh(46), 4, True)); p.drawArc(ring, -135 * 16, -270 * 16)
            frac = 0.0 if self.muted else self.vol
            if frac > 0.004:
                p.setPen(pen(self.accent_cur.lighter(125), 4, True)); p.drawArc(ring, -135 * 16, int(-270 * frac * 16))
        quiet = self.muted or self.vol <= 0.001                # swinging bell, swing = self.bell (decays after every change)
        p.save(); p.translate(c.x(), c.y() - 18); p.rotate(math.sin(self.t * 28) * 15 * self.bell)
        draw_bell(p, 7, QColor(255, 214, 120, 235), vol_waves(self.vol, quiet), quiet)
        p.restore()
        p.setPen(wh(245)); p.setFont(font(22 if self.muted else 26, 700))     # big number (or MUTE) + the small hint under it
        p.drawText(QRectF(ar.x(), c.y() + 1, ar.width(), 26), CENTER, "MUTE" if self.muted else str(round(self.vol * 100)))
        hint = "NEEDS PYCAW" if not self.volume.supported else ("CLICK / SCROLL" if self.vol_avail else "PLAY A SONG")
        p.setPen(wh(120)); p.setFont(font(8, 500, 1.6))
        p.drawText(QRectF(ar.x(), c.y() + 23, ar.width(), 10), CENTER, hint)
        p.restore()

    def draw_marquee(self, p, text, rect, fnt, color, center=False):
        """One-line text. Fits -> static (left or centred), too long -> waits 2.2s then scrolls in a loop."""
        fm = QFontMetrics(fnt); tw = fm.horizontalAdvance(text)       # same font -> letter spacing is included
        p.save(); p.setClipRect(rect, CLIP); p.setFont(fnt); p.setPen(color)
        base = rect.center().y() + (fm.ascent() - fm.descent()) / 2
        if tw <= rect.width():
            p.drawText(QPointF(rect.x() + ((rect.width() - tw) / 2 if center else 0), base), text)
        else:
            cyc = tw + 44; ph = self.t - self.track_t0
            off = 0 if ph < 2.2 else ((ph - 2.2) * 38) % cyc
            p.drawText(QPointF(rect.x() - off, base), text); p.drawText(QPointF(rect.x() - off + cyc, base), text)
        p.restore()

    def draw_text(self, p):
        """Title + artist (extra letter spacing, Oswald is tight), positions differ per design."""
        a = ease_out_back(self.text_anim) if self.text_anim < 1 else 1
        p.save(); p.setOpacity(clamp(self.text_anim * 1.8)); p.translate(14 * (1 - a), 0)
        if self.is_xmas:
            self.draw_marquee(p, self.title, QRectF(128, 50, 234, 26), font(17, 600, 0.9), wh())
            self.draw_marquee(p, self.artist, QRectF(128, 78, 234, 20), font(12, 400, 0.8), wh(165))
        else:
            self.draw_marquee(p, self.title, QRectF(28, 144, W - 56, 28), font(19, 600, 1.0), wh(), True)
            self.draw_marquee(p, self.artist, QRectF(28, 172, W - 56, 20), font(12, 400, 0.9), wh(175), True)
        p.restore()

    def draw_eq(self, p):
        """6 equalizer bars from the live peak (fake wave if the audio session isn't available)."""
        p.setPen(NOPEN)
        if self.is_xmas:
            for i, v in enumerate(self.eq):
                h = 4 + v * 30; p.setBrush(qc((RED, GREEN, GOLD)[i % 3], 230))
                p.drawRoundedRect(QRectF(128 + i * 11, 152 - h, 6, h), 3, 3)
        else:                                                  # slim bars on the right to balance the bell on the left
            p.setBrush(qc(self.accent_cur.lighter(130), 235)); cy = self.btns["vol"][0].y()
            for i, v in enumerate(self.eq):
                h = 4 + v * 24; p.drawRoundedRect(QRectF(W - 66 + i * 8, cy - h / 2, 4, h), 2, 2)

    # ---------------------------------------------------------------- Christmas countdown scene
    @staticmethod
    def arc_pt(u):
        """Point + tangent angle on the sleigh route for u = 0..1."""
        x = ARC_X0 + (ARC_X1 - ARC_X0) * u
        return x, ARC_Y - ARC_A * math.sin(math.pi * u), \
            math.degrees(math.atan2(-ARC_A * math.pi * math.cos(math.pi * u), ARC_X1 - ARC_X0))

    @staticmethod
    def _draw_sparks(p, lst):
        """Sparkle particles [x, y, vx, vy, age, life, size, colour], shrinking + fading with age."""
        p.setPen(NOPEN)
        for x, y, _, _, age, life, size, col in lst:
            a = clamp(1 - age / life); p.setBrush(qc(col, 230 * a))
            p.drawEllipse(QPointF(x, y), size * (0.4 + 0.6 * a), size * (0.4 + 0.6 * a))

    def draw_xmas(self, p):
        """Whole countdown: tree, route, trail, sleigh, gift tag, caption.
        clock_mode = the last 48h: the tag becomes a wider HH:MM:SS clock, so the first route dots and the caption make room."""
        d = self.xmas_days; clock = self.clock_mode
        self._draw_tree(p, d)
        reach = self.sled_p * 24                               # route dots: one per day, gold once Santa passed, big = week start
        for i in range(24):
            x, y, _ = self.arc_pt(i / 24.0); r = 1.7 if i % 7 == 0 else 1.0
            if clock and x < CLOCK_TAG_X1 + 3: continue        # hidden behind the wide clock tag anyway
            fill(p, qc(GOLD, 235) if d <= 24 and i <= reach + 0.02 else wh(50)); p.drawEllipse(QPointF(x, y), r, r)
        self._draw_sparks(p, self.trail)                       # sparkle trail behind the sleigh
        if d >= 0:
            x, y, ang = self.arc_pt(clamp(self.sled_p))
            self._draw_sleigh(p, x, y - 4 + math.sin(self.t * 3.2) * 1.1, ang, abs(self.sled_target() - self.sled_p) > 0.01)
        self._draw_tag(p, d)
        p.setFont(font(8, 500, 1.4)); p.setPen(qc(GOLD, 215))
        cap = QRectF(CLOCK_TAG_X1 - 2, 153, 84, 12) if clock else QRectF(240, 148, 96, 12)
        p.drawText(cap, CENTER, "UNTIL CHRISTMAS" if d > 0 else ("MERRY CHRISTMAS!" if d == 0 else "HAPPY HOLIDAYS"))

    def _draw_tag(self, p, d):
        """Gift tag, swings a little like it's hanging from a string. Shows the days left, or in the last 48h a live
        HH:MM:SS (clock_mode, wider tag). Christmas day = star, after that = XMAS. Eve adds a golden halo."""
        clock = self.clock_mode; w = CLOCK_TAG_W if clock else 42
        p.save(); hole = QPointF(7.5, 7.5)
        p.translate((CLOCK_TAG_X0 if clock else 198) + hole.x(), 113 + hole.y())
        p.rotate(math.sin(self.t * 1.7) * 3.0); p.translate(-hole.x(), -hole.y())
        if self.is_eve: glow(p, QPointF(w / 2, 20), 40 + w / 3, GOLD, 70 + 45 * math.sin(self.t * 3))
        string = QPainterPath(); string.moveTo(hole); string.cubicTo(2, -2, -6, 2, -9, -6)
        p.setPen(pen(qc(RED, 235), 1.4, True)); p.setBrush(NOBRUSH); p.drawPath(string)
        tag = QPainterPath(); tag.moveTo(0, 8)
        for pt in ((8, 0), (w, 0), (w, 40), (0, 40)): tag.lineTo(*pt)
        tag.closeSubpath()
        g = QLinearGradient(0, 0, 0, 40); g.setColorAt(0, QColor(255, 248, 234)); g.setColorAt(1, QColor(238, 222, 196))
        p.setPen(pen(qc(GOLD, 255 if self.is_eve else 200), 1.6 if self.is_eve else 1.0)); p.setBrush(QBrush(g)); p.drawPath(tag)
        fill(p, QColor(20, 26, 36)); p.drawEllipse(hole, 1.8, 1.8)
        if clock:
            secs = max(0, int(self.xmas_secs))
            cw = w / 3.0
            for i, (v, lab) in enumerate(((secs // 3600, "HRS"), (secs % 3600 // 60, "MIN"), (secs % 60, "SEC"))):
                p.setPen(QColor(168, 24, 40)); p.setFont(font(15, 700))
                p.drawText(QRectF(i * cw, 9, cw, 20), CENTER, f"{v:02d}")
                p.setFont(font(8, 600, 0.8)); p.setPen(QColor(120, 70, 40, 235))
                p.drawText(QRectF(i * cw, 29, cw, 10), CENTER, lab)
            blink = 0.45 + 0.55 * abs(math.sin(self.t * math.pi))           # the colons pulse once a second, like the seconds
            fill(p, QColor(168, 24, 40, int(255 * blink)))
            for i in (1, 2):
                for cy in (15.5, 22.5): p.drawEllipse(QPointF(i * cw, cy), 1.2, 1.2)
            p.restore(); return
        if d > 0:
            p.setPen(QColor(168, 24, 40)); p.setFont(font(21, 700)); p.drawText(QRectF(0, 10, 42, 20), CENTER, str(d))
        else:
            p.setBrush(SANTA_RED); sc = 1 + 0.08 * math.sin(self.t * 5); p.drawPolygon(star_poly(21, 20, 9 * sc, 3.8 * sc))
        p.setFont(font(8, 600, 1.6)); p.setPen(QColor(120, 70, 40, 235))
        p.drawText(QRectF(0, 29, 42, 10), CENTER, "DAY" if d == 1 else ("DAYS" if d > 1 else "XMAS"))
        p.restore()

    def _draw_tree(self, p, d):
        """Mini tree + twinkle lights + pulsing star (pulses harder on Christmas day).
        Eve: 15% bigger, baubles, a rotating halo of rays round the star, and presents at its feet."""
        eve = self.is_eve
        p.save()
        if eve: p.translate(TREE_X, 149); p.scale(1.15, 1.15); p.translate(-TREE_X, -149)    # grow from the trunk
        fill(p, QColor(110, 70, 40)); p.drawRect(QRectF(TREE_X - 2, 144, 4, 5))
        for base, hw, apex, col in ((144, 12, 128, QColor(24, 112, 66)), (134, 9.5, 118, QColor(30, 134, 78)),
                                    (124, 6.5, 109, QColor(40, 156, 92))):
            p.setBrush(col); p.drawPolygon(poly((TREE_X - hw, base), (TREE_X + hw, base), (TREE_X, apex)))
        if eve:
            for i, (bx, by) in enumerate(((347.5, 141.5), (353.5, 135.5), (346, 130.5), (354.5, 124.5), (348.5, 121), (351.5, 116))):
                p.setBrush((RED, GOLD, QColor(235, 235, 245))[i % 3]); p.drawEllipse(QPointF(bx, by), 1.9, 1.9)
        lights = ((343, 139), (357, 139), (350, 134), (345, 128), (353, 127), (347, 119), (353, 119), (350, 113.5))
        for i, (lx, ly) in enumerate(lights):
            col = XMAS[i % 4]; tw = 0.5 + 0.5 * math.sin(self.t * 3.4 + i * 1.9)
            glow(p, QPointF(lx, ly), 5, col, 190 * tw)
            p.setBrush(mix(col.darker(140), col.lighter(130), tw)); p.drawEllipse(QPointF(lx, ly), 1.4, 1.4)
        pulse = 0.5 + 0.5 * math.sin(self.t * 4)
        big = 1.0 + (0.35 if d <= 0 else 0.1) * pulse
        glow(p, QPointF(TREE_X, 106.5), 11 * big * (1.6 if eve else 1), GOLD, 150 + 80 * pulse)
        if eve:
            p.setPen(pen(qc(GOLD, 120 + 70 * pulse), 0.9, True))
            for k in range(8):
                ang = self.t * 0.6 + k * math.pi / 4; r0, r1 = 5.5, (14 if k % 2 == 0 else 10)
                p.drawLine(QPointF(TREE_X + r0 * math.cos(ang), 106.5 + r0 * math.sin(ang)),
                           QPointF(TREE_X + r1 * math.cos(ang), 106.5 + r1 * math.sin(ang)))
        p.setPen(NOPEN); p.setBrush(QColor(255, 214, 110)); p.drawPolygon(star_poly(TREE_X, 106.5, 4.6 * big, 1.9 * big))
        p.restore()
        if eve:                                                # presents: x, y, w, h, box colour, ribbon colour
            for x, y, w, h, box, rib in ((322, 141, 11, 8, SANTA_RED, GOLD), (366, 142, 10, 7, QColor(36, 150, 92), RED),
                                         (334, 145, 7, 4.5, GOLD, RED)):
                fill(p, box); p.drawRoundedRect(QRectF(x, y, w, h), 1, 1)
                p.setBrush(rib); p.drawRect(QRectF(x + w / 2 - 0.8, y, 1.6, h)); p.drawRect(QRectF(x, y + h / 2 - 0.7, w, 1.4))
                p.drawEllipse(QPointF(x + w / 2, y - 0.5), 1.8, 1.2)

    def _draw_deer(self, p, ox, g, nose):
        """One reindeer, ox = how far in front of the first one it runs, g = leg swing (-1..1). Only the leader gets the red nose."""
        P = QPointF
        p.setPen(pen(QColor(120, 76, 46), 1.2, True))
        for off, sg in ((0, 1), (3.5, -1)): p.drawLine(P(ox + 15 + off, -3), P(ox + 14.5 + off - 2.2 * g * sg, 2))
        fill(p, QColor(140, 90, 56)); p.drawEllipse(P(ox + 19, -5), 5.2, 2.9); p.drawEllipse(P(ox + 24.6, -8.6), 2.3, 2.0)
        p.setPen(pen(QColor(205, 176, 128), 0.9, True))                                  # antlers
        p.drawLine(P(ox + 23.8, -10.2), P(ox + 22.8, -14)); p.drawLine(P(ox + 22.8, -14), P(ox + 21.4, -15.4))
        p.drawLine(P(ox + 25.6, -10.2), P(ox + 26.6, -14))
        if nose:
            glow(p, P(ox + 27, -8.3), 4, RED, 220)                                       # red nose
            p.setBrush(QColor(255, 70, 80)); p.drawEllipse(P(ox + 26.8, -8.2), 1.0, 1.0)

    def _draw_sleigh(self, p, x, y, ang, moving, deer=1, scale=0.82):
        """Reindeer + sleigh + Santa, all hand-drawn shapes. Legs only wiggle fast while it's moving.
        deer=3, scale=1.55 is the big Christmas Eve team."""
        p.save(); p.translate(x, y); p.rotate(ang); p.scale(scale, scale)
        g = math.sin(self.t * (16 if moving else 9)); P = QPointF
        p.setPen(pen(wh(120), 0.8)); p.drawLine(P(8, -3), P(14 + 15 * (deer - 1), -4.5))   # reins first, the deer are ahead of the sleigh
        for k in range(deer - 1, -1, -1):                                                 # far deer first so the near ones overlap them
            self._draw_deer(p, 15 * k, g * (1 if k % 2 == 0 else -1), k == deer - 1)
        p.setPen(pen(qc(GOLD, 240), 1.5, True)); p.setBrush(NOBRUSH)                      # sleigh runner + body
        run = QPainterPath(); run.moveTo(-9, 4); run.lineTo(7, 4); run.quadTo(12, 4, 11, -1); p.drawPath(run)
        body = QPainterPath(); body.moveTo(-8, 3); body.lineTo(-8, -3); body.quadTo(-8, -5, -5, -5)
        body.lineTo(6, -5); body.quadTo(8.5, -3, 7.5, 3); body.closeSubpath()
        fill(p, SANTA_RED); p.drawPath(body)
        p.setBrush(qc(GOLD, 230)); p.drawRect(QRectF(-8, -0.6, 15.5, 1.2))
        p.setBrush(QColor(46, 160, 92)); p.drawEllipse(P(-6, -8), 3.2, 3.2)               # the sack, then Santa (tiny, small numbers)
        p.setBrush(QColor(255, 218, 190)); p.drawEllipse(P(0.5, -8.6), 2.1, 2.1)
        white = QColor(250, 250, 252); p.setBrush(white); p.drawEllipse(P(0.8, -6.9), 1.9, 1.2)
        p.setBrush(SANTA_RED); p.drawPolygon(poly((-1.8, -9.6), (2.6, -9.6), (-0.6, -13.6)))
        p.setBrush(white); p.drawEllipse(P(-0.6, -13.7), 1.0, 1.0)
        p.restore()

    # ---------------------------------------------------------------- Progress bar + controls
    def draw_progress(self, p):
        """Bar + knob + glow + elapsed/total time. Grows a bit while hovered/dragged."""
        x0, x1, y = self.prog_x0, self.prog_x1, self.prog_y; hp = self.hover_prog; h = 5 + 3 * hp
        fw = (x1 - x0) * (clamp(self.ppos / self.dur) if self.dur > 0 else 0)
        fill(p, wh(42)); p.drawRoundedRect(QRectF(x0, y - h / 2, x1 - x0, h), h / 2, h / 2)
        if fw > 0.5:
            bar = QRectF(x0, y - h / 2, fw, h); clip = QPainterPath(); clip.addRoundedRect(bar, h / 2, h / 2)
            p.save(); p.setClipPath(clip, CLIP)
            if self.is_xmas:                                   # candy-cane stripes that slide while playing
                p.fillRect(bar, QColor(246, 246, 250)); off = (self.t * 16) % 14 if self.playing else 0
                p.setBrush(QColor(224, 40, 56))
                for sx in range(-28, int(fw) + 28, 14):
                    a = x0 + sx + off
                    p.drawPolygon(poly((a, y - h), (a + 7, y - h), (a + 7 - h, y + h), (a - h, y + h)))
            else:                                              # plain bar in the song colour
                p.fillRect(bar, self.accent_cur.lighter(125))
            p.restore()
        kx, kr = x0 + fw, 5 + 2.5 * hp
        glow(p, QPointF(kx, y), kr * 3, self.accent_cur, 140)
        p.setBrush(wh()); p.drawEllipse(QPointF(kx, y), kr, kr)
        p.setFont(font(10, 400, 0.6)); p.setPen(wh(150))
        p.drawText(QRectF(x0, y + 9, 60, 16), LEFT, fmt(self.ppos))
        p.drawText(QRectF(x1 - 60, y + 9, 60, 16), RIGHT, fmt(self.dur))

    @staticmethod
    def draw_skip(p, c, s, d):
        """Next/prev icon. d = +1 next (triangle then bar), d = -1 previous (same shape mirrored)."""
        p.setPen(NOPEN)
        p.drawPolygon(poly((c.x() + d * (s - 3), c.y()), (c.x() - d * s, c.y() - s), (c.x() - d * s, c.y() + s)))
        p.drawRoundedRect(QRectF(c.x() + d * (s + 0.7) - 1.3, c.y() - s, 2.6, 2 * s), 1.3, 1.3)

    def draw_controls(self, p):
        """prev / play / next / volume bell. Hover = grow, press = shrink. Ripples are drawn last."""
        for n in ("prev", "next", "play", "vol"):
            c, r = self.btns[n]; hv, pr = self.hv[n], self.pr[n]
            sc = 1 + 0.12 * hv - 0.14 * pr
            p.save(); p.translate(c); p.scale(sc, sc)
            if n == "play":
                pulse = 0.5 + 0.5 * math.sin(self.t * 4) if self.playing else 0
                rg = QRadialGradient(QPointF(0, 0), r * 2.1)
                rg.setColorAt(0.45, qc(self.accent_cur, 90 + 90 * hv + 40 * pulse)); rg.setColorAt(1, qc(self.accent_cur, 0))
                fill(p, QBrush(rg)); p.drawEllipse(QPointF(0, 0), r * 2.1, r * 2.1)
                g = QLinearGradient(0, -r, 0, r); g.setColorAt(0, wh()); g.setColorAt(1, QColor(222, 226, 236))
                p.setBrush(QBrush(g)); p.drawEllipse(QPointF(0, 0), r, r)
                a = self.play_anim; p.setBrush(QColor(22, 24, 32))     # play triangle fades out while pause bars fade in
                p.save(); p.setOpacity(1 - a); p.scale(1 - 0.35 * a, 1 - 0.35 * a)
                p.drawPolygon(poly((-6, -10), (-6, 10), (11, 0))); p.restore()
                p.save(); p.setOpacity(a); p.scale(0.65 + 0.35 * a, 0.65 + 0.35 * a)
                p.drawRoundedRect(QRectF(-8, -10, 5.5, 20), 2, 2); p.drawRoundedRect(QRectF(2.5, -10, 5.5, 20), 2, 2); p.restore()
            else:
                if hv > 0.01: fill(p, wh(34 * hv)); p.drawEllipse(QPointF(0, 0), r, r)
                icon = wh(190 + 65 * hv)
                if n == "vol":
                    quiet = self.muted or self.vol <= 0.001
                    p.rotate(math.sin(self.t * 28) * 15 * self.bell)
                    draw_bell(p, 8, icon, vol_waves(self.vol, quiet), quiet)
                else:
                    d = -1 if n == "prev" else 1
                    p.setBrush(icon); self.draw_skip(p, QPointF(d * 2.5 * math.sin(self.t * 6) * hv, 0), 8, d)
            p.restore()
        for pos, t in self.ripples:
            p.setBrush(NOBRUSH); p.setPen(pen(wh(170 * (1 - t)), 2)); p.drawEllipse(pos, 14 + t * 34, 14 + t * 34)

    def draw_lyrics(self, p):
        """3 lines visible: previous, current (big), next. Lines glide on lyr_pos and fade with distance.
        2K Player gets its own tinted box so the lyrics stand apart from the backdrop."""
        regular = not self.is_xmas
        panel = QRectF(20, 286, W - 40, 58) if regular else QRectF(14, 268, W - 28, 68)
        gap, rad = (22, 16) if regular else (27, 14)
        pp = QPainterPath(); pp.addRoundedRect(panel, rad, rad)
        fill(p, wh(22 if regular else 17)); p.drawPath(pp)
        if self.is_eve:                                        # Eve: thin gold edge round the lyrics box
            p.setPen(pen(qc(GOLD, 85))); p.setBrush(NOBRUSH); p.drawPath(pp)
        if regular:                                            # song-coloured tint + hairline edge
            p.setBrush(qc(self.accent_cur, 38)); p.drawPath(pp)
            p.setPen(pen(qc(self.accent_cur.lighter(145), 85))); p.setBrush(NOBRUSH); p.drawPath(pp)
        p.save(); p.setClipPath(pp, CLIP)
        cx, cy = panel.center().x(), panel.center().y()
        base_font = font(16, 600); fm = QFontMetrics(base_font); p.setFont(base_font)
        if not self.lyr_t:
            msg = {"loading": "Finding lyrics…", "none": "No synced lyrics for this song",
                   "instrumental": "♪  Instrumental  ♪"}.get(self.lyr_status, "Play something on Spotify")
            p.setPen(wh(110 + (60 * math.sin(self.t * 4) if self.lyr_status == "loading" else 0)))
            p.setFont(font(13, 400)); p.drawText(panel, CENTER, msg)
        else:
            lp = self.lyr_pos
            for i in range(math.floor(lp) - 1, math.floor(lp) + 4):
                d = i - lp; ad = abs(d)
                if i < 0 or i >= len(self.lyr_s) or ad > 1.9: continue
                close = clamp(1 - ad)
                al = 255 * (0.3 + 0.7 * close) * clamp(1 - max(0, ad - 1) / 0.9)
                sc = (13 + 6 * close) / 16 * (1 + 0.07 * self.line_pop * close)    # current ~19px, neighbours ~13px
                txt = self.lyr_s[i]; tw = fm.horizontalAdvance(txt)
                sc = min(sc, (panel.width() - 26) / tw) if tw else sc
                p.save(); p.translate(cx, cy + d * gap); p.scale(sc, sc)
                ty = (fm.ascent() - fm.descent()) / 2
                if close > 0.5 and not regular:                # soft accent outline on the current line (Christmas)
                    p.setPen(qc(self.accent_cur, 70 * close))
                    for ox, oy in ((-1.2, 0), (1.2, 0), (0, -1.2), (0, 1.2)): p.drawText(QPointF(-tw / 2 + ox, ty + oy), txt)
                p.setPen(qc(mix(wh(), self.accent_cur.lighter(150), 0.15 * (1 - close)), al))
                p.drawText(QPointF(-tw / 2, ty), txt)
                p.restore()
        p.restore()
