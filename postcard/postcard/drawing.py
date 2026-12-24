"""The drawing tools behind the true-to-scale aircraft.

Shapes are laid out in meters: `s` runs aft from the nose tip, `y` up from the
middle of the cabin. Everything is painted large, then each screen pixel takes
whichever paint covers most of it, which keeps small details crisp.
"""
import math

from PIL import Image, ImageChops, ImageDraw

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


class Easel:
    """A large canvas of paint numbers, addressed in meters."""

    def __init__(self, craft, wide, tilt):
        self.k = wide / craft.length
        self.craft, self.tilt = craft, math.radians(tilt)
        reach = craft.length * self.k
        high = max(y for _, y in craft.body + craft.fin)
        low = min(y for _, y in craft.body + craft.nacelle)
        c, n = math.cos(self.tilt), math.sin(self.tilt)
        self.size = (int(reach * c + high * self.k * n) + 10,
                     int(reach * n + (high - low + 1.2) * self.k) + 8)
        self.img = Image.new("L", (self.size[0] * BIG, self.size[1] * BIG), 255)
        self.d = ImageDraw.Draw(self.img)
        self.stamps, self.edges = [], []
        self.hidden = []                 # stretches of cabin with no windows drawn
        self.tip = None                  # winglet paint, if not white
        # hang the drawing from its highest point, nose near the right edge
        tops = [s * n - y * c for s, y in ((craft.place(s), y) for s, y in craft.body + craft.fin)]
        self.nose = (self.size[0] - 5, 3 - min(tops) * self.k)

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

    def finish(self, edge=BLACK):
        """Reduce to screen size. Returns (picture, mask) in panel inks,
        with a one-pixel outline in the `edge` ink."""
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
            lines.line([(x / BIG - .5, y / BIG - .5) for x, y in points], fill=BLACK)
        for x, y, ink in self.stamps:
            if 0 <= x < w and 0 <= y < h and show[x, y]:
                put[x, y] = ink
        left, top, right, low = mask.getbbox()
        box = (left - 1, top - 1, right + 1, low + 1)
        return out.crop(box), mask.crop(box)

    def stamp(self, art, s, y, inks, lean=0):
        """Place hand-set pixels with their lower left corner at (s, y).
        They stay upright, so tiny letters keep perfectly clean edges.
        `lean` makes italics: one pixel over for every `lean` rows up."""
        left, base = (round(v / BIG) for v in self.at(s, y, fixed=True))
        for row, line in enumerate(art):
            for col, dot in enumerate(line):
                if dot in inks:
                    over = (len(art) - 1 - row) // lean if lean else 0
                    self.stamps.append((left + col + over, base - len(art) + 1 + row, inks[dot]))


class VectorEasel(Easel):
    """Writes strokes down as SVG instead of painting them."""

    COLORS = {"white": "#ffffff", "shade": "#d5d8dc", "metal": "#a9adb3", "dark": "#1c1b1e", "silver": "#e4e7ea",
              "slate": "#36495a",
              "royal": "#304cb2", "cobalt": "#0a3fa3", "sky": "#6cace4", "gold": "#ffbf27", "haze": "#c9cdd2",
              "forest": "#00573d", "orange": "#f58220", "azure": "#1f86de", "mist": "#cfe4f5",
              "teal": "#7fd0d2", "lime": "#b5cf4f", "purple": "#4d148c", "orchid": "#b98ac9",
              "umber": "#351c15", "fur": "#9a5a2c", "tan": "#cf9355", "bark": "#4a2a18",
              "red": "#c01933", "deep red": "#8a1428", "blue": "#003a70", "navy": "#003366",
              "green": "#2e7d4f", "yellow": "#f2c230"}

    def __init__(self, craft, wide, tilt):
        super().__init__(craft, wide, tilt)
        self.parts, self.clips, self.name = [], 0, "craft"

    def _path(self, points, fixed=False, close=True):
        return "M" + "L".join("%.1f %.1f" % tuple(v / BIG for v in self.at(*p, fixed=fixed))
                              for p in points) + ("Z" if close else "")

    def shape(self, points, paint, fixed=False):
        self.parts.append('<path fill="%s" d="%s"/>' % (
            self.COLORS[paint], self._path(points, fixed)))

    def line(self, points, paint, pixels, fixed=False):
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
        draw()
        self.parts.append("</g>")

    def document(self):
        return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" '
                'stroke-linejoin="round">%s</svg>\n' % (*self.size, "".join(self.parts)))


# -- lettering and logos -----------------------------------------------------


def arc(cx, cy, rx, ry, start, end, steps=10):
    return [(cx + rx * math.cos(math.radians(start + (end - start) * i / steps)),
             cy + ry * math.sin(math.radians(start + (end - start) * i / steps)))
            for i in range(steps + 1)]


# Pen strokes on a square one capital high.
LETTERS = {
    "D": [[(0, 0), (0, 1), (.45, 1), (.82, .8), (.92, .5), (.82, .2), (.45, 0), (0, 0)]],
    "B": [[(0, 0), (0, 1), (.36, 1)] + arc(.36, .76, .24, .24, 90, -90) + [(0, .52)],
          [(.36, .52)] + arc(.38, .26, .27, .26, 90, -90) + [(0, 0)]],
    "d": [arc(.24, .36, .23, .35, 0, 360, 20), [(.48, 1), (.48, 0)]],
    "f": [[(.05, 1), (.80, 1)], [(.02, .62), (.62, .62)], [(0, .36), (0, 0)]],   # Frontier's F
    "j": [[(.16, .71), (.16, -.12)] + arc(.0, -.12, .16, .14, 0, -100), [(.16, .93), (.16, 1.0)]],
    "k": [[(0, 0), (0, 1)], [(.42, .71), (.02, .28)], [(.16, .42), (.46, 0)]],
    "p": [[(0, .71), (0, -.27)], arc(.24, .36, .23, .35, 0, 360, 20)],
    "v": [[(0, .71), (.24, 0), (.48, .71)]],
    "W": [[(0, 1), (.24, 0), (.48, .9), (.72, 0), (.96, 1)]],
    "x": [[(0, 0), (.46, .71)], [(0, .71), (.46, 0)]],
    "E": [[(.62, 1), (0, 1), (0, 0), (.62, 0)], [(0, .52), (.55, .52)]],
    "L": [[(0, 1), (0, 0), (.72, 0)]],
    "T": [[(0, 1), (.9, 1)], [(.45, 1), (.45, 0)]],
    "A": [[(0, 0), (.45, 1), (.90, 0)], [(.17, .3), (.73, .3)]],
    "a": [arc(.24, .48, .22, .23, 140, 0) + [(.46, 0)],
          [(.46, .43), (.24, .42)] + arc(.21, .215, .19, .205, 90, 270) + [(.32, .02), (.46, .16)]],
    "c": [arc(.30, .36, .28, .35, 48, 312)],
    "e": [[(.03, .39), (.54, .39)] + arc(.29, .36, .26, .35, 5, 312)],
    "g": [arc(.24, .37, .23, .34, 0, 360, 20),
          [(.48, .71), (.48, -.05)] + arc(.25, -.05, .23, .21, 0, -145)],
    "i": [[(0, 0), (0, .71)], [(0, .93), (0, 1.0)]],
    "l": [[(0, 0), (0, 1)]],
    "m": [[(0, 0), (0, .71)], arc(.19, .46, .19, .25, 180, 0) + [(.38, 0)],
          arc(.57, .46, .19, .25, 180, 0) + [(.76, 0)]],
    "n": [[(0, 0), (0, .71)], arc(.215, .46, .215, .25, 180, 0) + [(.43, 0)]],
    "r": [[(0, 0), (0, .71)], arc(.26, .42, .26, .28, 180, 75)],
    "F": [[(.60, 1), (0, 1), (0, 0)], [(0, .50), (.52, .50)]],
    "I": [[(0, 0), (0, 1)]],
    "N": [[(0, 0), (0, 1), (.70, 0), (.70, 1)]],
    "O": [arc(.45, .5, .44, .5, 0, 360, 24)],
    "P": [[(0, 0), (0, 1), (.36, 1)] + arc(.36, .74, .26, .26, 90, -90) + [(0, .48)]],
    "R": [[(0, 0), (0, 1), (.36, 1)] + arc(.36, .75, .25, .25, 90, -90) + [(0, .50)],
          [(.34, .50), (.66, 0)]],
    "S": [arc(.32, .74, .28, .25, 35, 255) + arc(.32, .25, .30, .25, 80, -145)],
    "U": [[(0, 1), (0, .34)] + arc(.35, .34, .35, .34, 180, 360) + [(.70, 1)]],
    "X": [[(0, 0), (.66, 1)], [(0, 1), (.66, 0)]],
    "h": [[(0, 0), (0, 1)], arc(.215, .46, .215, .25, 180, 0) + [(.43, 0)]],
    "o": [arc(.27, .36, .26, .35, 0, 360, 20)],
    "s": [arc(.21, .53, .18, .18, 35, 255) + arc(.21, .18, .20, .18, 80, -145)],
    "t": [[(.14, .95), (.14, .18)] + arc(.30, .18, .16, .17, 180, 290), [(0, .70), (.38, .70)]],
    "u": [[(0, .71), (0, .26)] + arc(.215, .26, .215, .25, 180, 360), [(.43, .71), (.43, 0)]],
    "w": [[(0, .71), (.19, 0), (.38, .66), (.57, 0), (.76, .71)]],
    " ": [[(0, 0), (.12, 0)]],           # width only; never inked
}
# Titles for postcard size, set by hand: 7 pixels tall, heavy uprights.
HEAVY = {
    "D": ("####.", "##.##", "##.##", "##.##", "##.##", "##.##", "####."),
    "E": ("#####", "##...", "##...", "####.", "##...", "##...", "#####"),
    "L": ("##...", "##...", "##...", "##...", "##...", "##...", "#####"),
    "T": ("######", "..##..", "..##..", "..##..", "..##..", "..##..", "..##.."),
    "A": ("..##..", "..##..", ".####.", ".#..#.", "##..##", "######", "##..##"),
}
def _stem(top, stem, tall):
    return tuple(top) + (stem,) * (tall - len(top))


# 13 pixels tall: American's big billboard titles.
BILLBOARD = {
    "A": ("....####....", "....####....", "...##..##...", "...##..##...", "...##..##...",
          "..##....##..", "..##....##..", "..##....##..", ".##########.", ".##########.",
          ".##......##.", "##........##", "##........##"),
    "m": _stem(("##.###..###.", "###..###..##"), "##...##...##", 9),
    "e": ("..####..", ".##..##.", "##....##", "##....##", "########", "##......", "##......",
          ".##...##", "..#####."),
    "r": _stem(("##.###", "######", "###..."), "##....", 9),
    "i": _stem(("##", "##", "..", ".."), "##", 13),
    "c": ("..#####.", ".##...##", "##......", "##......", "##......", "##......", "##......",
          ".##...##", "..#####."),
    "a": (".#####.", "##...##", ".....##", ".######", "##...##", "##...##", "##...##",
          "##..###", ".###.##"),
    "n": _stem(("##.####.", "###..###"), "##....##", 9),
    "S": ("..#####.", ".##...##", "##......", "##......", ".##.....", "..####..", "....###.",
          ".....###", "......##", "......##", "......##", "##...##.", ".#####.."),
    "o": ("..####..", ".##..##.", "##....##", "##....##", "##....##", "##....##", "##....##",
          ".##..##.", "..####.."),
    "u": _stem((), "##....##", 7) + ("###..###", ".####.##"),
    "t": ("..##..", "..##..", "######", "######", "..##..", "..##..", "..##..", "..##..",
          "..##..", "..####", "...###"),
    "h": ("##......",) * 4 + ("##.####.", "###..###") + ("##....##",) * 7,
    "w": ("##..##..##",) * 5 + ("##.####.##", ".########.", "..##..##..", "..##..##.."),
    "s": (".#####.", "##...##", "##.....", "###....", ".#####.", "....###", ".....##", "##...##",
          ".#####."),
}
BILLBOARD.update({
    "B": ("######..", "##...##.", "##....##", "##....##", "##...##.", "######..", "##...##.",
          "##....##", "##....##", "##....##", "##....##", "##...##.", "######.."),
    "E": ("########", "########", "##......", "##......", "##......", "#######.", "#######.",
          "##......", "##......", "##......", "##......", "########", "########"),
    "F": ("########", "########", "##......", "##......", "##......", "#######.", "#######.",
          "##......", "##......", "##......", "##......", "##......", "##......"),
    "d": ("......##",) * 4 + (".####.##", "##..####") + ("##....##",) * 5 + ("##..####", ".####.##"),
    "g": (".####.##", "##..####") + ("##....##",) * 5 + ("##..####", ".####.##", "......##",
          "......##", "##...##.", ".#####.."),
    "j": ("..##", "..##", "....", "..##", "..##", "..##", "..##", "..##", "..##", "..##", "..##",
          "..##", "..##", "..##", "####", "###."),
    "k": ("##.....",) * 4 + ("##...##", "##..##.", "##.##..", "####...", "####...", "##.##..",
          "##..##.", "##..##.", "##...##"),
    "l": ("##",) * 13,
    "x": ("##...##", "##...##", ".##.##.", ".##.##.", "..###..", ".##.##.", ".##.##.", "##...##",
          "##...##"),
})
BILLBOARD_DROPS = {"g": 4, "j": 4}
# 11 pixels tall: all-capital billboards.
CAPITALS = {
    "f": ("#########", "#########", ".........", "########.", "########.", ".........", "##.......",
          "##.......", "##.......", "##.......", "##......."),
    "U": _stem((), "##.....##", 9) + (".##...##.", "..#####.."),
    "N": ("##.....##", "###....##", "####...##", "##.#...##", "##.##..##", "##..#..##",
          "##..##.##", "##...#.##", "##...####", "##....###", "##.....##"),
    "I": _stem((), "##", 11),
    "T": _stem(("########", "########"), "...##...", 11),
    "E": ("#######", "#######", "##.....", "##.....", "##.....", "######.", "##.....", "##.....",
          "##.....", "#######", "#######"),
    "D": ("######..", "##...##.") + ("##....##",) * 7 + ("##...##.", "######.."),
    "F": ("#######", "#######", "##.....", "##.....", "##.....", "######.", "######.", "##.....",
          "##.....", "##.....", "##....."),
    "R": ("######..", "##...##.", "##....##", "##....##", "##...##.", "######..", "##.##...",
          "##..##..", "##..##..", "##...##.", "##....##"),
    "O": ("..#####..", ".##...##.") + ("##.....##",) * 7 + (".##...##.", "..#####.."),
}
# 7 pixels tall and light: the regional jets.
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
TINY = {                                 # 5 pixels tall and heavy
    "D": ("###.", "##.#", "##.#", "##.#", "###."), "E": ("####", "##..", "###.", "##..", "####"),
    "L": ("##..", "##..", "##..", "##..", "####"), "T": ("####", ".##.", ".##.", ".##.", ".##."),
    "A": (".##.", "#..#", "#..#", "####", "#..#"), "I": ("##",) * 5,
    "U": ("#..#", "#..#", "#..#", "#..#", ".##."), "N": ("#..#", "##.#", "####", "#.##", "#..#"),
    "F": ("####", "##..", "###.", "##..", "##.."), "e": (".##.", "####", "#...", ".###"),
    "d": ("..##", ".###", "#.##", "#.##", ".###"), "x": ("#.#", ".#.", ".#.", "#.#"),
    "u": ("#.#", "#.#", "#.#", "###"), "p": ("###", "#.#", "###", "#.."), "s": ("###", "#..", "..#", "###"),
}
DROPS = {"g": 1}                         # tails that hang below the line
WIDGET = ("....#....", "....#....", "...###...", "...###...", "..#####..", "..##.##..",
          ".#.....#.", "...###...", "#########")
HEAVY.update({
    "U": ("##.##",) * 6 + (".###.",),
    "N": ("##..##", "###.##", "###.##", "######", "##.###", "##.###", "##..##"),
    "I": ("##",) * 7,
})
KERN = {"LT": -1, "TA": -1}              # tuck these pairs together


def pixel_lettering(easel, text, front, base, ink, face=HEAVY, space=1, lean=0):
    """Hand-set titles ending `front` meters from the nose. Each letter
    steps up the slope as a whole. Returns the aft end, in meters."""
    k = easel.k * math.cos(easel.tilt)
    tuck = {} if face is TINY else KERN
    gaps = [space + tuck.get(a + b, 0) for a, b in zip(text, text[1:])] + [0]
    s = begin = front + (sum(len(face[c][0]) for c in text) + sum(gaps)) / k
    for letter, gap in zip(text, gaps):
        # level each letter at its own middle
        middle = s - len(face[letter][0]) / 2 / k
        level = (easel.at(s, base, fixed=True)[1] - easel.at(middle, base, fixed=True)[1])
        drop = (BILLBOARD_DROPS if face is BILLBOARD else DROPS).get(letter, 0)
        easel.stamp(face[letter], s, base + level / BIG / easel.k - drop / easel.k, {"#": ink},
                    lean)
        s -= (len(face[letter][0]) + gap) / k
    return begin


def lettering(easel, text, front, base, tall, gap, paint, weight, lean=0.0):
    """Titles ending `front` meters from the nose. Returns where they begin."""
    wide = [max(x for stroke in LETTERS[c] for x, _ in stroke) * tall for c in text]
    kern = [gap + KERN.get(a + b, 0) * tall * .28 for a, b in zip(text, text[1:])] + [0]
    start = begin = front + sum(wide) + sum(kern)
    for i, (letter, w) in enumerate(zip(text, wide)):
        for stroke in LETTERS[letter] if letter != " " else ():
            easel.line([(start - (x + y * lean) * tall, base + y * tall) for x, y in stroke],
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
