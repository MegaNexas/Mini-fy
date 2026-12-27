"""Everything that gets drawn. Painter is mixed into Overlay (overlay.py), which owns the state these methods read.
Three designs share most pieces: "newyear", "christmas" (Christmas Holiday Design) and "regular" (2K Player Design)."""
import math

from PySide6.QtCore import QPointF, QRectF
from PySide6.QtGui import (QBrush, QColor, QConicalGradient, QFontMetrics, QLinearGradient, QPainter, QPainterPath,
                         QRadialGradient)

from .newyear import NY_BLUE, NY_LILAC, NY_RED, NY_VIOLET
from .gfx import (ARC_A, ARC_X0, ARC_X1, ARC_Y, CENTER, CLIP, GOLD, GREEN, H, LEFT, M, NOBRUSH, NOPEN, RED,
                  RIGHT, TREE_X, W, XMAS, clamp, draw_bell, ease_out_back, fill, fmt, font, glow, mix, pen,
                  poly, qc, star_poly, vol_waves, wh)

# Santa's red for the hat, the sleigh and the gift tag star.
SANTA_RED = QColor(204, 32, 48)


# The artist in residence. Owns no state, just draws what the Overlay tells it to.
class Painter:
    # The highlight colour of the shared controls: fixed violet on New Year, the song colour elsewhere
    @property
    def ui_accent(self):
        return mix(NY_VIOLET, self.accent_cur, .4) if self.is_ny else self.accent_cur

    # -_-_-_-_-_-_-_-_-_-_-_-_-_-   The window   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

    # The whole frame. First the card transform: everything is drawn around the card centre, and while the panel is being
    # dragged the card is lifted (a bit bigger), tilted with its speed and stretched along the movement. After a drop its
    # docked edge flashes (see draw_landing). The worst case of all that is limited so it always fits
    # inside the window margin M (4 degrees of tilt and 5.5% growth need roughly 23 px, M is 32). When nothing moves the
    # transform is just a translate, so text stays crisp. Then: the outer glow (stronger while lifted), the card with the design-specific content clipped to its rounded shape, and finally the border on top.
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing |
                         QPainter.RenderHint.SmoothPixmapTransform)
        ac = self.accent_cur
        breath = 0.5 + 0.5 * math.sin(self.t * 2.2) if self.playing else 0.25
        glow_c = self.ui_accent if self.is_ny else ac

        s = 1 + 0.035 * self.lift
        sx = min(1.055, s * (1 + 0.02 * self.stretch_x - 0.01 * self.stretch_y))
        sy = min(1.055, s * (1 + 0.02 * self.stretch_y - 0.01 * self.stretch_x))
        p.scale(self.scale, self.scale)
        p.translate(M + W / 2, M + H / 2)
        p.rotate(self.tilt)
        p.scale(sx, sy)
        p.translate(-W / 2, -H / 2)

        boost = 1 + 0.5 * self.lift
        p.setBrush(NOBRUSH)
        for i in range(1, 8):
            p.setPen(pen(qc(glow_c, (34 - 4 * i) * (0.6 + 0.8 * breath) * boost), 2))
            p.drawRoundedRect(QRectF(-i * 2, -i * 2, W + 4 * i, H + 4 * i), 22 + 2 * i, 22 + 2 * i)

        card = QPainterPath()
        card.addRoundedRect(QRectF(0, 0, W, H), 22, 22)
        p.save()
        p.setClipPath(card)
        paint = {"christmas": self._paint_christmas, "newyear": self.paint_newyear, "regular": self._paint_regular}
        paint[self.design](p, card, ac, breath)
        p.restore()
        if self.land_t is not None:
            self.draw_landing(p)

        # The border. Holiday designs: a spinning conical gradient. 2K Player: a thin hairline in the lightened song
        # colour.
        p.setBrush(NOBRUSH)
        if self.is_festive:
            cg = QConicalGradient(QPointF(W / 2, H / 2), (self.t * 45) % 360)
            stops = ((0, RED), (0.25, GOLD), (0.5, GREEN), (0.75, GOLD), (1, RED))
            if self.is_ny:
                stops = ((0, NY_RED), (0.33, NY_VIOLET), (0.66, NY_BLUE), (1, NY_RED))
            for pos, col in stops:
                cg.setColorAt(pos, qc(col, 210))
            p.setPen(pen(QBrush(cg), 2))
            p.drawRoundedRect(QRectF(1, 1, W - 2, H - 2), 21, 21)
        else:
            p.setPen(pen(qc(ac.lighter(135), 95), 1.2))
            p.drawRoundedRect(QRectF(0.6, 0.6, W - 1.2, H - 1.2), 21.4, 21.4)

    # -_-_-_-_-_-_-_-_-_-_-_-_-_-   Landing   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

    # A flash spreading along each docked edge and the particles.
    def draw_landing(self, p):
        t, pw = self.land_t, 0.3 + 0.7 * self.land_power
        col = mix(wh(), self.ui_accent.lighter(145), 0.65)
        u = t / 0.5
        if u < 1:
            grow, fade = 1 - (1 - u) ** 3, (1 - u) ** 1.5
            for edge in self.land_edges():
                flat = edge in ("top", "bottom")
                half = ((W if flat else H) / 2 - 18) * grow
                if flat:
                    y = 0 if edge == "top" else H
                    a, b = QPointF(W / 2 - half, y), QPointF(W / 2 + half, y)
                else:
                    x = 0 if edge == "left" else W
                    a, b = QPointF(x, H / 2 - half), QPointF(x, H / 2 + half)
                for width, alpha in ((12, 55), (6, 120), (2.5, 255)):
                    p.setPen(pen(qc(col, alpha * fade * pw), width))
                    p.drawLine(a, b)
        self._draw_sparks(p, self.land_dust)

    # -_-_-_-_-_-_-_-_-_-_-_-_-_-   Christmas Holiday Design   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

    # The Christmas card. Background first: a dark gradient tinted with the song colour, then a soft radial glow behind
    # the cover. Then, back to front: the bulb string, the snow, and all the UI pieces in the order they have to overlap.
    # The ripples are drawn right after the lyrics so they sit above everything, and the snow cap on the top edge is the
    # very last thing.
    def _paint_christmas(self, p, card, ac, breath):
        bg = QLinearGradient(0, 0, 0, H)
        bg.setColorAt(0, mix(QColor(14, 22, 30, 238), ac, 0.26))
        bg.setColorAt(1, mix(QColor(9, 11, 17, 242), QColor(120, 16, 28, 242), 0.22))
        p.fillPath(card, bg)
        g = QRadialGradient(QPointF(66, 104), 190)
        g.setColorAt(0, qc(ac, 85 * (0.7 + 0.3 * breath)))
        g.setColorAt(1, qc(ac, 0))
        p.fillRect(QRectF(0, 0, W, H), g)

        self.draw_lights(p)
        if self.snow_on:
            self.draw_snow(p)
        for draw in (self.draw_header, self.draw_art, self.draw_text, self.draw_eq, self.draw_xmas,
                     self.draw_progress, self.draw_controls, self.draw_lyrics, self.draw_taps):
            draw(p)
        fill(p, QBrush(self._snow_cap_gradient()))
        p.drawPath(self.cap)

    # White at the top fading to a pale blue, the colours of the snow cap on the top edge.
    @staticmethod
    def _snow_cap_gradient():
        g = QLinearGradient(0, -2, 0, 16)
        g.setColorAt(0, wh(250))
        g.setColorAt(1, QColor(214, 230, 246, 245))
        return g

    # -_-_-_-_-_-_-_-_-_-_-_-_-_-   2K Player Design   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

    # The 2K Player card. The background is the blurred cover backdrop (two of them cross-fading between songs) over a
    # gradient in the song colour, then a dark shade so the white text stays readable on bright covers, then a glow behind
    # the cover. The pieces are drawn in a different order than on Christmas because the layouts overlap differently.
    def _paint_regular(self, p, card, ac, breath):
        base = QLinearGradient(0, 0, 0, H)
        base.setColorAt(0, mix(QColor(14, 16, 24), ac, 0.40))
        base.setColorAt(1, mix(QColor(8, 9, 14), ac, 0.12))
        p.fillPath(card, base)
        for pm, a in ((self.bg_prev, 1.0 - self.bg_fade), (self.bg_cur, self.bg_fade)):
            if pm is not None and a > 0.01:
                p.setOpacity(a)
                p.drawPixmap(QRectF(0, 0, W, H), pm, QRectF(pm.rect()))
        p.setOpacity(1.0)
        shade = QLinearGradient(0, 0, 0, H)
        shade.setColorAt(0, QColor(8, 10, 16, 105))
        shade.setColorAt(0.5, QColor(8, 10, 16, 150))
        shade.setColorAt(1, QColor(6, 8, 12, 205))
        p.fillRect(QRectF(0, 0, W, H), shade)
        c = self.art.center()
        g = QRadialGradient(QPointF(c.x(), c.y() + 10), 210)
        g.setColorAt(0, qc(ac, 90 * (0.75 + 0.25 * breath)))
        g.setColorAt(1, qc(ac, 0))
        p.fillRect(QRectF(0, 0, W, H), g)

        for draw in (self.draw_header, self.draw_art, self.draw_text, self.draw_progress, self.draw_eq,
                     self.draw_controls, self.draw_lyrics, self.draw_taps):
            draw(p)

    # -_-_-_-_-_-_-_-_-_-_-_-_-_-   Christmas decorations   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

    # The string of bulbs along the top. The wire is six quadratic curves, and every bulb sits at a point ON that curve
    # (the Bezier formula). Each bulb twinkles on its own phase.
    def draw_lights(self, p):
        segs, y0 = 6, 9
        sw = W / segs
        wire = QPainterPath()
        wire.moveTo(0, y0)
        for i in range(segs):
            wire.quadTo(i * sw + sw / 2, y0 + 16, (i + 1) * sw, y0)
        p.setPen(pen(QColor(10, 40, 24, 230), 1.6))
        p.setBrush(NOBRUSH)
        p.drawPath(wire)
        for n in range(segs * 3):
            i, tt = n // 3, (0.2, 0.5, 0.8)[n % 3]
            x0, x1 = i * sw, (i + 1) * sw
            bx = (1 - tt) ** 2 * x0 + 2 * (1 - tt) * tt * (x0 + sw / 2) + tt ** 2 * x1
            by = (1 - tt) ** 2 * y0 + 2 * (1 - tt) * tt * (y0 + 16) + tt ** 2 * y0
            col = XMAS[n % 4]
            tw = 0.55 + 0.45 * math.sin(self.t * 3 + n * 1.3)
            glow(p, QPointF(bx, by + 6), 12, col, 150 * tw)
            p.setBrush(QColor(30, 30, 30))
            p.drawRect(QRectF(bx - 1.5, by, 3, 3))
            p.setBrush(mix(col.darker(160), col.lighter(130), tw))
            p.drawEllipse(QPointF(bx, by + 7), 3.2, 4.2)

    # Small flakes are plain dots, big flakes are little rotating six-arm stars made of three crossing lines.
    def draw_snow(self, p):
        for x, y, r, _, _, _, a, rot, _ in self.flakes:
            if r < 3:
                fill(p, wh(a))
                p.drawEllipse(QPointF(x, y), r, r)
            else:
                p.setPen(pen(wh(a), 1.1))
                p.setBrush(NOBRUSH)
                for k in range(3):
                    ang = rot + k * math.pi / 3
                    dx, dy = math.cos(ang) * r * 1.5, math.sin(ang) * r * 1.5
                    p.drawLine(QPointF(x - dx, y - dy), QPointF(x + dx, y + dy))

    # -_-_-_-_-_-_-_-_-_-_-_-_-_-   Click ripple   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

    # The ripple of a click on empty space: ONE soft ring, deliberately low-key. It grows slowly (ease-out, so it starts
    # quick and settles), and it fades twice over: its whole brightness fades with age, and the ring itself is a radial
    # gradient that is transparent in the middle, brightest just inside the rim and fades to nothing right AT the edge, so
    # the outer border dissolves instead of ending in a hard line. The colour is white pulled a little towards the song
    # colour. Drawn after the lyrics, so it also shows above them.
    def draw_taps(self, p):
        col = mix(wh(), self.ui_accent.lighter(140), 0.3)
        for pos, t in self.taps:
            e = 1 - (1 - t) ** 2
            r = 8 + 54 * e
            a = 96 * (1 - t) ** 1.5
            rg = QRadialGradient(pos, r)
            rg.setColorAt(0.0, qc(col, 0))
            rg.setColorAt(0.55, qc(col, a * 0.18))
            rg.setColorAt(0.86, qc(col, a))
            rg.setColorAt(1.0, qc(col, 0))
            fill(p, QBrush(rg))
            p.drawEllipse(pos, r, r)

    # -_-_-_-_-_-_-_-_-_-_-_-_-_-   Shared UI pieces   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

    # The label at the top (holiday designs only) plus the three-dot menu button. The label says NOW PLAYING / PAUSED /
    # SPOTIFY, with "NEW YEAR'S EVE" in front of it on Dec 31. The dots spread a little on hover and have a soft circle
    # behind them.
    def draw_header(self, p):
        if self.is_festive:
            p.setFont(font(9, 600, 1.8))
            p.setPen(wh(130))
            label = "NOW PLAYING" if self.playing else ("PAUSED" if self.active else "SPOTIFY")
            if self.is_ny and 0 < self.ny_secs <= 86400:
                label = "NEW YEAR'S EVE  ·  " + label
            p.drawText(QRectF(128, 28, 200, 16), LEFT, label)
        c, r = self.btns["menu"]
        h = self.hv["menu"]
        fill(p, wh(40 * h))
        p.drawEllipse(c, r + 2 * h, r + 2 * h)
        p.setBrush(wh(150 + 100 * h))
        for i in (-1, 0, 1):
            p.drawEllipse(QPointF(c.x() + i * (5 + h), c.y()), 1.8, 1.8)

    # The cover, with a pop-in scale (ease_out_back), a tiny "breathing" while playing, a rounded clip and the volume dial
    # on top. 2K Player gets a faked drop shadow under it. With no cover a note icon on a dark gradient is shown, and a
    # cover that is not square is cropped from the centre. On Christmas the Santa hat sits on the corner at the end.
    def draw_art(self, p):
        ar, rr = self.art, self.art_r
        s = (0.86 + 0.14 * ease_out_back(self.art_anim)) * (1 + 0.012 * math.sin(self.t * 3) * self.play_anim)
        p.save()
        c = ar.center()
        p.translate(c)
        p.scale(s, s)
        p.translate(-c.x(), -c.y())
        p.setOpacity(clamp(self.art_anim * 1.6))
        if not self.is_festive:
            fill(p, QColor(0, 0, 0, 20))
            for i in range(1, 6):
                p.drawRoundedRect(ar.adjusted(-i * 2, i * 1.2 + 2, i * 2, i * 2.4 + 2), rr + i * 2, rr + i * 2)
        path = QPainterPath()
        path.addRoundedRect(ar, rr, rr)
        p.setClipPath(path, CLIP)
        if self.pix:
            pw, ph = self.pix.width(), self.pix.height()
            side = min(pw, ph)
            p.drawPixmap(ar, self.pix, QRectF((pw - side) / 2, (ph - side) / 2, side, side))
        else:
            g = QLinearGradient(ar.topLeft(), ar.bottomRight())
            g.setColorAt(0, QColor(60, 66, 80))
            g.setColorAt(1, QColor(26, 30, 40))
            p.fillPath(path, g)
            p.setPen(wh(120))
            p.setFont(font(44, 600))
            p.drawText(ar, CENTER, "♪")
        p.restore()
        p.setPen(pen(wh(50)))
        p.setBrush(NOBRUSH)
        p.drawRoundedRect(ar, rr, rr)
        self.draw_volume_hud(p, ar)
        if not self.is_xmas:
            return
        p.save()
        p.translate(14, 64)
        p.rotate(-10)
        p.scale(0.85, 0.85)
        hat = QPainterPath()
        hat.moveTo(2, -4)
        hat.quadTo(8, -42, 44, -37)
        hat.quadTo(58, -34, 62, -17)
        hat.lineTo(58, -4)
        hat.closeSubpath()
        fill(p, SANTA_RED)
        p.drawPath(hat)
        p.setBrush(QColor(250, 250, 252))
        p.drawRoundedRect(QRectF(-3, -7, 66, 14), 7, 7)
        p.drawEllipse(QPointF(62, -15 + math.sin(self.t * 3) * 1.5), 7, 7)
        p.restore()

    # The volume dial: a dark scrim over the cover, the ring (bulbs on Christmas, a plain arc in the song colour on 2K
    # Player), the swinging bell, the big number (or MUTE) and a small hint under it. It opens by hovering the bell button,
    # by scrolling or by clicking, and closes by itself when the hud timer runs out. self.hud (0..1) is the open amount.
    def draw_volume_hud(self, p, ar):
        h = self.hud
        if h < 0.01:
            return
        if self.is_ny:
            return self._ny_volume(p, ar)
        N, R, c = 24, self.hud_r, self.hud_c
        path = QPainterPath()
        path.addRoundedRect(ar, self.art_r, self.art_r)
        p.save()
        p.setClipPath(path, CLIP)
        p.setOpacity(h)
        p.fillPath(path, QColor(8, 12, 20, 208))
        ring = QRectF(c.x() - R, c.y() - R, 2 * R, 2 * R)
        p.setBrush(NOBRUSH)
        if self.is_festive:
            p.setPen(pen(QColor(16, 70, 40, 220), 1.4))
            p.drawArc(ring, -135 * 16, -270 * 16)
            lit = 0.0 if self.muted else self.vol * N
            for i in range(N):
                pt = self.ring_pt(i, N, R)
                col = XMAS[i % 4]
                on = clamp(lit - i)
                if on > 0:
                    glow(p, pt, 9, col, 170 * on * (0.75 + 0.25 * math.sin(self.t * 6 + i * 1.7)))
                fill(p, mix(wh(34), col.lighter(125), on))
                p.drawEllipse(pt, 2.6 + 1.3 * on, 2.6 + 1.3 * on)
        else:
            p.setPen(pen(wh(46), 4, True))
            p.drawArc(ring, -135 * 16, -270 * 16)
            frac = 0.0 if self.muted else self.vol
            if frac > 0.004:
                p.setPen(pen(self.accent_cur.lighter(125), 4, True))
                p.drawArc(ring, -135 * 16, int(-270 * frac * 16))
        quiet = self.muted or self.vol <= 0.001
        p.save()
        p.translate(c.x(), c.y() - 18)
        p.rotate(math.sin(self.t * 28) * 15 * self.bell)
        draw_bell(p, 7, QColor(255, 214, 120, 235), vol_waves(self.vol, quiet), quiet)
        p.restore()
        p.setPen(wh(245))
        p.setFont(font(22 if self.muted else 26, 700))
        p.drawText(QRectF(ar.x(), c.y() + 1, ar.width(), 26), CENTER, "MUTE" if self.muted else str(round(self.vol * 100)))
        hint = "NEEDS PYCAW" if not self.volume.supported else ("CLICK / SCROLL" if self.vol_avail else "PLAY A SONG")
        p.setPen(wh(120))
        p.setFont(font(8, 500, 1.6))
        p.drawText(QRectF(ar.x(), c.y() + 23, ar.width(), 10), CENTER, hint)
        p.restore()

    # One line of text. If it fits it is drawn static (left or centred). If it is too long it waits 2.2 s after the
    # track changed and then scrolls in a loop, drawn twice side by side with a 44 px gap so the loop has no jump. The
    # width is measured with the same font, so the letter spacing is included.
    def draw_marquee(self, p, text, rect, fnt, color, center=False):
        fm = QFontMetrics(fnt)
        tw = fm.horizontalAdvance(text)
        p.save()
        p.setClipRect(rect, CLIP)
        p.setFont(fnt)
        p.setPen(color)
        base = rect.center().y() + (fm.ascent() - fm.descent()) / 2
        if tw <= rect.width():
            p.drawText(QPointF(rect.x() + ((rect.width() - tw) / 2 if center else 0), base), text)
        else:
            cyc = tw + 44
            ph = self.t - self.track_t0
            off = 0 if ph < 2.2 else ((ph - 2.2) * 38) % cyc
            p.drawText(QPointF(rect.x() - off, base), text)
            p.drawText(QPointF(rect.x() - off + cyc, base), text)
        p.restore()

    # Title and artist with extra letter spacing (Oswald is tight). Positions differ per design, and the pair slides in and
    # fades in when a new song starts.
    def draw_text(self, p):
        a = ease_out_back(self.text_anim) if self.text_anim < 1 else 1
        p.save()
        p.setOpacity(clamp(self.text_anim * 1.8))
        p.translate(14 * (1 - a), 0)
        if self.is_festive:
            self.draw_marquee(p, self.title, QRectF(128, 50, 234, 26), font(17, 600, 0.9), wh())
            self.draw_marquee(p, self.artist, QRectF(128, 78, 234, 20), font(12, 400, 0.8), wh(165))
        else:
            self.draw_marquee(p, self.title, QRectF(28, 144, W - 56, 28), font(19, 600, 1.0), wh(), True)
            self.draw_marquee(p, self.artist, QRectF(28, 172, W - 56, 20), font(12, 400, 0.9), wh(175), True)
        p.restore()

    # Six equalizer bars driven by the live peak (a fake wave when the audio session is not available, see tick). Christmas:
    # big red / green / gold bars under the title. 2K Player: slim bars on the right, to balance the bell on the left.
    def draw_eq(self, p):
        p.setPen(NOPEN)
        if self.is_festive:
            for i, v in enumerate(self.eq):
                h = 4 + v * 30
                p.setBrush(qc((RED, GREEN, GOLD)[i % 3], 230))
                p.drawRoundedRect(QRectF(128 + i * 11, 152 - h, 6, h), 3, 3)
        else:
            p.setBrush(qc(self.accent_cur.lighter(130), 235))
            cy = self.btns["vol"][0].y()
            for i, v in enumerate(self.eq):
                h = 4 + v * 24
                p.drawRoundedRect(QRectF(W - 66 + i * 8, cy - h / 2, 4, h), 2, 2)

    # -_-_-_-_-_-_-_-_-_-_-_-_-_-   Christmas countdown scene   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

    # A point on the sleigh route for u = 0..1, plus the angle of the tangent there, so the sleigh follows the arc.
    @staticmethod
    def arc_pt(u):
        x = ARC_X0 + (ARC_X1 - ARC_X0) * u
        return x, ARC_Y - ARC_A * math.sin(math.pi * u), \
            math.degrees(math.atan2(-ARC_A * math.pi * math.cos(math.pi * u), ARC_X1 - ARC_X0))

    # Sparkle particles are [x, y, vx, vy, age, life, size, colour]. They shrink and fade as they age.
    @staticmethod
    def _draw_sparks(p, lst):
        p.setPen(NOPEN)
        for x, y, _, _, age, life, size, col in lst:
            a = clamp(1 - age / life)
            p.setBrush(qc(col, 230 * a))
            p.drawEllipse(QPointF(x, y), size * (0.4 + 0.6 * a), size * (0.4 + 0.6 * a))

    # The whole scene: tree, route, trail, sleigh, gift tag and caption. The route has one gold dot per day, bigger at the
    # start of each week.
    def draw_xmas(self, p):
        self._draw_tree(p)
        reach = self.sled_p * 24
        for i in range(24):
            x, y, _ = self.arc_pt(i / 24.0)
            r = 1.7 if i % 7 == 0 else 1.0
            fill(p, qc(GOLD, 235) if i <= reach + 0.02 else wh(50))
            p.drawEllipse(QPointF(x, y), r, r)
        self._draw_sparks(p, self.trail)
        x, y, ang = self.arc_pt(clamp(self.sled_p))
        self._draw_sleigh(p, x, y - 4 + math.sin(self.t * 3.2) * 1.1, ang, abs(1 - self.sled_p) > 0.01)
        self._draw_tag(p)
        p.setFont(font(8, 500, 1.4))
        p.setPen(qc(GOLD, 215))
        p.drawText(QRectF(240, 148, 96, 12), CENTER, "MERRY CHRISTMAS!")

    # The gift tag with its star. It swings a little like it hangs from a string.
    def _draw_tag(self, p):
        p.save()
        hole = QPointF(7.5, 7.5)
        p.translate(198 + hole.x(), 113 + hole.y())
        p.rotate(math.sin(self.t * 1.7) * 3.0)
        p.translate(-hole.x(), -hole.y())
        string = QPainterPath()
        string.moveTo(hole)
        string.cubicTo(2, -2, -6, 2, -9, -6)
        p.setPen(pen(qc(RED, 235), 1.4, True))
        p.setBrush(NOBRUSH)
        p.drawPath(string)
        tag = QPainterPath()
        tag.moveTo(0, 8)
        for pt in ((8, 0), (42, 0), (42, 40), (0, 40)):
            tag.lineTo(*pt)
        tag.closeSubpath()
        g = QLinearGradient(0, 0, 0, 40)
        g.setColorAt(0, QColor(255, 248, 234))
        g.setColorAt(1, QColor(238, 222, 196))
        p.setPen(pen(qc(GOLD, 200), 1.0))
        p.setBrush(QBrush(g))
        p.drawPath(tag)
        fill(p, QColor(20, 26, 36))
        p.drawEllipse(hole, 1.8, 1.8)
        p.setBrush(SANTA_RED)
        sc = 1 + 0.08 * math.sin(self.t * 5)
        p.drawPolygon(star_poly(21, 20, 9 * sc, 3.8 * sc))
        p.setFont(font(8, 600, 1.6))
        p.setPen(QColor(120, 70, 40, 235))
        p.drawText(QRectF(0, 29, 42, 10), CENTER, "XMAS")
        p.restore()

    # The mini tree with twinkling lights and a pulsing star.
    def _draw_tree(self, p):
        fill(p, QColor(110, 70, 40))
        p.drawRect(QRectF(TREE_X - 2, 144, 4, 5))
        for base, hw, apex, col in ((144, 12, 128, QColor(24, 112, 66)), (134, 9.5, 118, QColor(30, 134, 78)),
                                    (124, 6.5, 109, QColor(40, 156, 92))):
            p.setBrush(col)
            p.drawPolygon(poly((TREE_X - hw, base), (TREE_X + hw, base), (TREE_X, apex)))
        lights = ((343, 139), (357, 139), (350, 134), (345, 128), (353, 127), (347, 119), (353, 119), (350, 113.5))
        for i, (lx, ly) in enumerate(lights):
            col = XMAS[i % 4]
            tw = 0.5 + 0.5 * math.sin(self.t * 3.4 + i * 1.9)
            glow(p, QPointF(lx, ly), 5, col, 190 * tw)
            p.setBrush(mix(col.darker(140), col.lighter(130), tw))
            p.drawEllipse(QPointF(lx, ly), 1.4, 1.4)
        pulse = 0.5 + 0.5 * math.sin(self.t * 4)
        big = 1.0 + 0.35 * pulse
        glow(p, QPointF(TREE_X, 106.5), 11 * big, GOLD, 150 + 80 * pulse)
        p.setPen(NOPEN)
        p.setBrush(QColor(255, 214, 110))
        p.drawPolygon(star_poly(TREE_X, 106.5, 4.6 * big, 1.9 * big))

    # The reindeer. g is the leg swing (-1..1), and it gets the glowing red nose.
    def _draw_deer(self, p, g):
        P = QPointF
        p.setPen(pen(QColor(120, 76, 46), 1.2, True))
        for off, sg in ((0, 1), (3.5, -1)):
            p.drawLine(P(15 + off, -3), P(14.5 + off - 2.2 * g * sg, 2))
        fill(p, QColor(140, 90, 56))
        p.drawEllipse(P(19, -5), 5.2, 2.9)
        p.drawEllipse(P(24.6, -8.6), 2.3, 2.0)
        p.setPen(pen(QColor(205, 176, 128), 0.9, True))
        p.drawLine(P(23.8, -10.2), P(22.8, -14))
        p.drawLine(P(22.8, -14), P(21.4, -15.4))
        p.drawLine(P(25.6, -10.2), P(26.6, -14))
        glow(p, P(27, -8.3), 4, RED, 220)
        p.setBrush(QColor(255, 70, 80))
        p.drawEllipse(P(26.8, -8.2), 1.0, 1.0)

    # Reindeer, sleigh and Santa, all hand-drawn shapes in sleigh coordinates (origin = the sleigh, x grows towards the
    # deer), then moved / rotated / scaled onto the route. The legs only wiggle fast while it is really moving. The reins are drawn first so the deer ends up in front of them.
    def _draw_sleigh(self, p, x, y, ang, moving):
        p.save()
        p.translate(x, y)
        p.rotate(ang)
        p.scale(0.82, 0.82)
        g = math.sin(self.t * (16 if moving else 9))
        P = QPointF
        p.setPen(pen(wh(120), 0.8))
        p.drawLine(P(8, -3), P(14, -4.5))
        self._draw_deer(p, g)
        p.setPen(pen(qc(GOLD, 240), 1.5, True))
        p.setBrush(NOBRUSH)
        run = QPainterPath()
        run.moveTo(-9, 4)
        run.lineTo(7, 4)
        run.quadTo(12, 4, 11, -1)
        p.drawPath(run)
        body = QPainterPath()
        body.moveTo(-8, 3)
        body.lineTo(-8, -3)
        body.quadTo(-8, -5, -5, -5)
        body.lineTo(6, -5)
        body.quadTo(8.5, -3, 7.5, 3)
        body.closeSubpath()
        fill(p, SANTA_RED)
        p.drawPath(body)
        p.setBrush(qc(GOLD, 230))
        p.drawRect(QRectF(-8, -0.6, 15.5, 1.2))
        p.setBrush(QColor(46, 160, 92))
        p.drawEllipse(P(-6, -8), 3.2, 3.2)
        p.setBrush(QColor(255, 218, 190))
        p.drawEllipse(P(0.5, -8.6), 2.1, 2.1)
        white = QColor(250, 250, 252)
        p.setBrush(white)
        p.drawEllipse(P(0.8, -6.9), 1.9, 1.2)
        p.setBrush(SANTA_RED)
        p.drawPolygon(poly((-1.8, -9.6), (2.6, -9.6), (-0.6, -13.6)))
        p.setBrush(white)
        p.drawEllipse(P(-0.6, -13.7), 1.0, 1.0)
        p.restore()

    # -_-_-_-_-_-_-_-_-_-_-_-_-_-   Progress bar and controls   _-_-_-_-_-_-_-_-_-_-_-_-_-_-_-

    # The progress bar: track, filled part, knob with a glow, and the elapsed / total time. Everything grows a little while
    # the bar is hovered or dragged (hover_prog). The filled part is clipped to a rounded shape. On Christmas it is
    # candy-cane stripes that slide while playing, on 2K Player a plain bar in the song colour.
    def draw_progress(self, p):
        x0, x1, y = self.prog_x0, self.prog_x1, self.prog_y
        hp = self.hover_prog
        h = 5 + 3 * hp
        fw = (x1 - x0) * (clamp(self.ppos / self.dur) if self.dur > 0 else 0)
        fill(p, wh(42))
        p.drawRoundedRect(QRectF(x0, y - h / 2, x1 - x0, h), h / 2, h / 2)
        if fw > 0.5:
            bar = QRectF(x0, y - h / 2, fw, h)
            clip = QPainterPath()
            clip.addRoundedRect(bar, h / 2, h / 2)
            p.save()
            p.setClipPath(clip, CLIP)
            if self.is_xmas:
                p.fillRect(bar, QColor(246, 246, 250))
                off = (self.t * 16) % 14 if self.playing else 0
                p.setBrush(QColor(224, 40, 56))
                for sx in range(-28, int(fw) + 28, 14):
                    a = x0 + sx + off
                    p.drawPolygon(poly((a, y - h), (a + 7, y - h), (a + 7 - h, y + h), (a - h, y + h)))
            elif self.is_ny:
                g = QLinearGradient(x0, y, x1, y)
                for at, col in ((0, NY_RED), (.5, NY_VIOLET), (1, NY_BLUE)):
                    g.setColorAt(at, col)
                p.fillRect(bar, QBrush(g))
            else:
                p.fillRect(bar, self.accent_cur.lighter(125))
            p.restore()
        kx, kr = x0 + fw, 5 + 2.5 * hp
        glow(p, QPointF(kx, y), kr * 3, self.ui_accent, 140)
        p.setBrush(wh())
        p.drawEllipse(QPointF(kx, y), kr, kr)
        p.setFont(font(10, 400, 0.6))
        p.setPen(wh(150))
        p.drawText(QRectF(x0, y + 9, 60, 16), LEFT, fmt(self.ppos))
        p.drawText(QRectF(x1 - 60, y + 9, 60, 16), RIGHT, fmt(self.dur))

    # The next / previous icon: a triangle followed by a bar. d = +1 is next, d = -1 is previous (the same shape mirrored).
    @staticmethod
    def draw_skip(p, c, s, d):
        p.setPen(NOPEN)
        p.drawPolygon(poly((c.x() + d * (s - 3), c.y()), (c.x() - d * s, c.y() - s), (c.x() - d * s, c.y() + s)))
        p.drawRoundedRect(QRectF(c.x() + d * (s + 0.7) - 1.3, c.y() - s, 2.6, 2 * s), 1.3, 1.3)

    # Prev / play / next / volume bell. Hover makes a button grow, pressing shrinks it. The play button also has a pulsing
    # glow in the song colour, and its triangle and pause bars cross-fade through play_anim. The button ripples (the
    # rings from clicking a button) are drawn last, over all of them.
    def draw_controls(self, p):
        for n in ("prev", "next", "play", "vol"):
            c, r = self.btns[n]
            hv, pr = self.hv[n], self.pr[n]
            sc = 1 + 0.12 * hv - 0.14 * pr
            p.save()
            p.translate(c)
            p.scale(sc, sc)
            if n == "play":
                pulse = 0.5 + 0.5 * math.sin(self.t * 4) if self.playing else 0
                rg = QRadialGradient(QPointF(0, 0), r * 2.1)
                rg.setColorAt(0.45, qc(self.ui_accent, 90 + 90 * hv + 40 * pulse))
                rg.setColorAt(1, qc(self.ui_accent, 0))
                fill(p, QBrush(rg))
                p.drawEllipse(QPointF(0, 0), r * 2.1, r * 2.1)
                g = QLinearGradient(0, -r, 0, r)
                g.setColorAt(0, wh())
                g.setColorAt(1, QColor(222, 226, 236))
                p.setBrush(QBrush(g))
                p.drawEllipse(QPointF(0, 0), r, r)
                a = self.play_anim
                p.setBrush(QColor(22, 24, 32))
                p.save()
                p.setOpacity(1 - a)
                p.scale(1 - 0.35 * a, 1 - 0.35 * a)
                p.drawPolygon(poly((-6, -10), (-6, 10), (11, 0)))
                p.restore()
                p.save()
                p.setOpacity(a)
                p.scale(0.65 + 0.35 * a, 0.65 + 0.35 * a)
                p.drawRoundedRect(QRectF(-8, -10, 5.5, 20), 2, 2)
                p.drawRoundedRect(QRectF(2.5, -10, 5.5, 20), 2, 2)
                p.restore()
            else:
                if hv > 0.01:
                    fill(p, wh(34 * hv))
                    p.drawEllipse(QPointF(0, 0), r, r)
                icon = wh(190 + 65 * hv)
                if n == "vol":
                    quiet = self.muted or self.vol <= 0.001
                    p.rotate(math.sin(self.t * 28) * 15 * self.bell)
                    if self.is_ny:
                        self.draw_ny_speaker(p, icon, quiet)
                    else:
                        draw_bell(p, 8, icon, vol_waves(self.vol, quiet), quiet)
                else:
                    d = -1 if n == "prev" else 1
                    p.setBrush(icon)
                    self.draw_skip(p, QPointF(d * 2.5 * math.sin(self.t * 6) * hv, 0), 8, d)
            p.restore()
        for pos, t in self.ripples:
            p.setBrush(NOBRUSH)
            p.setPen(pen(wh(170 * (1 - t)), 2))
            p.drawEllipse(pos, 14 + t * 34, 14 + t * 34)

    # The lyrics box shows three lines: previous, current (big) and next. The lines glide on lyr_pos and fade with their
    # distance from the current one, and a new line gets a little bump (line_pop). On 2K Player the box has its own
    # tinted background and hairline so the lyrics stand apart from the backdrop. Without lyrics a status message is
    # shown (loading pulses). Every line is scaled down if it would not fit the box, long Romaji lines included, squint
    # responsibly.
    def draw_lyrics(self, p):
        regular = not self.is_festive
        panel = self.lyric_rect()
        gap, rad = (22, 16) if regular else (27, 14)
        pp = QPainterPath()
        pp.addRoundedRect(panel, rad, rad)
        fill(p, wh(22 if regular else (0 if self.is_ny else 17)))
        p.drawPath(pp)
        if regular:
            p.setBrush(qc(self.accent_cur, 38))
            p.drawPath(pp)
            p.setPen(pen(qc(self.accent_cur.lighter(145), 85)))
            p.setBrush(NOBRUSH)
            p.drawPath(pp)
        p.save()
        p.setClipPath(pp, CLIP)
        cx, cy = panel.center().x(), panel.center().y()
        base_font = font(16, 600)
        fm = QFontMetrics(base_font)
        p.setFont(base_font)
        if not self.lyr_t:
            msg = {"loading": "Finding lyrics…", "none": "No lyrics found for this song",
                   "instrumental": "♪  Instrumental  ♪"}.get(self.lyr_status, "Play something on Spotify")
            p.setPen(wh(110 + (60 * math.sin(self.t * 4) if self.lyr_status == "loading" else 0)))
            p.setFont(font(13, 400))
            p.drawText(panel, CENTER, msg)
        else:
            lp = self.lyr_pos
            for i in range(math.floor(lp) - 1, math.floor(lp) + 4):
                d = i - lp
                ad = abs(d)
                if i < 0 or i >= len(self.lyr_s) or ad > 1.9:
                    continue
                close = clamp(1 - ad)
                al = 255 * (0.3 + 0.7 * close) * clamp(1 - max(0, ad - 1) / 0.9)
                sc = (13 + 6 * close) / 16 * (1 + 0.07 * self.line_pop * close)
                txt = self.lyr_s[i]
                tw = fm.horizontalAdvance(txt)
                sc = min(sc, (panel.width() - 26) / tw) if tw else sc
                p.save()
                p.translate(cx, cy + d * gap)
                p.scale(sc, sc)
                ty = (fm.ascent() - fm.descent()) / 2
                if close > 0.5 and not regular:
                    p.setPen(qc(self.ui_accent, (55 if self.is_ny else 70) * close))
                    for ox, oy in ((-1.2, 0), (1.2, 0), (0, -1.2), (0, 1.2)):
                        p.drawText(QPointF(-tw / 2 + ox, ty + oy), txt)
                col = mix(wh(), NY_LILAC, clamp(2 * (1 - close))) if self.is_ny else \
                    mix(wh(), self.accent_cur.lighter(150), 0.15 * (1 - close))
                if self.is_ny and close < 1:
                    # neighbour lines stay readable
                    al = min(255, al * (1 + 1.0 * (1 - close)))
                p.setPen(qc(col, al))
                p.drawText(QPointF(-tw / 2, ty), txt)
                p.restore()
        p.restore()
