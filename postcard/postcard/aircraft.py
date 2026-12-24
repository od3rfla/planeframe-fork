"""True-to-scale side views of real aircraft, in real liveries.

Shapes are laid out in meters: `s` runs aft from the nose tip, `y` up from the
middle of the cabin. Everything is painted large, then each screen pixel takes
whichever paint covers most of it, which keeps small details crisp.

These are original drawings, checked against published dimensions and
reference views. Airline names and logos belong to their owners and appear
here only to depict the real aircraft, for personal use.
"""
import math

from PIL import Image, ImageChops, ImageDraw

BLACK, WHITE, YELLOW, RED, BLUE, GREEN = 0, 1, 2, 3, 5, 6

# Paints: (main ink, second ink, how many of every 16 dots are the second).
PAINTS = {
    "white": (WHITE, WHITE, 0),
    "shade": (WHITE, BLACK, 3),
    "metal": (WHITE, BLACK, 7),
    "dark": (BLACK, BLACK, 0),
    "red": (RED, RED, 0),
    "deep red": (RED, BLACK, 6),
    "blue": (BLUE, BLUE, 0),
    "navy": (BLUE, BLACK, 5),
    "green": (GREEN, GREEN, 0),
    "yellow": (YELLOW, YELLOW, 0),
}
NAMES = list(PAINTS)
DOTS = (0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5)
LINE = 1.15                              # outline, in screen pixels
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


class A320Family:
    """A320neo; the A321neo adds plugs ahead of and behind the wing."""

    LENGTH = 37.57
    CROWN, KEEL = 1.92, -2.22            # 4.14 m tall cabin tube

    def __init__(self, ahead=0.0, behind=0.0):
        self.ahead, self.behind = ahead, behind
        self.length = self.LENGTH + ahead + behind

    def place(self, s):
        if s > 24:
            return s + self.ahead + self.behind
        return s + self.ahead if s > 10 else s

    def body(self):
        top = curve([(0.0, -.83), (.12, -.56), (.32, -.33), (.65, -.09), (1.37, .32),
                     (1.95, .84), (2.6, 1.27), (3.45, 1.56), (4.7, 1.82), (6.4, self.CROWN)])
        tail_top = [(29.0, self.CROWN)] + curve([(32.0, 1.88), (35.0, 1.66), (36.8, 1.38),
                                                 (37.45, 1.12)])
        tail_low = curve([(37.57, .95), (37.40, .58), (36.7, .28), (35.0, -.22), (32.8, -.88),
                          (30.4, -1.52), (28.0, -1.95), (26.0, -2.13), (24.4, self.KEEL)])
        belly = curve([(22.4, -2.22), (20.6, -2.34), (17.5, -2.42), (13.5, -2.36), (12.0, self.KEEL)])
        chin = curve([(5.8, self.KEEL), (3.8, -2.15), (2.2, -1.96), (.9, -1.66), (.25, -1.27),
                      (0.0, -.83)])
        return top + tail_top + tail_low + belly + chin

    FIN = (curve([(28.6, 1.93), (29.5, 2.10), (30.2, 2.53), (30.9, 3.22)])
           + curve([(34.55, 7.36), (34.75, 7.58), (35.02, 7.72)])
           + [(36.72, 7.72), (35.2, 1.60)])
    TAILPLANE = [(31.85, .92), (31.90, .26), (32.85, .06), (33.4, .18), (35.35, 1.40),
                 (35.0, 1.46)]
    # One clean sweep: root, straight leading edge, blended upturned tip, back.
    WING = ([(13.7, -.92), (14.8, -.50), (17.5, -.13), (20.0, .20)]
            + curve([(20.0, .20), (20.8, .42), (21.4, .92), (22.15, 1.80), (22.85, 2.62)])
            + curve([(23.25, 2.66), (22.85, 1.80), (22.25, .86), (21.6, .22), (20.7, -.10)])
            + [(19.6, -.74), (17.6, -1.08), (14.6, -1.12)])
    WING_UNDER = [(14.1, -1.0), (17.2, -.46), (20.3, .0), (20.7, -.10), (19.6, -.74),
                  (17.6, -1.08), (14.6, -1.12)]
    # LEAP-1A: big round nacelle well ahead of the wing
    NACELLE = (curve([(11.42, -1.35), (11.72, -1.14), (12.8, -1.02), (14.0, -1.06), (14.95, -1.22)])
               + curve([(14.98, -2.2), (14.90, -3.30), (13.6, -3.50), (12.4, -3.48), (11.62, -3.28),
                        (11.52, -3.05)]))
    LIP = [(11.42, -1.35), (11.72, -1.14), (11.98, -1.10), (11.90, -3.38), (11.62, -3.28),
           (11.52, -3.05)]
    CORE = [(14.95, -1.45), (15.9, -1.82), (16.75, -2.18), (16.75, -2.32), (15.9, -2.66),
            (14.92, -2.98)]
    PYLON = [(12.9, -1.04), (14.4, -.86), (17.2, -1.05), (16.2, -1.75), (14.9, -1.45)]

    def windows(self):
        s = 6.55
        while s < 27.75 + self.ahead + self.behind:
            yield s
            s += .533                    # one frame

    def doors(self):
        return (4.55, .95), (30.05 + self.ahead + self.behind, .92)


class Easel:
    """A large canvas of paint numbers, addressed in meters."""

    def __init__(self, craft, wide, tilt):
        self.k = wide / craft.length
        self.craft, self.tilt = craft, math.radians(tilt)
        reach = craft.length * self.k
        rise = 7.8 * self.k
        self.size = (int(reach * math.cos(self.tilt) + rise * math.sin(self.tilt)) + 8,
                     int(reach * math.sin(self.tilt) + 12.0 * self.k) + 8)
        self.img = Image.new("L", (self.size[0] * BIG, self.size[1] * BIG), 255)
        self.d = ImageDraw.Draw(self.img)
        self.stamps, self.edges = [], []
        self.nose = (self.size[0] - 4, (8.3 * self.k * math.cos(self.tilt)) + 2)
        self.nose = (self.nose[0], max(self.nose[1] - reach * math.sin(self.tilt), 5.5 * self.k))

    def at(self, s, y, fixed=False):
        s = s if fixed else self.craft.place(s)
        c, n = math.cos(self.tilt), math.sin(self.tilt)
        return ((self.nose[0] + (-s * c - y * n) * self.k) * BIG,
                (self.nose[1] + (s * n - y * c) * self.k) * BIG)

    def shape(self, points, paint, fixed=False):
        self.d.polygon([self.at(*p, fixed=fixed) for p in points], fill=NAMES.index(paint))

    def line(self, points, paint, pixels, fixed=False):
        self.d.line([self.at(*p, fixed=fixed) for p in points], fill=NAMES.index(paint),
                    width=max(1, round(pixels * BIG)), joint="curve")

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

    def finish(self):
        """Reduce to screen size. Returns (picture, mask) in panel inks."""
        best = Image.new("L", self.size, 0)
        paint = Image.new("L", self.size, 255)
        for i in range(len(NAMES)):
            cover = self.img.point([255 if v == i else 0 for v in range(256)]).reduce(BIG)
            more = ImageChops.subtract(cover, best).point([0] + [255] * 255)
            paint.paste(i, (0, 0), more)
            best = ImageChops.lighter(best, cover)
        solid = self.img.point([255] * 255 + [0]).reduce(BIG).point(
            [0] * 128 + [255] * 128)
        w, h = self.size
        src, inside = paint.load(), solid.load()
        out, mask = Image.new("L", self.size, BLACK), Image.new("L", self.size, 0)
        put, show = out.load(), mask.load()
        for y in range(h):
            for x in range(w):
                if inside[x, y]:
                    a, b, many = PAINTS[NAMES[src[x, y]]]
                    put[x, y] = b if DOTS[(y & 3) * 4 + (x & 3)] < many else a
                    show[x, y] = 255
                elif ((x and inside[x - 1, y]) or (x < w - 1 and inside[x + 1, y])
                      or (y and inside[x, y - 1]) or (y < h - 1 and inside[x, y + 1])):
                    show[x, y] = 255     # one-pixel black keyline
        # Hairlines go on last, one pixel wide, so they can never break up.
        lines = ImageDraw.Draw(out)
        for points in self.edges:
            lines.line([(x / BIG - .5, y / BIG - .5) for x, y in points], fill=BLACK)
        for x, y, ink in self.stamps:
            if 0 <= x < w and 0 <= y < h and show[x, y]:
                put[x, y] = ink
        return out, mask

    def stamp(self, art, s, y, inks):
        """Place hand-set pixels with their lower left corner at (s, y).
        They stay upright, so tiny letters keep perfectly clean edges."""
        left, base = (round(v / BIG) for v in self.at(s, y, fixed=True))
        for row, line in enumerate(art):
            for col, dot in enumerate(line):
                if dot in inks:
                    self.stamps.append((left + col, base - len(art) + 1 + row, inks[dot]))


class VectorEasel(Easel):
    """Also writes down every stroke, so it can be saved as an SVG."""

    COLORS = {"white": "#ffffff", "shade": "#d5d8dc", "metal": "#a9adb3", "dark": "#1c1b1e",
              "red": "#c01933", "deep red": "#8a1428", "blue": "#003a70", "navy": "#003366",
              "green": "#2e7d4f", "yellow": "#f2c230"}

    def __init__(self, craft, wide, tilt):
        super().__init__(craft, wide, tilt)
        self.parts, self.clips, self.name = [], 0, "craft"

    def _path(self, points, fixed=False, close=True):
        return "M" + "L".join("%.1f %.1f" % tuple(v / BIG for v in self.at(*p, fixed=fixed))
                              for p in points) + ("Z" if close else "")

    def shape(self, points, paint, fixed=False):
        super().shape(points, paint, fixed)
        self.parts.append('<path fill="%s" d="%s"/>' % (
            self.COLORS[paint], self._path(points, fixed)))

    def line(self, points, paint, pixels, fixed=False):
        super().line(points, paint, pixels, fixed)
        self.parts.append('<path fill="none" stroke="%s" stroke-width="%.1f" d="%s"/>' % (
            self.COLORS[paint], max(pixels, 1.6), self._path(points, fixed, close=False)))

    def hairline(self, points):
        self.line(points, "dark", 1.6)

    def only_on(self, area, draw):
        self.clips += 1
        # named after the drawing, so several can share one web page
        label = "%s-%d" % (self.name, self.clips)
        self.parts.append('<clipPath id="%s"><path d="%s"/></clipPath><g clip-path="url(#%s)">'
                          % (label, self._path(area), label))
        super().only_on(area, draw)
        self.parts.append("</g>")

    def document(self):
        return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" '
                'stroke-linejoin="round">%s</svg>\n' % (*self.size, "".join(self.parts)))


# -- lettering and logos -----------------------------------------------------
LETTERS = {                              # strokes on a 1 x 1 square
    "D": [[(0, 0), (0, 1), (.45, 1), (.82, .8), (.92, .5), (.82, .2), (.45, 0), (0, 0)]],
    "E": [[(.75, 1), (0, 1), (0, 0), (.75, 0)], [(0, .52), (.65, .52)]],
    "L": [[(0, 1), (0, 0), (.72, 0)]],
    "T": [[(0, 1), (.9, 1)], [(.45, 1), (.45, 0)]],
    "A": [[(0, 0), (.48, 1), (.96, 0)], [(.2, .3), (.76, .3)]],
}


# Titles for postcard size, set by hand: 7 pixels tall, heavy uprights.
PIXELS = {
    "D": ("####.", "##.##", "##.##", "##.##", "##.##", "##.##", "####."),
    "E": ("#####", "##...", "##...", "####.", "##...", "##...", "#####"),
    "L": ("##...", "##...", "##...", "##...", "##...", "##...", "#####"),
    "T": ("######", "..##..", "..##..", "..##..", "..##..", "..##..", "..##.."),
    "A": ("..##..", "..##..", ".####.", ".#..#.", "##..##", "######", "##..##"),
}
WIDGET = ("....#....", "....#....", "...###...", "...###...", "..#####..", "..##.##..",
          ".#.....#.", "...###...", "#########")
KERN = {"LT": -1, "TA": -1}              # tuck these pairs together


def pixel_lettering(easel, text, front, base, ink):
    """Hand-set titles ending `front` meters from the nose. Each letter
    steps up the slope as a whole. Returns the aft end, in meters."""
    k = easel.k * math.cos(easel.tilt)
    gaps = [1 + KERN.get(a + b, 0) for a, b in zip(text, text[1:])] + [0]
    s = begin = front + (sum(len(PIXELS[c][0]) for c in text) + sum(gaps)) / k
    for letter, gap in zip(text, gaps):
        # level each letter at its own middle
        middle = s - len(PIXELS[letter][0]) / 2 / k
        level = (easel.at(s, base, fixed=True)[1] - easel.at(middle, base, fixed=True)[1])
        easel.stamp(PIXELS[letter], s, base + level / BIG / easel.k, {"#": ink})
        s -= (len(PIXELS[letter][0]) + gap) / k
    return begin


def lettering(easel, text, front, base, tall, gap, paint, weight):
    """Titles ending `front` meters from the nose. Returns where they begin."""
    wide = [max(x for stroke in LETTERS[c] for x, _ in stroke) * tall for c in text]
    kern = [gap + KERN.get(a + b, 0) * tall * .28 for a, b in zip(text, text[1:])] + [0]
    start = begin = front + sum(wide) + sum(kern)
    for i, (letter, w) in enumerate(zip(text, wide)):
        for stroke in LETTERS[letter]:
            easel.line([(start - x * tall, base + y * tall) for x, y in stroke],
                       paint, weight, fixed=True)
        start -= w + kern[i]
    return begin


def widget(easel, s, base, wide, left="red", right="deep red"):
    """Delta's four-sided "widget" on the cabin; s is its aft corner."""
    def spot(x, y):
        return s - x * wide, base + y * wide
    for points, paint in (
            ([(.04, .10), (.5, .32), (.5, 1.0)], left), ([(.96, .10), (.5, .32), (.5, 1.0)], right),
            ([(0, 0), (.5, .21), (.5, 0)], left), ([(1, 0), (.5, .21), (.5, 0)], right)):
        easel.shape([spot(*p) for p in points], paint, fixed=True)


# -- liveries ----------------------------------------------------------------
def delta(e, craft):
    body = craft.body()

    def belly():
        e.shape([(0, -2.0), (2.0, -1.93), (7.5, -1.74), (11.5, -1.62), (26.3, -1.64),
                 (30.6, -1.50), (30.6, -4), (0, -4)], "navy")
    e.only_on(body, belly)

    def tail():
        e.shape(craft.FIN, "navy")
        # The widget again, enormous, tipped over and running off the fin.
        e.shape([(37.0, 5.70), (33.30, 5.90), (32.50, 5.00), (34.15, 3.82), (36.6, 5.00)], "deep red")
        e.shape([(32.50, 5.00), (31.77, 4.12), (32.72, 1.5), (33.78, 1.5), (34.15, 3.82)], "red")
        e.shape([(36.3, 4.10), (34.72, 3.32), (36.0, 2.62)], "deep red")
        e.shape([(34.72, 3.32), (34.36, 1.4), (35.6, 1.4), (36.0, 2.62)], "red")
    e.only_on(craft.FIN, tail)
    if e.k < 14:
        aft = pixel_lettering(e, "DELTA", 5.7, .84, BLUE)
        e.stamp(WIDGET, aft + 11 / e.k, .84, {"#": RED})
    else:
        aft = lettering(e, "DELTA", 5.8, .78, .66, .20, "blue", .13 * e.k)
        widget(e, aft + 1.12, .72, .84)
    return "navy"                        # engine color


NAMES_FOR_FILES = {"A20N": "a320neo", "A21N": "a321neo", "DAL": "delta", "": "blank"}


def plain(tail_paint):
    """Right shape, made-up paint: white with a tail in the airline's color."""
    def dress(e, craft):
        e.shape(craft.FIN, tail_paint)
        return tail_paint
    return dress


SHAPES = {"A20N": A320Family(), "A21N": A320Family(4.27, 2.67)}
LIVERIES = {"DAL": delta}


def draw(kind, airline, wide, tilt, tail_paint="blue"):
    return paint(Easel(SHAPES[kind], wide, tilt), airline, tail_paint).finish()


def svg(kind, airline, tail_paint="white"):
    """The same drawing as a scalable file, in full color."""
    e = VectorEasel(SHAPES[kind], 1500, 0)
    e.name = "%s-%s" % (NAMES_FOR_FILES[airline], NAMES_FOR_FILES[kind])
    return paint(e, airline, tail_paint).document()


def paint(e, airline, tail_paint):
    craft = e.craft
    body = craft.body()
    e.shape(craft.FIN, "white")
    e.shape(body, "white")
    if isinstance(e, VectorEasel):       # outline goes under wing and engine
        for edge in (craft.FIN, body):
            e.line(edge + edge[:1], "dark", 3)
    engine = LIVERIES.get(airline, plain(tail_paint))(e, craft)

    # openings
    wing = Image.new("L", e.img.size, 0)
    near = ImageDraw.Draw(wing)
    outline = [e.at(*p) for p in craft.WING + craft.WING[:1]]
    near.polygon(outline, fill=255)
    near.line(outline, fill=255, width=round(3.4 * BIG), joint="curve")
    for s in craft.windows():
        pane = [(s - .13, .22), (s + .13, .22), (s + .13, .60), (s - .13, .60)]
        # whole windows only: none half hidden by the wing
        if not any(wing.getpixel(tuple(map(int, e.at(*p, fixed=True)))) for p in pane):
            e.shape(pane, "dark", fixed=True)
    if e.k > 14:                         # smaller than this, doors turn to dust
        for s, across in craft.doors():
            e.line([(s, -.58), (s, 1.55), (s + across, 1.55), (s + across, -.58), (s, -.58)],
                   "metal", 1.2, fixed=True)
    e.shape([(1.62, .36), (2.28, .98), (2.62, 1.02), (2.66, .44), (2.1, .36)], "dark")
    e.shape([(2.78, .46), (2.76, 1.02), (3.12, 1.00), (3.40, .78), (3.34, .50)], "dark")

    e.shape(craft.TAILPLANE, "shade")
    e.line(craft.TAILPLANE + craft.TAILPLANE[:1], "dark", LINE)
    # engine, then the wing over it
    e.shape(craft.CORE, "metal")
    e.line(craft.CORE, "dark", LINE)
    e.shape(craft.PYLON, "white")
    e.shape(craft.NACELLE, engine)
    e.shape(craft.LIP, "white")
    e.line(craft.NACELLE + craft.NACELLE[:1], "dark", LINE)
    e.shape(craft.WING, "white")
    if e.k > 14:
        e.shape(craft.WING_UNDER, "shade")
    e.hairline(craft.WING + craft.WING[:1])
    return e
