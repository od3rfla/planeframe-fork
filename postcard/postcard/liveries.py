"""Airline paint, written once and fitted to every shape that airline flies.

Airline names and logos belong to their owners. They appear here only to
depict the real aircraft, for personal use.
"""
import math

from .drawing import BLACK, BLUE, CLOSE, FADE, LINE, MARKS, curve, small_print
from .traced import (A320_HOME, A333_HOME, ASA_BANDS, AURORA, AURORA_BRIGHT, AURORA_DARK,
                     AURORA_FIN, AURORA_GLOW, AURORA_NAVY, B789_HOME, BA_CONE, BA_FLAG, DISCOVER_LINE, FERN,
                     GLOBE, GLOBE_ARC, ICE_LIGHT, ICE_NAVY, MAX_HOME, RIBBON, SUN, TULIP, UAE,
                     UAE_FIN)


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


def _smooth(runs):
    """One outline from several runs of points; long runs become curves."""
    return [p for run in runs for p in (curve(run, 4) if len(run) > 4 else run)]


def _from_photo(craft, home, points):
    """Points traced on one aircraft's tail, moved to where this one's tail is."""
    return _fit([(craft.place(s), y) for s, y in craft.FIN_FRAME], points, home)


def _over_tail(e, craft, paint):
    """Paint that runs over both fin and body without a break."""
    e.only_on(craft.body, paint)
    e.only_on(craft.fin, paint)


def _behind(e, craft, color, below, edge=0.0):
    """Paint everything behind one unbroken line: down the fin's leading edge
    and on to the belly. `below` is how many meters forward it leans for each
    meter down, or a list of (share of length forward, height) to curve along.
    `edge` leaves that many meters of the leading edge bare."""
    ring = [(craft.place(s), y) for s, y in craft.fin]
    top = min(ring, key=lambda p: p[0] - 3 * p[1])
    s, y = craft.place(craft.FIN_FRAME[2][0]), craft.FIN_FRAME[2][1]
    slope = (top[0] - s) / (top[1] - y)
    root = s - slope * (y - craft.crown) + edge
    if isinstance(below, tuple):
        line = curve([(root - ahead * craft.length, craft.keel + h * (craft.crown - craft.keel))
                      for ahead, h in below], 5)
    else:
        line = [(root, craft.crown), (root - 12 * below, craft.crown - 12)]
    points = [(root + 30 * slope, craft.crown + 30)] + line + [(199, line[-1][1]), (199, 40)]
    _over_tail(e, craft, lambda: e.shape(points, color, fixed=True))


# -- Delta -------------------------------------------------------------------
DELTA_FIN = ((36.72, 7.72), (35.2, 1.6), (31.0, 3.3))
DELTA_TAIL = (                           # the widget, enormous, running off the fin
    ("deep red", ((37.0, 5.70), (33.30, 5.90), (32.50, 5.00), (34.15, 3.82), (36.6, 5.00))),
    ("red", ((32.50, 5.00), (31.77, 4.12), (32.72, 1.5), (33.78, 1.5), (34.15, 3.82))),
    ("deep red", ((36.3, 4.10), (34.72, 3.32), (36.0, 2.62))),
    ("red", ((34.72, 3.32), (34.36, 1.4), (35.6, 1.4), (36.0, 2.62))),
)


def delta(e, craft):
    if hasattr(craft, "PLATE"):          # A330s of both kinds
        e.tip = "navy"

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
    ink, small = {"ink": "blue"}, hasattr(craft, "TINY")
    front, base = craft.TINY if small else craft.DELTA
    cap = .50 if small else min(.76, .70 * (craft.crown - craft.DELTA[1]))
    aft = e.mark("delta", front, base, cap, ink)
    e.mark("widget", aft + .45 * cap, base - .06, cap * 1.18,
           {"left": "red", "right": "red" if e.k < CLOSE else "deep red"})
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


def _above_wing(craft, front, aft, base, top):
    """`base`, raised if need be so that a name from `front` to `aft` stands
    clear of the wing and engines, as far as the roof allows."""
    high = base
    for part in (craft.wing, craft.nacelle, craft.OUTER["nacelle"] if craft.OUTER else ()):
        ring = [(craft.place(s), y) for s, y in part]
        for (a, ya), (b, yb) in zip(ring, ring[1:] + ring[:1]):
            for n in range(9):
                if front <= a + (b - a) * n / 8 <= aft:
                    high = max(high, ya + (yb - ya) * n / 8 + .12)
    return max(base, min(high, craft.crown - .14 * (craft.crown - craft.keel) - top))


def american(e, craft, eagle=False):
    e.shape(craft.body, "silver")
    _flag_tail(e, craft)
    symbol = {"blue": "blue", "beak": "metal" if e.k >= CLOSE else "white", "red": "red",
              "shadow": "deep red" if e.k >= CLOSE else "red"}
    if hasattr(craft, "BILLBOARD") and not eagle:
        front, base, tall, (s, y) = craft.BILLBOARD
        if e.k < CLOSE:                  # keep the letters clear of a big engine
            base = max(base, max(y for _, y in craft.nacelle) + .6)
        cap = tall * (.86 if e.k < CLOSE else .95)
        base = _above_wing(craft, front, front + MARKS["american"]["wide"] * cap, base, cap)
        aft = e.mark("american", front, base, cap,
                     {"ink": "blue" if e.k < CLOSE else "slate"})
        e.hidden.append((0 if e.k < CLOSE else front - 2.6, aft + .4))
        size = 1.17 * tall
        e.mark("flight-symbol", s - size, y - size, size, symbol)
    else:
        front, base, tall, (s, y) = craft.SMALL
        if e.k < CLOSE:
            small_print(e, "American Eagle", front, base, BLACK)
        else:
            aft = e.mark("eagle", front, base, tall, {"ink": "slate"})
            e.mark("american", aft + .35 * tall, base, tall, {"ink": "slate"})
        e.mark("flight-symbol", s - .8, y - .8, .8, symbol)
    return "silver"


def eagle(e, craft):
    return american(e, craft, eagle=True)


# -- United ------------------------------------------------------------------
# The line along the cabin (length, height), on narrow bodies and wide ones.
SWOOP = ((-.02, .0), (.035, .10), (.06, .20), (.10, .31), (.15, .37), (.20, .405), (.27, .42), (.36, .39),
         (.50, .30), (.60, .25), (.70, .245), (.77, .27), (.85, .35), (.90, .44), (.95, .56), (1.02, .76))
WIDE_SWOOP = ((-.02, .04), (.05, .15), (.10, .22), (.15, .29), (.20, .34), (.25, .38), (.30, .41),
              (.36, .43), (.45, .40), (.60, .30), (.70, .35), (.80, .47), (.86, .57), (.95, .74), (1.02, .88))


def _swoop(e, craft, color):
    rise = craft.crown - craft.keel
    line = curve([(x * craft.length, craft.keel + y * rise) 
                  for x, y in (WIDE_SWOOP if craft.length > 50 else SWOOP)], 6)
    e.shape([(0, -20)] + line + [(99, -20)], "silver", fixed=True)
    e.line(line, color, max(1.3, .13 * e.k), fixed=True)


def united(e, craft, express=False):
    blue = "blue" if e.k < CLOSE else "cobalt"
    e.tip = blue
    e.only_on(craft.body, lambda: _swoop(e, craft, "blue" if e.k < CLOSE else "navy"))

    def tail():
        e.shape(craft.fin, blue)
        e.loops([_from_photo(craft, A320_HOME, cell) for cell in GLOBE], "ice")
        e.line(_from_photo(craft, A320_HOME, curve(GLOBE_ARC, 5)), "white", max(1.2, .12 * e.k),
               fixed=True)
        if hasattr(craft, "DORSAL"):
            e.shape(craft.DORSAL, "white")
    e.only_on(craft.fin, tail)
    ink = {"ink": blue}
    if express and hasattr(craft, "TINY"):
        front, base = craft.TINY
        e.mark("united", front, base, .46, ink)
    elif express:
        front, base = craft.EXPRESS
        if e.k < CLOSE:
            aft = small_print(e, "EXPRESS", front, base, BLUE)
        else:
            aft = e.mark("express", front, base, .50, {"ink": "haze"})
        e.mark("united", aft + .5, base, .54, ink)
    else:                                # sit just above the line along the cabin
        front = craft.BILLBOARD[0] - .8
        rise, tall = craft.crown - craft.keel, .27 * (craft.crown - craft.keel)
        base = max((craft.WINDOWS[3] + craft.WINDOWS[4]) / 2 - tall / 2, craft.keel + .50 * rise)
        aft = e.mark("united", front, base, tall, ink)
        e.hidden.append((front - 2.6, aft + .4))
    return blue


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
    aft = e.mark("southwest", front - .8, base, tall, {"ink": "white"})
    e.hidden.append((front - 1.2, aft + .4))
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
    aft = e.mark("frontier", 6.9, .02, 1.42, {"ink": "green" if e.k < CLOSE else "forest"},
                 script=True)
    e.hidden.append((5.8, aft + .4))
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
    aft = e.mark("jetblue", front, base + .1, tall * 1.06, {"ink": "white"})
    e.hidden.append((front - 2.6, aft + .4))
    return "cobalt"


# -- Allegiant ---------------------------------------------------------------
def allegiant(e, craft):
    blue = "blue" if e.k < CLOSE else "vivid"
    e.tip = blue

    def back():
        e.shape(craft.body, blue)
        for color, edge in RIBBON:       # each covers everything ahead of its edge
            line = _along(craft, curve(edge, 4))
            e.shape(line + [(-9, line[-1][1]), (-9, line[0][1])], color, fixed=True)

    def sun():
        e.shape(_from_photo(craft, MAX_HOME, _smooth(((q,) for q in SUN[0]))), "orange", fixed=True)
    e.only_on(craft.body, back)
    e.shape(craft.fin, blue)
    _over_tail(e, craft, sun)
    (s, y), = _from_photo(craft, MAX_HOME, ((.952, 1.0),))
    e.only_on(craft.fin, lambda: e.shape(
        [(s + 1.35 * math.cos(math.radians(a)), y + 1.35 * math.sin(math.radians(a)))
         for a in range(0, 360, 15)], "gold", fixed=True))
    front, base, tall, _ = craft.BILLBOARD
    aft = e.mark("allegiant", front - 1.4, base - .1, tall * .92,
                 {"ink": blue,
                  "sun": "red" if e.k < CLOSE else "orange", "core": "gold"})
    e.hidden.append((front - 1.8, aft + .4))
    return blue


# -- Alaska ------------------------------------------------------------------
# The portrait and the bands around it are traced outlines, already placed in
# 737-800 meters.
B737_FIN = ((39.4, 9.93), (37.7, 2.35), (32.7, 4.2))


def alaska(e, craft):
    navy = "blue" if e.k < CLOSE else "navy"

    def bands():
        for color, edge in ASA_BANDS:
            line = _from_photo(craft, MAX_HOME, curve(edge, 4))
            if not hasattr(craft, "HEART"):      # a slimmer body: still sweep right to the belly
                low = min(y for _, y in line)
                deep = (craft.crown - craft.keel) / (craft.crown - low)
                line = [(s, y if y > craft.crown else craft.crown - (craft.crown - y) * deep) for s, y in line]
            e.shape(line + [(199, line[-1][1]), (199, line[0][1])], color or navy, fixed=True)

    def place(points):                   # the same spot on the E175's fin
        return _fit([(craft.place(s), y) for s, y in craft.FIN_FRAME], points, B737_FIN)

    def portrait():
        for role, loops in MARKS["alaska-tail"]["parts"]:
            if role != "face":
                for loop in loops:
                    e.shape(place(loop), role, fixed=True)
        for role, loops in MARKS["alaska-tail"]["parts"]:
            if role == "face":
                e.loops([place(loop) for loop in loops], "white")
    _over_tail(e, craft, bands)
    e.only_on(craft.fin, portrait)
    e.tip = navy
    if hasattr(craft, "HEART"):
        _script(e, craft, "alaska", 4.85, craft.keel + .25 * (craft.crown - craft.keel), 8.2, navy)
        return "white"
    _script(e, craft, "alaska", 3.5, craft.keel + .30 * (craft.crown - craft.keel), 6.1, navy)
    if e.k < CLOSE:
        return "white"
    e.tip = "white"

    def stripes():                       # across the winglet
        for low, high, color in ((-9, 1.42, navy), (1.42, 1.58, "azure"), (1.58, 1.80, "lime")):
            e.shape([(15.5, low), (15.5, high - .10), (19.05, high + .12), (19.05, low)], color)
        e.hairline(craft.wing + craft.wing[:1])
    e.late = lambda: e.only_on([p for p in craft.wing if p[1] > .95], stripes)
    return "white"


def _script(e, craft, name, front, base, wide, ink):
    aft = e.mark(name, front, base, wide / MARKS[name]["wide"], {"ink": ink}, script=True)
    e.hidden.append((front - 2.2, aft + .3))


def alaska_787(e, craft):
    navy = "blue" if e.k < CLOSE else "navy"

    def place(points):
        return _from_photo(craft, B789_HOME, points)

    def above(edge, color):
        line = place(curve(edge, 4))
        e.shape(line + [(line[-1][0], 40), (199, 40)], color, fixed=True)

    def aurora():                        # dark at the belly, bright under a navy crest
        e.shape(place(_smooth(AURORA)), "aurora 0", fixed=True)
        for n in range(1, FADE):
            above([(s, low + (high - low) * n / (FADE - 1)) for (s, low), (_, high)
                   in zip(AURORA_DARK, AURORA_BRIGHT)], "aurora %d" % n)
        above(AURORA_NAVY, navy)
        roof = place(_smooth(AURORA[:1]))
        e.shape(roof + [(roof[-1][0] - 60, roof[-1][1]), (roof[-1][0] - 60, 60), (199, 60)], "white",
                fixed=True)
        low = place(_smooth(AURORA[1:2]))
        e.shape([(-60, low[0][1])] + low + [(low[-1][0], -40), (-60, -40)], "white", fixed=True)

    def feathers():                      # two, bright at their lower edge and fading upward
        e.shape(craft.fin, navy)
        for edge, reach in zip(AURORA_FIN, (.50, .20)):
            lower = curve(edge, 4)
            for n in range(FADE):
                up = reach * (1 - n / FADE) ** 1.3
                e.shape(place(lower + [(s, h + up) for s, h in lower[::-1]]), "dusk %d" % n, fixed=True)
    e.only_on(craft.body, aurora)
    e.only_on(craft.fin, feathers)
    _over_tail(e, craft, lambda: e.shape(place(_smooth(AURORA_GLOW)), "lagoon", fixed=True))
    e.only_on(craft.fin, lambda: e.shape(
        _fin(craft, [(.93, n / 10) for n in range(11)] + [(1.5, n / 10) for n in range(10, -1, -1)]),
        "white"))
    e.tip = navy
    _script(e, craft, "alaska", .137 * craft.length, craft.keel + .40 * (craft.crown - craft.keel),
            .178 * craft.length, navy)
    return "white"


# -- cargo -------------------------------------------------------------------
UPS_TOP = ((.17, 1.03), (.277, .96), (.37, .90), (.518, .80), (.592, .69), (.666, .51), (.712, .31),
           (.76, .10), (.78, -.05))
# On a 747 the brown meets the roof halfway along; gold runs on as a thin line.
UPS_747_TOP = ((.4985, 1.03), (.523, .985), (.573, .94), (.622, .875), (.671, .80), (.721, .646),
               (.760, .48), (.792, .354), (.820, .20), (.845, .0))
UPS_747_LOW = ((.375, 1.02), (.424, .992), (.474, .975), (.523, .935), (.573, .862), (.622, .765),
               (.671, .645), (.721, .458), (.752, .28), (.775, .10), (.785, -.02))
UPS_LOW = ((.17, 1.00), (.277, .915), (.37, .835), (.518, .673), (.573, .58), (.629, .44),
           (.684, .26), (.721, .10), (.74, -.05))
A300_FIN = ((54.0, 11.15), (50.5, 2.72), (44.3, 4.5))


def _along(craft, points):
    """Points given as shares of the cabin's length and height."""
    return [(x * craft.length, craft.keel + y * (craft.crown - craft.keel)) for x, y in points]


def ups(e, craft):
    e.hidden.append((0, 99))             # freighter: no windows
    jumbo = craft.UPPER is not None

    def swoosh():
        for edge, color in ((UPS_747_LOW, "gold"), (UPS_747_TOP, "umber")) if jumbo else \
                ((UPS_LOW, "gold"), (UPS_TOP, "umber")):
            line = curve(_along(craft, edge), 6)
            e.shape(line + [(99, -9), (99, 20), (line[0][0], 20)], color, fixed=True)

    e.only_on(craft.body, swoosh)
    e.shape(craft.fin, "umber")
    # low on the fin, and as large as fits behind its leading edge
    tall, wide = craft.FIN_FRAME[0][1] - craft.FIN_FRAME[1][1], MARKS["ups"]["wide"]
    (s, y), (front, _) = _fin(craft, ((.41 if jumbo else .36, .42), (1, .65)))
    size = min(.49 * tall, 2.1 * abs(s - front) / wide)
    e.mark("ups", craft.place(s) - wide * size / 2, y - size / 2, size,
           {"brown": "dark" if e.k < CLOSE else "umber", "gold": "gold"}, script=True)
    rise = craft.crown - craft.keel
    middle = craft.keel + (.64 if jumbo else .60) * rise
    front = (.1155 if jumbo else .145) * craft.length
    if e.k < CLOSE:
        small_print(e, "Worldwide Services", front, middle, BLACK)
    else:
        e.mark("worldwide", front, middle, .0165 * craft.length, {"ink": "umber"})
        if jumbo:                        # the few windows upstairs
            for s in (10.2, 10.8, 11.4):
                e.shape([(s, 3.55), (s + .3, 3.55), (s + .3, 3.95), (s, 3.95)], "dark")
    return "white"


def fedex(e, craft):
    e.hidden.append((0, 99))

    if hasattr(craft, "TAIL_MARK"):      # an engine in the way: the fin is all purple
        a, b = _along(craft, ((.825, 1.05), (.735, -.4)))
        e.only_on(craft.body, lambda: e.shape([a, (99, 20), (99, -9), b], "purple", fixed=True))
        e.shape(craft.fin, "purple")
    else:
        _behind(e, craft, "purple", .73)
    colors = {"fed": "blue", "ex": "red"} if e.k < CLOSE else {"fed": "purple", "ex": "orange"}
    big = hasattr(craft, "TAIL_MARK")
    e.mark("fedex", 7.4, craft.keel + (.36 if big else .43) * (craft.crown - craft.keel),
           2.8 if big else 2.0, colors)
    colors = {"fed": "white", "ex": "gold" if e.k < CLOSE else "orange"}
    if hasattr(craft, "TAIL_MARK"):
        e.mark("fedex", *craft.TAIL_MARK, colors)
    else:
        (s, y), = _fit(craft.FIN_FRAME, [(49.4, 6.4)], A300_FIN)
        e.mark("fedex", craft.place(s) - 1.95, y - .5, 1.13, colors)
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


def _wing_in(e, craft, color, shade):
    e.shape(craft.wing, color)
    e.shape(craft.under, shade)
    e.hairline(craft.wing + craft.wing[:1])


def _small(e, craft, paint, spinner):
    """The bits every small propeller plane shares."""
    e.only_on(craft.body, paint)
    e.shape(craft.spinner, spinner)
    e.line(craft.spinner + craft.spinner[:1], "dark", LINE)
    return "white"


def skyhawk(e, craft):                   # San Carlos Flight Center's stripes
    def stripes():
        e.shape(curve([(1.4, -.27), (2.27, -.31), (3.18, -.25), (4.45, -.02)], 5)
                + curve([(4.30, -.12), (3.18, -.38), (2.27, -.41), (1.4, -.27)], 5), "metal")
        e.shape(curve([(.66, -.06), (1.22, -.16), (1.99, -.17), (2.86, -.08), (3.86, .09), (5.03, .22), (6.6, .16)], 5)
                + curve([(5.03, .15), (3.86, -.02), (2.86, -.20), (1.99, -.28), (1.22, -.24), (.66, -.06)], 5), "savoy")
        e.shape(curve([(.48, .04), (.94, -.02), (1.47, -.05), (1.99, -.04), (2.95, .03)], 5)
                + curve([(1.99, -.12), (1.47, -.13), (.94, -.09), (.48, .04)], 5), "navy")

    def tail():
        e.shape([(6, .99), (9, 1.13), (9, 1.21), (6, 1.07)], "savoy")
        e.shape([(6, 1.11), (9, 1.25), (9, 1.29), (6, 1.15)], "navy")
    e.only_on(craft.fin, tail)
    return _small(e, craft, stripes, "white")


def skywagon(e, craft):                  # green and gold, since the others are mostly blue or red
    def paint():
        e.shape([(.3, 1), (1.72, 1), (1.72, .19), (1.2, .13), (.3, .07)], "italian green")     # over the engine
        e.shape([(.3, .04), (1.2, .10), (1.72, .16), (1.72, .19), (1.2, .13), (.3, .07)], "gold")
        band = curve([(.3, .0), (1.2, -.04), (2.3, -.09), (3.75, -.12), (5.25, -.13), (6.7, -.07)], 5)
        low = curve([(.3, -.07), (1.2, -.14), (2.3, -.22), (3.75, -.29), (5.25, -.32), (6.5, -.25)], 5)
        e.shape(band + low[::-1], "italian green")
        e.shape(low + [(s, y - .05) for s, y in reversed(low)], "gold")
        e.shape([(4.42, .60), (5.0, .50), (6.0, .40), (8, .24), (8, .13), (6.2, .17), (5.2, .17), (4.30, .10)],
                "italian green")

    def tail():
        e.shape([(6, 1.32), (9, 1.32), (9, 2), (6, 2)], "italian green")
        e.shape([(6, 1.25), (9, 1.25), (9, 1.32), (6, 1.32)], "gold")
        e.shape([(6.2, .38), (8, .24), (8, .13), (6.2, .17)], "italian green")
    e.only_on(craft.fin, tail)
    return _small(e, craft, paint, "italian green")


def cirrus(e, craft):
    line = curve([(0, -.36), (.52, -.38), (1.01, -.43), (1.98, -.38), (3.21, -.22), (3.91, .04), (4.80, .36)], 5)
    rise = curve([(4.3, -.90), (4.75, -.62), (5.25, -.34), (5.9, -.17), (6.62, -.06), (8.1, .04)], 5)

    def paint():
        e.shape(line + [(4.8, 2), (0, 2)], "red")
        e.shape(line + [(s, y - .07) for s, y in reversed(line)], "dark")
        e.shape(rise + [(8.1, -2), (4.3, -2)], "red")
        e.shape(rise + [(s, y + .11) for s, y in reversed(rise)], "dark")
    e.shape(craft.fin, "silver")
    e.shape(craft.body, "silver")
    e.only_on(craft.fin, paint)
    e.late = lambda: _wing_in(e, craft, "silver", "metal")
    return _small(e, craft, paint, "dark")


def caravan(e, craft):
    navy = curve([(-.2, -.02), (.53, -.16), (.87, -.24), (1.39, -.36), (2.31, -.42), (3.48, -.37), (4.52, -.27),
                  (5.69, -.17), (6.60, -.08), (7.64, -.02), (8.42, -.03), (8.94, -.10), (9.45, -.24)], 5)

    def ribbon(top, bottom, color):
        e.shape(curve(top, 5) + curve(bottom[::-1], 5), color)

    def paint():
        e.shape(navy + [(9.45, -2), (-.2, -2)], "prairie navy")
        ribbon([(.63, -.10), (1.13, -.20), (1.78, -.24), (3.21, -.22), (4.38, -.13), (5.42, .01), (6.59, .21), (7.88, .39),
                (8.92, .45), (9.97, .41), (10.88, .30), (11.65, .15)],
               [(.63, -.10), (1.13, -.25), (1.78, -.31), (3.21, -.30), (4.38, -.22), (5.42, -.09), (6.59, .11), (7.88, .30),
                (8.92, .37), (9.97, .33), (10.82, .20), (11.35, .08)], "prairie navy")
        ribbon([(6.7, .06), (7.89, .21), (8.93, .22), (9.85, .15), (10.95, .04)],
               [(6.7, .05), (7.89, .13), (8.93, .13), (9.85, .05), (10.50, -.06)], "prairie navy")
        ribbon([(1.78, -.14), (3.47, -.09), (5.03, .08), (6.58, .36), (6.86, .38)],
               [(1.78, -.17), (3.47, -.15), (5.03, .01), (6.58, .27), (6.86, .33)], "metal")

    def tail():
        e.shape([(11, 2.70), (13, 2.80), (13, 4), (11, 4)], "prairie navy")
        e.shape([(11, 2.53), (13, 2.63), (13, 2.71), (11, 2.61)], "metal")
    e.only_on(craft.fin, tail)
    return _small(e, craft, paint, "metal")


def cherokee(e, craft):
    def paint():
        # all along the belly, then up into the tail
        e.shape(curve([(-.2, -.12), (.5, -.14), (1.5, -.21), (2.6, -.24), (3.5, -.29), (4.2, -.37), (5.0, -.29), (5.7, -.15),
                       (6.1, .03), (6.35, .22)], 5) + [(7.2, .22), (7.2, -.9), (-.2, -.9)], "savoy")

    def tail():
        e.shape([(6.12, .74), (7.20, 1.27), (7.2, 1.4), (6.1, 1.4)], "savoy")
        e.shape([(6.92, .52), (6.40, .255), (6.2, .08), (6.2, -.1), (7, -.1)], "savoy")

    def covers():
        for _, foot in craft.gear:
            e.only_on(foot, lambda: e.shape([(0, -.81), (4, -.81), (4, -.5), (0, -.5)], "savoy"))
            e.line(foot, "dark", LINE)
    e.only_on(craft.fin, tail)
    e.late = covers
    return _small(e, craft, paint, "white")


def bonanza(e, craft):
    line = [(-.1, .01), (1.6, .01), (3.1, .01), (4.8, .02), (6.4, .02), (8.1, .0)]

    def paint():
        e.shape(line + [(8.1, -1), (-.1, -1)], "silver")
        for up, down, color in ((.10, .07, "ember"), (.065, .035, "dark")):     # thinner toward the tail
            e.shape([(s, y + up * (1 - s / 14)) for s, y in line] + [(s, y - down * (1 - s / 14)) for s, y in reversed(line)],
                    color)
    e.shape(craft.fin, "silver")
    e.only_on(craft.fin, lambda: e.line([(7.15, 1.2), (7.38, .05)], "metal", 1.2))
    e.late = lambda: _wing_in(e, craft, "white", "metal")
    return _small(e, craft, paint, "metal")


def bonanza_36(e, craft):
    def paint():
        e.shape([(0, .6), (0, -.01), (.5, .0), (1.2, .09), (1.9, .20), (2.12, .29), (2.0, .34), (1.60, .36), (1.4, .8)], "red")
        # red below, black above, crossing over on the way to the tail
        e.shape(curve([(.42, -.36), (.9, -.29), (1.6, -.14), (2.5, .02), (3.4, .08), (4.5, .06)], 5)
                + curve([(3.4, .03), (2.5, -.05), (1.6, -.24), (.9, -.43), (.42, -.50)], 5), "red")
        e.shape(curve([(.95, -.13), (1.7, .02), (2.6, .12), (3.6, .15), (4.8, .12), (5.9, .12), (6.8, .20), (7.8, .42)], 5)
                + curve([(7.8, .28), (6.8, .11), (5.9, .06), (4.8, .07), (3.6, .10), (2.6, .07), (1.7, -.02), (.95, -.13)], 5), "dark")
        e.shape(curve([(4.6, .17), (5.6, .22), (6.4, .32), (7.1, .52), (7.8, .86)], 5)
                + curve([(7.8, .66), (7.1, .38), (6.4, .23), (5.6, .17), (4.6, .17)], 5), "red")
        e.shape(curve([(5.0, .01), (6.0, -.01), (7.0, .06), (8.4, .22)], 5) + curve([(8.4, .12), (7.0, -.02), (6.0, -.05), (5.0, .01)], 5),
                "red")

    def tail():
        e.shape([(6.6, .34), (7.15, .52), (8.6, 1.10), (8.6, .84), (7.3, .42)], "red")
        e.shape([(6.9, .55), (7.3, .70), (8.6, 1.32), (8.6, 1.20), (7.3, .63)], "dark")
        e.shape([(7.2, .20), (7.6, .36), (8.6, .72), (8.6, .40), (7.6, .20)], "dark")
    e.only_on(craft.fin, tail)
    e.late = lambda: _wing_in(e, craft, "white", "metal")
    return _small(e, craft, paint, "metal")


def king_air(e, craft):                  # Wheels Up's sweep of blue
    top = curve([(.9, .27), (1.8, .42), (2.78, .59), (4.31, .82), (5.84, 1.07), (7.38, 1.27)], 5)
    low = curve([(.9, .25), (2.79, .42), (4.63, .50), (6.37, .47), (8.94, .41), (10.98, .50), (13.0, .77)], 5)
    e.only_on(craft.body, lambda: e.shape(top + [(13, 1.4)] + low[::-1], "savoy"))
    e.shape(craft.fin, "savoy")
    e.only_on(craft.fin, lambda: e.shape([(10.7, 1.44), (11.3, 1.66), (14, 1.98), (14, 1.72), (11.0, 1.38)], "savoy light"))
    e.tip = "savoy"

    def cowl(nacelle):
        e.only_on(nacelle, lambda: (
            e.shape(curve([(2.10, .10), (2.23, .26), (2.53, .34), (3.10, .36), (4.02, .32), (5.05, .24), (5.6, .14)], 4)
                    + curve([(4.9, .0), (4.2, -.10), (2.8, -.16), (2.24, -.12), (2.10, .10)], 4), "savoy"),
            e.shape([(6.4, .2), (7.1, .2), (7.1, -.5), (6.62, -.42)], "savoy"),
            e.shape([(2.32, .12), (2.42, .16), (2.80, .16), (2.80, -.03), (2.42, -.04), (2.32, .0)], "dark")))
    e.badge = cowl
    return "white"


def robinson(e, craft):
    e.shape(craft.body, "dark")
    e.shape(craft.fin, "dark")
    e.only_on(craft.body, lambda: [e.line([(2.5, y - .02), (6.9, y + .10)], "lotus gold", max(1, .035 * e.k))
                                   for y in (-.09, -.16)])


def bell(e, craft):
    def paint():
        e.shape(curve([(3.1, -.50), (3.7, -.36), (4.5, -.27), (5.2, -.28), (5.9, -.33), (6.35, -.20), (6.85, .08),
                       (7.35, .18), (7.9, .17)], 5) + [(7.9, -1), (3.1, -1)], "gold")
        ribbon = curve([(6.16, .02), (6.4, .22), (6.75, .43), (7.2, .59), (8.0, .66), (9.3, .70), (10.6, .80), (11.4, .96)], 5)
        e.shape(ribbon + [(s, y - max(.03, .10 - .008 * abs(s - 7))) for s, y in reversed(ribbon)], "gold")
    e.shape(craft.body, "dark")
    e.shape(craft.fin, "dark")
    e.only_on(craft.body, paint)
    e.only_on(craft.fin, lambda: [e.line(curve(points, 5), "gold", max(1.4, .05 * e.k)) for points in (
        [(11.3, .90), (11.7, 1.20), (11.95, 1.6), (12.12, 2.1)], [(11.5, .85), (11.9, 1.2), (12.05, 1.6), (12.15, 1.9)])])


def pilatus(e, craft):
    line = [(-.1, -.20), (.86, -.17), (4.32, -.01), (8.16, .19), (11.7, .47), (14, .66)]

    def paint():
        e.shape(line + [(14, -2), (-.1, -2)], "savoy")
        e.shape([(s, y + .09) for s, y in line] + [(s, y + .04) for s, y in reversed(line)], "savoy pale")
        e.shape([(1.02, .10), (1.12, .15), (1.42, .14), (1.42, .0), (1.12, -.03), (1.02, .02)], "dark")
    e.only_on(craft.fin, lambda: (paint(), e.shape([(13.28, 2.36), (14.2, 2.36), (13.4, .3), (12.2, .3)], "savoy")))

    def wing():
        _wing_in(e, craft, "savoy", "navy")
        e.shape(craft.POD, "savoy")
        e.only_on(craft.POD, lambda: e.shape([(4.7, 0), (5.08, 0), (5.08, -1), (4.7, -1)], "dark"))
        e.line(craft.POD, "dark", LINE)
    e.late = wing
    return _small(e, craft, paint, "metal")


# -- the rest of the world -----------------------------------------------------
# Drawn from photographs. Most of a livery is the same few moves: paint sweeping
# up the tail, an emblem on the fin, and a name along the cabin.
def _sweep(e, craft, edge, color):
    """Paint everything behind a line given as shares of length and height."""
    line = curve(_along(craft, edge), 6)
    low, high = min(line, key=lambda p: p[1]), max(line, key=lambda p: p[1])
    e.shape(line + [(high[0], 30), (99, 30), (99, -9), (low[0], -9)], color, fixed=True)


def _belly(e, craft, height, color, start=0.0, stop=1.1):
    s = [(start, -1), (start + .02, height * .8), (start + .06, height), (stop, height), (stop, -1)]
    e.only_on(craft.body, lambda: e.shape(_along(craft, s), color, fixed=True))


def _fin(craft, points):
    """Fin positions: 0 to 1 from trailing edge to leading edge, and from the
    root to the tip."""
    top, base = craft.FIN_FRAME[0][1], craft.FIN_FRAME[1][1]
    ring, out = craft.fin + craft.fin[:1], []
    for along, up in points:
        y = base + up * (top - base)
        level = min(max(y, base + .05 * (top - base)), top - .03 * (top - base))
        hits = [a + (level - ay) / (by - ay) * (b - a)
                for (a, ay), (b, by) in zip(ring, ring[1:]) if (ay - level) * (by - level) < 0]
        rear, front = max(hits), min(hits)
        out.append((rear + along * (front - rear), y))
    return out


def _emblem(e, craft, name, size, middle, colors, whole=False):
    """An emblem on the fin, `size` as a share of fin height. `whole` lets it
    run off the edges, as the big ones do."""
    (s, y), = _fin(craft, [middle])
    size *= craft.FIN_FRAME[0][1] - craft.FIN_FRAME[1][1]
    front, base = craft.place(s) - MARKS[name]["wide"] * size / 2, y - size / 2
    if not whole:
        return e.mark(name, front, base, size, colors, script=True)

    def place():
        aft = front + MARKS[name]["wide"] * size
        for role, loops in MARKS[name]["parts"]:
            e.loops([[(aft - x * size, base + y * size) for x, y in loop] for loop in loops],
                    colors[role])
    return e.only_on(craft.fin, place)


def _title(e, craft, name, ink, front, cap, base=None, role="ink", script=False):
    """The airline's name. `front` and `cap` are shares of length and height;
    with no `base` it sits above the windows, otherwise it replaces them."""
    rise = craft.crown - craft.keel
    front, cap = front * craft.length, cap * rise
    if base is None:
        room = (craft.UPPER[3] if craft.UPPER else craft.crown) - craft.WINDOWS[4]
        return e.mark(name, front, craft.WINDOWS[4] + max(.12, (room - cap) * .35), cap,
                      {role: ink}, lift=True)
    base = _above_wing(craft, front, front + MARKS[name]["wide"] * cap, craft.keel + base * rise, cap)
    aft = e.mark(name, front, base, cap, {role: ink}, script)
    e.hidden.append((0, aft + .4))
    return aft


def british(e, craft):
    navy = "blue" if e.k < CLOSE else "navy"
    _belly(e, craft, .26, navy)
    e.only_on(craft.body, lambda: e.shape(
        _from_photo(craft, B789_HOME, _smooth(BA_CONE)), "flag red", fixed=True))
    e.only_on(craft.fin, lambda: [e.shape(
        _from_photo(craft, B789_HOME, _smooth(runs)), color, fixed=True) for color, runs in BA_FLAG])
    front, rise = .068 * craft.length, craft.crown - craft.keel
    size = .27 * rise
    aft = e.mark("ba-ribbon", front, craft.keel + .60 * rise, size, {"red": "flag red", "blue": navy},
                 script=True)
    e.hidden.append((0, aft + .3))
    if e.k < CLOSE:                      # a little larger, to stay readable
        _title(e, craft, "british-airways", navy, .100, .205 if craft.length > 60 else .165, .35)
    else:
        cap = .158 * craft.length / MARKS["british-airways"]["wide"] / rise
        _title(e, craft, "british-airways", navy, .120, min(cap, .165), .41)
    return navy


def qatar(e, craft):
    e.shape(craft.body, "silver")                       # the lighter belly
    line = .42                                          # just under the windows
    _band(e, craft, "haze", ((-.1, line), (1.1, line), (1.1, 1.3), (-.1, 1.3)))
    e.shape(craft.fin, "haze")
    e.tip = "burgundy"
    _emblem(e, craft, "oryx", .98, (.46, .50), {"ink": "burgundy"}, whole=True)
    _title(e, craft, "qatar", "burgundy", .135, .34, .42)
    return "silver"


def aer_lingus(e, craft):
    e.tip = "peacock"

    _behind(e, craft, "lime", ((-.004, 1.0), (.045, .60), (.108, .20), (.170, -.06)))
    _behind(e, craft, "peacock", ((.0, 1.0), (.034, .60), (.086, .20), (.140, -.06)))
    leaf = "gold" if e.k < CLOSE else "lime"
    _emblem(e, craft, "shamrock", .47, (.47, .46), {"leaf": leaf, "edge": leaf})
    cap = .17 * (craft.crown - craft.keel)
    aft = e.mark("shamrock", .118 * craft.length, craft.WINDOWS[4] + .15, cap,
                 {"leaf": "green", "edge": "green"})
    e.mark("aer-lingus", aft + .5 * cap, craft.WINDOWS[4] + .15, cap, {"ink": "peacock"})
    return "peacock"


def lufthansa(e, craft):
    navy = "blue" if e.k < CLOSE else "navy"
    _behind(e, craft, navy, .64, .02 if e.k < CLOSE else .25)
    _emblem(e, craft, "crane", .42 if e.k >= CLOSE else .50, (.47, .43), {"ink": "white"})
    _title(e, craft, "lufthansa", navy, .135, .235 if e.k < CLOSE else .20)
    return "silver"


def discover(e, craft):
    navy = "blue" if e.k < CLOSE else "navy"
    line = _from_photo(craft, A333_HOME, curve(DISCOVER_LINE, 4))
    layers = ((-9, 9, navy, "azure"), (1.29, 1.86, "azure", "sky"), (1.86, 2.24, "breeze", "mist"),
              (2.24, 9, "gold", "gold"))
    middle, side = _from_photo(craft, A333_HOME, ((.955, 1.55), (.955, 2.09)))
    reach = side[1] - middle[1]

    def front_at(height):                # where the paint's front edge is, up there
        for (a, ya), (b, yb) in zip(line, line[1:]):
            if yb <= height <= ya:
                return a + (b - a) * (ya - height) / (ya - yb)
        return line[0][0]

    def horizon():                       # sun, sky and sea, with a pale disc over them
        e.shape(craft.fin, "white")
        for low, high, color, over in layers:
            (_, floor), (_, roof) = _from_photo(craft, A333_HOME, ((.95, low), (.95, high)))
            e.shape(line + [(199, -30), (199, roof)] if low < 0 else
                    [(front_at(roof), roof)] + [p for p in line if floor < p[1] < roof]
                    + [(front_at(floor), floor), (199, floor), (199, roof)], color, fixed=True)
            if over != color:
                disc = [(middle[0] + reach * math.cos(math.radians(a)),
                         min(max(middle[1] + reach * math.sin(math.radians(a)), floor), roof))
                        for a in range(0, 360, 5)]
                e.shape(disc, over, fixed=True)
    e.only_on(craft.fin, horizon)
    e.only_on(craft.body, lambda: e.shape(line + [(199, -30), (199, 30)], navy, fixed=True))
    rise = craft.crown - craft.keel
    aft = e.mark("discover", (.140 if craft.length > 50 else .165) * craft.length, craft.keel + .50 * rise,
                 .42 * rise,
                 {"ink": "azure", "dot": "gold"})
    e.hidden.append((0, aft + .4))
    return "white"


def icelandair(e, craft):
    blue = "blue" if e.k < CLOSE else "deep blue"
    e.tip = blue

    def tail():
        for color, edge in (("ice", ICE_LIGHT), (blue, ICE_NAVY)):
            line = _from_photo(craft, MAX_HOME, edge)
            e.shape(line + [(199, line[-1][1]), (199, line[0][1])], color, fixed=True)
    _over_tail(e, craft, tail)
    if hasattr(craft, "DORSAL"):
        e.only_on(craft.fin, lambda: e.shape(craft.DORSAL, "white"))
    _emblem(e, craft, "ice-flag", .25, (.30, .28), {"ink": "white"})
    rise = craft.crown - craft.keel      # huge, and partly behind the wing as in life
    aft = e.mark("icelandair", .155 * craft.length, craft.keel + .40 * rise, .43 * rise, {"ink": blue},
                 script=True)
    e.hidden.append((0, aft + .4))
    return blue


def air_canada(e, craft, express=False):
    _belly(e, craft, .13, "black", .03)
    e.shape(craft.fin, "black")
    if hasattr(craft, "DORSAL"):
        e.shape(craft.DORSAL, "white")
    # the black mask around the cockpit
    spots = [p for pane in craft.panes for p in pane]
    left, right = min(s for s, _ in spots) - .15, max(s for s, _ in spots) + .45
    low, high = min(y for _, y in spots) - .10, max(y for _, y in spots) + .12
    e.only_on(craft.body, lambda: e.shape(
        curve([(left, low), (right - .3, low), (right, (low + high) / 2), (right - .6, high),
               (left + .7, high), (left, low)], 5), "black"))
    _emblem(e, craft, "rondel", .74 if hasattr(craft, "TINY") else .46, (.47, .47), {"ink": "red"})
    if not express:
        _title(e, craft, "air-canada", "black", .135, .20)
        return "black"
    _title(e, craft, "air-canada", "black", .205, .20)
    base, front = craft.WINDOWS[3] - .85, .205 * craft.length
    aft = e.mark("rondel", front, base - .10, .78, {"ink": "red"}, script=True)
    if e.k < CLOSE:
        small_print(e, "EXPRESS", aft + .4, base, BLACK)
    else:
        e.mark("express", aft + .4, base, .50, {"ink": "slate"})
    return "black"


def air_canada_express(e, craft):
    return air_canada(e, craft, express=True)


def aeromexico(e, craft):
    navy = "blue" if e.k < CLOSE else "navy"
    e.tip = navy

    def comb():                          # navy teeth over pink ones, all pointing forward
        for i in range(-1, 11):
            y = i / 10
            back = .615 + .165 * y
            for reach, low, high, color in ((.055, .02, .05, "magenta"), (.03, .0, .055, navy)):
                e.shape(_along(craft, ((back - reach, y + low), (1.1, y + low), (1.1, y + high),
                                       (back - reach, y + high))), color, fixed=True)
        _sweep(e, craft, ((.61, -.05), (.70, .5), (.79, 1.05)), navy)
    e.only_on(craft.body, comb)
    e.shape(craft.fin, navy)
    _emblem(e, craft, "eagle-knight", .42, (.48, .38), {"ink": "white"})
    _title(e, craft, "aeromexico", navy, .165, .20)
    return "silver"


def sun_country(e, craft):
    e.tip = "blue"
    top = ((.375, 1.05), (.43, .90), (.50, .62), (.57, .42), (.64, .36), (.70, .46), (.747, .63),
           (.79, 1.05))
    low = ((.52, -.05), (.60, .05), (.66, .10), (.71, .20), (.747, .34), (.78, .55), (.805, .85),
           (.82, 1.05))

    def body():
        e.shape(craft.body, "ember")
        e.shape(curve(_along(craft, top), 6), "white", fixed=True)
        _sweep(e, craft, low, "royal")

    def fin():
        e.shape(craft.fin, "royal")
        e.shape(_fin(craft, ((1.3, .55), (.86, .42), (.80, .2), (.86, -.1), (1.3, -.1))), "ember")
        e.shape(craft.DORSAL, "white")
    e.only_on(craft.body, body)
    e.only_on(craft.fin, fin)
    _emblem(e, craft, "compass", 1.28, (.42, .41), {"sun": "ember", "s": "royal"}, whole=True)
    _title(e, craft, "sun-country", "white", .150, .42, .45)
    return "royal"


def breeze(e, craft):
    e.tip = "royal"

    def body():
        e.shape(craft.body, "breeze")
        _sweep(e, craft, ((.735, -.05), (.745, .5), (.775, 1.05)), "royal")
        _sweep(e, craft, ((.800, -.05), (.780, .5), (.795, 1.05)), "white")
        _sweep(e, craft, ((.800, -.05), (.845, .45), (.93, 1.05)), "royal")

    def fin():
        e.shape(craft.fin, "royal")
        e.shape(_fin(craft, ((1.3, .10), (.75, .30), (.40, .56), (.10, .66), (-.1, .66), (.02, .36),
                             (.20, .06), (.42, -.2), (1.3, -.2))), "white")
    e.only_on(craft.body, body)
    e.only_on(craft.fin, fin)
    rise = craft.crown - craft.keel
    e.mark("breeze", .105 * craft.length, craft.keel + .29 * rise, .29 * rise, {"ink": "white"})
    return "royal"


def atlas(e, craft):
    navy = "blue" if e.k < CLOSE else "navy"
    e.hidden.append((0, 99))
    _behind(e, craft, navy, ((.0, 1.0), (.034, .72), (.098, .32), (.180, -.06)))
    _emblem(e, craft, "titan", 1.0, (.42, .50), {"ink": "gold"}, whole=True)
    _title(e, craft, "atlas", navy, .17, .36, .42, script=True)
    return navy


# Measured from a side-on photograph: the fin's corners, then the split X.
JSX_FIN = ((1046, 92), (1022, 198), (946, 145))
JSX_CHEVRONS = (
    ((965, 122), (990, 100), (1003, 124), (1028, 88), (1050, 88), (1040, 110), (1006, 152)),
    ((1000, 157), (943, 246), (973, 246), (1003, 186), (1020, 202), (1030, 190)))


def jsx(e, craft):
    e.shape(craft.body, "white")
    e.only_on(craft.body, lambda: e.shape(((0, -9), (0, craft.body[0][1] + .05), (1.5, craft.keel + .5),
                                           (3.6, craft.keel - .1), (3.6, -9)), "red"))

    def chevrons(edge):
        for points in JSX_CHEVRONS:
            e.shape(_fit(craft.FIN_FRAME, points, JSX_FIN), "red")
        if edge:                         # a red line up the front of the fin
            rim = [p for p in craft.fin if p[1] < craft.FIN_FRAME[0][1] + .3]
            e.line(sorted(rim)[:7], "red", max(3.0, .34 * e.k))
    e.only_on(craft.body, lambda: chevrons(False))
    e.only_on(craft.fin, lambda: chevrons(True))
    rise = craft.crown - craft.keel
    aft = e.mark("jsx-x", .215 * craft.length, craft.keel + .28 * rise, .58 * rise, {"x": "red"})
    e.hidden.append((.215 * craft.length - .4, aft + .4))
    front, back = min(s for s, _ in craft.nacelle), max(s for s, _ in craft.nacelle)
    middle = (max(y for _, y in craft.nacelle) + min(y for _, y in craft.nacelle)) / 2
    e.late = lambda: e.mark("jsx", craft.place((front + back) / 2) - 1.05, middle - .36, .70,
                            {"ink": "slate" if e.k >= CLOSE else "dark", "x": "red"})
    return "white"


# -- everyone else, for now ----------------------------------------------------
# Measured from photographs, as shares of the fin: (from its rear edge, height).
AF_STRIPES = (
    ("", ((1.06, .94), (.85, 1.01), (.36, 1.01), (.84, .16), (.87, .12), (1.06, .12), (1.01, .15))),
    ("", ((.14, 1.01), (-.15, 1.01), (.57, .16), (.63, .12), (.79, .12), (.73, .15))),
    ("", ((-.02, .88), (-.03, .84), (.52, .15), (.55, .12), (.63, .12), (.58, .15))),
    ("red", ((-.06, .70), (-.01, .39), (.15, .16), (.26, .11), (.50, .11), (.42, .15))))


def _band(e, craft, color, points):
    e.only_on(craft.body, lambda: e.shape(_along(craft, points), color, fixed=True))


def _on_engines(e, craft, name, share, colors):
    """A badge on each engine, once the engines are painted."""
    if e.k < CLOSE:                      # it would only be a smudge
        return

    def badge():
        for engine in ({"nacelle": craft.nacelle}, craft.OUTER):
            if engine:
                xs, ys = zip(*engine["nacelle"])
                cap = share * (max(ys) - min(ys))
                middle = min(xs) + .56 * (max(xs) - min(xs))
                e.mark(name, craft.place(middle) - MARKS[name]["wide"] * cap / 2,
                       (max(ys) + min(ys) - cap) / 2, cap, colors)
    e.late = badge


def emirates(e, craft):
    gold = "gold" if e.k < CLOSE else "sand"
    def flag():                          # it runs on down over the body
        for color, points in UAE:
            e.shape(_fit(craft.FIN_FRAME, points, UAE_FIN), color)
    e.only_on(craft.body, flag)
    e.only_on(craft.fin, flag)
    rise, cap = craft.crown - craft.keel, .335
    if craft.UPPER:                      # just above the lower windows, in place of upper ones
        base = .478
        aft = e.mark("emirates", .150 * craft.length, craft.keel + base * rise, cap * rise, {"ink": gold})
        e.hidden.append((0, aft + .4, craft.UPPER[3]))
    else:
        base = .47
        aft = _title(e, craft, "emirates", gold, .155, cap, base)
    arabic = MARKS["emirates-arabic"]["wide"] * .16 * rise
    front = aft + .025 * craft.length
    e.mark("emirates-arabic", front, craft.keel + (base + .10) * rise, .16 * rise, {"ink": gold},
           script=True)
    if not craft.UPPER:
        e.hidden.append((aft, front + arabic + .4))
    _on_engines(e, craft, "emirates-seal", .52, {"ink": gold})
    return "white"


def air_china(e, craft):
    row = ((craft.WINDOWS[3] + craft.WINDOWS[4]) / 2 - craft.keel) / (craft.crown - craft.keel)
    navy = "blue" if e.k < CLOSE else "cobalt"
    _band(e, craft, "silver", ((-.1, -.3), (1.1, -.3), (1.1, row), (-.1, row)))
    _band(e, craft, navy, ((-.1, row - .055), (1.1, row - .055), (1.1, row + .055), (-.1, row + .055)))
    if e.k >= CLOSE:
        _band(e, craft, navy, ((-.1, row + .085), (1.1, row + .085), (1.1, row + .11),
                              (-.1, row + .11)))
    _emblem(e, craft, "phoenix", .55, (.41, .42), {"ink": "flag red"})
    rise, base = craft.crown - craft.keel, craft.keel + (row + .143) * (craft.crown - craft.keel)
    cap = .150 * rise if craft.UPPER else .165 * rise
    if e.k < CLOSE:                      # larger, and without the row upstairs
        cap, base = .235 * rise, base - .03 * rise
        if craft.UPPER:
            e.hidden.append((0, .33 * craft.length, craft.UPPER[3]))
    aft = e.mark("air-china", .210 * craft.length, base, cap, {"ink": "black"})
    if e.k >= CLOSE:
        e.mark("air-china-hanzi", aft + .032 * craft.length, base, cap, {"ink": "black"})
        s, cap = .147 * craft.length, .87 * cap
        base += .1 * cap
        e.shape([(s, base), (s + 1.8 * cap, base), (s + 1.8 * cap, base + cap), (s, base + cap)],
                "flag red", fixed=True)
        star = [(s + 1.45 * cap + cap * (.2 if n % 2 == 0 else .08) * math.sin(math.radians(n * 36)),
                 base + .7 * cap + cap * (.2 if n % 2 == 0 else .08) * math.cos(math.radians(n * 36)))
                for n in range(10)]
        e.shape(star, "gold", fixed=True)
    return "white"


def virgin(e, craft):
    e.only_on(craft.body, lambda: _sweep(
        e, craft, ((.895, -.1), (.885, .15), (.865, .5), (.842, 1.05)), "red"))
    e.shape(craft.fin, "red")
    e.tip = "red"
    _emblem(e, craft, "virgin", .52, (.47, .30), {"ink": "white"})
    _title(e, craft, "virgin-atlantic", "plum", .125, .44, .42)
    return "red"


def air_france(e, craft):
    navy = "blue" if e.k < CLOSE else "navy"
    stripes = AF_STRIPES if e.k >= CLOSE else AF_STRIPES[:2] + AF_STRIPES[3:]
    e.only_on(craft.fin, lambda: [e.shape(_fin(craft, points), color or navy)
                                  for color, points in stripes])
    e.tip = navy
    rise = craft.crown - craft.keel
    base = max(craft.keel + .67 * rise, craft.WINDOWS[4] + .12)
    e.mark("air-france", .113 * craft.length, base, .19 * rise, {"ink": navy, "red": "red"}, lift=True)
    return "white"


def klm(e, craft):
    line = .42
    _band(e, craft, "azure", ((-.1, line), (1.1, line), (1.1, 1.2), (-.1, 1.2)))
    _band(e, craft, "navy", ((-.1, line - .035), (1.1, line - .035), (1.1, line), (-.1, line)))
    blue = {"ink": "blue" if e.k < CLOSE else "azure"}
    _emblem(e, craft, "klm-crown", .30, (.50, .38), blue)
    rise = craft.crown - craft.keel
    if e.k < CLOSE:                      # the small words would be lost
        e.mark("klm-crown", .150 * craft.length, craft.WINDOWS[4] + .1, .30 * rise, {"ink": "white"},
               script=True)
    else:
        e.mark("klm", .131 * craft.length, max(craft.WINDOWS[4] + .15, craft.keel + .66 * rise),
               .14 * rise, {"ink": "white"})
    _on_engines(e, craft, "klm-crown", .20, blue)
    return "white"


def swiss(e, craft):
    e.only_on(craft.fin, lambda: e.shape(
        _fin(craft, ((-.4, .135), (1.6, .135), (1.6, .89), (-.4, .89))), "flag red"))
    (s, y), = _fin(craft, ((.42, .50),))
    half = .17 * (craft.FIN_FRAME[0][1] - craft.FIN_FRAME[1][1])
    for a, b in ((half, half / 3), (half / 3, half)):
        e.shape([(s - a, y - b), (s + a, y - b), (s + a, y + b), (s - a, y + b)], "white")
    _title(e, craft, "swiss", "flag red", .147, .43, .33)
    return "white"


def turkish(e, craft):
    _belly(e, craft, .22, "haze", -.02)
    e.shape(craft.fin, "flag red")
    _emblem(e, craft, "goose", .52, (.46, .31), {"ink": "white"})
    if e.k >= CLOSE:                     # the tulip, faint, behind the wing
        for petal in TULIP:
            _band(e, craft, "haze", petal)
    _title(e, craft, "turkish", "blue" if e.k < CLOSE else "royal", .123, .165)
    return "white"


def singapore(e, craft):
    navy = "blue" if e.k < CLOSE else "navy"
    gold = "gold" if e.k < CLOSE else "sand"
    row = ((craft.WINDOWS[3] + craft.WINDOWS[4]) / 2 - craft.keel) / (craft.crown - craft.keel)
    for color, low, high in ((gold, -.23, -.09), ("gold", -.085, -.065), (navy, -.065, .075)):
        lean = [(.142 + (.075 - v) * .06, row + v) for v in (low, high)]
        sag = .30 if color == gold else 0    # the gold widens under the tail
        _band(e, craft, color, [lean[1], lean[0], (.68, row + low), (.80, row + low - sag * .4),
                                (.92, row + low - sag * .4), (1.1, row + low), (1.1, row + high)])
    e.only_on(craft.fin, lambda: (
        e.shape(_fin(craft, ((-.3, .04), (1.6, .15), (1.6, 1.2), (-.3, 1.2))), navy),
        e.shape(_fin(craft, ((-.3, .04), (.09, .04), (.13, 1.1), (-.3, 1.1))), "gold")))
    _emblem(e, craft, "silver-kris", .60, (.50, .42), {"ink": gold})
    if craft.UPPER:
        rise = craft.crown - craft.keel
        cap = min(.165 * rise, .80 * (craft.UPPER[3] - craft.WINDOWS[4]) - .3)
        e.mark("singapore", .149 * craft.length, craft.keel + (row + .10) * rise, cap, {"ink": navy},
               lift=False)
    else:
        _title(e, craft, "singapore", navy, .149, .165 if e.k >= CLOSE else .20)
    return "white"


def ana(e, craft):
    navy = "blue" if e.k < CLOSE else "cobalt"
    _band(e, craft, "cyan", ((.27, .28), (.44, .34), (.61, .47), (.80, .63), (.95, .75), (1.1, .85),
                             (1.1, 1.2), (.80, .86), (.61, .68), (.44, .42), (.30, .32)))
    _band(e, craft, navy, ((-.02, .19), (.04, .22), (.30, .30), (.44, .37), (.61, .60), (.80, .77),
                           (.93, .91), (1.0, 1.1), (.86, 1.1), (.80, .92), (.61, .75), (.44, .57),
                           (.30, .43), (.10, .29), (-.02, .23)))
    e.only_on(craft.fin, lambda: (
        e.shape(craft.fin, navy),
        e.shape(_fin(craft, ((-.4, -.1), (.14, -.1), (.16, 1.1), (-.4, 1.1))), "cyan"),
        e.shape(_fin(craft, ((.93, .05), (1.5, .05), (1.5, 1.1), (.86, 1.1))), "white")))
    # the name runs down the leading edge
    (s0, y0), (s1, y1) = _fin(craft, ((.15, .635), (.50, .13)))
    long = math.hypot(s0 - s1, y0 - y1)
    (us, uy), size = ((s1 - s0) / long, (y1 - y0) / long), long / MARKS["ana-letters"]["wide"]
    shift = craft.place(s0) - s0
    for _, loops in MARKS["ana-letters"]["parts"]:
        e.loops([[(s0 + shift + size * (x * us + y * uy), y0 + size * (x * uy - y * us))
                  for x, y in loop] for loop in loops], "white")
    rise = craft.crown - craft.keel
    cap = .165 * rise if e.k >= CLOSE else .21 * rise
    e.mark("ana", .131 * craft.length, craft.WINDOWS[4] + .15, cap,
           {"ink": navy, "sky": "cyan"}, lift=True)
    return "white"


def korean(e, craft):
    navy = "blue" if e.k < CLOSE else "navy"
    e.shape(craft.body, "cyan")
    _band(e, craft, "haze", curve(((-.05, .02), (.03, .13), (.10, .20), (.50, .21), (.74, .27), (.86, .48),
                                   (.93, .78), (.97, 1.2)), 6) + [(1.2, 1.2), (1.2, -.3), (-.05, -.3)])
    e.shape(craft.fin, "cyan")
    _emblem(e, craft, "taegeuk", .47, (.41, .47), {"ink": navy})
    _title(e, craft, "korean", navy, .115, .43, .31)
    _on_engines(e, craft, "taegeuk", .34, {"ink": navy})
    return "white"


def air_new_zealand(e, craft):
    def fern():                          # it climbs from the body onto the fin
        for color, points in FERN:
            e.shape(_along(craft, points), color, fixed=True)

    def rear():
        _sweep(e, craft, ((.505, -.08), (.520, -.02), (.555, .25), (.589, .50), (.632, .77), (.677, 1.0),
                          (.690, 1.08)), "black")
        fern()
    e.only_on(craft.body, rear)
    e.hidden.append((.640 * craft.length, .80 * craft.length))
    e.shape(craft.fin, "black")
    if e.k >= CLOSE:                     # the leading edge is a thin white line
        edge = [n / 12 for n in range(13)]
        e.only_on(craft.fin, lambda: e.shape(
            _fin(craft, [(.92, up) for up in edge] + [(1.5, up) for up in edge[::-1]]), "white"))
    e.only_on(craft.fin, fern)
    _emblem(e, craft, "koru", .53, (.46, .47), {"ink": "white"})
    _title(e, craft, "air-new-zealand", "black", .125, .225 if e.k >= CLOSE else .20)
    return "white"


# -- seen around San Francisco -------------------------------------------------
# Volaris' cross of pixels, as squares counted forward from the back one and up
# from the lowest. It sits where the photograph has it.
VOLARIS_FIN = ((95, 36), (212, 545), (555, 403))
VOLARIS_CROSS = ((3, 5, "pale sky"), (2, 4, "pale sky"), (3, 4, "silver"), (4, 4, "pale sky"),
                 (0, 3, "slate"), (1, 3, "violet"), (2, 3, "pale violet"), (3, 3, "white"),
                 (4, 3, "pale leaf"), (5, 3, "leaf"), (2, 2, "violet"), (3, 2, "pale violet"),
                 (4, 2, "leaf"), (3, 1, "violet"), (3, 0, "slate"))


def volaris(e, craft):
    e.tip = "black"

    def cross():
        e.shape(craft.fin, "black")
        for along, up, color in VOLARIS_CROSS:
            left, low = 122 + 68.6 * along, 557 - 68.3 * up
            e.shape(_fit(craft.FIN_FRAME, [(left, low), (left + 68.6, low), (left + 68.6, low - 68.3),
                                           (left, low - 68.3)], VOLARIS_FIN), color)
    e.only_on(craft.fin, cross)
    cap = 1.20                           # one size on every length, as in life
    aft = e.mark("volaris", 6.1, craft.keel + .45 * (craft.crown - craft.keel), cap, {"ink": "black"})
    e.hidden.append((5.8, aft + .3))
    return "violet"


HAWAIIAN_FIN = ((76, 227), (158, 446), (307, 387.5))


def hawaiian(e, craft):
    grape = "grape"
    (tip, high), base, lead = craft.FIN_FRAME
    high = max(y for _, y in craft.fin)  # the A330-200's fin is taller than its family's
    frame = [(craft.place(s), y) for s, y in ((tip, high), base, lead)]

    def place(points):
        return _fit(frame, points, HAWAIIAN_FIN)

    def flowers(skip=()):
        for role, loops in MARKS["hawaiian-flowers"]["parts"]:
            if role not in skip:
                paint = {"dusk": "dusky pink"}.get(role, role)
                for loop in loops:
                    e.shape(_along(craft, loop), paint, fixed=True)

    def sunset():
        e.shape(craft.fin, "hula 0")
        for n in range(1, FADE):         # deepest at the root, and leaning with the fin
            y = 268 + 14 * n
            e.shape(place([(-200, y - 60), (600, y + 70), (600, 700), (-200, 700)]), "hula %d" % n,
                    fixed=True)
        # her hair: over the crown of her head, then down behind her neck
        e.shape(place(curve([(140, 276), (158, 274), (176, 279), (193, 289), (205, 302), (211, 318)], 5)
                      + [(190, 330), (165, 350), (165, 500), (60, 500), (60, 290)]), grape, fixed=True)

    def portrait():
        for role, loops in MARKS["hawaiian-tail"]["parts"]:
            paint = {"flower": "hibiscus", "stamen": grape, "face": "white"}[role]
            if role == "face":           # her features show the color behind
                e.shape(place(max(loops, key=len)), grape, fixed=True)
            elif role == "flower":       # and the flower runs off the fin
                e.shape(place([(102, 288), (123, 347), (100, 347), (80, 288)]), paint, fixed=True)
            e.loops([place(loop) for loop in loops], paint)
    e.only_on(craft.body, lambda: [e.loops([_along(craft, loop) for loop in loops], "lei")
                                   for _, loops in MARKS["hawaiian-lei"]["parts"]])
    e.only_on(craft.body, flowers)
    e.only_on(craft.fin, sunset)
    e.only_on(craft.fin, lambda: flowers(skip=("grape",)))
    _over_tail(e, craft, portrait)
    _title(e, craft, "hawaiian", grape, .119, .235)
    return "white"


def _freighter(craft):
    """777s of this length and four-engined jets carry only cargo for the
    airlines below."""
    return craft.UPPER is not None or abs(craft.length - 63.73) < .01


def eva(e, craft):
    e.tip = "jade"
    if _freighter(craft):
        e.hidden.append((0, 99))
    line = ((.03, -.10), (.06, .07), (.10, .19), (.20, .28), (.30, .35), (.40, .40), (.50, .43),
            (.60, .44), (.70, .43), (.80, .40), (.87, .40), (.95, .50), (1.02, .66))

    def body():
        _sweep(e, craft, ((.70, .30), (.73, .44), (.765, .53), (.788, .66), (.808, .87), (.815, 1.05)), "jade")
        edge = curve(_along(craft, line), 5)
        e.shape(edge + [(99, -9), (0, -9)], "pine", fixed=True)
        e.line(edge, "ember", max(1.3, .13 * e.k), fixed=True)
    e.only_on(craft.body, body)
    e.shape(craft.fin, "jade")
    _emblem(e, craft, "eva-globe", .56, (.60, .52), {"disc": "white", "line": "ember", "star": "jade"},
            whole=True)
    _title(e, craft, "eva-air", "jade", .168, .19 if e.k >= CLOSE else .25)
    return "white"


def china_airlines(e, craft):
    navy = "blue" if e.k < CLOSE else "cobalt"
    if _freighter(craft):
        e.hidden.append((0, 99))
    top = ((-.02, .52), (.05, .54), (.10, .51), (.15, .46), (.20, .37), (.27, .335), (.60, .335),
           (.80, .31), (1.02, .31))

    def body():
        edge = curve(_along(craft, top), 5)
        e.shape(edge + [(99, -9), (-9, -9)], "pale lilac", fixed=True)
        e.shape([(s, y - .07 * (craft.crown - craft.keel)) for s, y in edge]
                + [(99, -9), (-9, -9)], "lilac", fixed=True)
        e.shape(curve(_along(craft, ((-.02, .32), (.05, .33), (.10, .29), (.14, .20), (.17, .08),
                                     (.185, -.1))), 5) + [(-9, -9)], "white", fixed=True)
        e.shape(_along(craft, ((-.02, .50), (.03, .465), (.07, .415), (.115, .335), (.07, .345),
                               (.03, .355), (-.02, .36))), navy, fixed=True)

    def fin():                           # a breath of lilac rising from the root
        for n in range(FADE):
            up = .44 * (1 - n / FADE)
            e.shape(_fin(craft, [(-.2, up * .3), (1.6, up * 1.3), (1.6, -.4), (-.2, -.4)]),
                    "twilight %d" % (FADE - 1 - n))
    e.only_on(craft.body, body)
    e.only_on(craft.fin, fin)
    blossom = {"edge": "blush 0", "tone0": "blush 1", "tone1": "blush 2", "tone2": "blush 3",
               "tone3": "blush 4", "tone4": "blush 5", "stamen": "crimson"}
    _emblem(e, craft, "plum-blossom", .55, (.50, .38), blossom, whole=True)
    _title(e, craft, "china-airlines", navy, .250, .155)
    return "silver"


def japan_airlines(e, craft):
    _emblem(e, craft, "tsurumaru", .45, (.46, .37), {"ink": "flag red"})
    aft = _title(e, craft, "japan-airlines", "black", .131, .172 if e.k >= CLOSE else .205)
    spot = craft.WINDOWS[4] + .55, .19   # the rising sun after the name
    e.shape([(aft + .9 + spot[1] * math.cos(math.radians(a)), spot[0] + spot[1] * math.sin(math.radians(a)))
             for a in range(0, 360, 20)], "flag red", fixed=True)
    return "white"


def cathay(e, craft):
    teal = "pine teal"
    e.tip = teal
    if craft.UPPER is not None:
        e.hidden.append((0, 99))

    rise = craft.crown - craft.keel      # a straight stripe, just under the windows
    top = (craft.WINDOWS[3] - craft.keel) / rise - .035
    e.only_on(craft.body, lambda: e.shape(
        _along(craft, ((-.1, top), (1.1, top), (1.1, top - .31), (-.1, top - .31))), "celadon", fixed=True))
    e.shape(craft.fin, teal)
    e.only_on(craft.fin, lambda: e.shape(
        _fin(craft, [(.955, .40), (.955, .93), (1.5, .93), (1.5, .40)]), "silver"))
    _emblem(e, craft, "brushwing", .80, (.47, .46), {"ink": "white"}, whole=True)
    if e.k >= CLOSE:
        # just behind the cockpit, or below it on a 747
        window = 3.5 if craft.UPPER else max(x for pane in craft.panes for x, _ in pane)
        e.mark("brushwing", window + .12, craft.keel + (top - .165) * rise, .31 * rise, {"ink": teal})
    _title(e, craft, "cathay-pacific", teal, .107, .165)
    return "celadon"


# Each photographed tail has its home: the fin's top rear corner, base rear corner
# and a point on its leading edge, in pixels of that photograph.
def _pinned(craft, home):
    """Moves points from a photograph's fin to this one's."""
    return lambda points: _fit([(craft.place(s), y) for s, y in craft.FIN_FRAME], points, home)


AVIANCA_FIN = ((42, 106), (93, 309), (226, 252.6))


def avianca(e, craft):
    place = _pinned(craft, AVIANCA_FIN)
    e.tip = "scarlet"

    def tail():                          # three sheets of red, darkest where they overlap
        back = curve([(72, 90), (71, 130), (71, 165), (75, 205), (84, 240), (97, 275), (114, 312)], 4)
        fold = curve([(20, 112), (47, 131), (69, 152), (100, 176), (140, 211), (180, 240), (215, 262)], 4)
        front = curve([(215, 262), (222, 280), (236, 303), (252, 325)], 4)
        e.shape(craft.fin, "white")
        e.shape(place(back + [(206, 312), (206, 226), (215, 90)]), "scarlet", fixed=True)
        e.shape(place([(200, 222), (208, 232), (212, 248), (216, 263), (260, 330), (114, 330), (100, 90)]),
                "scarlet", fixed=True)
        e.shape(place(fold + [(215, 330), (20, 330)]), "scarlet", fixed=True)
        e.shape(place([p for p in back if p[1] > 153] + [(236, 330)] + front[::-1] + [
            p for p in fold[::-1] if p[0] > 69]), "deep scarlet", fixed=True)
        e.shape(place(front + [(330, 330), (330, 266), (240, 265)]), "amber", fixed=True)

    def body():
        lead = curve(_along(craft, ((.834, 1.06), (.822, .95), (.794, .70), (.75, .43), (.70, .21), (.65, .02),
                                    (.64, -.05))), 5)
        rear = curve(_along(craft, ((.80, -.05), (.843, .32), (.8875, .54), (.915, .80), (.93, 1.06))), 5)
        e.shape(lead + rear, "scarlet", fixed=True)
    e.only_on(craft.body, body)
    e.only_on(craft.fin, tail)
    rise = craft.crown - craft.keel
    cap, front = .275 * rise, .149 * craft.length
    wide = MARKS["avianca"]["wide"] * cap
    base = craft.keel + .46 * rise
    if craft.length > 50:                # clear of a big engine
        base = _above_wing(craft, front, front + wide, base, 1.2 * cap)
    aft = e.mark("avianca", front, base, cap, {"ink": "scarlet"}, script=True)
    e.hidden.append((front - .2, max(aft, front + wide) + .3))
    if e.k >= CLOSE:
        _on_engines(e, craft, "avianca-bird", .42, {"ink": "white"})
    return "scarlet"


COPA_FIN = ((51, 155), (113, 385), (243, 329))


def copa(e, craft):
    place = _pinned(craft, COPA_FIN)
    e.tip = "ink blue"
    rise = craft.crown - craft.keel

    def tail():
        e.shape(craft.fin, "white")
        e.shape(place([(20, 120), (72, 120), (102, 158), (249, 330), (262, 346), (302, 380), (302, 420), (100, 420)]),
                "ink blue", fixed=True)
        for role, loops in MARKS["copa-globe"]["parts"]:
            e.loops([place(loop) for loop in loops], {"white": "white", "gold": "copper"}[role])
    e.only_on(craft.fin, tail)
    low = craft.keel + .29 * rise        # gray below a fine copper line

    def belly():
        e.shape([(-1, low), (199, low), (199, -30), (-1, -30)], "silver", fixed=True)
        e.line([(-1, low), (199, low)], "copper", max(1.0, .07 * e.k), fixed=True)
    e.only_on(craft.body, belly)
    _title(e, craft, "copa", "ink blue", .1675, .175 if e.k >= CLOSE else .20)
    return "silver"


PAL_FIN = ((68, 140), (135, 311), (231, 262))


def philippine(e, craft):
    place = _pinned(craft, PAL_FIN)

    def tail():
        e.shape(craft.fin, "white")
        e.shape(place([(112, 141), (120, 143), (280, 301), (330, 306), (330, 340), (209, 340), (209, 314),
                       (153, 243)]), "flag blue", fixed=True)
        for _, loops in MARKS["pal-sun"]["parts"]:
            e.loops([place(loop) for loop in loops], "sunshine")
        e.shape(place([(60, 128), (68, 141), (153, 243), (209, 314), (230, 341), (90, 341), (40, 150)]),
                "crimson", fixed=True)
    e.only_on(craft.fin, tail)
    _title(e, craft, "philippines", *(("slate", .128, .18) if e.k >= CLOSE else ("black", .128, .235)))
    return "white"


STARLUX_FIN = ((37, 129), (147, 342), (268, 282))


def starlux(e, craft):
    """The everyday paint. The first two A350-1000s have a dark carbon-fiber
    weave on the tail instead."""
    place = _pinned(craft, STARLUX_FIN)
    e.tip = "iron"

    def stripe(*points):
        return curve(_along(craft, points), 5)

    def body():
        upper = stripe((-.03, .02), (.02, .08), (.05, .19), (.098, .30), (.131, .34), (.197, .385), (.26, .415),
                       (.33, .43), (.39, .415), (.50, .37), (.60, .31), (.70, .305), (.77, .37), (.80, .43),
                       (.833, .514), (.865, .676), (.888, .81), (.918, 1.05))
        lower = stripe((.945, 1.05), (.918, .80), (.89, .66), (.868, .57), (.857, .48), (.833, .394), (.80, .33),
                       (.77, .296), (.70, .25), (.60, .25), (.50, .325), (.39, .38), (.33, .387), (.26, .345),
                       (.197, .26), (.131, .15), (.098, .08), (.05, -.04), (-.03, -.12))
        e.shape(upper + lower, "bronze", fixed=True)
        e.shape(stripe((.12, -.05), (.131, .0), (.164, .125), (.23, .254), (.33, .345), (.39, .345), (.50, .28),
                       (.60, .18), (.70, .175), (.77, .22), (.833, .32), (.865, .415), (.90, .55), (.945, .70),
                       (1.02, .80)) + [(199, -20), (0, -20)], "iron", fixed=True)

    def tail():
        e.shape(craft.fin, "white")
        e.shape(place(curve([(80, 255), (111, 273), (140, 288), (170, 307), (195, 325), (222, 350)], 4)
                      + [(222, 400), (80, 400)]), "bronze", fixed=True)
        mark = MARKS["starlux-s"]
        for role, loops in mark["parts"]:
            e.loops([place([(86 + x / mark["wide"] * 109, 272.5 - y * 85.5) for x, y in loop])
                     for loop in loops], {"gold": "bronze", "brown": "umber"}[role])
    e.only_on(craft.body, body)
    e.only_on(craft.fin, tail)
    _title(e, craft, "starlux", "iron", .200, .305, .50)
    return "iron"


# The name covers the tail in slanting rows, white and pale blue by turns. Each:
# how far down the row sits, then where its words start, measured along the slant.
PORTER_ROWS = ((113, 558), (186, 457), (257, 341, 522), (328, 403, 584), (402, 299, 480, 661),
               (478, 186, 367, 548), (550, 261, 442, 622), (628, 161, 342, 525), (696, 236, 417, 600),
               (764, 289, 470, 651), (834, 386, 569), (909, 466, 644), (980, 517, 698), (1052, 578, 760))


def porter(e, craft):
    small = e.k < CLOSE                  # fewer, larger words where there are few dots
    size, lean = 62 if small else 30, math.radians(1.3)
    c, n = math.cos(math.radians(43)), math.sin(math.radians(43))

    def spot(x, y):                      # 120 to a meter, as laid out from the photograph
        x, y = x - 560, y - 100
        return 42 - (130 + x * c + y * n) / 120, 8 - (48 - x * n + y * c) / 120

    def words():
        e.shape(craft.fin, "blue" if small else "midnight")
        for row, (down, *starts) in enumerate(PORTER_ROWS):
            if small and row % 2:
                continue
            for start in starts[::2] if small else starts:
                for _, loops in MARKS["porter"]["parts"]:
                    e.loops([[spot(start + size * (x * math.cos(lean) - y * math.sin(lean)),
                                   down - .023 * (start - starts[0])
                                   - size * (x * math.sin(lean) + y * math.cos(lean))) for x, y in loop]
                             for loop in loops], "pale denim" if row % 2 else "white")
    e.only_on(craft.fin, words)
    rise = craft.crown - craft.keel
    e.only_on(craft.body, lambda: e.shape([(39.7, 9), (99, 9), (99, -9), (39.5, -9)], "metal", fixed=True))
    if not small:
        for low in (.125, .09, .055):    # fine lines along the belly
            e.only_on(craft.body, lambda: e.line(
                _along(craft, ((-.1, low), (.95, low))), "metal", max(1.0, .035 * e.k), fixed=True))
    e.mark("porter", 8.0, craft.keel + (.31 if not small else .27) * rise, .62 if not small else .72,
           {"ink": "blue" if small else "midnight"}, lift=False)
    if e.k >= 22:
        e.mark("porter", 2.45, .43, .15, {"ink": "midnight"}, lift=False)
    return "white"


QANTAS_FIN = ((138, 237), (217, 455), (326, 387))


def qantas(e, craft):
    place = _pinned(craft, QANTAS_FIN)
    e.tip = "scarlet"

    # start where the fin's red ends, whatever the shape
    (lead, _), (tail_end, _) = place([(363, 447), (217, 455)])
    ahead, behind = lead / craft.length - .835, tail_end / craft.length - .934

    def ribbon(*points):
        return curve(_along(craft, [(s + (behind if s > .9 else ahead), h) for s, h in points]), 5)

    def body():
        rear = ribbon((.925, -.1), (.928, .40), (.936, .60), (.942, .84), (.95, 1.06))
        e.shape(ribbon((.845, 1.06), (.832, .95), (.816, .73), (.791, .47), (.763, .235), (.738, .05), (.72, -.08))
                + rear, "metal", fixed=True)
        e.shape(ribbon((.848, 1.06), (.835, .95), (.82, .70), (.798, .41), (.777, .21), (.756, .06), (.74, -.08))
                + rear, "scarlet", fixed=True)

    def tail():
        e.shape(craft.fin, "silver")
        e.shape(place([(120, 220), (188, 238), (202, 254), (325, 398), (366, 440), (380, 480), (200, 480)]),
                "scarlet", fixed=True)

    def kangaroo():
        for _, loops in MARKS["kangaroo"]["parts"]:
            e.loops([place(loop) for loop in loops], "white")
        e.shape(place([(148, 278), (157, 288), (167, 304), (180, 321), (172, 336), (155, 309)]), "white", fixed=True)
    e.only_on(craft.body, body)
    e.only_on(craft.fin, tail)
    _over_tail(e, craft, kangaroo)
    _title(e, craft, "qantas", "iron", .164, .185 if e.k >= CLOSE else .21)
    if e.k >= 22 and not craft.UPPER:    # a blur on anything smaller
        rise = craft.crown - craft.keel
        e.mark("spirit-of-australia", .401 * craft.length, craft.WINDOWS[4] + .09 * rise, .10 * rise,
               {"ink": "iron"})
    return "white"


ZIPAIR_FIN = ((43, 99), (125, 310), (229, 244))


def zipair(e, craft):
    place = _pinned(craft, ZIPAIR_FIN)
    rise = craft.crown - craft.keel

    def dashes():                        # white, black, mint, over and over
        e.shape(craft.fin, "ice gray")
        small = e.k < CLOSE              # half as many, twice as thick
        for row in range(1, 11, 2) if small else range(11):
            y, half = 97.3 + 19.8 * row, 3.6 if small else 1.6
            for n in range(-2, 9):
                x, tilt = 74 + 28.7 * n, .02
                e.shape(place([(x, y - half + tilt * (x - 100)), (x + 28.7, y - half + tilt * (x - 71)),
                               (x + 28.7, y + half + tilt * (x - 71)), (x, y + half + tilt * (x - 100))]),
                        ("black", "mint", "white")[n % 3], fixed=True)
    e.only_on(craft.fin, dashes)
    low, high = craft.WINDOWS[3] - .10, craft.WINDOWS[4] + .10
    if e.k < CLOSE:                      # wide enough to show around the windows
        low, high = low - .12, high + .12
    for front, aft in ((.125, .845), (.935, .972)):
        e.only_on(craft.body, lambda: e.shape(
            [(front * craft.length, low), (aft * craft.length, low), (aft * craft.length, high),
             (front * craft.length, high)], "mint", fixed=True))
    cap, base, front = .255 * rise, craft.keel + .16 * rise, .114 * craft.length
    if e.k < CLOSE:                      # sturdier letters, and no room for the line under them
        e.mark("zipair-small", front, base - .1, .30 * rise, {"ink": "black"}, lift=False)
        return "white"
    e.mark("zipair", front, base, cap, {"ink": "black"})
    wide = MARKS["zipair"]["wide"] * cap
    e.only_on(craft.body, lambda: e.shape(  # underlines only the AIR
        [(front, base - .30), (front + .557 * wide, base - .30), (front + .557 * wide, base - .18),
         (front, base - .18)], "mint", fixed=True))
    return "white"


def _curved(craft, *points):
    """A smooth line through shares of length and height."""
    return curve(_along(craft, points), 5)


def _sheen(e, craft, paint):
    """Light rolling off metallic paint: bright near the top, deep below."""
    for n, high in enumerate((1.2, .93, .80, .64, .49, .35, .22, .10)):
        e.shape(_along(craft, ((-.1, high), (1.1, high), (1.1, -.5), (-.1, -.5))), "%s %d" % (paint, n), fixed=True)


def _past_door(craft, share):
    """`share` of the length, or a little more if the front door is in the way."""
    door, across = craft.doors[0][:2]
    return max(share, ((door if craft.DOORS_AS_BUILT else craft.place(door)) + across + .25) / craft.length)


def _on_nacelles(e, craft, paint):
    """Runs paint(place) on each engine; `place` takes shares of the engine:
    back from its lip, and up from its lowest point."""
    def badge(nacelle):
        xs, ys = zip(*[(craft.place(s), y) for s, y in nacelle])
        e.only_on(nacelle, lambda: paint(lambda points: [
            (min(xs) + u * (max(xs) - min(xs)), min(ys) + v * (max(ys) - min(ys))) for u, v in points]))
    if e.k >= CLOSE:
        e.badge = badge


SAS_FIN = ((24, 15), (97, 176), (182, 130))


def sas(e, craft):
    place = _pinned(craft, SAS_FIN)
    e.tip = "sas blue"

    def body():
        e.shape(craft.body, "mist gray")
        e.shape(_curved(craft, (.835, 1.06), (.80, .95), (.785, .70), (.765, .50), (.738, .30), (.712, .15), (.68, .02),
                        (.66, -.06)) + _curved(craft, (.90, -.06), (.915, .40), (.925, .65), (.935, 1.06)),
                "sas blue", fixed=True)
    e.only_on(craft.body, body)
    e.shape(craft.fin, "sas blue")
    wide = MARKS["sas"]["wide"]
    e.only_on(craft.fin, lambda: [e.loops([place([(91 + x / wide * 87, 159 - y * 33) for x, y in loop])
                                          for loop in loops], "white") for _, loops in MARKS["sas"]["parts"]])
    rise = craft.crown - craft.keel
    cap = .72 * rise                     # so large that it is shading rather than lettering
    e.loops([[(.115 * craft.length + (wide - x) * cap, craft.keel + (.165 + .72 * y) * rise) for x, y in loop]
             for _, loops in MARKS["sas"]["parts"] for loop in loops], "pewter")
    if e.k >= CLOSE:                     # the flags of the three countries
        for front, aft, color in ((.752, .765, "orange"), (.726, .741, "sas blue"), (.722, .726, "gold"),
                                  (.718, .722, "sas blue"), (.706, .717, "orange"), (.699, .703, "sas blue"),
                                  (.693, .697, "orange")):
            e.shape(_along(craft, ((front, .76), (aft, .76), (aft, .81), (front, .81))), color, fixed=True)
    _on_nacelles(e, craft, lambda at: e.shape(at(((.10, -.1), (.22, -.1), (.20, 1.1), (.08, 1.1))), "sas blue",
                                              fixed=True))
    return "silver"


ITA_FIN = ((22, 17), (143, 283), (284, 208))
def ita(e, craft):
    place = _pinned(craft, ITA_FIN)

    def stripes():
        for left, right, color in (((2, 122), (45, 165), "italian red"), ((45, 165), (70, 193), "white"),
                                   ((70, 193), (95, 212), "italian green")):
            e.shape(place([(p + (p - q) * (18 - y) / 262, y) for (p, q), y in
                           ((left, -20), (right, -20), (right, 420), (left, 420))]), color, fixed=True)

    def tile(kind, x, y, size, move, color):
        ring = [(math.cos(math.radians(a)), math.sin(math.radians(a))) for a in range(0, 360, 15)]
        if e.k < 22:                     # too small for petals: a plain dot keeps the lines clear
            return e.shape(move([(x + .62 * size * a, y + .62 * size * b) for a, b in ring]), color, fixed=True)
        if kind == 0:                    # a hoop
            return e.loops([move([(x + r * size * a, y + r * size * b) for a, b in ring]) for r in (1, .70, .34)], color)
        reach = ([1 if n % 3 else .45 for n in range(24)] if kind == 1 else     # a daisy, or four petals
                 [1.1 if n % 6 == 3 else .65 if n % 6 in (2, 4) else .24 for n in range(24)])
        e.shape(move([(x + size * r * a, y + size * r * b) for r, (a, b) in zip(reach, ring)]), color, fixed=True)

    def tail_tiles():                    # in lines that follow the stripes
        for line in range(7):
            for n in range(-6, 14):
                tile((line + n) % 3, 120 + 31.7 * line + 9.5 * n, 46.7 + 10.3 * line + 20.3 * n, 8.2, place,
                     "savoy pale")

    def body_tiles():                    # and in rows along the body, fading out by the door
        first = place([(224, 290)])[0][0]
        for row in range(8):
            for n in range(12):
                s = first - .3 - 1.17 * n - .58 * (row % 2)
                if s > .765 * craft.length:
                    tile((row + n) % 3, s, craft.crown - .55 - .62 * row, .30, lambda points: points, "savoy mid")

    def shine():                         # light at the tip, easing into the body's blue
        for n in range(FADE):
            y = 60 + 24 * n
            e.shape(place([(-200, y), (900, y), (900, 900), (-200, 900)]), "savoy %d" % n, fixed=True)
    e.only_on(craft.body, lambda: _sheen(e, craft, "azzurro"))
    e.shape(craft.fin, "savoy light")
    e.only_on(craft.fin, shine)
    if e.k >= CLOSE:
        e.only_on(craft.fin, tail_tiles)
        e.only_on(craft.body, body_tiles)
    _over_tail(e, craft, stripes)
    rise = craft.crown - craft.keel
    cap = .44 * rise
    e.mark("ita", .125 * craft.length, craft.keel + (.415 if e.k >= CLOSE else .45) * rise, cap if e.k >= CLOSE else .50 * rise,
           {"ink": "white", "accent": "italian red"}, script=True)
    e.hidden.append((0, .125 * craft.length + MARKS["ita"]["wide"] * cap + .8))

    def badge(at):
        e.shape(at(((.72, .22), (.60, .22), (.42, .80), (.54, .80))), "italian green", fixed=True)
        e.shape(at(((.56, .22), (.44, .22), (.37, .44), (.49, .44))), "italian red", fixed=True)
    _on_nacelles(e, craft, badge)
    return "white"


EL_AL_FIN = ((60, 35), (126, 193), (216, 144))


def el_al(e, craft):
    place = _pinned(craft, EL_AL_FIN)

    def tail():
        e.shape(craft.fin, "white")
        for top, low, color in (
                (((40, 34), (63, 40), (95, 52), (133, 70), (170, 90)), ((170, 97), (135, 72), (95, 58), (63, 46), (40, 41)),
                 "sandstone"),
                (((40, 41), (63, 46), (95, 58), (135, 72), (170, 97)), ((190, 101), (154, 90), (112, 82), (76, 72), (50, 62)),
                 "israel blue"),
                (((80, 136), (104, 143), (143, 151), (191, 157), (270, 163)),
                 ((270, 173), (246, 173), (150, 170), (116, 167), (90, 163)), "israel blue"),
                (((90, 163), (116, 167), (150, 170), (246, 173), (270, 173)),
                 ((270, 176), (235, 177), (164, 176), (119, 174), (95, 170)), "sandstone")):
            e.shape(place(list(top) + list(low)), color, fixed=True)
        star = [[(137.5 + r * math.sin(math.radians(a - 10)), 117.5 - r * math.cos(math.radians(a - 10)))
                 for a in range(first, first + 360, 120)] for first in (0, 60) for r in (24, 14)]
        for outer, inner in (star[:2], star[2:]):
            e.loops([place(outer), place(inner)], "israel blue")

    def sweep():
        top = _curved(craft, (.60, 1.03), (.475, .975), (.40, .91), (.35, .82), (.30, .69), (.25, .55), (.20, .38),
                      (.15, .18), (.10, -.05))
        blue = _curved(craft, (.60, 1.0), (.475, .93), (.40, .84), (.35, .73), (.30, .58), (.25, .35), (.20, .10),
                       (.175, -.05))
        sand = _curved(craft, (.60, .99), (.475, .90), (.40, .79), (.35, .66), (.30, .48), (.25, .23), (.215, .03),
                       (.205, -.05))
        e.shape(top + sand[::-1], "sandstone", fixed=True)
        e.shape(top + blue[::-1], "israel blue", fixed=True)
    e.only_on(craft.body, sweep)
    e.only_on(craft.fin, tail)
    rise = craft.crown - craft.keel
    e.mark("el-al", .128 * craft.length, craft.WINDOWS[4] + .06 * rise, .175 * rise if e.k >= CLOSE else .20 * rise,
           {"dark": "sas blue", "pale": "sandstone" if e.k >= CLOSE else "black"}, lift=True)
    return "silver"


WESTJET_FIN = ((177, 12), (224, 259), (347, 199))


def westjet(e, craft):
    place = _pinned(craft, WESTJET_FIN)

    def spot(*points):                   # read off the enlarged photograph
        return place([(x / 2.098 + 165, (y - 640) / 2.098 + 5) for x, y in points])

    def tail():
        e.shape(craft.fin, "white")
        e.shape(spot((-40, 600), (260, 600), (420, 1068), (88, 968), (-40, 930)), "sea foam", fixed=True)
        e.shape(spot((-60, 830), (58, 843), (90, 862), (103, 860), (118, 750), (165, 812), (205, 860), (235, 850),
                     (290, 905), (400, 1067), (88, 968), (-60, 930)), "frost", fixed=True)
        e.shape(spot((276, 900), (292, 1010), (346, 965)), "sea teal", fixed=True)
        e.shape(spot((10, 640), (70, 668), (66, 760), (20, 790)), "sea teal", fixed=True)
        e.shape(spot((92, 980), (205, 1178), (60, 1178)), "sea foam", fixed=True)
        e.shape(spot((163, 1038), (400, 1067), (445, 1094), (640, 1145), (640, 1260), (225, 1260), (222, 1172)),
                "prairie navy", fixed=True)
        e.shape(spot((502, 1090), (468, 1125), (424, 1160), (400, 1260), (900, 1260), (900, 1060)), "sea teal", fixed=True)
        front, roof = .735 * craft.length, craft.crown     # white again ahead of the body's teal
        e.shape([(front + .8, roof + 1.6), (front, roof), (.725 * craft.length, roof - .04 * (roof - craft.keel)),
                 (.71 * craft.length, roof - 1), (0, roof - 1), (0, roof + 1.6)],
                "white", fixed=True)

    def body():
        e.shape(_curved(craft, (.735, 1.06), (.725, .96), (.71, .80), (.69, .60), (.665, .40), (.63, .20), (.585, .02),
                        (.57, -.05)) + _along(craft, ((1.1, -.1), (1.1, 1.1))), "sea teal", fixed=True)
        # the leaf's navy runs down from the fin, then narrows to a stem
        (ahead, _), (behind, _) = place([(367, 253), (268, 258)])
        ahead, behind = ahead / craft.length, behind / craft.length
        wide = behind - ahead
        e.shape(_curved(craft, (ahead - .004, 1.06), (ahead + .006, .92), (ahead + .10 * wide, .78),
                        (ahead + .24 * wide, .68), (ahead + .42 * wide, .65), (ahead + .60 * wide, .655),
                        (ahead + .74 * wide, .60), (ahead + .84 * wide, .46), (ahead + .95 * wide, .24),
                        (ahead + 1.04 * wide, .10))
                + _curved(craft, (ahead + 1.06 * wide, .10), (ahead + 1.0 * wide, .30), (ahead + .93 * wide, .50),
                          (ahead + .90 * wide, .66), (ahead + .93 * wide, .82), (behind, 1.06)),
                "prairie navy", fixed=True)
        e.shape(_along(craft, ((behind, 1.06), (behind + .014, 1.06), (behind + .010, .86), (behind - .006, .86))),
                "white", fixed=True)
    e.only_on(craft.body, body)
    e.only_on(craft.fin, tail)
    rise = craft.crown - craft.keel
    cap = 8.1 / MARKS["westjet"]["wide"]
    aft = e.mark("westjet", 6.2, craft.keel + .47 * rise, cap, {"ink": "prairie navy"}, script=True)
    e.hidden.append((6.0, aft + .3))
    e.tip = "prairie navy"
    if craft.TIP is not None:
        def bands():                     # navy, a white band, then teal at the very tip
            tall = max(y for _, y in craft.wing)
            for share, color in ((.52, "white"), (.70, "sea teal")):
                low = craft.TIP + share * (tall - craft.TIP)
                e.shape([(0, low), (99, low), (99, 40), (0, 40)], color)

        def late():
            e.only_on(craft.wing, bands)
            e.hairline([p for p in craft.wing if p[1] >= craft.TIP])
        if e.k >= CLOSE:
            _on_nacelles(e, craft, lambda at: e.shape(
                at(((.05, -.1), (.30, .10), (.65, .24), (1.05, .42), (1.05, -.1))), "sea teal", fixed=True))
            e.late = late
    return "white"


VIETNAM_FIN = ((50, 62), (131, 203), (219, 163))


def vietnam(e, craft):
    place = _pinned(craft, VIETNAM_FIN)
    e.tip = "lotus teal"

    def body():
        e.shape(craft.body, "lotus teal")
        gold = _curved(craft, (-.02, -.02), (.02, .06), (.05, .16), (.10, .24), (.15, .30), (.20, .35), (.25, .385),
                       (.33, .42), (.45, .45), (.60, .44), (.70, .425), (.80, .375), (.85, .335), (.90, .28), (.95, .20))
        cream = _curved(craft, (.03, -.02), (.05, .07), (.10, .175), (.15, .245), (.20, .30), (.25, .335), (.33, .375),
                        (.45, .39), (.60, .33), (.70, .285), (.80, .19), (.85, .12), (.90, .02))
        e.shape(gold + _along(craft, ((.95, -.4), (-.02, -.4))), "lotus amber", fixed=True)
        e.shape(cream + _along(craft, ((.90, -.4), (.03, -.4))), "ivory", fixed=True)

    def tail():
        e.shape(craft.fin, "lotus teal")
        for _, loops in MARKS["lotus"]["parts"]:
            e.loops([place([(101.2 + 86.7 * (x - .608) - 35.3 * (y - 1), 106 - 16 * (x - .608) - 99.7 * (y - 1))
                            for x, y in loop]) for loop in loops], "lotus gold")
        if e.k >= CLOSE:
            e.shape(place([(74, 68), (87, 68), (92, 77), (79, 78)]), "flag red", fixed=True)
            e.shape(place([(83 + (3.4 if n % 2 == 0 else 1.4) * math.sin(math.radians(36 * n)),
                            73 - (3.4 if n % 2 == 0 else 1.4) * math.cos(math.radians(36 * n)))
                           for n in range(10)]), "gold", fixed=True)
    e.only_on(craft.body, body)
    e.only_on(craft.fin, tail)
    rise = craft.crown - craft.keel
    base = craft.WINDOWS[4] + .05 * rise
    e.mark("lotus", .123 * craft.length, base, .165 * rise, {"ink": "lotus gold"}, script=True)
    e.mark("vietnam-airlines", .160 * craft.length, base, (.205 if e.k >= CLOSE else .215) * rise * 63.7 / 66.8,
           {"ink": "white"}, lift=True)
    return "lotus teal"


CHINA_EASTERN_FIN = ((59, 27), (129, 200), (228.5, 150))


def china_eastern(e, craft):
    place = _pinned(craft, CHINA_EASTERN_FIN)
    wide = MARKS["swallow"]["wide"]

    def tail():
        for role, loops in MARKS["swallow"]["parts"]:
            e.loops([place([(97.5 + x / wide * 98, 170.8 - y * 82) for x, y in loop]) for loop in loops],
                    "swallow " + role)
    e.only_on(craft.fin, tail)
    if _freighter(craft) and craft.length > 60:
        e.hidden.append((0, 99))
    rise = craft.crown - craft.keel
    small = e.k < CLOSE
    base = craft.WINDOWS[4] + .05 * rise
    aft = e.mark("china-eastern-hanzi", .095 * craft.length, base, (.235 if small else .21) * rise,
                 {"ink": "swallow red"}, script=True)
    e.mark("china-eastern", max(.245 * craft.length, aft + 1.2), base + .02 * rise, (.20 if small else .165) * rise,
           {"ink": "swallow blue"}, lift=True)
    return "silver"


CHINA_SOUTHERN_FIN = ((136, 16), (184, 185), (249, 137))


def china_southern(e, craft):
    place = _pinned(craft, CHINA_SOUTHERN_FIN)
    if _freighter(craft):
        e.hidden.append((0, 99))

    def tail():
        e.shape(craft.fin, "southern blue")
        for role, loops in MARKS["kapok"]["parts"]:
            e.loops([place([(171 + x / MARKS["kapok"]["wide"] * 54, 156.5 - y * 72.5) for x, y in loop])
                     for loop in loops], {"red": "italian red"}.get(role, role))
    e.only_on(craft.fin, tail)
    rise = craft.crown - craft.keel
    top = (craft.WINDOWS[3] - craft.keel) / rise - .035

    def ribbon():                        # blue, a gold thread, navy, gold, and blue again
        for low, high, aft, color in ((.0, .030, .80, "southern blue"), (.040, .048, .79, "sand"),
                                      (.058, .165, .775, "southern navy"), (.175, .183, .755, "sand"),
                                      (.193, .232, .75, "southern blue")):
            e.shape(_along(craft, ((-.1, top - low), (aft, top - low), (aft - (high - low) * .15, top - high),
                                   (-.1, top - high))), color, fixed=True)
    e.only_on(craft.body, ribbon)
    base = craft.WINDOWS[4] + .06 * rise
    small = e.k < CLOSE
    aft = e.mark("china-southern-hanzi", .098 * craft.length, base, (.17 if small else .145) * rise,
                 {"ink": "southern navy"}, script=True)
    e.mark("china-southern", max(.235 * craft.length, aft + 1.2), base, (.185 if small else .13) * rise,
           {"ink": "southern navy"}, lift=True)
    return "silver"


FRENCH_BEE_FIN = ((64, 9), (130, 159), (211.5, 116.5))
BEE = (("bee sky", ((830, 180), (838, 150), (862, 140), (900, 155), (938, 195), (947, 225), (935, 262), (905, 295),
                    (880, 316), (850, 270), (833, 225))),
       ("bee pale", ((880, 322), (915, 288), (960, 270), (1000, 262), (1016, 270), (1005, 300), (975, 335), (940, 354),
                     (905, 350), (885, 335))),
       ("bee navy", ((775, 283), (800, 274), (830, 285), (858, 305), (874, 326), (840, 338), (795, 348))),
       ("bee blue", ((882, 333), (880, 352), (865, 375), (838, 398), (826, 385), (835, 360), (855, 342))))


def _bee(e, place):
    for color, points in BEE:
        points = list(points) + [points[0]]
        e.shape(place(curve(points, 5)), color, fixed=True)


def french_bee(e, craft):
    pin = _pinned(craft, FRENCH_BEE_FIN)
    e.tip = "bee sky"

    def place(points):                   # read off the enlarged photograph
        return pin([((x - 640) / 3.122 + 55, y / 3.122) for x, y in points])

    def tail():
        e.shape(craft.fin, "bee sky")
        e.shape(place(curve([(700, 235), (742, 190), (775, 150), (825, 125), (890, 112), (980, 150), (1045, 290),
                             (1028, 350), (985, 405), (925, 435), (860, 446), (790, 440)], 5)), "white", fixed=True)
        _bee(e, place)

    def body():
        e.shape(_curved(craft, (.45, 1.06), (.465, .98), (.512, .82), (.56, .60), (.60, .40), (.63, .20), (.655, .02),
                        (.665, -.4)) + _along(craft, ((1.1, -.4), (1.1, 1.1))), "bee pale", fixed=True)
        e.shape(_curved(craft, (.525, 1.06), (.545, .93), (.585, .74), (.634, .53), (.683, .36), (.72, .21), (.755, .04),
                        (.77, -.4)) + _along(craft, ((1.1, -.4), (1.1, 1.1))), "bee sky", fixed=True)
    e.only_on(craft.body, body)
    e.only_on(craft.fin, tail)
    rise = craft.crown - craft.keel
    front, base, size = .118 * craft.length, craft.keel + .20 * rise, .60 * rise
    e.hidden.append((0, .43 * craft.length))
    _bee(e, lambda points: [(front + (1016 - x) / 258 * size * 1.02, base + (398 - y) / 258 * size) for x, y in points])
    aft = front + size
    room = .425 * craft.length - (aft + .8)
    e.mark("french-bee", aft + .8, craft.keel + .43 * rise, min(.33 * rise, room / MARKS["french-bee"]["wide"]),
           {"navy": "bee navy", "sky": "bee sky"}, script=True)

    def badge(at):
        e.shape(at([(.55 + .20 * math.cos(math.radians(a)), .52 + .30 * math.sin(math.radians(a)))
                    for a in range(0, 360, 15)]), "white", fixed=True)
        _bee(e, lambda points: at([(.68 - (x - 775) / 258 * .26, .73 - (y - 140) / 258 * .42) for x, y in points]))
    _on_nacelles(e, craft, badge)
    return "bee sky"


FIJI_FIN = ((56, 29), (113, 178), (184.5, 136))


def _masi(e, place, left, top, wide, high, cell):
    """Fijian bark cloth: rows of stars and combs in white on black. `place`
    takes positions across and down."""
    row, y = 0, top
    while y < top + high:
        col, x = 0, left
        while x < left + wide:
            def tile(*points):
                e.shape(place([(x + a * cell, y + b * cell) for a, b in points]), "white", fixed=True)
            if (row + col) % 2:          # a star, from the gaps between its points
                for turn in range(4):
                    c, n = ((1, 0), (0, 1), (-1, 0), (0, -1))[turn]
                    for shape in (((-.19, -.42), (.19, -.42), (0, -.12)), ((.28, -.42), (.42, -.42), (.42, -.28), (.17, -.17))):
                        tile(*[(.5 + a * c - b * n, .5 + a * n + b * c) for a, b in shape])
            else:                        # a comb, and a pair of triangles
                for n in range(3):
                    tile((.08 + n * .16, .08), (.16 + n * .16, .08), (.16 + n * .16, .92), (.08 + n * .16, .92))
                tile((.58, .10), (.92, .10), (.75, .42))
                tile((.58, .90), (.92, .90), (.75, .58))
            x, col = x + cell, col + 1
        y, row = y + cell, row + 1


def fiji(e, craft):
    place = _pinned(craft, FIJI_FIN)
    e.tip = "masi black"
    rise = craft.crown - craft.keel
    start = .822 * craft.length
    cell = 24 if e.k >= CLOSE else 32    # fewer, bolder shapes where there are few dots

    def tail():
        e.shape(craft.fin, "masi black")
        _masi(e, place, 50, 24, 90, 48, cell)
        _masi(e, place, 174, 118, 70, 70, cell)
        e.shape(place([(30, 76), (171, 76), (171, 200), (30, 200)]), "masi brown", fixed=True)
        e.shape(place([(171, 60), (174, 60), (174, 200), (171, 200)]), "masi black", fixed=True)
        e.shape([(0, -9), (start, -9), (start, craft.crown + .5), (start - 1, craft.crown + 1.2), (0, craft.crown + 1.2)],
                "white", fixed=True)
        for _, loops in MARKS["fiji-medallion"]["parts"]:
            e.loops([place([(97.5 + x / MARKS["fiji-medallion"]["wide"] * 57, 161 - y * 71) for x, y in loop])
                     for loop in loops], "white")

    def body():
        e.shape([(start, -40), (start, 40), (199, 40), (199, -40)], "masi black", fixed=True)
        size = (.334 if e.k >= CLOSE else .5) * rise
        _masi(e, lambda points: [(start + .35 + s, craft.crown - y) for s, y in points], 0, .1, 14, rise, size)
        if e.k >= CLOSE:
            for low in (.24, .31, .38, .62, .69, .76):
                e.shape([(start - .9, craft.keel + low * rise), (start - .15, craft.keel + low * rise),
                         (start - .15, craft.keel + (low + .025) * rise), (start - .9, craft.keel + (low + .025) * rise)],
                        "masi black", fixed=True)
    e.only_on(craft.body, body)
    e.only_on(craft.fin, tail)
    front = .115 * craft.length
    aft = e.mark("fiji", front, craft.keel + .36 * rise, .50 * rise, {"ink": "masi black"}, script=True)
    e.hidden += [(front - .2, aft + .3), (.80 * craft.length, 99)]
    e.mark("fiji-airways", .128 * craft.length, craft.keel + .15 * rise, .13 * rise if e.k >= CLOSE else .16 * rise,
           {"ink": "masi black"}, lift=False)

    def band(at):
        e.shape(at(((.30, -.1), (.58, -.1), (.58, 1.1), (.30, 1.1))), "masi black", fixed=True)
        _masi(e, lambda points: at([(.30 + x, y) for x, y in points]), 0, 0, .28, 1, .28)
    _on_nacelles(e, craft, band)
    return "white"


CARIBBEAN_FIN = ((103, 62), (228, 512), (520.9, 402.2))


def caribbean(e, craft):
    place = _pinned(craft, CARIBBEAN_FIN)
    e.tip = "calypso"

    def carnival():
        e.shape(place([(236, 560), (262, 545), (330, 560), (290, 650), (240, 625)]), "carnival purple", fixed=True)
        e.shape(place([(284, 545), (400, 540), (412, 560), (385, 600), (340, 650), (296, 636)]), "carnival red", fixed=True)
        e.shape(place([(412, 560), (424, 553), (384, 612), (372, 606)]), "carnival sky", fixed=True)
        e.shape(place([(282, 560), (296, 560), (340, 660), (322, 660)]), "carnival lime", fixed=True)
        for color, loops in MARKS["carnival"]["parts"]:
            e.loops([place(loop) for loop in loops], "carnival " + color)
    _over_tail(e, craft, carnival)
    _title(e, craft, "caribbean", "calypso", .165, .165 if e.k >= CLOSE else .20)
    return "calypso"


LATAM_FIN = ((113, 45), (224, 340), (367.2, 247.9))


def latam(e, craft):
    place = _pinned(craft, LATAM_FIN)

    def ribbon():
        e.shape(place([(100, 80), (133, 91), (225, 129)] + curve([(225, 129), (245, 137), (270, 152), (294, 174)], 4)
                      + [(378, 275), (325, 254), (229, 215)] + curve([(229, 215), (200, 203), (180, 190), (161, 168)], 4)),
                "latam navy", fixed=True)
        e.shape(place([(131, 88), (203, 75), (245, 125), (225, 129)]), "latam red", fixed=True)
        e.shape(place([(181, 227), (275, 264), (405, 320), (445, 364), (492, 415), (540, 468), (440, 426), (350, 390),
                       (290, 366), (243, 342)] + curve([(243, 342), (228, 331), (217, 318), (208, 303)], 4)),
                "latam navy", fixed=True)
        e.shape(place([(180, 225), (229, 215), (325, 253), (275, 264)]), "latam red", fixed=True)
    _over_tail(e, craft, ribbon)
    rise = craft.crown - craft.keel
    size = .43 * rise
    front = _past_door(craft, .117) * craft.length
    base = craft.keel + .46 * rise
    e.hidden.append((front - .3, front + MARKS["latam-mark"]["wide"] * size + .2))
    aft = e.mark("latam-mark", front, base, size, {"red": "latam red", "navy": "latam navy"}, script=True)
    e.mark("latam", aft + .07 * rise, max(craft.WINDOWS[4] + .06 * rise, base + .23 * rise),
           (.16 if e.k >= CLOSE else .18) * rise, {"ink": "latam navy"}, lift=True)
    return "white"


ETIHAD_FIN = ((52, 56), (258, 415), (501.5, 313.9))
# The facets, in the photograph's pixels: fin first, then the cabin behind the wing.
ETIHAD_FIN_FACETS = (
    ("desert brown", ((52, 56), (60, 20), (180, 20), (260, 80), (222, 96), (218, 150))),
    ("desert gold", ((30, 40), (52, 56), (218, 150), (135, 202), (90, 200))),
    ("desert dark", ((222, 96), (290, 110), (330, 160), (300, 162), (218, 150))),
    ("desert dark", ((218, 150), (204, 260), (163, 250), (120, 250), (135, 202))),
    ("desert pale", ((218, 150), (300, 162), (280, 208))), ("desert mist", ((218, 150), (280, 208), (250, 270), (204, 260))),
    ("desert sand", ((300, 162), (360, 190), (343, 200), (321, 236), (280, 208))),
    ("desert dark", ((280, 208), (321, 236), (250, 270))), ("desert brown", ((321, 236), (276, 320), (250, 270))),
    ("desert brown", ((163, 250), (204, 260), (198, 312), (170, 320), (130, 250))),
    ("desert gold", ((204, 260), (248, 271), (208, 327), (190, 340), (198, 312))),
    ("desert mist", ((248, 271), (276, 320), (208, 327))),
    ("desert pale", ((343, 200), (400, 200), (386, 240), (321, 236))), ("desert mist", ((321, 236), (386, 240), (354, 298))),
    ("desert dark", ((386, 240), (430, 230), (470, 290), (446, 292), (354, 298))),
    ("desert sand", ((321, 236), (354, 298), (276, 320))), ("desert pale", ((354, 298), (386, 373), (276, 320))),
    ("desert sand", ((354, 298), (446, 292), (386, 373))),
    ("desert pale", ((446, 292), (480, 290), (560, 350), (500, 352), (386, 373))),
    ("desert sand", ((208, 327), (276, 320), (230, 367), (200, 370), (180, 330))),
    ("desert mist", ((276, 320), (386, 373), (230, 367))),
    ("desert gold", ((200, 367), (230, 367), (386, 373), (276, 420), (230, 430))))
ETIHAD_CABIN_FACETS = (
    ("desert mist", ((250, 430), (276, 420), (388, 373), (402, 412), (403, 487), (225, 480))),
    ("desert brown", ((120, 420), (250, 430), (200, 480), (120, 500))),
    ("desert dark", ((250, 430), (225, 482), (403, 487), (470, 560), (150, 560), (200, 480))),
    ("desert pale", ((388, 373), (528, 433), (402, 412))), ("desert mist", ((530, 352), (560, 320), (670, 320), (660, 365), (614, 392))),
    ("desert pale", ((528, 433), (614, 392), (650, 485))), ("desert mist", ((528, 433), (403, 487), (440, 560), (470, 540))),
    ("desert brown", ((528, 433), (650, 485), (690, 580), (490, 580), (500, 525))),
    ("desert gold", ((650, 485), (695, 580), (500, 580), (560, 520))),
    ("desert brown", ((745, 560), (800, 505), (806, 560))), ("desert brown", ((730, 310), (735, 331), (845, 338), (830, 310))),
    ("desert pale", ((845, 338), (1130, 292), (1130, 270), (900, 290), (830, 318))))


def etihad(e, craft):
    place = _pinned(craft, ETIHAD_FIN)
    e.tip = "desert gold"

    def cabin():
        _sheen(e, craft, "champagne")
        for color, points in ETIHAD_CABIN_FACETS:
            e.shape(_along(craft, [((1963 - x) / 1815, 1 - (y - 350 + .11 * (x - 600)) / 200) for x, y in points]),
                    color, fixed=True)

    def tail():
        e.shape(craft.fin, "desert pale")
        for color, points in ETIHAD_FIN_FACETS:
            e.shape(place(points), color, fixed=True)
    e.only_on(craft.body, cabin)
    e.only_on(craft.fin, tail)
    rise = craft.crown - craft.keel
    cap = (.15 if craft.UPPER else .185) * rise
    if craft.UPPER:                      # between the two decks
        base = craft.WINDOWS[4] + .06 * rise
    else:
        base = craft.WINDOWS[4] + .07 * rise
    ink = {"ink": "desert bronze" if e.k >= CLOSE else "desert dark"}
    aft = e.mark("etihad-arabic", .112 * craft.length, base, cap * 1.25, ink, script=True)
    e.mark("etihad", aft + .13 * rise, base, cap, ink, lift=True)
    return "white"


AIR_INDIA_FIN = ((66, 23), (186, 264), (318.5, 195.8))


def air_india(e, craft):
    place = _pinned(craft, AIR_INDIA_FIN)
    e.tip = "vista bronze"

    def flower(x, y):
        for n in range(12):
            a, near, far = math.radians(30 * n + 12), 3.4, 11.5 if n % 2 else 9.5
            e.line(place([(x + near * math.cos(a), y + near * math.sin(a)), (x + far * math.cos(a), y + far * math.sin(a))]),
                   "vista shade", .75 * math.dist(*place([(0, 0), (0, 1)])) * e.k * 1.2, fixed=True)

    def tail():
        for color, points in (
                ("vista red", ((60, 36), (196, 79), (210, 118), (175, 109), (80, 78))),
                ("vista shade", ((196, 79), (210, 118), (175, 109))),
                ("vista gold", ((80, 78), (232, 125), (283, 262), (290, 300), (262, 300), (211, 150), (95, 113))),
                ("vista bronze", ((232, 125), (283, 262), (290, 300), (262, 300), (211, 150))),
                ("vista red", ((95, 113), (211, 150), (262, 300), (180, 300))),
                ("vista purple", ((245, 162), (280, 172), (316, 262), (322, 300), (292, 300), (283, 262))),
                ("vista violet", ((262, 195), (280, 172), (300, 222), (285, 262)))):
            e.shape(place(points), color, fixed=True)
        if e.k >= CLOSE:                 # the woven stars
            for spot in ((150, 154), (168, 178), (186, 201), (203, 224), (220, 247), (157, 202), (175, 227), (193, 251),
                         (194, 174)):
                flower(*spot)

    def body():
        rear = ((1.1, 1.1), (1.1, -.4))
        for color, line in (("vista purple", ((.890, 1.1), (.878, .97), (.869, .80), (.867, .60), (.870, .42), (.878, .25))),
                            ("vista gold", ((.905, 1.1), (.897, .97), (.891, .80), (.890, .60), (.893, .42), (.900, .25))),
                            ("vista red", ((.925, 1.1), (.918, .97), (.913, .80), (.912, .60), (.915, .42), (.922, .25)))):
            e.shape(_curved(craft, *line) + _along(craft, rear[::-1]), color, fixed=True)
        # a red keel, edged in gold
        e.shape(_curved(craft, (.72, -.3), (.705, .02), (.692, .09), (.677, .14), (.655, .155))
                + _curved(craft, (.25, .155), (.238, .145), (.231, .11), (.227, .02), (.225, -.3)), "vista red", fixed=True)
        e.line(_curved(craft, (.80, -.02), (.775, .07), (.755, .15), (.74, .18), (.715, .195))
               + _curved(craft, (.205, .195), (.188, .18), (.175, .13), (.167, .05), (.162, -.05)),
               "vista gold", max(1.6, .15 * e.k), fixed=True)
    e.only_on(craft.body, body)
    e.only_on(craft.fin, tail)
    _title(e, craft, "air-india", "vista red", .118, .30, .50)
    _on_nacelles(e, craft, lambda at: e.shape(at(((.10, -.1), (.17, -.1), (.17, 1.1), (.10, 1.1))), "vista gold", fixed=True))
    return "vista red"


TAP_FIN = ((50, 23), (116, 312), (308.1, 231.7))


def tap(e, craft):
    place = _pinned(craft, TAP_FIN)
    e.tip = "tap lime"

    def tail():
        e.shape(place([(30, 0), (119, 0), (117, 330), (100, 330)]), "tap lime", fixed=True)
        e.shape(place([(119, 0), (140, 28), (198, 103), (198, 148), (236, 148), (297, 221)]
                      + curve([(297, 221), (285, 226), (265, 229), (240, 229)], 4) + [(198, 229), (197, 330), (117, 330)]),
                "tap red", fixed=True)
        if e.k >= CLOSE:                 # reads up the tail
            wide = MARKS["air-portugal"]["wide"]
            for _, loops in MARKS["air-portugal"]["parts"]:
                e.loops([place([(168 - 24 * y, 303 - 200 * x / wide) for x, y in loop]) for loop in loops], "white")
    e.only_on(craft.fin, tail)
    rise = craft.crown - craft.keel
    front, size = .128 * craft.length, .90 * rise

    def letters():
        aft = front + MARKS["tap"]["wide"] * size
        at = lambda loop: [(aft - x * size, craft.keel + .05 * rise + y * size) for x, y in loop]
        for role, loops in MARKS["tap"]["parts"]:
            e.loops([at(loop) for loop in loops], {"lime": "tap lime", "green": "tap lime", "red": "tap red",
                                                   "dark": "tap red"}[role])
        # the bent ribbons that shade the T and the P
        e.shape(at(curve([(.50, 1), (.475, .66), (.39, .32), (.21, 0)], 5) + curve([(.49, 0), (.63, .32), (.70, .66), (.71, 1)], 5)),
                "tap green", fixed=True)
        e.shape(at(curve([(.95, 1), (1.03, .66), (1.12, .32), (1.21, 0)], 5) + [(.935, 0), (.935, 1)]), "tap shade", fixed=True)
    e.only_on(craft.body, letters)
    aft = front + MARKS["tap"]["wide"] * size
    if e.k < CLOSE:
        e.hidden.append((front, aft))
    room = max(.10, (craft.crown - craft.WINDOWS[4] - .165 * rise) * .35)
    e.mark("air-portugal", aft + .25 * rise, craft.WINDOWS[4] + room, .165 * rise, {"ink": "dark"}, lift=True)
    return "white"


PREMIA_FIN = ((53, 40), (185, 325), (343.6, 236.0))


def premia(e, craft):
    place = _pinned(craft, PREMIA_FIN)

    def pill(x, top, low, half=34):
        ring = [(math.cos(math.radians(a)), math.sin(math.radians(a))) for a in range(180, 361, 15)]
        return [(x - 1 + half * a, top + half * b) for a, b in ring] + [(x + 2 - half * a, low - half * b) for a, b in ring]

    def tail():
        e.shape(craft.fin, "premia navy")
        for x, top, low in ((127, 206, 244), (220, 200, 239), (312, 194, 234)):
            e.shape(place(pill(x, top, low)), "premia red", fixed=True)
        e.shape(place([(135, 38), (152, 38), (400, 270), (375, 275), (355, 262)]), "silver", fixed=True)
    e.only_on(craft.body, lambda: _sweep(e, craft, (
        (.58, -.09), (.612, -.02), (.655, .09), (.690, .22), (.722, .38), (.752, .58), (.778, .78), (.806, .97), (.830, 1.10)),
        "premia navy"))
    e.only_on(craft.fin, tail)
    _title(e, craft, "air-premia", "premia navy", .125, .19 if e.k >= CLOSE else .21)
    return "premia navy"


AUSTRIAN_FIN = ((81, 27), (200, 320), (353.1, 228.5))


def austrian(e, craft):
    place = _pinned(craft, AUSTRIAN_FIN)

    def tail():
        e.shape(place([(60, 0), (145, 20), (245, 131)] + curve([(245, 131), (205, 137), (170, 144), (110, 158)], 4)), "scarlet",
                fixed=True)
        e.shape(place(curve([(160, 306), (230, 275), (300, 254), (351, 244)], 4) + [(395, 285), (425, 300), (420, 340), (180, 340)]),
                "scarlet", fixed=True)
        wide = MARKS["austrian-arrow"]["wide"]
        for _, loops in MARKS["austrian-arrow"]["parts"]:
            e.loops([place([(176 + 109 * x / wide, 242 - 60 * y) for x, y in loop]) for loop in loops], "scarlet")
    e.only_on(craft.body, lambda: _sweep(e, craft, (
        (.85, -.08), (.838, .08), (.825, .25), (.808, .47), (.785, .72), (.758, .90), (.728, 1.0), (.69, 1.10)), "scarlet"))
    e.only_on(craft.fin, tail)
    _title(e, craft, "austrian", "scarlet", _past_door(craft, .130), .37, .53)
    return "white"


IBERIA_FIN = ((66, 38), (187, 308), (335.2, 231.6))


def iberia(e, craft):
    place = _pinned(craft, IBERIA_FIN)
    e.tip = "scarlet"
    ahead = place([(385, 290)])[0][0] / craft.length - 0.8193      # meet the fin, whatever the shape

    def tail():
        e.shape(place([(40, 20), (160, 40), (229, 128)] + curve([(229, 128), (200, 116), (160, 101), (120, 89), (70, 80)], 4)),
                "sunshine", fixed=True)
        e.shape(place(curve([(80, 115), (150, 121), (200, 134), (240, 150), (265, 168), (290, 196)], 4)
                      + [(385, 290), (400, 340), (180, 340)]), "scarlet", fixed=True)
    e.only_on(craft.body, lambda: e.shape(
        _curved(craft, *[(s + ahead, h) for s, h in (
            (.832, 1.08), (.815, .93), (.792, .60), (.768, .30), (.750, .10), (.735, -.08))])
        + _curved(craft, (.86, -.08), (.885, .38), (.905, .52), (.925, .75), (.955, 1.08)), "scarlet", fixed=True))
    e.only_on(craft.fin, tail)
    _title(e, craft, "iberia", "scarlet", .178, .185 if e.k >= CLOSE else .20)

    def badge(at):
        for role, loops in MARKS["iberia-flag"]["parts"]:
            e.loops([at([(.56 - x * .15, .33 + y * .26) for x, y in loop]) for loop in loops],
                    {"red": "scarlet", "yellow": "sunshine"}[role])
    _on_nacelles(e, craft, badge)
    return "white"


FINNAIR_FIN = ((85, 36), (197, 310), (335.1, 232.5))


def finnair(e, craft):
    place = _pinned(craft, FINNAIR_FIN)

    def tail():
        e.shape(place([(135, 141), (205, 141)] + curve([(210, 141), (228, 145), (240, 156)], 4) + curve([(278, 210), (284, 216), (292, 218)], 3)
                      + [(318, 218), (347, 255)] + curve([(290, 255), (270, 251), (258, 240)], 4) + [(243, 219)]
                      + curve([(210, 219), (196, 213), (187, 203)], 4) + [(180, 192), (233, 192), (222, 175)]
                      + curve([(178, 175), (161, 171), (148, 158)], 4)), "finn blue", fixed=True)
        e.shape(place([(321, 216), (360, 256), (352, 256)]), "finn blue", fixed=True)
    e.only_on(craft.fin, tail)
    short = craft.length < 50            # the wing sits further forward
    _title(e, craft, "finnair", "finn blue", _past_door(craft, .118), .28 if short else .37, .54 if short else .49)
    return "white"


KENYA_FIN = ((100, 50), (257, 357), (414.1, 232.2))


def kenya(e, craft):
    place = _pinned(craft, KENYA_FIN)

    def tail():
        e.shape(craft.fin, "white")
        e.shape(place([(80, 20), (118, 30)] + curve([(128, 50), (150, 80), (185, 112), (230, 131), (275, 138)], 4)
                      + curve([(375, 217), (430, 262), (482, 300)], 4) + curve([(450, 294), (420, 277), (390, 260), (355, 250), (330, 249),
                      (305, 257), (285, 275), (262, 300), (225, 322)], 4) + [(180, 300)]), "kenya red", fixed=True)
        e.shape(place([(137, 30), (183, 44), (264, 125)] + curve([(264, 125), (235, 118), (210, 110), (170, 88), (137, 48)], 4)), "dark",
                fixed=True)
        wide = MARKS["kenya-k"]["wide"]
        for _, loops in MARKS["kenya-k"]["parts"]:
            e.loops([place([(200 + 121 * x / wide, 263 - 4 * x - 117 * y) for x, y in loop]) for loop in loops], "white")

    def sweep():                         # over the tail, then down and round the cabin
        e.shape(place([(220, 336)] + curve([(245, 325), (270, 308), (295, 280), (315, 265), (335, 261), (360, 264), (395, 278), (430, 295),
                                            (450, 306)], 4) + [(456, 311), (478, 345), (369, 350), (262, 420)]), "kenya green", fixed=True)
    e.only_on(craft.fin, tail)
    e.only_on(craft.fin, sweep)
    lead = place([(450, 306)])[0][0] / craft.length - .790

    def band(front, back, color):
        e.shape(_curved(craft, *[(s + lead, h) for s, h in front]) + _curved(craft, *[(s + lead, h) for s, h in back[::-1]]), color,
                fixed=True)

    def body():
        band(((.795, 1.08), (.780, .90), (.760, .68), (.735, .45), (.705, .24), (.675, .08), (.650, -.06)),
             ((.93, 1.08), (.846, .92), (.826, .70), (.800, .45), (.770, .22), (.740, .05), (.715, -.06)), "kenya green")
        band(((.732, 1.08), (.722, .95), (.700, .72), (.672, .47), (.645, .26), (.615, .09), (.580, -.06)),
             ((.784, 1.08), (.768, .92), (.748, .70), (.722, .47), (.692, .25), (.662, .08), (.638, -.06)), "kenya red")
    e.only_on(craft.body, body)
    _title(e, craft, "kenya-airways", "kenya coral", _past_door(craft, .142), .17 if e.k >= CLOSE else .20)
    return "kenya red"


EGYPTAIR_FIN = ((178, 36), (279, 322), (420.4, 232.7))


def egyptair(e, craft):
    place = _pinned(craft, EGYPTAIR_FIN)

    def tail():
        e.shape(craft.fin, "falcon navy")
        for color, line in (                              # above the falcon's head, darkest at the tip
                ("royal", ((170, 86), (190, 76), (210, 71), (225, 71), (250, 75), (276, 85), (320, 118))),
                ("cobalt", ((180, 110), (200, 98), (215, 91), (232, 89), (255, 94), (280, 105), (302, 115), (340, 145))),
                ("azure", ((190, 124), (208, 114), (225, 108), (240, 107), (265, 113), (295, 126), (318, 142), (345, 165))),
                ("sky", ((195, 142), (214, 133), (232, 127), (255, 125), (285, 131), (310, 141), (335, 157), (352, 170)))):
            e.shape(place(curve(line, 4) + [(353, 173), (376, 330), (150, 330)]), "falcon " + color, fixed=True)
        e.shape(place(curve([(200, 164), (220, 154), (240, 144), (262, 141), (290, 143), (315, 151), (345, 164)], 4)
                      + [(353, 171), (376, 330), (200, 330)]), "white", fixed=True)
        for color, line in (                              # and below it, spreading from the beak
                ("sky", ((353, 171), (335, 175), (318, 184), (300, 202), (288, 222), (280, 245), (276, 270), (277, 300), (282, 335))),
                ("azure", ((355, 173), (335, 188), (318, 208), (305, 232), (298, 258), (296, 285), (300, 335))),
                ("cobalt", ((357, 174), (340, 197), (327, 222), (319, 248), (316, 275), (318, 300), (326, 335))),
                ("royal", ((359, 176), (345, 205), (338, 230), (336, 255), (339, 280), (352, 330))),
                ("navy", ((361, 178), (352, 205), (351, 225), (354, 250), (362, 278), (384, 330)))):
            e.shape(place(curve(line, 4) + [(520, 335), (520, 280), (372, 178)]), "falcon " + color, fixed=True)
        for _, loops in MARKS["falcon-head"]["parts"]:
            e.loops([place(loop) for loop in loops], "falcon navy")
        e.shape(place([(248, 38), (700, 38), (700, 330), (478, 295), (446, 276)]), "white", fixed=True)
    e.only_on(craft.fin, tail)
    rise = craft.crown - craft.keel
    front = _past_door(craft, .105) * craft.length
    wide = 2.02 * rise

    def falcon():
        for color, loops in MARKS["falcon"]["parts"]:
            e.loops([[(front + (1725 - x) / 360 * wide, craft.keel + (469 - y) / 192 * rise) for x, y in loop] for loop in loops],
                    "falcon " + color)
    e.only_on(craft.body, falcon)
    cap = (.27 if craft.length > 50 else .21) * rise
    title = front + wide + .22 * rise
    aft = title + MARKS["egyptair"]["wide"] * cap
    e.mark("egyptair", title, _above_wing(craft, title, aft, craft.keel + .53 * rise, cap), cap, {"ink": "falcon navy"})
    e.hidden.append((title - .4 if e.k >= CLOSE else front, aft + .4))
    return "white"


ETHIOPIAN_FIN = ((46, 33), (172, 342), (333.6, 245.5))


def ethiopian(e, craft):
    place = _pinned(craft, ETHIOPIAN_FIN)

    def feathers():
        for color, points in (
                ("green", ((370, 301), (300, 270), (250, 243), (200, 213), (150, 183), (115, 160), (97, 138), (88, 108), (87, 82), (93, 67),
                           (106, 69), (150, 115), (200, 163), (250, 208), (300, 250), (370, 301))),
                ("gold", ((371, 306), (320, 297), (250, 278), (200, 262), (160, 245), (140, 230), (122, 205), (114, 185), (119, 174),
                          (132, 177), (200, 211), (270, 245), (320, 275), (371, 306))),
                ("red", ((351, 308), (300, 312), (230, 311), (190, 305), (170, 292), (155, 275), (148, 258), (155, 251), (170, 255),
                         (220, 271), (280, 288), (351, 308)))):
            e.shape(place(curve(points, 5)), "feather " + color, fixed=True)
    e.only_on(craft.fin, feathers)
    _title(e, craft, "ethiopian", "feather red", _past_door(craft, .112), .37, .53)
    if e.k >= CLOSE:                     # the same name in Amharic, by the tail
        rise = craft.crown - craft.keel
        e.mark("ethiopian-amharic", .685 * craft.length, craft.WINDOWS[4] + .06 * rise, .13 * rise, {"ink": "feather red"}, script=True)
    return "white"


AIR_EUROPA_FIN = ((112, 30), (225, 325), (374.1, 232.9))


def air_europa(e, craft):
    place = _pinned(craft, AIR_EUROPA_FIN)

    def tail():
        e.shape(craft.fin, "europa blue")
        e.shape(place([(188, 20), (700, 20), (700, 330), (440, 303), (400, 275), (300, 162)]), "white", fixed=True)
        wide = MARKS["air-europa-ae"]["wide"]
        for _, loops in MARKS["air-europa-ae"]["parts"]:
            e.loops([place([(195 + 111 * x / wide, 250 - 82 * y) for x, y in loop]) for loop in loops], "white")
    e.only_on(craft.fin, tail)
    _title(e, craft, "air-europa", "europa blue", _past_door(craft, .135), .32, .51)
    return "white"


COMPAGNIE_FIN = ((40, 32), (115, 302), (298.4, 227.0))


def la_compagnie(e, craft):
    place = _pinned(craft, COMPAGNIE_FIN)
    e.tip = "paris 1"
    e.only_on(craft.body, lambda: _sheen(e, craft, "paris"))
    e.only_on(craft.body, lambda: _sweep(e, craft, (
        (.758, -.08), (.774, .10), (.793, .30), (.817, .57), (.841, .90), (.853, 1.08)), "graphite"))

    def tail():
        e.shape(craft.fin, "graphite")
        # sky blue climbs the fillet ahead of the fin, along the same line as on the body
        e.shape([(.846 * craft.length, craft.crown - .1), (.846 * craft.length, craft.crown)]
                + place([(326, 256), (420, 200), (560, 330)]) + [(.70 * craft.length, craft.crown - .1)], "paris 0", fixed=True)
        for _, loops in MARKS["co"]["parts"]:
            e.loops([place(loop) for loop in loops], "co sky")
    e.only_on(craft.fin, tail)
    _title(e, craft, "la-compagnie", "graphite", _past_door(craft, .124), .24 if e.k >= CLOSE else .27, .53)
    return "graphite"


BRUSSELS_FIN = ((75, 55), (343, 697), (745, 514))
BRUSSELS_DOTS = (                         # middle and size of each, largest at the foot of the b
    (178, 166, 15), (196, 203, 17), (214, 240, 20), (235, 282, 24), (260, 335, 29), (287, 389, 34), (319, 454, 40),
    (354, 527, 46), (399, 613, 54), (543, 605, 49), (617, 531, 44), (587, 451, 36), (497, 409, 31), (400, 398, 26))


def brussels(e, craft):
    place = _pinned(craft, BRUSSELS_FIN)
    navy = "brussels navy"
    e.tip = navy
    _belly(e, craft, .50, "brussels mist", -.1)

    def tail():
        e.shape(craft.fin, navy)
        for x, y, r in BRUSSELS_DOTS:
            e.shape(place([(x + r * math.cos(a * math.pi / 12), y + .85 * r * math.sin(a * math.pi / 12))
                           for a in range(24)]), "scarlet", fixed=True)
    root = place([(1000, 695)])[0][0] / craft.length - .811      # start where the fin does
    e.only_on(craft.body, lambda: _sweep(e, craft, [(s + root, h) for s, h in (
        (.634, -.04), (.671, .06), (.716, .20), (.761, .46), (.790, .75), (.811, 1.03), (.822, 1.12))], navy))
    e.only_on(craft.fin, tail)
    cap = .157 if e.k >= CLOSE else .21
    aft = _title(e, craft, "brussels-airlines", navy, _past_door(craft, .117), cap)
    if e.k >= CLOSE:
        rise = craft.crown - craft.keel
        e.mark("brussels-b", aft + .12 * rise, craft.WINDOWS[4] + .04 * rise, .20 * rise, {"ink": "scarlet"})

    if e.k >= CLOSE and hasattr(craft, "PLATE") and craft.TIP == 1.07:
        def winglet():                   # a small b, as on the fin
            rear, foot = craft.place(41.1), 1.10
            for x, y, r in ((263, 1055, 22), (243, 1020, 19), (226, 993, 15), (209, 966, 12), (196, 945, 9), (184, 929, 7),
                            (175, 912, 6), (327, 1055, 20), (362, 1036, 17), (355, 1008, 14), (328, 988, 11), (296, 976, 10)):
                e.shape([(rear + (245 - x - r * math.cos(a * math.pi / 8)) * .0072,
                          foot + (1085 - y - .8 * r * math.sin(a * math.pi / 8)) * .0072) for a in range(16)],
                        "scarlet", fixed=True)
        e.late = winglet
    return "white"


MAROC_FIN = ((1367, 42), (1697, 893), (2135, 627))
MAROC_ARC = (                             # the crescent: around the outside, then back along the inside
    ((1932, 530), (1905, 460), (1850, 380), (1790, 310), (1720, 262), (1650, 243), (1590, 260), (1555, 305), (1541, 370),
     (1548, 450), (1575, 545), (1620, 640), (1680, 715), (1740, 765), (1785, 785)),
    ((1785, 785), (1740, 735), (1690, 665), (1630, 580), (1592, 490), (1577, 410), (1585, 345), (1612, 312), (1655, 305),
     (1720, 322), (1790, 385), (1850, 465), (1890, 535), (1908, 600)))
MAROC_STAR = ((1940, 515), (2070, 612), (2022, 765), (1862, 760), (1813, 610))


def _star(tips):
    """A five-pointed star's outline, from its tips."""
    out = []
    for n in range(5):
        (ax, ay), (bx, by) = tips[n], tips[(n + 2) % 5]
        (cx, cy), (dx, dy) = tips[(n + 1) % 5], tips[(n + 4) % 5]
        t = ((cx - ax) * (dy - cy) - (cy - ay) * (dx - cx)) / ((bx - ax) * (dy - cy) - (by - ay) * (dx - cx))
        out += [tips[n], (ax + t * (bx - ax), ay + t * (by - ay))]
    return out


def royal_air_maroc(e, craft):
    place = _pinned(craft, MAROC_FIN)

    def tail():
        e.shape(craft.fin, "white")
        e.shape(place(curve([(1600, 650), (1640, 712), (1690, 770), (1750, 818), (1810, 846), (1880, 860), (1960, 868), (2080, 885)], 4)
                      + [(2080, 1100), (1600, 1100)]), "flag red", fixed=True)
        e.shape(place([p for run in MAROC_ARC for p in curve(run, 4)]), "flag red", fixed=True)
        ring = _star(MAROC_STAR)
        e.shape(place(ring), "forest", fixed=True)
        if e.k >= CLOSE:                 # open inside, as if woven from five ribbons
            for n in range(5):
                arm = ring[2 * n], ring[2 * n + 1], ring[2 * n - 1]
                x, y = (sum(p[i] for p in arm) / 3 for i in (0, 1))
                e.shape(place([(x + .36 * (a - x), y + .36 * (b - y)) for a, b in arm]), "white", fixed=True)
            x, y = (sum(p[i] for p in ring[1::2]) / 5 for i in (0, 1))
            e.shape(place([(x + .66 * (a - x), y + .66 * (b - y)) for a, b in ring[1::2]]), "white", fixed=True)

    def body():                          # three ribbons, rising forward from the belly to the roof
        for color, upper, lower in (
                ("flag red", ((1.1, 1.3), (.51, 1.3)),
                 ((.505, 1.04), (.545, .94), (.592, .80), (.633, .65), (.69, .52), (.772, .42), (.86, .43), (.955, .51), (1.1, .70))),
                ("forest", ((.832, .29), (.70, .375), (.635, .50), (.59, .70), (.535, .87), (.465, .98), (.43, 1.06)),
                 ((.40, 1.06), (.455, .90), (.52, .68), (.57, .47), (.62, .27), (.672, .10), (.70, .06), (.772, .14), (.832, .29))),
                ("atlas lime", ((.43, 1.06), (.465, .935), (.525, .70), (.575, .485), (.622, .29), (.672, .11), (.70, .06)),
                 ((.69, .03), (.60, .24), (.555, .39), (.51, .57), (.455, .80), (.405, .96), (.375, 1.06)))):
            e.shape((_along(craft, upper) if color == "flag red" else _curved(craft, *upper)) + _curved(craft, *lower),
                    color, fixed=True)
    e.only_on(craft.body, body)
    e.only_on(craft.fin, tail)
    rise, front = craft.crown - craft.keel, _past_door(craft, .141)
    _title(e, craft, "royal-air-maroc", "flag red", front, .183 if e.k >= CLOSE else .22)
    if e.k >= CLOSE:
        e.mark("royal-air-maroc-arabic", front * craft.length, craft.keel + .385 * rise, .078 * rise, {"ink": "flag red"},
               script=True)
    return "white"


JORDAN_FIN = ((25, 43), (265, 575), (553, 374))
JORDAN_NEW_FIN = ((940, 50), (1148, 855), (1415, 578))


def _crown(e, place, left, base, wide, high):
    for _, loops in MARKS["jordan-crown"]["parts"]:
        e.loops([place([(left + wide * x / MARKS["jordan-crown"]["wide"], base - high * y) for x, y in loop])
                 for loop in loops], "sand" if e.k >= CLOSE else "gold")


def royal_jordanian(e, craft):
    """The 787-8s still wear gray with stripes; the 787-9s came in the new green."""
    new = craft.length > 60
    gold, rise = "sand" if e.k >= CLOSE else "gold", craft.crown - craft.keel
    place = _pinned(craft, JORDAN_NEW_FIN if new else JORDAN_FIN)
    dark = "petra green" if new else "petra gray"

    def old_body():
        e.shape(craft.body, "white")
        e.shape(_curved(craft, (-.02, .43), (.03, .41), (.09, .36), (.16, .33)) + _along(craft, ((1.1, .33), (1.1, 1.3), (-.1, 1.3))),
                dark, fixed=True)
        _stripe(((-.02, .40), (1.1, .40)), .045, gold)
        _stripe(((.03, .475), (1.1, .475)), .018, "flag red")

    def new_body():
        e.shape(craft.body, dark)
        edge = ((.085, -.08), (.12, .05), (.19, .15), (.29, .21), (.42, .235))
        e.shape(_curved(craft, *edge) + _along(craft, ((1.1, .235), (1.1, -.5))), "flag red", fixed=True)
        e.shape(_curved(craft, (.17, -.08), (.20, .05), (.255, .14), (.34, .20), (.45, .235))
                + _along(craft, ((1.1, .235), (1.1, -.5))), "white", fixed=True)
        e.line(_curved(craft, *edge) + _along(craft, ((1.1, .235),)), gold, max(1.4, .028 * rise * e.k), fixed=True)

    def _stripe(points, thick, color):
        e.line(_along(craft, points), color, max(1.2, thick * rise * e.k), fixed=True)

    def old_tail():
        e.shape(craft.fin, dark)
        for n in range(14):              # dark feathers, longer toward the root
            x, y = 57 + 14.9 * n, 98 + 35 * n
            tip = (145, 190, 228, 262, 298, 332, 365, 400, 440, 476, 512, 547, 580, 600)[n]
            e.shape(place([(x - 40, y - 1), (x, y), (tip, 113 + 31.7 * n), (x + 11, y + 26), (x - 40, y + 26)]), "petra black", fixed=True)
        e.shape(place([(-40, 52), (25, 50), (85, 58), (140, 72), (200, 103), (290, 162), (365, 208), (420, 200), (230, -40), (-40, -40)]),
                "flag red", fixed=True)
        e.shape(place([(186, 46), (240, 92), (365, 205), (480, 320), (590, 430), (650, 478), (700, 496), (800, 520),
                       (1100, 300), (400, -60)]), "white", fixed=True)
        _crown(e, place, 250, 440, 178, 148)

    def new_tail():
        e.shape(craft.fin, "petra slate")
        fold = curve([(1070, 650), (1095, 668), (1180, 715), (1280, 760), (1390, 785), (1480, 797), (1545, 798)], 4)
        low = curve([(1085, 735), (1110, 745), (1200, 775), (1300, 792), (1420, 800), (1545, 800)], 4)
        e.shape(place(fold + [(1545, 1100), (1070, 1100)]), dark, fixed=True)
        for line in (fold, low):
            e.line(place(line), gold, max(1.3, .11 * e.k), fixed=True)
        e.shape(place([(985, 0), (988, 55), (1035, 74), (1072, 105), (1112, 150), (1200, 100), (1080, 0)]), "flag red", fixed=True)
        e.shape(place([(1080, 70), (1112, 138), (1230, 330), (1350, 520), (1450, 690), (1500, 760), (1560, 805), (1800, 800),
                       (1300, 100)]), "white", fixed=True)
        _crown(e, place, 1070, 468, 135, 170)

    e.only_on(craft.body, new_body if new else old_body)
    e.only_on(craft.fin, new_tail if new else old_tail)
    front = _past_door(craft, .165)
    cap = (.15 if new else .135) if e.k >= CLOSE else .185
    aft = _title(e, craft, "royal-jordanian", gold, front, cap)
    if e.k >= CLOSE:
        e.mark("royal-jordanian-arabic", aft + .25 * rise, craft.WINDOWS[4] + .05 * rise, .19 * rise, {"ink": gold}, script=True)

    def cowl(at):
        if new:
            e.shape(at(((.09, -.1), (.17, -.1), (.17, 1.1), (.09, 1.1))), "flag red", fixed=True)
        else:
            e.shape(at(((.10, 1.1), (.10, .62), (.30, .80), (.62, 1.1))), "flag red", fixed=True)
    _on_nacelles(e, craft, cowl)
    if new:
        _on_engines(e, craft, "jordan-crown", .30, {"ink": gold})
    return dark


SAUDIA_FIN = ((1735, 38), (1968, 655), (2312, 479))


def saudia(e, craft):
    place = _pinned(craft, SAUDIA_FIN)
    gold, navy, rise = "sand" if e.k >= CLOSE else "gold", "saudi navy", craft.crown - craft.keel
    e.shape(craft.body, "desert pale")
    line = (craft.WINDOWS[3] - craft.keel) / rise - .09          # one thin gold line under the windows
    e.only_on(craft.body, lambda: e.line(_along(craft, ((-.1, line), (1.1, line))), gold, max(1.2, .02 * rise * e.k), fixed=True))

    def tail():
        e.shape(craft.fin, navy)
        for _, loops in MARKS["saudi-emblem"]["parts"]:
            e.loops([place([(1921 + 268 * x, 566 - 268 * y) for x, y in loop]) for loop in loops], gold)
    e.only_on(craft.fin, tail)
    front, base = _past_door(craft, .156) * craft.length, craft.WINDOWS[4] + .10 * rise
    if e.k < CLOSE:                      # room for one of the two names
        _title(e, craft, "saudia", navy, front / craft.length, .22)
        return "desert pale"
    cap = .165 * rise
    aft = e.mark("saudia-arabic", front, base, cap, {"ink": navy}, script=True)
    e.mark("saudia", aft + .55 * cap, base, cap, {"ink": navy})
    flag, low = craft.place(craft.doors[0][0]) + craft.doors[0][1] + .35, base + .1 * cap
    if front - flag > 1.7 * cap:
        e.shape([(flag, low), (flag + 1.25 * cap, low), (flag + 1.25 * cap, low + .85 * cap), (flag, low + .85 * cap)],
                "forest", fixed=True)
    _on_engines(e, craft, "saudi-emblem", .36, {"ink": gold})
    return "desert pale"


def plain(tail_paint):
    """The right shape in made-up paint: white, with a tail in the airline's color."""
    def dress(e, craft):
        e.shape(craft.fin, tail_paint)
        return tail_paint
    return dress


# livery name: (painter, what a shape must have to wear it, fleet to export)
LIVERIES = {
    "american": (american, "BILLBOARD", "A319 A320 A321 A21N B738 B38M B788 B789 B772 B77W"),
    "american-eagle": (eagle, "SMALL", "E145 CRJ7 CRJ9 E170 E75L"),
    "delta": (delta, "DELTA", "A319 A320 A321 A20N A21N B738 B739 B712 BCS1 BCS3 B752 B753 B763 B764 A332 A333 A339 A359"),
    "delta-connection": (delta, "FIN_FRAME", "CRJ2 CRJ7 CRJ9 E170 E75L"),
    "united": (united, "BILLBOARD", "A319 A320 A21N B737 B738 B739 B38M B39M B788 B789 B78X B752 B753 B763 B764 B772 B77W"),
    "united-express": (united_express, "SMALL", "E145 CRJ2 CRJ7 E170 E75L"),
    "southwest": (southwest, "HEART", "B737 B738 B38M"),
    "frontier": (frontier, "BEAR", "A320 A321 A20N A21N"),
    "jetblue": (jetblue, "BILLBOARD", "A320 A321 A21N BCS3"),
    "allegiant": (allegiant, "BILLBOARD", "A319 A320 B38M"),
    "alaska": (alaska, "ALASKA", "B737 B738 B739 B38M B39M E75L"),
    "alaska-787": (alaska_787, "AURORA", "B789"),
    "ups": (ups, "FIN_FRAME", "B752 B763 A306 B744 B748"),
    "fedex": (fedex, "FIN_FRAME", "B752 B763 B772 MD11"),
    "private": (private, "PRIVATE", "C750"), "skyhawk": (skyhawk, "PRIVATE", "C172"),
    "skywagon": (skywagon, "PRIVATE", "C180"),
    "cirrus": (cirrus, "PRIVATE", "SR22"), "caravan": (caravan, "PRIVATE", "C208"),
    "cherokee": (cherokee, "PRIVATE", "P28A"), "bonanza": (bonanza, "PRIVATE", "BE35"),
    "bonanza-36": (bonanza_36, "PRIVATE", "BE36"),
    "king-air": (king_air, "PRIVATE", "B350"), "robinson": (robinson, "PRIVATE", "R44"), "bell": (bell, "PRIVATE", "B407"),
    "pilatus": (pilatus, "PRIVATE", "PC12"),
    "british-airways": (british, "BILLBOARD", "B772 B77W B788 B789 B78X A35K"),
    "qatar": (qatar, "BILLBOARD", "A359 A35K B77W B789"),
    "aer-lingus": (aer_lingus, "FIN_FRAME", "A21N A20N A320 A332 A333"),
    "lufthansa": (lufthansa, "FIN_FRAME", "A359 A333 B744 B748 B789 A320 A20N A21N"),
    "discover": (discover, "BILLBOARD", "A333 A332 A320"),
    "icelandair": (icelandair, "BILLBOARD", "B38M B39M B752 B763 A21N"),
    "air-canada": (air_canada, "FIN_FRAME", "A320 A321 BCS3 B38M B788 B789 B77W A333"),
    "air-canada-express": (air_canada_express, "FIN_FRAME", "CRJ9 E75L"),
    "aeromexico": (aeromexico, "FIN_FRAME", "B738 B38M B39M B788 B789"),
    "sun-country": (sun_country, "HEART", "B738 B739"),
    "breeze": (breeze, "FIN_FRAME", "BCS3"),
    "atlas": (atlas, "FIN_FRAME", "B763 B744 B748"),
    "jsx": (jsx, "SMALL", "E145"),
    "emirates": (emirates, "FIN_FRAME", "A388 B77W A359"),
    "air-china": (air_china, "FIN_FRAME", "B748 B77W A359 B789 A333"),
    "virgin-atlantic": (virgin, "FIN_FRAME", "A35K A339 B789 A333"),
    "air-france": (air_france, "FIN_FRAME", "A359 B77W B772 B789 A332"),
    "klm": (klm, "FIN_FRAME", "B77W B772 B78X B789 A333 A332"),
    "swiss": (swiss, "FIN_FRAME", "B77W A333 A359 A20N"),
    "turkish": (turkish, "FIN_FRAME", "B77W A359 B789 A333 A332 A21N"),
    "singapore": (singapore, "FIN_FRAME", "A359 B77W A388"),
    "ana": (ana, "FIN_FRAME", "B77W B789 B788 B78X"),
    "korean": (korean, "FIN_FRAME", "B789 B78X B77W B748 A388"),
    "air-new-zealand": (air_new_zealand, "FIN_FRAME", "B789 B77W"),
    "volaris": (volaris, "BILLBOARD", "A319 A320 A321 A20N A21N"),
    "hawaiian": (hawaiian, "FIN_FRAME", "A332 A21N B712"),
    "eva-air": (eva, "FIN_FRAME", "B77W B772 B789 B78X A333"),
    "china-airlines": (china_airlines, "FIN_FRAME", "B77W B772 A359 A333 A21N B744"),
    "japan-airlines": (japan_airlines, "FIN_FRAME", "B77W B789 B788 A35K B763 B738"),
    "cathay-pacific": (cathay, "FIN_FRAME", "A359 A35K B77W A333 B748"),
    "avianca": (avianca, "FIN_FRAME", "A319 A320 A20N B788"),
    "copa": (copa, "HEART", "B737 B738 B39M"),
    "philippine-airlines": (philippine, "FIN_FRAME", "B77W A35K A359 A333 A21N"),
    "starlux": (starlux, "FIN_FRAME", "A359 A35K A339 A21N"),
    "qantas": (qantas, "FIN_FRAME", "B789 A388 A333 A332"),
    "zipair": (zipair, "AURORA", "B788 B789"),
    "porter": (porter, "SMALL", "E295"),
    "sas": (sas, "FIN_FRAME", "A359 A333 A20N"),
    "ita-airways": (ita, "FIN_FRAME", "A339 A359 A332 A21N"),
    "el-al": (el_al, "AURORA", "B789 B788"),
    "westjet": (westjet, "HEART", "B38M B738 B737"),
    "vietnam-airlines": (vietnam, "FIN_FRAME", "A359 B789 B78X"),
    "china-eastern": (china_eastern, "FIN_FRAME", "B77W B772 A359 A333"),
    "china-southern": (china_southern, "FIN_FRAME", "B77W B772 B789 A359"),
    "french-bee": (french_bee, "FIN_FRAME", "A359 A35K"),
    "finnair": (finnair, "FIN_FRAME", "A359 A333 A319 A320 A321"),
    "kenya-airways": (kenya, "FIN_FRAME", "B788 B738"),
    "egyptair": (egyptair, "FIN_FRAME", "B789 A359 A333 A332 B77W B738 A20N A21N BCS3"),
    "ethiopian": (ethiopian, "FIN_FRAME", "B789 B788 A359 A35K B77W B772 B738 B38M"),
    "air-europa": (air_europa, "FIN_FRAME", "B789 B788 A333 A332 B738 B38M"),
    "la-compagnie": (la_compagnie, "BILLBOARD", "A21N"),
    "caribbean": (caribbean, "HEART", "B38M B738"),
    "latam": (latam, "FIN_FRAME", "B788 B789 B763 B77W A319 A320 A321 A20N A21N"),
    "etihad": (etihad, "FIN_FRAME", "A35K A388 B789 B78X B77W"),
    "air-india": (air_india, "FIN_FRAME", "A359 A35K B788 B789 B77W B772 A20N A21N A320"),
    "tap": (tap, "FIN_FRAME", "A21N A20N A339 A332 A321 A320 A319"),
    "air-premia": (premia, "AURORA", "B789"),
    "austrian": (austrian, "FIN_FRAME", "B789 B788 B772 B763 A320 A321 A20N"),
    "iberia": (iberia, "FIN_FRAME", "A359 A333 A332 A319 A320 A321 A20N A21N"),
    "fiji-airways": (fiji, "FIN_FRAME", "A359 A333 A332"),
    "brussels-airlines": (brussels, "FIN_FRAME", "A333"),
    "royal-air-maroc": (royal_air_maroc, "FIN_FRAME", "B788 B789"),
    "royal-jordanian": (royal_jordanian, "FIN_FRAME", "B788 B789"),
    "saudia": (saudia, "FIN_FRAME", "B77W B789 B78X"),
}
# Airlines whose 747-8s carry freight.
FREIGHT = ("ups", "atlas", "cathay-pacific")

AIRLINES = {"DAL": "delta", "AAL": "american", "UAL": "united", "SWA": "southwest",
            "FFT": "frontier", "JBU": "jetblue", "AAY": "allegiant", "ASA": "alaska",
            "UPS": "ups", "FDX": "fedex",
            "BAW": "british-airways", "QTR": "qatar", "EIN": "aer-lingus", "DLH": "lufthansa", "OCN": "discover",
            "ICE": "icelandair", "ACA": "air-canada", "JZA": "air-canada-express",
            "AMX": "aeromexico", "SCX": "sun-country", "MXY": "breeze", "GTI": "atlas",
            "JSX": "jsx",
            "UAE": "emirates", "CCA": "air-china", "VIR": "virgin-atlantic", "AFR": "air-france",
            "KLM": "klm", "SWR": "swiss", "THY": "turkish", "SIA": "singapore", "ANA": "ana",
            "KAL": "korean", "ANZ": "air-new-zealand", "HAL": "hawaiian",
            "VOI": "volaris", "EVA": "eva-air", "CAL": "china-airlines", "JAL": "japan-airlines",
            "CPA": "cathay-pacific", "AVA": "avianca", "CMP": "copa", "PAL": "philippine-airlines",
            "SJX": "starlux", "QFA": "qantas", "TZP": "zipair", "POE": "porter",
            "SAS": "sas", "ITY": "ita-airways", "ELY": "el-al", "WJA": "westjet", "HVN": "vietnam-airlines",
            "CES": "china-eastern", "CKK": "china-eastern", "CSN": "china-southern", "CSG": "china-southern",
            "FBU": "french-bee", "FJI": "fiji-airways",
            "FIN": "finnair", "KQA": "kenya-airways", "MSR": "egyptair", "ETH": "ethiopian", "AEA": "air-europa",
            "DJT": "la-compagnie", "BWA": "caribbean", "ETD": "etihad", "AIC": "air-india", "TAP": "tap", "APZ": "air-premia", "AUA": "austrian",
            "IBE": "iberia", "IBS": "iberia",
            "BEL": "brussels-airlines", "RAM": "royal-air-maroc", "RJA": "royal-jordanian", "SVA": "saudia",
            # LATAM's Chile, Brazil, Peru, Ecuador, Colombia and Paraguay arms
            "LAN": "latam", "TAM": "latam", "LPE": "latam", "LNE": "latam", "ARE": "latam", "LAP": "latam",
            # regionals that fly for one airline only
            "PDT": "american-eagle", "ENY": "american-eagle", "JIA": "american-eagle",
            "EDV": "delta-connection", "GJS": "united-express", "UCA": "united-express",
            "QXE": "alaska"}
# Republic, SkyWest and others fly for several; the ticket says which.
SOLD_BY = {"AA": "american-eagle", "DL": "delta-connection", "UA": "united-express", "AS": "alaska"}
# Hawaiian flies under Alaska's callsign. Alaska has none of these types itself.
FLOWN_AS = {"ASA": {"A21N": "hawaiian", "A332": "hawaiian", "B712": "hawaiian"}}
BRANDS = {"alaska": "Alaska Airlines", "hawaiian": "Hawaiian Airlines",
          "american-eagle": "American Eagle", "delta-connection": "Delta Connection",
          "united-express": "United Express",
          "air-canada-express": "Air Canada Express"}


def brand_for(callsign, sold_by="", kind=""):
    """Livery name for a flight, or "". `kind` is the aircraft type."""
    known = FLOWN_AS.get(callsign[:3], {}).get(kind) or AIRLINES.get(callsign[:3], "")
    if known or callsign[:3] not in ("RPA", "SKW", "ASH"):
        return known
    return SOLD_BY.get(sold_by, "")


def sold_as(callsign, sold_by=""):
    """The airline code on the ticket when a regional flies it, or ""."""
    codes = {name: code for code, name in SOLD_BY.items()}
    codes["air-canada-express"] = "AC"
    return codes.get(brand_for(callsign, sold_by), "")


def livery_for(callsign, craft, sold_by="", kind=""):
    if hasattr(craft, "PRIVATE"):
        return craft.PRIVATE
    name = brand_for(callsign, sold_by, kind)
    if name == "delta-connection" and not (hasattr(craft, "DELTA") or hasattr(craft, "TINY")):
        return ""
    if name == "alaska" and hasattr(craft, "AURORA"):
        name = "alaska-787"
    return name if name in LIVERIES and hasattr(craft, LIVERIES[name][1]) else ""
