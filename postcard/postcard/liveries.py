"""Airline paint, written once and fitted to every shape that airline flies.

Airline names and logos belong to their owners. They appear here only to
depict the real aircraft, for personal use.
"""
import math

from .drawing import (BILLBOARD, BLACK, BLUE, CAPITALS, GREEN, RED, SMALL, TINY, WHITE, WIDGET,
                      YELLOW, curve, lettering, pixel_lettering, widget)

CLOSE = 14          # pixels per meter: below this, hand-set pixels replace strokes


def _fit(frame, points, home):
    """Map points drawn on one fin onto another (three matching corners)."""
    (ax, ay), (bx, by), (cx, cy) = home
    det = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
    out = []
    for x, y in points:
        u = ((x - ax) * (cy - ay) - (cx - ax) * (y - ay)) / det
        v = ((bx - ax) * (y - ay) - (x - ax) * (by - ay)) / det
        out.append(tuple(a + u * (b - a) + v * (c - a) for a, b, c in zip(*frame)))
    return out


# -- Delta -------------------------------------------------------------------
DELTA_FIN = ((36.72, 7.72), (35.2, 1.6), (31.0, 3.3))
DELTA_TAIL = (                           # the widget, enormous, running off the fin
    ("deep red", ((37.0, 5.70), (33.30, 5.90), (32.50, 5.00), (34.15, 3.82), (36.6, 5.00))),
    ("red", ((32.50, 5.00), (31.77, 4.12), (32.72, 1.5), (33.78, 1.5), (34.15, 3.82))),
    ("deep red", ((36.3, 4.10), (34.72, 3.32), (36.0, 2.62))),
    ("red", ((34.72, 3.32), (34.36, 1.4), (35.6, 1.4), (36.0, 2.62))),
)


def delta(e, craft):
    def belly():
        line = list(craft.BELLY)
        e.shape([(0, line[0][1])] + line + [(line[-1][0], -9), (0, -9)], "navy")
    if hasattr(craft, "BELLY"):          # the regional jets have white bellies
        e.only_on(craft.body, belly)

    def tail():
        e.shape(craft.fin, "navy")
        for color, points in DELTA_TAIL:
            e.shape(_fit(craft.FIN_FRAME, points, DELTA_FIN), color)
    e.only_on(craft.fin, tail)
    if hasattr(craft, "TINY"):
        front, base = craft.TINY
        if e.k < CLOSE:
            pixel_lettering(e, "DELTA", front, base, BLUE, TINY)
        else:
            aft = lettering(e, "DELTA", front, base, .42, .14, "blue", .085 * e.k)
            widget(e, aft + .72, base - .04, .54)
        return "white" if hasattr(craft, "BARE_ENGINES") else "navy"
    front, base = craft.DELTA
    if e.k < CLOSE:
        aft = pixel_lettering(e, "DELTA", front, base, BLUE)
        e.stamp(WIDGET, aft + 11 / e.k, base, {"#": RED})
    else:
        aft = lettering(e, "DELTA", front + .1, base - .06, .66, .20, "blue", .13 * e.k)
        widget(e, aft + 1.12, base - .12, .84)
    return "white" if hasattr(craft, "BARE_ENGINES") else "navy"


# -- American ----------------------------------------------------------------
def _flag_tail(e, craft):
    plan = craft.STRIPES
    (top_s, top_y), (low_s, low_y) = plan["split"]
    (f1, fy1), (f2, fy2) = plan["front"]

    def edge(y, a, ay, b, by):
        return a + (b - a) * (ay - y) / (ay - by)

    rows, y, height, red = [], plan["top"] + .02, plan["first"], True
    while y > plan["bottom"] + .05:
        low = max(y - height, plan["bottom"])
        rows.append((y, low, red))
        y, height, red = low, plan["band"], not red

    def body_rows():
        for high, low, red in rows:
            if red:
                e.shape([(99, high), (edge(high, f1, fy1, f2, fy2), high),
                         (edge(low, f1, fy1, f2, fy2), low), (99, low)], "red")

    def fin_rows():
        e.shape(craft.fin, "silver")
        for high, low, red in rows:
            front = f1 - 3 if high <= low_y + .05 else None
            left = [edge(v, top_s, top_y, low_s, low_y) if front is None
                    else edge(v, f1, fy1, f2, fy2) for v in (high, low)]
            if red:
                e.shape([(99, high), (left[0], high), (left[1], low), (99, low)], "red")
            if front is None:            # blue leading edge, split by thin silver lines
                gap = plan["band"] * (.16 if e.k >= CLOSE else .22)
                mid = (high + low) / 2
                e.shape([(left[0], high), (0, high), (0, low + gap), (left[1], low + gap)], "blue")
                if e.k >= CLOSE:
                    e.shape([(edge(mid, top_s, top_y, low_s, low_y), mid), (0, mid),
                             (0, low + gap), (left[1], low + gap)], "navy")
    e.only_on(craft.body, body_rows)
    e.only_on(craft.fin, fin_rows)


def _flight_symbol(e, s, y, size):
    """The eagle: blue wing, silver beak, red wing. (s, y) is its top aft corner."""
    def spot(x, v):
        return s - x * size, y - v * size
    for points, paint in (
            (((0, 0), (.33, 0), (.44, .08), (.56, .36), (.24, .36), (.10, .24)), "blue"),
            (((.44, .56), (.58, .46), (.82, .54), (1.0, 1.0), (.68, 1.0), (.55, .90)), "red"),
            (((.32, .40), (.62, .40), (.74, .47), (.55, .45), (.42, .52)), "metal")):
        if e.k >= CLOSE or paint != "metal":
            e.shape([spot(*p) for p in points], paint, fixed=True)


def american(e, craft, eagle=False):
    e.shape(craft.body, "silver")
    _flag_tail(e, craft)
    if hasattr(craft, "BILLBOARD") and not eagle:
        front, base, tall, (s, y) = craft.BILLBOARD
        if e.k < CLOSE:
            # hand-set letters go on last, so keep them clear of a big engine
            base = max(base + (tall - 13 / e.k) / 2, max(y for _, y in craft.nacelle) + .8)
            aft = pixel_lettering(e, "American", front, base, BLUE, BILLBOARD, 2)
            e.hidden.append((front - 2.6, aft + .5))    # windows would muddle the letters
        else:
            lettering(e, "American", front, base, tall, .27, "slate", .245 * e.k)
        _flight_symbol(e, s, y, 1.17 * tall)
    elif hasattr(craft, "SMALL"):
        front, base, tall, (s, y) = craft.SMALL
        if e.k < CLOSE:
            pixel_lettering(e, "American Eagle", front, base, BLACK, SMALL)
        else:
            lettering(e, "American Eagle", front, base, tall, .10, "slate", .075 * e.k)
        _flight_symbol(e, s, y, .78)
    return "silver"


def eagle(e, craft):
    return american(e, craft, eagle=True)


# -- United ------------------------------------------------------------------
# The tail globe, laid out on an E170 fin and fitted to the others.
GLOBE_FIN = ((29.4, 7.58), (28.2, 2.10), (24.7, 3.75))
POLE = (26.4, 5.95)
GLOBE_EDGE = ((26.5, 5.9), (27.5, 5.3), (28.2, 4.4), (28.45, 3.4), (28.3, 2.6), (27.8, 1.9),
              (26.6, 1.6), (25.4, 1.6), (24.2, 1.7), (22.6, 1.9))
RINGS = (((26.35, 5.8), (26.2, 5.1), (25.9, 4.7), (25.0, 4.5)),
         ((26.6, 5.72), (27.05, 5.0), (26.7, 4.2), (25.8, 3.75), (24.0, 3.65)),
         ((26.8, 5.6), (27.6, 4.6), (27.3, 3.6), (26.3, 3.0), (24.9, 2.8), (22.8, 2.9)),
         ((27.0, 5.55), (28.05, 4.4), (28.0, 3.3), (27.3, 2.6), (26.2, 2.1), (24.5, 1.9)))
# The line along the cabin: how far back, and how far up between belly and roof.
SWOOP = ((0, .26), (.05, .34), (.11, .42), (.22, .53), (.37, .47), (.55, .325), (.74, .46),
         (.90, .66), (1.02, .84))


def _swoop(e, craft, color):
    rise = craft.crown - craft.keel
    line = curve([(x * craft.length, craft.keel + y * rise) for x, y in SWOOP], 6)
    e.shape([(0, -20)] + line + [(99, -20)], "haze", fixed=True)
    e.line(line, color, max(1.5, .16 * e.k), fixed=True)


def united(e, craft, express=False):
    e.tip = "blue"
    e.only_on(craft.body, lambda: _swoop(e, craft, "blue" if e.k < CLOSE else "navy"))

    def fit(points):
        return _fit(craft.FIN_FRAME, points, GLOBE_FIN)

    def tail():
        e.shape(craft.fin, "blue")
        edge = curve(list(GLOBE_EDGE), 4)
        for i in range(0, len(edge) - 2, 4):     # alternate slices of sky
            e.shape(fit([POLE] + edge[i:i + 3]), "sky")
        for ring in RINGS:
            e.line(fit(curve(list(ring), 5)), "white", max(1.0, .10 * e.k))
        e.line(fit(edge[:22]), "white", max(1.2, .13 * e.k))
        if hasattr(craft, "DORSAL"):
            e.shape(craft.DORSAL, "white")
    e.only_on(craft.fin, tail)
    if express and hasattr(craft, "TINY"):
        front, base = craft.TINY
        if e.k < CLOSE:
            pixel_lettering(e, "UNITED", front, base, BLUE, TINY)
        else:
            lettering(e, "UNITED", front, base, .36, .15, "blue", .075 * e.k)
        return "blue"
    if express:
        front, base = craft.EXPRESS
        if e.k < CLOSE:
            aft = pixel_lettering(e, "EXPRESS", front, base, BLUE, SMALL)
            pixel_lettering(e, "UNITED", aft + 4 / e.k, base, BLUE)
        else:
            aft = lettering(e, "EXPRESS", front, base, .46, .20, "haze", .07 * e.k)
            lettering(e, "UNITED", aft + .30, base, .46, .20, "blue", .09 * e.k)
        return "blue"
    front, base, tall, _ = craft.BILLBOARD
    # sit just above the line along the cabin
    line = craft.keel + .54 * (craft.crown - craft.keel)
    if e.k < CLOSE:
        base = line + 2.5 / e.k
        aft = pixel_lettering(e, "UNITED", front - .6, base, BLUE, CAPITALS, 2)
        e.hidden.append((front - 2.6, aft + .4))
    else:
        size = .80 * tall
        lettering(e, "UNITED", front - .6, line + .24, size, .30 * size, "blue", .17 * size * e.k)
    return "blue"


def united_express(e, craft):
    return united(e, craft, express=True)


# -- Southwest ---------------------------------------------------------------
HEART_BANDS = (                          # laid out on the 737-800
    ("silver", ((39.9, 10.2), (36.9, 10.2), (31.9, 4.1), (29.9, 3.5), (28.2, 2.55), (22.0, -1.7),
                (30.9, -1.7), (34.0, .10), (38.5, 5.10))),
    ("gold", ((38.45, 10.2), (36.9, 10.2), (31.9, 4.1), (29.9, 3.5), (28.55, 2.50), (22.5, -1.7),
              (23.5, -1.7), (31.55, 2.10))),
    ("red", ((39.9, 10.2), (38.95, 10.2), (32.05, 1.90), (24.3, -1.7), (30.1, -1.7), (33.75, .42),
             (38.35, 5.55), (39.9, 7.0))),
)


def southwest(e, craft):
    def bands():
        for color, points in HEART_BANDS:
            e.shape(points, color)
    e.shape(craft.body, "royal")
    e.shape(craft.fin, "royal")
    e.only_on(craft.body, bands)
    e.only_on(craft.fin, bands)
    front, base, tall, _ = craft.BILLBOARD
    front -= .8
    if e.k < CLOSE:
        aft = pixel_lettering(e, "Southwest", front, base, WHITE, BILLBOARD, 1)
        e.hidden.append((front - .4, aft + .4))
    else:
        lettering(e, "Southwest", front, base, tall - .1, .27, "white", .23 * e.k)
    return "royal"


# -- Frontier ----------------------------------------------------------------
# Every Frontier tail carries a different animal. This is a simplified drawing
# of Grizwald the Bear, placed where he sits on N227FR. All in A320 meters.
GRIZWALD = (
    ("bark", ((33.10, 5.62), (33.42, 5.30), (32.55, 4.60), (32.45, 5.05))),              # ears
    ("bark", ((34.40, 5.30), (34.72, 5.58), (35.08, 5.64), (35.36, 5.40), (35.32, 4.85), (34.9, 4.7))),
    ("fur", ((33.36, 5.32), (33.75, 5.40), (34.45, 5.28), (34.95, 4.98), (35.32, 4.60), (35.52, 3.55),
             (35.48, 2.60), (35.30, 1.95), (36.05, 1.40), (36.35, .85), (36.2, -.2), (30.4, -1.6),
             (30.50, -.90), (30.85, -.20), (31.30, .98), (31.85, 1.75), (32.10, 2.30), (32.08, 3.62),
             (32.35, 4.30), (32.55, 4.85))),
    ("bark", ((32.30, 2.55), (33.1, 2.85), (33.95, 2.55), (34.8, 2.85), (35.40, 2.45), (35.2, 1.75),
              (33.4, 1.55), (32.0, 1.75))),                                              # chest
    ("bark", ((31.6, .30), (33.2, .95), (35.6, .35), (35.9, -.3), (30.9, -1.5), (30.9, -.75))),
    ("tan", ((32.72, 4.55), (33.20, 5.12), (33.80, 5.24), (34.40, 5.10), (34.92, 4.55), (34.98, 3.75),
             (34.55, 3.05), (33.90, 2.85), (33.20, 3.05), (32.68, 3.75))),                # face
    ("gold", ((33.62, 4.45), (34.02, 4.45), (34.36, 3.72), (34.28, 3.12), (33.85, 2.95), (33.42, 3.12),
              (33.34, 3.72))),                                                           # muzzle
    ("dark", ((33.55, 3.66), (34.12, 3.66), (34.10, 3.38), (33.85, 3.18), (33.58, 3.38))),  # nose
    ("dark", ((33.12, 4.50), (33.48, 4.50), (33.48, 4.22), (33.12, 4.22))),               # eyes
    ("dark", ((34.20, 4.42), (34.54, 4.42), (34.54, 4.14), (34.20, 4.14))),
)


def frontier(e, craft):
    e.tip = "azure"

    def tail():
        e.shape([(20, 9), (40, 9), (40, 4.9), (20, 4.9)], "azure")
        e.shape([(20, 4.9), (40, 4.9), (40, 3.2), (20, 3.2)], "sky")
        e.shape([(20, 3.2), (40, 3.2), (40, 0), (20, 0)], "mist")
        for color, points in GRIZWALD:
            e.shape(points, color)

    def body():
        e.shape([(30.1, 2.2), (32.5, 2.2), (31.2, -3), (27.0, -3), (27.4, -1.6)], "mist")
        for color, points in GRIZWALD:
            e.shape(points, color)
        # the arrow that runs the length of the cabin
        e.shape([(4.9, -.80), (6.6, -.28), (6.6, -.80)], "green" if e.k < CLOSE else "forest")
        e.line([(6.0, -.76), (25.2, -.76)], "green" if e.k < CLOSE else "forest", max(1.2, .10 * e.k))
        e.shape([(24.2, -.45), (27.0, -.45), (26.6, -.95), (24.5, -.95)],
                "green" if e.k < CLOSE else "forest")
    e.only_on(craft.fin, tail)
    e.only_on(craft.body, body)
    if e.k < CLOSE:
        front = 7.2
        aft = pixel_lettering(e, "fRONTIER", front, .02, GREEN, CAPITALS, 1, lean=4)
        e.hidden.append((front - 1.2, aft + .4))
    else:
        lettering(e, "fRONTIER", 7.2, -.14, 1.55, .36, "forest", .30 * e.k, lean=.22)
    return "forest" if e.k >= CLOSE else "green"


# -- JetBlue -----------------------------------------------------------------
# Ribbons curl up and back from the belly. Distances are from the tail end of
# an A220-300, front edge of each ribbon first.
RIBBONS = ((15.1, "white"), (13.3, "teal"), (11.5, "cobalt"), (9.8, "orchid"), (9.25, "white"),
           (7.8, "teal"), (5.6, "cobalt"), (3.3, "white"))
CURL = ((0, 0), (.10, .20), (.44, .33), (1.18, .68), (1.90, .88), (2.9, 1.02), (4.2, 1.10))
JETBLUE_FIN = ((37.65, 5.8), (35.8, -.45), (31.6, 1.15))


def jetblue(e, craft):
    e.tip = "orchid"
    size, rise = craft.length / 38.71, craft.crown - craft.keel

    def ribbons():
        for back, color in RIBBONS:
            edge = [(craft.length - (back - x) * size, craft.keel - .3 + y * rise) for x, y in CURL]
            e.shape(curve(edge, 5) + [(99, 9), (99, -9), (edge[0][0], -9)], color, fixed=True)

    def tail():
        def band(points, color):
            e.shape(_fit(craft.FIN_FRAME, curve(points, 5) + [(45, 9), (45, -3)], JETBLUE_FIN), color)
        e.shape(craft.fin, "white")
        band([(30.4, -1.0), (31.0, .6), (32.2, 2.6)], "teal")
        band([(33.2, -1.0), (33.45, 1.2), (34.1, 3.1), (35.2, 5.2), (36.0, 6.4)], "orchid")
        band([(33.65, -1.0), (33.9, 1.2), (34.55, 3.1), (35.65, 5.2), (36.4, 6.4)], "cobalt")
        band([(35.0, -1.0), (35.35, .8), (36.0, 2.7), (36.9, 4.5), (38.2, 6.2)], "white")
    e.shape(craft.body, "cobalt")
    e.only_on(craft.body, ribbons)
    e.only_on(craft.fin, tail)
    front, base, tall, _ = craft.BILLBOARD
    if e.k < CLOSE:
        aft = pixel_lettering(e, "jetBlue", front, base + .15, WHITE, BILLBOARD, 1)
        e.hidden.append((front - 2.6, aft + .4))
    else:
        lettering(e, "jetBlue", front, base + .1, tall, .25, "white", .24 * e.k)
    return "cobalt"


# -- Allegiant ---------------------------------------------------------------
def allegiant(e, craft):
    def back():
        e.shape([(21.0, 2.2), (99, 2.2), (99, -4), (24.8, -4)], "gold")
        e.shape([(21.7, 2.2), (99, 2.2), (99, -4), (26.0, -4)], "orange")
        e.shape([(22.8, 2.2), (99, 2.2), (99, -4), (27.3, -4)], "royal")

    def sun():
        e.shape(craft.fin, "royal")
        s, y, points = 35.0, 1.5, []
        for i in range(23):              # rays alternate long and short
            turn, reach = math.radians(60 + i * 5.6), 5.3 if i % 2 else 3.7
            points.append((s - reach * math.cos(turn) * -1, y + reach * math.sin(turn)))
        e.shape([(s, y)] + points, "orange")
        e.shape([(s + 2.0 * math.cos(math.radians(a)), y + 2.0 * math.sin(math.radians(a)))
                 for a in range(0, 360, 20)], "gold")
    e.only_on(craft.body, back)
    e.only_on(craft.fin, sun)
    front, base, tall, _ = craft.BILLBOARD
    front -= 1.4
    if e.k < CLOSE:
        aft = pixel_lettering(e, "allegiant", front, base + .1, BLUE, BILLBOARD, 1)
        e.hidden.append((front - .4, aft + .4))
    else:
        lettering(e, "allegiant", front, base + .1, tall * .95, .24, "royal", .24 * e.k)
    return "royal"


# -- Alaska ------------------------------------------------------------------
# A much simplified take on the portrait, around a point on the 737's fin.
ALASKAN = (
    ("white", ((-1.45, .95), (-1.55, -.15), (-1.15, -1.25), (-.45, -2.1), (.35, -2.2), (1.05, -1.35),
               (1.5, -.2), (1.45, .95))),
    ("white", ((-1.35, 1.35), (-.85, 1.95), (.1, 2.2), (.95, 1.85), (1.35, 1.35), (.5, 1.62),
               (-.5, 1.62))),
    ("navy", ((-1.5, 1.05), (-.75, 1.0), (-.18, .72), (-.18, .42), (-.7, .62), (-1.45, .58))),
    ("navy", ((1.5, 1.05), (.75, 1.0), (.22, .72), (.22, .42), (.7, .62), (1.45, .58))),
    ("navy", ((-1.0, .36), (-.42, .30), (-.42, .10), (-1.0, .16))),
    ("navy", ((1.0, .36), (.45, .30), (.45, .10), (1.0, .16))),
    ("navy", ((-.38, -.42), (0, -.62), (.40, -.42), (.12, -.38), (-.12, -.38))),
    ("navy", ((-.95, -.72), (0, -1.05), (.92, -.72), (.55, -1.42), (0, -1.62), (-.58, -1.42))),
    ("white", ((-.66, -.92), (0, -1.14), (.64, -.92), (.42, -1.18), (0, -1.32), (-.44, -1.18))),
)


def alaska(e, craft):
    front_edge = ((30.2, 3.0), (28.8, 1.15), (26.4, -.33), (22.8, -1.7))

    def bands():
        for back, color in ((0, "lime"), (.62, "sky"), (1.35, "azure"), (2.15, "navy")):
            edge = curve([(s + back, y) for s, y in front_edge], 6)
            e.shape([(99, 3.0)] + edge + [(99, -1.7)], color)

    def tail():
        e.shape(craft.fin, "navy")
        for r, color in ((4.35, "lime"), (4.0, "sky"), (3.72, "navy")):
            e.shape([(35.6 + r * math.cos(math.radians(a)), 5.0 + r * math.sin(math.radians(a)))
                     for a in range(0, 360, 12)], color)
        for color, points in ALASKAN:
            e.shape([(36.0 + x, 4.95 + y) for x, y in points], color)
        e.shape(craft.DORSAL, "white")
        e.only_on(((25, 2.0), (25, 4.5), (31.6, 4.5), (31.6, 2.0)), bands)
    e.only_on(craft.body, bands)
    e.only_on(craft.fin, tail)
    front, base, tall, _ = craft.BILLBOARD
    front -= 2.2
    if e.k < CLOSE:
        aft = pixel_lettering(e, "Alaska", front, base - .2, BLUE, BILLBOARD, 1, lean=4)
        e.hidden.append((front - 1.4, aft + .4))
    else:
        lettering(e, "Alaska", front + .5, base - .3, tall * 1.12, .22, "navy", .30 * e.k, lean=.28)
    return "white"


# -- cargo -------------------------------------------------------------------
UPS_TOP = ((.17, 1.03), (.277, .96), (.37, .90), (.518, .80), (.592, .69), (.666, .51), (.712, .31),
           (.76, .10), (.78, -.05))
UPS_LOW = ((.17, 1.00), (.277, .915), (.37, .835), (.518, .673), (.573, .58), (.629, .44),
           (.684, .26), (.721, .10), (.74, -.05))
A300_FIN = ((54.0, 11.15), (50.5, 2.72), (44.3, 4.5))


def _along(craft, points):
    """Points given as shares of the cabin's length and height."""
    return [(x * craft.length, craft.keel + y * (craft.crown - craft.keel)) for x, y in points]


def ups(e, craft):
    e.hidden.append((0, 99))             # freighter: no windows

    def swoosh():
        for edge, color in ((UPS_LOW, "gold"), (UPS_TOP, "umber")):
            line = curve(_along(craft, edge), 6)
            e.shape(line + [(99, -9), (99, 20), (line[0][0], 20)], color, fixed=True)

    core = "dark" if e.k < CLOSE else "umber"

    def shield():
        e.shape(craft.fin, "umber")
        for color, points in (
                ("gold", ((51.15, 8.1), (50.4, 8.5), (49.5, 8.62), (48.6, 8.5), (47.85, 8.1),
                          (47.85, 6.0), (48.4, 5.3), (49.5, 4.65), (50.6, 5.3), (51.15, 6.0))),
                (core, ((50.75, 7.35), (49.5, 7.75), (48.2, 7.9), (48.2, 6.1), (48.7, 5.55),
                           (49.5, 5.1), (50.3, 5.55), (50.75, 6.1)))):
            e.shape(_fit(craft.FIN_FRAME, points, A300_FIN), color)
    e.only_on(craft.body, swoosh)
    e.only_on(craft.fin, shield)
    (s, y), = _fit(craft.FIN_FRAME, [(49.45, 6.5)], A300_FIN)
    s = craft.place(s)
    middle = craft.keel + .60 * (craft.crown - craft.keel)
    if e.k < CLOSE:
        pixel_lettering(e, "ups", s - 5.5 / e.k, y - 2 / e.k, YELLOW, TINY)
        pixel_lettering(e, "Worldwide Services", 7.4, middle, BLACK, SMALL)
    else:
        lettering(e, "ups", s - .95, y - .45, 1.35, .16, "gold", .26 * e.k)
        lettering(e, "Worldwide Services", 7.2, middle, .85, .16, "umber", .12 * e.k)
    return "white"


def fedex(e, craft):
    e.hidden.append((0, 99))

    def purple():
        a, b = _along(craft, ((.825, 1.05), (.735, -.4)))
        e.shape([a, (99, 20), (99, -9), b], "purple", fixed=True)
    e.only_on(craft.body, purple)
    e.shape(craft.fin, "purple")
    (s, y), = _fit(craft.FIN_FRAME, [(49.3, 6.6)], A300_FIN)
    s = craft.place(s)
    base = craft.keel + .44 * (craft.crown - craft.keel)
    if e.k < CLOSE:
        aft = pixel_lettering(e, "Ex", 7.4, base, RED, BILLBOARD)
        pixel_lettering(e, "Fed", aft + 1 / e.k, base, BLUE, BILLBOARD)
        aft = pixel_lettering(e, "Ex", s - 10 / e.k, y, YELLOW, TINY)
        pixel_lettering(e, "Fed", aft + 1 / e.k, y, WHITE, TINY)
    else:
        aft = lettering(e, "Ex", 7.4, base, 2.0, .28, "orange", .42 * e.k)
        lettering(e, "Fed", aft + .34, base, 2.0, .28, "purple", .42 * e.k)
        aft = lettering(e, "Ex", s - 1.7, y - .4, 1.05, .16, "orange", .22 * e.k)
        lettering(e, "Fed", aft + .2, y - .4, 1.05, .16, "white", .22 * e.k)
    return "white"


# -- private jets ------------------------------------------------------------
def private(e, craft, color="navy"):
    def stripes():
        wave = curve(_along(craft, ((0, .30), (.2, .36), (.45, .33), (.7, .42), (.9, .72))), 6)
        e.line(wave, "metal" if e.k >= CLOSE else "red", max(1.2, .05 * e.k), fixed=True)
        e.line([(s, y - .16) for s, y in wave], color, max(1.8, .11 * e.k), fixed=True)
    e.only_on(craft.body, stripes)
    e.only_on(craft.fin, lambda: e.shape([(13, 1.0), (22, 2.6), (22, 0), (13, 0)], color))
    return "white"


# -- everyone else, for now ----------------------------------------------------
def plain(tail_paint):
    """The right shape in made-up paint: white, with a tail in the airline's color."""
    def dress(e, craft):
        e.shape(craft.fin, tail_paint)
        return tail_paint
    return dress


# livery name: (painter, what a shape must have to wear it, fleet to export)
LIVERIES = {
    "american": (american, "BILLBOARD", "A319 A320 A321 A21N B738 B38M B788 B789"),
    "american-eagle": (eagle, "SMALL", "E145 CRJ7 CRJ9 E170 E75L"),
    "delta": (delta, "DELTA", "A319 A320 A321 A20N A21N B738 B739 B712 BCS1 BCS3 B752 B763"),
    "delta-connection": (delta, "FIN_FRAME", "CRJ7 CRJ9 E170 E75L"),
    "united": (united, "BILLBOARD", "A319 A320 A21N B737 B738 B739 B38M B39M B788 B789 B752 B763"),
    "united-express": (united_express, "SMALL", "E145 CRJ7 E170 E75L"),
    "southwest": (southwest, "HEART", "B737 B738 B38M"),
    "frontier": (frontier, "BEAR", "A320 A321 A20N A21N"),
    "jetblue": (jetblue, "BILLBOARD", "A320 A321 A21N BCS3"),
    "allegiant": (allegiant, "BEAR", "A319 A320"),
    "alaska": (alaska, "HEART", "B737 B738 B739 B38M B39M"),
    "ups": (ups, "FIN_FRAME", "B752 B763 A306"),
    "fedex": (fedex, "FIN_FRAME", "B752 B763"),
    "private": (private, "PRIVATE", "C750"),
}

AIRLINES = {"DAL": "delta", "AAL": "american", "UAL": "united", "SWA": "southwest",
            "FFT": "frontier", "JBU": "jetblue", "AAY": "allegiant", "ASA": "alaska",
            "UPS": "ups", "FDX": "fedex",
            # regionals that fly for one airline only
            "PDT": "american-eagle", "ENY": "american-eagle", "JIA": "american-eagle",
            "EDV": "delta-connection", "GJS": "united-express", "UCA": "united-express"}
# Republic, SkyWest and others fly for several; the ticket says which.
SOLD_BY = {"AA": "american-eagle", "DL": "delta-connection", "UA": "united-express"}
BRANDS = {"american-eagle": "American Eagle", "delta-connection": "Delta Connection",
          "united-express": "United Express"}


def brand_for(callsign, sold_by=""):
    """Livery name for a flight, or ""."""
    known = AIRLINES.get(callsign[:3], "")
    if known or callsign[:3] not in ("RPA", "SKW", "ASH"):
        return known
    return SOLD_BY.get(sold_by, "")


def livery_for(callsign, craft, sold_by=""):
    if hasattr(craft, "PRIVATE"):
        return "private"
    name = brand_for(callsign, sold_by)
    if name == "delta-connection" and not (hasattr(craft, "DELTA") or hasattr(craft, "TINY")):
        return ""
    return name if name and hasattr(craft, LIVERIES[name][1]) else ""
