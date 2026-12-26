"""The drawing tools behind the true-to-scale aircraft.

Shapes are laid out in meters: `s` runs aft from the nose tip, `y` up from the
middle of the cabin. Everything is painted large, then each screen pixel takes
whichever paint covers most of it, which keeps small details crisp.
"""
import functools
import json
import math
import os

from PIL import Image, ImageChops, ImageColor, ImageDraw, ImageFilter

BLACK, WHITE, YELLOW, RED, BLUE, GREEN = 0, 1, 2, 3, 5, 6

# Paints: (main ink, second ink, how many of every 16 dots are the second),
# and optionally a third ink with its share of the dots.
PAINTS = {
    "white": (WHITE, WHITE, 0),
    "silver": (WHITE, WHITE, 0),         # reads as white in ink; gray in SVG
    "shade": (WHITE, BLACK, 3),
    "metal": (WHITE, BLACK, 7),
    "dark": (BLACK, BLACK, 0),
    "red": (RED, RED, 0),
    "deep red": (RED, BLACK, 6),
    "blue": (BLUE, BLUE, 0),
    "slate": (BLUE, BLACK, 8),
    "navy": (BLUE, BLACK, 5),
    "royal": (BLUE, BLUE, 0),
    "cobalt": (BLUE, BLUE, 0),
    "sky": (BLUE, WHITE, 7),
    "gold": (YELLOW, YELLOW, 0),
    "orange": (YELLOW, RED, 8),
    "azure": (BLUE, WHITE, 5),
    "mist": (WHITE, BLUE, 4),
    "teal": (WHITE, GREEN, 6, BLUE, 2),
    "lime": (YELLOW, GREEN, 7),
    "purple": (BLUE, RED, 3, BLACK, 6),
    "orchid": (WHITE, RED, 5, BLUE, 4),
    "umber": (BLACK, RED, 4),
    "fur": (RED, YELLOW, 6, BLACK, 4),
    "tan": (YELLOW, RED, 6, BLACK, 1),
    "bark": (BLACK, RED, 6),
    "haze": (WHITE, BLACK, 1),
    "forest": (GREEN, BLACK, 3),
    "green": (GREEN, GREEN, 0),
    "yellow": (YELLOW, YELLOW, 0),
    "burgundy": (RED, BLACK, 7),
    "peacock": (BLUE, GREEN, 8),
    "ember": (RED, YELLOW, 4),
    "magenta": (RED, WHITE, 3),
    "breeze": (BLUE, WHITE, 3),
    "black": (BLACK, BLACK, 0),
    "cyan": (BLUE, WHITE, 6),
    "sand": (YELLOW, WHITE, 4),
    "plum": (BLACK, BLACK, 0),
    "flag red": (RED, RED, 0),
    "ice": (WHITE, BLUE, 4),
    "vivid": (BLUE, BLUE, 0),
    "lagoon": (BLUE, WHITE, 4),
    "deep blue": (BLUE, BLUE, 0),
    "ba blue": (BLUE, BLUE, 0),
    "flag green": (GREEN, GREEN, 0),
    "leaf": (GREEN, YELLOW, 6),
    "pale leaf": (YELLOW, WHITE, 6),
    "violet": (RED, BLUE, 7),
    "pale violet": (WHITE, RED, 4, BLUE, 3),
    "pale sky": (BLUE, WHITE, 8),
    "grape": (BLUE, RED, 4, BLACK, 5),
    "mauve": (BLUE, RED, 7, BLACK, 2),
    "dusky pink": (RED, BLUE, 6),
    "petal": (RED, WHITE, 6, BLUE, 3),
    "rose": (RED, BLUE, 2),
    "hibiscus": (YELLOW, RED, 5),
    "lei": (WHITE, BLACK, 2),
    "celadon": (WHITE, BLUE, 4, GREEN, 2),
    "jade": (GREEN, GREEN, 0),
    "pine": (GREEN, BLACK, 9),
    "pine teal": (GREEN, BLACK, 5, BLUE, 5),
    "crimson": (RED, BLACK, 4),
    "lilac": (WHITE, BLUE, 6),
    "pale lilac": (WHITE, BLUE, 3),
    "scarlet": (RED, RED, 0),
    "deep scarlet": (RED, BLACK, 5),
    "amber": (YELLOW, RED, 5),
    "copper": (YELLOW, RED, 5),
    "ink blue": (BLUE, BLUE, 0),
    "flag blue": (BLUE, BLUE, 0),
    "sunshine": (YELLOW, YELLOW, 0),
    "iron": (BLACK, BLACK, 0),
    "bronze": (YELLOW, BLACK, 5, RED, 3),
    "mint": (GREEN, WHITE, 4),
    "ice gray": (WHITE, WHITE, 0),
    "midnight": (BLUE, BLACK, 8),
    "pale denim": (WHITE, BLUE, 5),
    "sas blue": (BLUE, BLUE, 0),
    "mist gray": (WHITE, WHITE, 0),
    "pewter": (WHITE, BLACK, 4),
    "savoy": (BLUE, BLUE, 0),
    "savoy light": (BLUE, WHITE, 3),
    "savoy pale": (BLUE, WHITE, 6),
    "glass": (WHITE, BLACK, 5),
    "finn blue": (BLUE, BLACK, 7),
    "kenya red": (RED, RED, 0),
    "kenya green": (GREEN, GREEN, 0),
    "kenya coral": (RED, WHITE, 2),
    "falcon navy": (BLUE, BLACK, 7),
    "falcon royal": (BLUE, BLACK, 2),
    "falcon cobalt": (BLUE, WHITE, 2),
    "falcon azure": (BLUE, WHITE, 5),
    "falcon sky": (WHITE, BLUE, 6),
    "feather green": (GREEN, YELLOW, 3),
    "feather gold": (YELLOW, YELLOW, 0),
    "feather red": (RED, RED, 0),
    "europa blue": (BLUE, WHITE, 2),
    "graphite": (BLACK, BLACK, 0),
    "co sky": (WHITE, BLUE, 5),
    "desert bronze": (RED, YELLOW, 5, BLACK, 3),
    "calypso": (RED, BLUE, 8),
    "carnival purple": (RED, BLUE, 8),
    "carnival pink": (RED, WHITE, 5),
    "carnival red": (RED, RED, 0),
    "carnival gold": (YELLOW, YELLOW, 0),
    "carnival lime": (GREEN, YELLOW, 7),
    "carnival sky": (WHITE, BLUE, 6),
    "latam navy": (BLUE, BLACK, 5),
    "latam red": (RED, WHITE, 2),
    "desert sand": (WHITE, YELLOW, 2),
    "desert pale": (WHITE, WHITE, 0),
    "desert mist": (WHITE, BLACK, 3),
    "desert gold": (YELLOW, RED, 2),
    "desert brown": (RED, BLACK, 5, YELLOW, 6),
    "desert dark": (BLACK, RED, 5),
    "vista red": (RED, RED, 0),
    "vista shade": (RED, BLACK, 4),
    "vista gold": (YELLOW, BLACK, 3),
    "vista bronze": (YELLOW, BLACK, 5),
    "vista purple": (BLUE, BLACK, 6, RED, 5),
    "vista violet": (BLUE, BLACK, 8),
    "tap lime": (YELLOW, GREEN, 4),
    "tap green": (GREEN, GREEN, 0),
    "tap red": (RED, RED, 0),
    "tap shade": (RED, BLACK, 5),
    "premia navy": (BLUE, BLACK, 7),
    "premia red": (RED, YELLOW, 1),
    "savoy mid": (BLUE, BLUE, 0),
    "italian green": (GREEN, GREEN, 0),
    "italian red": (RED, RED, 0),
    "israel blue": (BLUE, BLUE, 0),
    "sandstone": (WHITE, BLACK, 5),
    "sea teal": (GREEN, BLUE, 7),
    "frost": (WHITE, GREEN, 3),
    "sea foam": (GREEN, WHITE, 7, BLUE, 3),
    "prairie navy": (BLUE, BLACK, 6),
    "lotus teal": (BLUE, GREEN, 7),
    "lotus gold": (YELLOW, RED, 2),
    "lotus amber": (YELLOW, BLACK, 4),
    "ivory": (WHITE, YELLOW, 1),
    "swallow red": (RED, RED, 0),
    "swallow blue": (BLUE, BLUE, 0),
    "southern blue": (BLUE, WHITE, 3),
    "southern navy": (BLUE, BLACK, 7),
    "bee sky": (BLUE, WHITE, 4),
    "bee pale": (WHITE, BLUE, 6),
    "bee navy": (BLUE, BLACK, 5),
    "bee blue": (BLUE, WHITE, 2),
    "masi brown": (RED, BLACK, 7),
    "masi black": (BLACK, BLACK, 0),
    "brussels navy": (BLUE, BLACK, 7),
    "brussels mist": (WHITE, BLUE, 2),
    "atlas lime": (GREEN, YELLOW, 6),
    "petra gray": (BLACK, BLUE, 4),
    "petra black": (BLACK, BLACK, 0),
    "petra slate": (BLACK, WHITE, 5),
    "petra green": (BLACK, GREEN, 4),
    "saudi navy": (BLUE, BLACK, 6),
    "accent": (BLUE, BLUE, 0),           # the airline's own color, on a color screen
}
FADE = 10                                # steps in Alaska's green and blue fades
PAINTS.update({"aurora %d" % n: (BLACK, GREEN, 5 + n) if n < 4 else (GREEN, BLACK, 9 - n) if n < 8 else
               (GREEN, WHITE, (n - 7) * 2) for n in range(FADE)})
PAINTS.update({"dusk %d" % n: (BLUE, GREEN, 1 + n) if n < 7 else (GREEN, BLUE, 9 - n)
               for n in range(FADE)})
PAINTS.update({"hula %d" % n: (RED, BLUE, 2 + n) if n < 6 else (BLUE, RED, 13 - n, BLACK, n - 4)
               for n in range(FADE)})
PAINTS.update({"blush %d" % n: (RED, WHITE, (0, 3, 6, 9, 12, 16)[n]) for n in range(6)})
PAINTS.update({"savoy %d" % n: (BLUE, WHITE, max(0, 3 - n // 2)) for n in range(FADE)})
PAINTS.update({"champagne %d" % n: (WHITE, YELLOW, (3, 1, 2, 4, 5, 6, 7, 8)[n]) for n in range(8)})
PAINTS.update({"paris %d" % n: (BLUE, WHITE, (10, 13, 12, 12, 11, 9, 7, 5)[n]) for n in range(8)})
PAINTS.update({"azzurro %d" % n: (BLUE, *((WHITE, 1), (WHITE, 2), (WHITE, 1), (BLUE, 0), (BLUE, 0), (BLUE, 0), (BLACK, 2),
                                          (BLACK, 4))[n]) for n in range(8)})
PAINTS.update({"twilight %d" % n: (WHITE, BLUE, max(0, 5 - n // 2)) for n in range(FADE)})
NAMES = list(PAINTS)
DOTS = (0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5)
LINE = 1.15                              # outline, in screen pixels
CLOSE = 14                               # pixels per meter: below this, logos are hinted
BIG = 6                                  # painting scale before reduction


def curve(points, steps=8):
    """Smooth line through points (Catmull-Rom)."""
    out = []
    p = [points[0]] + list(points) + [points[-1]]
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        for i in range(steps):
            t = i / steps
            out.append(tuple(
                0.5 * (2 * q + (r - o) * t + (2 * o - 5 * q + 4 * r - u) * t * t
                       + (3 * q - o - 3 * r + u) * t ** 3)
                for o, q, r, u in zip(a, b, c, d)))
    return out + [points[-1]]


class Easel:
    """A large canvas of paint numbers, addressed in meters."""

    big = BIG
    outlined = False                     # draws its outline before the wing goes on

    def __init__(self, craft, wide, tilt):
        self.k = wide / craft.length
        self.craft, self.tilt = craft, math.radians(tilt)
        reach = craft.length * self.k
        high = max(y for _, y in craft.body + craft.fin)
        low = min(y for _, y in list(craft.body) + list(craft.nacelle))
        outer = list(craft.body + craft.fin)
        if craft.prop:                   # small planes have more sticking out
            outer += craft.wing + craft.tailplane + [(craft.prop[0], y) for y in craft.prop[1:]]
            high, low = max(high, craft.prop[2]), min(low, craft.prop[1])
            for _, foot in tuple(craft.gear) + tuple(craft.wheels):
                low = min([low] + ([foot[1] - foot[2]] if len(foot) == 3 else [y for _, y in foot]))
        if craft.above:
            outer += craft.wing + craft.tailplane
            high = max([high] + [y for _, y in craft.tailplane])
        for points, _ in tuple(craft.below) + tuple(craft.above):
            outer += points
            high, low = max([high] + [y for _, y in points]), min([low] + [y for _, y in points])
        c, n = math.cos(self.tilt), math.sin(self.tilt)
        self.size = (int(reach * c + high * self.k * abs(n)) + 10,
                     int(reach * abs(n) + (high - low + 1.2) * self.k) + 8)
        self.img = Image.new("L", (self.size[0] * self.big, self.size[1] * self.big), 255)
        self.d = ImageDraw.Draw(self.img)
        self.stamps, self.edges = [], []
        self.hidden = []                 # stretches of cabin with no windows drawn
        self.tip = None                  # winglet paint, if not white
        self.late = None                 # anything that goes on over the engines
        self.badge = None                # paints each engine, before the wing covers it
        # hang the drawing from its highest point, nose near the right edge
        tops = [s * n - y * c for s, y in ((craft.place(s), y) for s, y in outer)]
        self.nose = (self.size[0] - 5 - max(0, -n) * high * self.k, 3 - min(tops) * self.k)

    def at(self, s, y, fixed=False):
        s = s if fixed else self.craft.place(s)
        c, n = math.cos(self.tilt), math.sin(self.tilt)
        return ((self.nose[0] + (-s * c - y * n) * self.k) * self.big,
                (self.nose[1] + (s * n - y * c) * self.k) * self.big)

    def shape(self, points, paint, fixed=False):
        self.d.polygon([self.at(*p, fixed=fixed) for p in points], fill=NAMES.index(paint))

    def line(self, points, paint, pixels, fixed=False):
        self.d.line([self.at(*p, fixed=fixed) for p in points], fill=NAMES.index(paint),
                    width=max(1, round(pixels * self.big)), joint="curve")

    def hairline(self, points):
        self.edges.append([self.at(*p) for p in points])

    def only_on(self, area, draw):
        """Run draw(), keeping only what lands inside `area`."""
        before = self.img.copy()
        draw()
        mask = Image.new("L", self.img.size, 0)
        ImageDraw.Draw(mask).polygon([self.at(*p) for p in area], fill=255)
        before.paste(self.img, (0, 0), mask)
        self.img.paste(before)

    def finish(self, edge=BLACK):
        """Reduce to screen size. Returns (picture, mask) in panel inks,
        with a one-pixel outline in the `edge` ink."""
        best = Image.new("L", self.size, 0)
        paint = Image.new("L", self.size, 255)
        for i in range(len(NAMES)):
            cover = self.img.point([255 if v == i else 0 for v in range(256)]).reduce(self.big)
            more = ImageChops.subtract(cover, best).point([0] + [255] * 255)
            paint.paste(i, (0, 0), more)
            best = ImageChops.lighter(best, cover)
        solid = self.img.point([255] * 255 + [0]).reduce(self.big).point(
            [0] * 128 + [255] * 128)
        w, h = self.size
        src, inside = paint.load(), solid.load()
        _trim_bumps(inside, w, h)
        out, mask = Image.new("L", self.size, edge), Image.new("L", self.size, 0)
        put, show = out.load(), mask.load()
        for y in range(h):
            for x in range(w):
                if inside[x, y]:
                    a, b, many, *third = PAINTS[NAMES[src[x, y]]]
                    dot = DOTS[(y & 3) * 4 + (x & 3)]
                    if third and dot >= 16 - third[1]:
                        a = third[0]
                    put[x, y] = b if dot < many else a
                    show[x, y] = 255
                elif ((x and inside[x - 1, y]) or (x < w - 1 and inside[x + 1, y])
                      or (y and inside[x, y - 1]) or (y < h - 1 and inside[x, y + 1])):
                    show[x, y] = 255
        # Hairlines go on last, one pixel wide, so they can never break up.
        lines = ImageDraw.Draw(out)
        for points in self.edges:
            lines.line([(x / self.big - .5, y / self.big - .5) for x, y in points], fill=BLACK)
        for x, y, ink in self.stamps:
            if 0 <= x < w and 0 <= y < h and show[x, y]:
                put[x, y] = ink
        left, top, right, low = mask.getbbox()
        box = (left - 1, top - 1, right + 1, low + 1)
        return out.crop(box), mask.crop(box)

    def loops(self, loops, paint, fixed=True):
        """Fill outlines, leaving their holes open."""
        spots = [[self.at(*p, fixed=fixed) for p in loop] for loop in loops]
        left, top, right, low = (int(v) for v in _box(spots))
        whole = Image.new("1", (right - left + 3, low - top + 3), 0)
        for loop in spots:
            one = Image.new("1", whole.size, 0)
            ImageDraw.Draw(one).polygon([(x - left, y - top) for x, y in loop], fill=1)
            whole = ImageChops.logical_xor(whole, one)
        self.img.paste(NAMES.index(paint), (left, top), whole)

    def clear_of_windows(self, line, front, base):
        """Lift a title that sits on the window row until a clean pixel shows
        between the two."""
        high = self.craft.WINDOWS[4]
        if base < high - .2 or (0, 99) in self.hidden:      # not above any windows
            return line
        return min(line, self.at(front, high, fixed=True)[1] / self.big - 2.6)

    def mark(self, name, front, base, cap, paints, script=False, lift=None):
        """A real wordmark or logo whose right-hand end is `front` meters from
        the nose, with capitals `cap` meters tall. Returns its other end.
        `lift` keeps it off the windows; big titles replace them instead."""
        aft = front + MARKS[name]["wide"] * cap
        if self.k >= CLOSE:
            for role, loops in MARKS[name]["parts"]:
                self.loops([[(aft - x * cap, base + y * cap) for x, y in loop] for loop in loops],
                           paints[role])
            return aft
        dots = hinted(name, cap * self.k, script)
        wide = max(x for x, _ in dots) + 1   # snapping can change this: hold the front end
        right, line = (v / self.big for v in self.at(front, base, fixed=True))
        left, aft = round(right) - wide, front + wide / self.k
        if cap < 1 if lift is None else lift:
            line = self.clear_of_windows(line, front, base)
        # Climb one whole letter at a time: a step inside a letter looks broken.
        lean = math.tan(self.tilt)
        for (x, y), (role, middle) in dots.items():
            self.stamps.append((left + x, round(line + (wide - middle) * lean) - y,
                                PAINTS[paints[role]][0]))
        return aft


def _trim_bumps(inside, w, h):
    """A nearly flat belly can flicker between two rows of pixels. Remove the
    little bumps that leaves hanging below it."""
    for y in range(h - 2, 0, -1):
        x = 0
        while x < w:
            start = x
            while x < w and inside[x, y]:
                x += 1
            if 0 < x - start <= 8 and 4 <= start and x + 4 <= w \
                    and all(inside[i, y - 1] for i in range(start - 4, x + 4)) \
                    and not any(inside[i, y + 1] for i in range(start, x)):
                for i in range(start, x):
                    inside[i, y] = 0
            x += 1


def _between(low, high, share):
    pairs = zip(ImageColor.getrgb(low), ImageColor.getrgb(high))
    return "#%02x%02x%02x" % tuple(round(a + (b - a) * share) for a, b in pairs)


class VectorEasel(Easel):
    """Writes strokes down as SVG instead of painting them."""

    outlined = True

    COLORS = {"white": "#ffffff", "accent": "#003a70", "shade": "#d5d8dc", "metal": "#a9adb3", "dark": "#1c1b1e", "silver": "#e4e7ea",
              "slate": "#36495a",
              "royal": "#304cb2", "burgundy": "#662046", "peacock": "#00707f", "ember": "#f2541b",
              "magenta": "#d6187e", "breeze": "#86b6ee", "black": "#141414", "cobalt": "#0a3fa3", "sky": "#6cace4", "gold": "#ffbf27", "haze": "#c9cdd2",
              "forest": "#00573d", "orange": "#f58220", "azure": "#1f86de", "mist": "#cfe4f5",
              "teal": "#7fd0d2", "lime": "#b5cf4f", "purple": "#4d148c", "orchid": "#b98ac9",
              "umber": "#351c15", "fur": "#9a5a2c", "tan": "#cf9355", "bark": "#4a2a18",
              "red": "#c01933", "deep red": "#8a1428", "blue": "#003a70", "navy": "#003366",
              "green": "#2e7d4f", "yellow": "#f2c230",
              "cyan": "#35b2e8", "sand": "#cba052", "plum": "#3b1a4d", "flag red": "#dd1f2d", "flag green": "#0a8f3d",
              "ice": "#6fd0f2", "vivid": "#0b62c6", "deep blue": "#10297c", "ba blue": "#0f4ea0",
              "lagoon": "#0a7fb0", "leaf": "#7ac20c", "pale leaf": "#cbe07f",
              "violet": "#a23f9c", "pale violet": "#dca7d6", "pale sky": "#79bdea", "grape": "#46216f",
              "mauve": "#7d2a8a", "dusky pink": "#a63a86", "petal": "#b8588f", "rose": "#c8125c",
              "hibiscus": "#f4452b", "lei": "#c6c4cc", "celadon": "#b3d0da",
              "sas blue": "#10309c", "mist gray": "#e9e9e7", "pewter": "#b4b4b6", "savoy": "#1560c4",
              "savoy light": "#2f88e2", "savoy pale": "#7db9f0", "savoy mid": "#6aa5f3", "glass": "#8fa9bc", "desert bronze": "#a8691c",
              **{"champagne %d" % n: color for n, color in enumerate((      # metal: bright near the top, deep below
                  "#ecd6a6", "#f8e9c6", "#f3deb0", "#ebd09a", "#e1c186", "#d4b073", "#c49d60", "#af874b"))},
              **{"paris %d" % n: color for n, color in enumerate((
                  "#5fb0e8", "#93d2f9", "#80c6f4", "#69b5eb", "#52a2de", "#3f8ecc", "#2f77b3", "#245f92"))},
              **{"azzurro %d" % n: color for n, color in enumerate((
                  "#1f6bd2", "#4b95ee", "#3681e2", "#2470d5", "#1761c6", "#1254b1", "#0e4799", "#0b3a7f"))},
              "finn blue": "#10204f", "kenya red": "#e4122a", "kenya green": "#0a8f66", "kenya coral": "#ee5b58",
              "falcon navy": "#14234c", "falcon royal": "#0c4a90", "falcon cobalt": "#0f66b4", "falcon azure": "#1f8fcf",
              "falcon sky": "#45b5dd", "feather green": "#4f8a2b", "feather gold": "#fccf1c", "feather red": "#d9252b",
              "europa blue": "#0d86e3", "graphite": "#2b2c32", "co sky": "#a9dcf8",
              "calypso": "#82308a", "carnival purple": "#9c1c8a", "carnival pink": "#ea3f9f", "carnival red": "#e5141c",
              "carnival gold": "#f7dc2c", "carnival lime": "#8edc3a", "carnival sky": "#6fd0f2", "latam navy": "#14176e",
              "latam red": "#f5384c", "desert sand": "#ead3a2", "desert pale": "#f4f1ed", "desert mist": "#c4beb9",
              "desert gold": "#e2a233", "desert brown": "#9b6424", "desert dark": "#431e1b", "vista red": "#da0e29",
              "vista shade": "#a01c30", "vista gold": "#cba567", "vista bronze": "#a88a5e", "vista purple": "#4d2465",
              "vista violet": "#30205a", "tap lime": "#cfd935", "tap green": "#3fae3d", "tap red": "#e3202a",
              "tap shade": "#a5151c", "premia navy": "#10204f", "premia red": "#e2281c", "italian green": "#0b7a4b", "italian red": "#e3202b",
              "israel blue": "#0b5cab", "sandstone": "#b3aba0", "sea teal": "#12818f", "frost": "#cfe0e1",
              "sea foam": "#6fb3b8", "prairie navy": "#17275c", "lotus teal": "#0b6b8a", "lotus gold": "#efb65a",
              "lotus amber": "#b9853c", "ivory": "#ebe4cf", "swallow red": "#e01020", "swallow blue": "#20278c",
              "southern blue": "#0a7fcb", "southern navy": "#0d1f52", "bee sky": "#19a9de", "bee pale": "#8fd3ea",
              "bee navy": "#14478f", "bee blue": "#4f8fd6", "masi brown": "#8a3f1f", "masi black": "#1b1817",
              "midnight": "#15284c", "pale denim": "#9cc6d2", "scarlet": "#ee1521", "deep scarlet": "#b80d17",
              "amber": "#f7820f", "copper": "#dc9048", "ink blue": "#0f2f96", "flag blue": "#0b47a8",
              "sunshine": "#fcd02e", "iron": "#262d35", "bronze": "#a37a3c", "mint": "#12b5a0", "ice gray": "#dfe7eb", "jade": "#00a14b", "pine": "#06331f",
              "pine teal": "#00505a", "crimson": "#a5122b", "lilac": "#a3a9db", "pale lilac": "#cdd2f0",
              "brussels navy": "#1b1c4d", "brussels mist": "#d9e8ef", "atlas lime": "#5cb531", "petra gray": "#424957",
              "petra black": "#171c2b", "petra slate": "#66727a", "petra green": "#2f474c", "saudi navy": "#222459",
              "blush 0": "#d23a55", "blush 1": "#e2566f", "blush 2": "#ea7f93", "blush 3": "#f2a8b5",
              "blush 4": "#f8cdd5", "blush 5": "#fffafa"}
    COLORS.update({"%s %d" % (name, n): _between(low, high, n / (FADE - 1)) for name, low, high in (
        ("aurora", "#04231f", "#0aa696"), ("dusk", "#062f57", "#0aa696"),
        ("hula", "#b8125f", "#46216f"), ("twilight", "#b3b8e2", "#ffffff"),
        ("savoy", "#2f88e2", "#1560c4")) for n in range(FADE)})

    def __init__(self, craft, wide, tilt):
        super().__init__(craft, wide, tilt)
        self.parts, self.clips, self.name = [], 0, "craft"

    def _path(self, points, fixed=False, close=True):
        return "M" + "L".join("%.1f %.1f" % tuple(v / self.big for v in self.at(*p, fixed=fixed))
                              for p in points) + ("Z" if close else "")

    def shape(self, points, paint, fixed=False):
        self.parts.append('<path fill="%s" d="%s"/>' % (
            self.COLORS[paint], self._path(points, fixed)))

    def line(self, points, paint, pixels, fixed=False):
        self.parts.append('<path fill="none" stroke="%s" stroke-width="%.1f" d="%s"/>' % (
            self.COLORS[paint], max(pixels, 1.6), self._path(points, fixed, close=False)))

    def hairline(self, points):
        self.line(points, "dark", 1.6)

    def loops(self, loops, paint, fixed=True):
        self.parts.append('<path fill="%s" fill-rule="evenodd" d="%s"/>' % (
            self.COLORS[paint], "".join(self._path(loop, fixed) for loop in loops)))

    def only_on(self, area, draw):
        self.clips += 1
        # named after the drawing, so several can share one web page
        label = "%s-%d" % (self.name, self.clips)
        self.parts.append('<clipPath id="%s"><path d="%s"/></clipPath><g clip-path="url(#%s)">'
                          % (label, self._path(area), label))
        draw()
        self.parts.append("</g>")

    def document(self):
        return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" '
                'stroke-linejoin="round">%s</svg>\n' % (*self.size, "".join(self.parts)))


class ColorEasel(Easel):
    """Paints in full color for a screen that has it. Draw it larger than
    needed and shrink the result, for smooth edges."""

    big = 1

    def __init__(self, craft, wide, tilt, accent="#003a70"):
        super().__init__(craft, wide, tilt)
        self.accent = accent

    def line(self, points, paint, pixels, fixed=False):
        super().line(points, paint, max(pixels, 2.2), fixed)

    def hairline(self, points):
        self.line(points, "dark", 2.2)

    def finish(self, edge="#1c1b1e"):
        """Returns (picture, mask) with an outline in the `edge` color."""
        table = []
        for name in NAMES:
            table += ImageColor.getrgb(self.accent if name == "accent"
                                       else VectorEasel.COLORS[name])
        solid = self.img.point([255] * 255 + [0])
        flat = self.img.point(list(range(255)) + [0]).convert("P")
        flat.putpalette(table + [0] * (768 - len(table)))
        mask = solid.filter(ImageFilter.MaxFilter(5))
        picture = Image.new("RGB", self.size, edge)
        picture.paste(flat.convert("RGB"), (0, 0), solid)
        return picture, mask


# -- wordmarks and logos -----------------------------------------------------
# marks.json holds the real outlines, scaled so capitals are 1 tall, with x
# from the left edge and y up from the baseline. Each mark is a list of
# [role, loops]; loops inside loops are holes.
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "marks.json"),
          encoding="utf-8") as _fh:
    MARKS = json.load(_fh)
for _name in ("crane", "oryx", "titan"):  # these face forward on both sides of a plane
    _wide = MARKS[_name]["wide"]
    MARKS[_name] = {"wide": _wide, "parts": [
        [role, [[[_wide - x, y] for x, y in loop] for loop in loops]]
        for role, loops in MARKS[_name]["parts"]]}
FINE = 8                                 # samples across each pixel


def _box(loops):
    xs, ys = [p[0] for loop in loops for p in loop], [p[1] for loop in loops for p in loop]
    return min(xs), min(ys), max(xs), max(ys)


def _coverage(loops, wide, high, spot):
    """How much of each pixel the outlines cover, 0 to 255."""
    whole = Image.new("1", (wide * FINE, high * FINE), 0)
    for loop in loops:
        one = Image.new("1", whole.size, 0)
        ImageDraw.Draw(one).polygon([tuple(v * FINE - .5 for v in spot(*p)) for p in loop], fill=1)
        whole = ImageChops.logical_xor(whole, one)
    return whole.convert("L").reduce(FINE).tobytes()


def _letters(loops):
    """Outlines grouped with their holes and dots, left to right."""
    groups = []
    for loop in sorted(loops, key=lambda one: _box([one])[0] - _box([one])[2]):
        left, _, right, _ = _box([loop])
        for (a, b), members in groups:
            if left >= a - .02 and right <= b + .02:
                members.append(loop)
                break
        else:
            groups.append(((left, right), [loop]))
    return [members for _, members in sorted(groups, key=lambda g: g[0][0])]


def _level(y):
    """Round letters poke past the line to look right in print; at this size
    that is only a stray pixel, so trim it."""
    return 0.0 if -.06 < y < 0 else 1.0 if 1 < y < 1.05 else y


@functools.lru_cache(maxsize=64)
def hinted(name, cap, script=False):
    """A mark as pixels, {(x, y up): (role, middle)}, where middle is the
    center of the letter each pixel belongs to. Letters shift by fractions of a
    pixel, and the size by a few percent, to where their edges come out
    cleanest: what a font calls hinting."""
    best, emblem = None, MARKS[name]["wide"] < 1.5
    for size in (cap * f for f in (.94, .97, 1.0, 1.03, 1.06)):
        dots, crisp, area = {}, 0, 1
        for role, loops in MARKS[name]["parts"]:
            loops = [[(x, _level(y)) for x, y in loop] for loop in loops]
            for group in ([loops] if script else _letters(loops)):
                left, low, right, high = _box(group)
                wide, tall = int((right - left) * size) + 4, int((high - low) * size) + 5
                top, pick = int(high * size) + 2, None
                for step in range(-4, 5) if not script else (0,):
                    shift = step / 8
                    x0 = math.floor(left * size + shift) - 1
                    cover = _coverage(group, wide, tall, lambda x, y: (
                        x * size + shift - x0, top - y * size))
                    sharp = sum(abs(v - 127.5) for v in cover if 8 < v < 247) \
                        + 127.5 * sum(1 for v in cover if v >= 247)
                    edge = sum(1 for v in cover if 8 < v < 247)
                    score = sharp - 70 * edge - 12 * abs(step)
                    if pick is None or score > pick[0]:
                        pick = score, x0, cover
                score, x0, cover = pick
                crisp += score
                area += sum(cover) / 255
                for n, v in enumerate(cover):
                    if v >= 122:
                        x = x0 + n % wide
                        middle = MARKS[name]["wide"] * size / 2 if emblem else \
                            x if script else (left + right) * size / 2
                        dots[x, top - 1 - n // wide] = role, middle
        crisp = crisp / area - 40 * abs(size / cap - 1)
        if best is None or crisp > best[0]:
            best = crisp, dots
    return best[1]


def _stem(top, stem, tall):
    return tuple(top) + (stem,) * (tall - len(top))


# Hand-set, 7 pixels tall: the regional jets' small print, where even good
# hinting cannot save an outline.
SMALL = {
    "A": ("..#..", ".#.#.", ".#.#.", "#...#", "#####", "#...#", "#...#"),
    "m": _stem(("####.",), "#.#.#", 5), "n": _stem(("###.",), "#..#", 5),
    "e": (".##.", "#..#", "####", "#...", ".###"), "r": ("#.#", "##.", "#..", "#..", "#.."),
    "i": ("#", ".", "#", "#", "#", "#", "#"), "c": (".##", "#..", "#..", "#..", ".##"),
    "a": (".##.", "...#", ".###", "#..#", ".###"), " ": ("..",),
    "E": ("####", "#...", "#...", "###.", "#...", "#...", "####"),
    "g": (".###", "#..#", "#..#", ".###", "...#", "###."), "l": _stem((), "#", 7),
    "U": _stem((), "#...#", 6) + (".###.",),
    "N": ("#...#", "##..#", "##..#", "#.#.#", "#..##", "#..##", "#...#"),
    "I": _stem((), "#", 7), "T": _stem(("#####",), "..#..", 7),
    "D": ("####.",) + ("#...#",) * 5 + ("####.",),
    "X": ("#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#"),
    "P": ("####.", "#...#", "#...#", "####.", "#....", "#....", "#...."),
    "R": ("####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"),
    "S": (".####", "#....", "#....", ".###.", "....#", "....#", "####."),
    "W": ("#...#",) * 3 + ("#.#.#",) * 3 + (".#.#.",),
    "d": ("...#", "...#", ".###", "#..#", "#..#", "#..#", ".###"),
    "o": (".##.", "#..#", "#..#", "#..#", ".##."), "s": (".##", "#..", ".#.", "..#", "##."),
    "v": ("#.#", "#.#", "#.#", "#.#", ".#."), "w": ("#...#", "#.#.#", "#.#.#", "#.#.#", ".#.#."),
}
DROPS = {"g": 1}                         # tails that hang below the line


def small_print(easel, text, front, base, ink):
    """Hand-set words ending `front` meters from the nose. Returns the aft end."""
    wide = sum(len(SMALL[c][0]) + 1 for c in text) - 1
    aft = front + wide / easel.k
    right, line = (v / easel.big for v in easel.at(front, base, fixed=True))
    line, start = easel.clear_of_windows(line, front, base), round(right) - wide
    left, lean = start, math.tan(easel.tilt)
    for letter in text:
        art = SMALL[letter]
        low = round(line + (start + wide - left - len(art[0]) / 2) * lean)
        for row, dots in enumerate(art):
            for col, dot in enumerate(dots):
                if dot == "#":
                    easel.stamps.append((left + col, low - len(art) + 1 + row
                                         + DROPS.get(letter, 0), ink))
        left += len(art[0]) + 1
    return aft
