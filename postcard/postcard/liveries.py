"""Airline paint, written once and fitted to every shape that airline flies.

Airline names and logos belong to their owners. They appear here only to
depict the real aircraft, for personal use.
"""
from .drawing import (BILLBOARD, BLACK, BLUE, CAPITALS, GREEN, RED, SMALL, TINY, WHITE, WIDGET,
                      curve, lettering, pixel_lettering, widget)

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
        return "navy"
    front, base = craft.DELTA
    if e.k < CLOSE:
        aft = pixel_lettering(e, "DELTA", front, base, BLUE)
        e.stamp(WIDGET, aft + 11 / e.k, base, {"#": RED})
    else:
        aft = lettering(e, "DELTA", front + .1, base - .06, .66, .20, "blue", .13 * e.k)
        widget(e, aft + 1.12, base - .12, .84)
    return "navy"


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
        e.hidden.append((front - 1.0, aft + .4))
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
# Every Frontier tail is a different animal photo. This stands in for all of
# them: an original fox, looking out from a green tail.
FOX = (("red", ((-.50, .62), (-.42, -.02), (0, -.62), (.42, -.02), (.50, .62), (.20, .30), (-.20, .30))),
       ("white", ((-.40, -.02), (-.13, -.02), (0, -.40), (.13, -.02), (.40, -.02), (0, -.62))),
       ("dark", ((-.10, -.46), (.10, -.46), (0, -.62))),
       ("dark", ((-.27, .14), (-.12, .06), (-.24, .02))), ("dark", ((.27, .14), (.12, .06), (.24, .02))),
       ("dark", ((-.46, .54), (-.40, .24), (-.28, .32))), ("dark", ((.46, .54), (.40, .24), (.28, .32))))


def frontier(e, craft):
    s, y, size = craft.ANIMAL

    def tail():
        e.shape(craft.fin, "green")
        for color, points in FOX:
            e.shape([(s + a * size, y + b * size) for a, b in points], color)
    e.only_on(craft.fin, tail)
    front, base, tall, _ = craft.BILLBOARD
    if e.k < CLOSE:
        base += (tall - 11 / e.k) / 2
        aft = pixel_lettering(e, "FRONTIER", front - 1.6, base, GREEN, CAPITALS, 1)
        e.hidden.append((front - 2.0, aft + .4))
    else:
        lettering(e, "FRONTIER", front - 1.6, base + .1, tall * .85, .26, "forest", .24 * e.k)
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
    "delta": (delta, "DELTA", "A319 A320 A321 A20N A21N B738 B739 B712"),
    "delta-connection": (delta, "FIN_FRAME", "CRJ7 CRJ9 E170 E75L"),
    "united": (united, "BILLBOARD", "A319 A320 A21N B737 B738 B739 B38M B39M B788 B789"),
    "united-express": (united_express, "SMALL", "E145 CRJ7 E170 E75L"),
    "southwest": (southwest, "HEART", "B737 B738 B38M"),
    "frontier": (frontier, "ANIMAL", "A320 A321 A20N A21N"),
}

AIRLINES = {"DAL": "delta", "AAL": "american", "UAL": "united", "SWA": "southwest",
            "FFT": "frontier",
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
    name = brand_for(callsign, sold_by)
    if name == "delta-connection" and not (hasattr(craft, "DELTA") or hasattr(craft, "TINY")):
        return ""
    return name if name and hasattr(craft, LIVERIES[name][1]) else ""
