"""Draw the Cutest Puppy entry program.

Title: Hello Over the Blanket.

The puppy is drawn entirely with code: shapes are rasterised into
an RGB buffer at twice the output size, box-downscaled for smooth
edges, and encoded as a PNG with a small standard-library encoder.
No image assets, no third-party libraries, no network, and no
clock or random input, so every run writes identical bytes.

The scene is one cartoon puppy front and centre: oversized glossy
eyes, floppy ginger ears, a tiny tongue-out smile, blush cheeks,
and two paws with pink toe beans draped over a knitted blanket.
"""

import math
import os
import struct
import sys
import zlib

SCALE = 2
OUT_W = 1024
OUT_H = 1024
DEV_W = OUT_W * SCALE
DEV_H = OUT_H * SCALE
MAX_BYTES = 1048576


def clamp255(value):
    if value < 0:
        return 0
    if value > 255:
        return 255
    return value


def mix(col_a, col_b, t):
    return (
        clamp255(int(col_a[0] + (col_b[0] - col_a[0]) * t + 0.5)),
        clamp255(int(col_a[1] + (col_b[1] - col_a[1]) * t + 0.5)),
        clamp255(int(col_a[2] + (col_b[2] - col_a[2]) * t + 0.5)),
    )


class Canvas:
    """Three byte planes (R, G, B) with fast span fills.

    Solid fills use bytes multiplication and alpha blends use
    bytes.translate tables, so whole spans are painted by C-speed
    slice operations instead of per-pixel Python loops.
    """

    def __init__(self):
        self.red = bytearray(DEV_W * DEV_H)
        self.grn = bytearray(DEV_W * DEV_H)
        self.blu = bytearray(DEV_W * DEV_H)
        self.tables = {}

    def blend_tables(self, colour, alpha):
        key = (colour[0], colour[1], colour[2], alpha)
        cached = self.tables.get(key)
        if cached is not None:
            return cached
        keep = 255 - alpha
        made = []
        for chan in colour:
            table = bytes(
                clamp255((v * keep + chan * alpha + 127) // 255)
                for v in range(256)
            )
            made.append(table)
        result = (made[0], made[1], made[2])
        self.tables[key] = result
        return result

    def span(self, y, x0, x1, colour, alpha=255):
        if y < 0 or y >= DEV_H:
            return
        if x0 < 0:
            x0 = 0
        if x1 > DEV_W:
            x1 = DEV_W
        if x1 <= x0:
            return
        start = y * DEV_W + x0
        stop = y * DEV_W + x1
        if alpha >= 255:
            width = x1 - x0
            self.red[start:stop] = bytes((colour[0],)) * width
            self.grn[start:stop] = bytes((colour[1],)) * width
            self.blu[start:stop] = bytes((colour[2],)) * width
        else:
            tr, tg, tb = self.blend_tables(colour, alpha)
            self.red[start:stop] = self.red[start:stop].translate(tr)
            self.grn[start:stop] = self.grn[start:stop].translate(tg)
            self.blu[start:stop] = self.blu[start:stop].translate(tb)

    def ellipse(self, cx, cy, rx, ry, colour, alpha=255):
        cx = cx * SCALE
        cy = cy * SCALE
        rx = rx * SCALE
        ry = ry * SCALE
        y0 = int(math.floor(cy - ry))
        y1 = int(math.ceil(cy + ry))
        for y in range(y0, y1 + 1):
            dy = (y - cy) / ry
            if dy < -1.0 or dy > 1.0:
                continue
            half = rx * math.sqrt(1.0 - dy * dy)
            self.span(y, int(cx - half), int(cx + half) + 1, colour, alpha)

    def rellipse(self, cx, cy, rx, ry, degrees, colour, alpha=255):
        cx = cx * SCALE
        cy = cy * SCALE
        rx = rx * SCALE
        ry = ry * SCALE
        theta = math.radians(degrees)
        cos_t = math.cos(theta)
        sin_t = math.sin(theta)
        reach = math.sqrt(rx * rx + ry * ry)
        y0 = int(math.floor(cy - reach))
        y1 = int(math.ceil(cy + reach))
        coef_a = cos_t * cos_t / (rx * rx) + sin_t * sin_t / (ry * ry)
        cross = sin_t * cos_t * (1.0 / (rx * rx) - 1.0 / (ry * ry))
        coef_c0 = sin_t * sin_t / (rx * rx) + cos_t * cos_t / (ry * ry)
        for y in range(y0, y1 + 1):
            dy = y - cy
            coef_b = 2.0 * dy * cross
            coef_c = dy * dy * coef_c0 - 1.0
            disc = coef_b * coef_b - 4.0 * coef_a * coef_c
            if disc < 0.0:
                continue
            root = math.sqrt(disc)
            dx0 = (-coef_b - root) / (2.0 * coef_a)
            dx1 = (-coef_b + root) / (2.0 * coef_a)
            self.span(y, int(cx + dx0), int(cx + dx1) + 1, colour, alpha)

    def clipped_ellipse(self, cx, cy, rx, ry, clips, colour, alpha=255):
        cx = cx * SCALE
        cy = cy * SCALE
        rx = rx * SCALE
        ry = ry * SCALE
        y0 = int(math.floor(cy - ry))
        y1 = int(math.ceil(cy + ry))
        for y in range(y0, y1 + 1):
            dy = (y - cy) / ry
            if dy < -1.0 or dy > 1.0:
                continue
            half = rx * math.sqrt(1.0 - dy * dy)
            px0 = int(cx - half)
            px1 = int(cx + half) + 1
            for (ccx, ccy, crx, cry) in clips:
                ccx = ccx * SCALE
                ccy = ccy * SCALE
                crx = crx * SCALE
                cry = cry * SCALE
                cdy = (y - ccy) / cry
                if cdy < -1.0 or cdy > 1.0:
                    continue
                chalf = crx * math.sqrt(1.0 - cdy * cdy)
                ix0 = max(px0, int(ccx - chalf))
                ix1 = min(px1, int(ccx + chalf) + 1)
                if ix1 > ix0:
                    self.span(y, ix0, ix1, colour, alpha)

    def disc(self, cx, cy, radius, colour, alpha=255):
        self.ellipse(cx, cy, radius, radius, colour, alpha)

    def capsule(self, x0, y0, x1, y1, width, colour, alpha=255):
        dist = math.hypot(x1 - x0, y1 - y0)
        steps = max(2, int(dist / max(1.0, width * 0.35)))
        radius = width * 0.5
        for i in range(steps + 1):
            t = i / steps
            self.disc(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, radius, colour, alpha)

    def stroke_points(self, points, width, colour, alpha=255):
        for i in range(len(points) - 1):
            ax, ay = points[i]
            bx, by = points[i + 1]
            self.capsule(ax, ay, bx, by, width, colour, alpha)

    def bezier(self, p0, p1, p2, width, colour, alpha=255):
        points = []
        steps = 26
        for i in range(steps + 1):
            t = i / steps
            u = 1.0 - t
            x = u * u * p0[0] + 2.0 * u * t * p1[0] + t * t * p2[0]
            y = u * u * p0[1] + 2.0 * u * t * p1[1] + t * t * p2[1]
            points.append((x, y))
        self.stroke_points(points, width, colour, alpha)

    def polygon(self, points, colour, alpha=255):
        dev = [(x * SCALE, y * SCALE) for (x, y) in points]
        ys = [p[1] for p in dev]
        y0 = int(math.floor(min(ys)))
        y1 = int(math.ceil(max(ys)))
        count = len(dev)
        for y in range(y0, y1 + 1):
            hits = []
            for i in range(count):
                ax, ay = dev[i]
                bx, by = dev[(i + 1) % count]
                if (ay <= y < by) or (by <= y < ay):
                    t = (y - ay) / (by - ay)
                    hits.append(ax + t * (bx - ax))
            hits.sort()
            for i in range(0, len(hits) - 1, 2):
                self.span(y, int(hits[i]), int(hits[i + 1]) + 1, colour, alpha)

    def soft_ellipse(self, cx, cy, rx, ry, colour, alpha):
        layers = (
            (1.00, 0.16), (0.90, 0.17), (0.80, 0.18), (0.70, 0.19),
            (0.60, 0.20), (0.50, 0.21), (0.40, 0.22),
        )
        for (scale, share) in layers:
            layer_alpha = int(alpha * share)
            if layer_alpha > 0:
                self.ellipse(cx, cy, rx * scale, ry * scale, colour, layer_alpha)

    def heart(self, cx, cy, size, colour, alpha=255):
        self.disc(cx - size * 0.34, cy - size * 0.22, size * 0.36, colour, alpha)
        self.disc(cx + size * 0.34, cy - size * 0.22, size * 0.36, colour, alpha)
        self.polygon(
            [
                (cx - size * 0.66, cy - size * 0.04),
                (cx + size * 0.66, cy - size * 0.04),
                (cx, cy + size * 0.66),
            ],
            colour,
            alpha,
        )

    def sparkle(self, cx, cy, size, colour, alpha=200):
        self.ellipse(cx, cy, size * 0.16, size, colour, alpha)
        self.ellipse(cx, cy, size, size * 0.16, colour, alpha)
        self.disc(cx, cy, size * 0.20, colour, alpha)


# Palette: warm nursery tones, cream and ginger fur, rose knit.
BG_TOP = (255, 227, 194)
BG_MID = (255, 241, 222)
BG_BOT = (255, 219, 190)
GLOW = (255, 248, 236)
BOKEH = (255, 214, 170)
SPARK = (255, 205, 130)
SHADOW = (196, 132, 92)
OUTLINE = (156, 102, 66)
CREAM = (255, 242, 223)
CREAM_SHADE = (246, 222, 192)
MUZZLE = (255, 249, 239)
GINGER = (232, 161, 92)
GINGER_DARK = (201, 123, 61)
EAR_BROWN = (217, 142, 74)
INNER_EAR = (246, 199, 155)
NOSE = (74, 44, 32)
EYE_DARK = (58, 35, 23)
EYE_PUPIL = (30, 18, 11)
IRIS_GLOW = (122, 74, 38)
WHITE = (255, 255, 255)
BLUSH = (255, 179, 193)
TONGUE = (255, 158, 176)
TONGUE_LINE = (232, 116, 140)
PAD = (255, 167, 184)
BROW = (176, 123, 79)
FRECKLE = (201, 138, 94)
BLANKET = (239, 160, 180)
BLANKET_DARK = (222, 127, 153)
BLANKET_LIGHT = (248, 190, 205)
TRIM = (255, 243, 224)
COLLAR = (127, 209, 192)
COLLAR_DARK = (94, 178, 160)
GOLD = (242, 193, 78)
HEART_PINK = (255, 143, 168)


class FixedRandom:
    """A tiny linear congruential generator with a fixed seed.

    Used only to scatter fur strokes and bokeh in a way that is
    identical on every run: no clock and no system randomness.
    """

    def __init__(self, seed):
        self.state = seed % 2147483648

    def next(self):
        self.state = (self.state * 1103515245 + 12345) % 2147483648
        return self.state / 2147483648.0

    def between(self, low, high):
        return low + (high - low) * self.next()


def paint_background(canvas):
    stops = ((0.0, BG_TOP), (0.55, BG_MID), (1.0, BG_BOT))
    for y in range(DEV_H):
        t = y / (DEV_H - 1)
        if t <= stops[1][0]:
            colour = mix(stops[0][1], stops[1][1], t / stops[1][0])
        else:
            span_t = (t - stops[1][0]) / (stops[2][0] - stops[1][0])
            colour = mix(stops[1][1], stops[2][1], span_t)
        canvas.span(y, 0, DEV_W, colour)
    canvas.soft_ellipse(512, 430, 400, 380, GLOW, 190)
    rng = FixedRandom(20261205)
    bokeh_spots = []
    for _ in range(26):
        bx = rng.between(30, 994)
        by = rng.between(30, 760)
        br = rng.between(14, 58)
        ba = int(rng.between(26, 64))
        bokeh_spots.append((bx, by, br, ba))
    for (bx, by, br, ba) in bokeh_spots:
        canvas.soft_ellipse(bx, by, br, br, BOKEH, ba)
    canvas.soft_ellipse(512, 806, 340, 48, SHADOW, 150)


def blanket_top_y(x):
    return 788.0 + 18.0 * math.sin(math.pi * x / 1024.0)


def paint_blanket(canvas):
    top_points = []
    x = 0.0
    while x <= 1024.0:
        top_points.append((x, blanket_top_y(x)))
        x += 32.0
    blanket_points = top_points + [(1024.0, 1024.0), (0.0, 1024.0)]
    canvas.polygon(blanket_points, BLANKET)
    canvas.soft_ellipse(512, 980, 560, 130, BLANKET_DARK, 90)
    trim_points = []
    for (px, py) in top_points:
        trim_points.append((px, py + 17.0))
    band_points = top_points + list(reversed(trim_points))
    canvas.polygon(band_points, TRIM)
    stitch_x = 14.0
    while stitch_x < 1020.0:
        sy = blanket_top_y(stitch_x) + 8.5
        canvas.capsule(stitch_x, sy, stitch_x + 13.0, sy, 4.0, BLANKET_DARK, 190)
        stitch_x += 30.0
    row = 0
    knit_y = 842.0
    while knit_y < 1010.0:
        offset = 17.0 if row % 2 else 0.0
        knit_x = 26.0 + offset
        while knit_x < 1010.0:
            canvas.capsule(knit_x - 9.0, knit_y - 7.0, knit_x, knit_y + 7.0, 5.0, BLANKET_DARK, 130)
            canvas.capsule(knit_x, knit_y + 7.0, knit_x + 9.0, knit_y - 7.0, 5.0, BLANKET_DARK, 130)
            canvas.capsule(knit_x - 9.0, knit_y - 9.0, knit_x, knit_y + 5.0, 2.5, BLANKET_LIGHT, 110)
            knit_x += 34.0
        knit_y += 34.0
        row += 1


def fur_strokes(canvas, cx, cy, rx, ry, count, colour, seed, alpha=44):
    rng = FixedRandom(seed)
    placed = 0
    guard = 0
    while placed < count and guard < count * 30:
        guard += 1
        px = rng.between(cx - rx, cx + rx)
        py = rng.between(cy - ry, cy + ry)
        nx = (px - cx) / rx
        ny = (py - cy) / ry
        if nx * nx + ny * ny > 0.82:
            continue
        length = rng.between(9.0, 18.0)
        tilt = rng.between(-0.45, 0.45) + nx * 0.5
        ex = px + math.sin(tilt) * length
        ey = py + math.cos(tilt) * length
        canvas.capsule(px, py, ex, ey, 3.0, colour, alpha)
        placed += 1


HEAD_CLIPS = [
    (512, 470, 255, 225),
    (330, 560, 95, 95),
    (694, 560, 95, 95),
    (512, 600, 180, 110),
]


def paint_body(canvas):
    canvas.ellipse(512, 745, 196, 136, OUTLINE)
    canvas.ellipse(512, 740, 190, 130, CREAM)
    canvas.soft_ellipse(512, 800, 170, 60, CREAM_SHADE, 120)
    canvas.ellipse(512, 762, 74, 52, MUZZLE, 220)


def paint_ears(canvas):
    canvas.rellipse(296, 472, 112, 198, 16, OUTLINE)
    canvas.rellipse(728, 472, 112, 198, -16, OUTLINE)
    canvas.rellipse(300, 470, 104, 190, 16, EAR_BROWN)
    canvas.rellipse(724, 470, 104, 190, -16, GINGER_DARK)
    canvas.rellipse(322, 496, 62, 138, 16, INNER_EAR, 240)
    canvas.rellipse(702, 496, 62, 138, -16, INNER_EAR, 240)
    canvas.rellipse(300, 616, 86, 64, 16, GINGER_DARK, 120)
    canvas.rellipse(724, 616, 86, 64, -16, EAR_BROWN, 120)
    fur_strokes(canvas, 302, 480, 72, 150, 26, GINGER_DARK, 77001, 52)
    fur_strokes(canvas, 722, 480, 72, 150, 26, EAR_BROWN, 77002, 52)


def paint_head(canvas):
    canvas.ellipse(512, 474, 262, 232, OUTLINE)
    canvas.disc(330, 564, 102, OUTLINE)
    canvas.disc(694, 564, 102, OUTLINE)
    canvas.ellipse(512, 604, 187, 117, OUTLINE)
    canvas.ellipse(512, 470, 255, 225, CREAM)
    canvas.disc(330, 560, 95, CREAM)
    canvas.disc(694, 560, 95, CREAM)
    canvas.ellipse(512, 600, 180, 110, CREAM)
    canvas.clipped_ellipse(646, 398, 132, 118, HEAD_CLIPS, GINGER)
    canvas.clipped_ellipse(660, 386, 96, 84, HEAD_CLIPS, GINGER_DARK, 70)
    canvas.soft_ellipse(430, 350, 190, 120, WHITE, 80)
    canvas.soft_ellipse(512, 660, 210, 70, CREAM_SHADE, 100)
    fur_strokes(canvas, 330, 565, 70, 66, 10, CREAM_SHADE, 88001, 34)
    fur_strokes(canvas, 694, 565, 70, 66, 10, CREAM_SHADE, 88002, 34)


def paint_tuft(canvas):
    canvas.capsule(492, 262, 472, 230, 24, OUTLINE)
    canvas.capsule(532, 262, 552, 230, 24, OUTLINE)
    canvas.capsule(512, 260, 512, 222, 26, OUTLINE)
    canvas.capsule(494, 262, 478, 236, 17, CREAM)
    canvas.capsule(530, 262, 546, 236, 17, CREAM)
    canvas.capsule(512, 260, 512, 230, 19, CREAM)
    canvas.capsule(512, 248, 512, 234, 9, CREAM_SHADE, 170)


def paint_collar(canvas):
    collar_points = []
    for i in range(25):
        t = i / 24.0
        x = 404.0 + 216.0 * t
        y = 690.0 + 16.0 * math.sin(math.pi * t)
        collar_points.append((x, y))
    canvas.stroke_points(collar_points, 27.0, COLLAR_DARK)
    canvas.stroke_points(collar_points, 21.0, COLLAR)
    canvas.disc(512, 712, 17, GOLD)
    canvas.disc(512, 712, 13, mix(GOLD, WHITE, 0.25))
    canvas.heart(512, 713, 13, (214, 140, 40))


def paint_eye(canvas, cx, cy, flip):
    canvas.ellipse(cx, cy, 54, 66, EYE_DARK)
    canvas.ellipse(cx, cy + 26, 42, 34, IRIS_GLOW, 210)
    canvas.ellipse(cx, cy + 4, 31, 42, EYE_PUPIL)
    canvas.disc(cx - 16 * flip, cy - 26, 15, WHITE)
    canvas.disc(cx + 17 * flip, cy + 20, 7, WHITE, 235)
    canvas.disc(cx - 4 * flip, cy - 8, 4, WHITE, 220)
    lid_points = []
    for i in range(17):
        angle = math.radians(195.0 + 150.0 * i / 16.0)
        lid_points.append((cx + 54 * math.cos(angle), cy + 66 * math.sin(angle)))
    canvas.stroke_points(lid_points, 10.0, NOSE)
    lash_base_x = cx + 48 * flip
    lash_base_y = cy - 42
    canvas.capsule(lash_base_x, lash_base_y, lash_base_x + 22 * flip, lash_base_y - 12, 7.0, NOSE)
    canvas.capsule(lash_base_x + 4 * flip, lash_base_y + 10, lash_base_x + 26 * flip, lash_base_y + 2, 7.0, NOSE)
    canvas.capsule(lash_base_x - 6 * flip, lash_base_y - 10, lash_base_x + 12 * flip, lash_base_y - 26, 7.0, NOSE)


def paint_face(canvas):
    canvas.soft_ellipse(330, 578, 50, 28, BLUSH, 150)
    canvas.soft_ellipse(694, 578, 50, 28, BLUSH, 150)
    canvas.ellipse(512, 588, 132, 90, MUZZLE)
    canvas.soft_ellipse(512, 640, 110, 34, CREAM_SHADE, 70)
    paint_eye(canvas, 408, 478, -1)
    paint_eye(canvas, 616, 478, 1)
    canvas.bezier((364, 400), (406, 378), (452, 384), 9.0, BROW, 215)
    canvas.bezier((660, 400), (618, 378), (572, 384), 9.0, BROW, 215)
    canvas.ellipse(512, 542, 39, 26, NOSE)
    canvas.polygon([(478, 548), (546, 548), (512, 574)], NOSE)
    canvas.ellipse(497, 533, 13, 7, WHITE, 200)
    canvas.ellipse(524, 552, 8, 5, (150, 96, 74), 160)
    canvas.capsule(512, 570, 512, 584, 6.0, NOSE)
    canvas.bezier((512, 584), (488, 606), (464, 596), 7.0, NOSE)
    canvas.bezier((512, 584), (536, 606), (560, 596), 7.0, NOSE)
    canvas.ellipse(512, 606, 18, 24, TONGUE)
    canvas.ellipse(512, 600, 18, 16, TONGUE)
    canvas.capsule(512, 592, 512, 620, 4.0, TONGUE_LINE, 200)
    for (fx, fy) in ((468, 576), (486, 586), (538, 586), (556, 576)):
        canvas.disc(fx, fy, 3.5, FRECKLE, 180)


def paint_paw(canvas, cx, cy):
    canvas.soft_ellipse(cx, cy + 52, 58, 18, BLANKET_DARK, 170)
    canvas.ellipse(cx, cy + 3, 60, 56, OUTLINE)
    canvas.ellipse(cx, cy, 54, 50, CREAM)
    canvas.soft_ellipse(cx, cy + 28, 46, 22, CREAM_SHADE, 110)
    for toe_x in (cx - 19, cx, cx + 19):
        canvas.capsule(toe_x, cy + 26, toe_x, cy + 42, 5.0, (222, 192, 152))
    canvas.ellipse(cx - 21, cy + 18, 9, 11, PAD)
    canvas.ellipse(cx, cy + 12, 9, 11, PAD)
    canvas.ellipse(cx + 21, cy + 18, 9, 11, PAD)
    canvas.ellipse(cx, cy + 37, 21, 14, PAD)
    canvas.ellipse(cx - 6, cy + 33, 6, 4, WHITE, 150)


def paint_decor(canvas):
    canvas.sparkle(176, 214, 26, SPARK, 210)
    canvas.sparkle(852, 176, 30, SPARK, 210)
    canvas.sparkle(884, 430, 20, SPARK, 190)
    canvas.sparkle(146, 470, 18, SPARK, 190)
    canvas.sparkle(762, 292, 15, SPARK, 180)
    canvas.disc(238, 330, 6, SPARK, 170)
    canvas.disc(806, 560, 6, SPARK, 170)
    canvas.heart(826, 318, 24, HEART_PINK, 235)
    canvas.heart(196, 596, 17, HEART_PINK, 200)


def downscale(canvas):
    out_r = bytearray(OUT_W * OUT_H)
    out_g = bytearray(OUT_W * OUT_H)
    out_b = bytearray(OUT_W * OUT_H)
    src_r = canvas.red
    src_g = canvas.grn
    src_b = canvas.blu
    for y in range(OUT_H):
        row0 = (2 * y) * DEV_W
        row1 = row0 + DEV_W
        out_row = y * OUT_W
        for x in range(OUT_W):
            i = row0 + 2 * x
            j = row1 + 2 * x
            o = out_row + x
            out_r[o] = (src_r[i] + src_r[i + 1] + src_r[j] + src_r[j + 1] + 2) // 4
            out_g[o] = (src_g[i] + src_g[i + 1] + src_g[j] + src_g[j + 1] + 2) // 4
            out_b[o] = (src_b[i] + src_b[i + 1] + src_b[j] + src_b[j + 1] + 2) // 4
    return out_r, out_g, out_b


def png_chunk(kind, data):
    return (
        struct.pack(">I", len(data))
        + kind
        + data
        + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    )


def encode_png(width, height, red, grn, blu):
    raw = bytearray()
    for y in range(height):
        raw.append(0)
        start = y * width
        stop = start + width
        row = bytearray(width * 3)
        row[0::3] = red[start:stop]
        row[1::3] = grn[start:stop]
        row[2::3] = blu[start:stop]
        raw += row
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    body = zlib.compress(bytes(raw), 9)
    return (
        b"\x89PNG\r\n\x1a\n"
        + png_chunk(b"IHDR", header)
        + png_chunk(b"IDAT", body)
        + png_chunk(b"IEND", b"")
    )


def render():
    canvas = Canvas()
    paint_background(canvas)
    paint_body(canvas)
    paint_ears(canvas)
    paint_head(canvas)
    paint_tuft(canvas)
    paint_collar(canvas)
    paint_face(canvas)
    paint_blanket(canvas)
    paint_paw(canvas, 368, 808)
    paint_paw(canvas, 656, 808)
    paint_decor(canvas)
    red, grn, blu = downscale(canvas)
    return encode_png(OUT_W, OUT_H, red, grn, blu)


def main():
    image = render()
    if len(image) > MAX_BYTES:
        print("output exceeds the 1 MiB gate", file=sys.stderr)
        return 1
    folder = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, "entry.png")
    with open(path, "wb") as handle:
        handle.write(image)
    print("wrote " + path + " (" + str(len(image)) + " bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
