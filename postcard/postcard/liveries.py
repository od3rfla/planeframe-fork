"""Airline paint, written once and fitted to every shape that airline flies.

Airline names and logos belong to their owners. They appear here only to
depict the real aircraft, for personal use.
"""
from .drawing import (BILLBOARD, BLACK, BLUE, RED, SMALL, WIDGET, lettering, pixel_lettering,
                      widget)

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
    e.only_on(craft.body, belly)

    def tail():
        e.shape(craft.fin, "navy")
        for color, points in DELTA_TAIL:
            e.shape(_fit(craft.FIN_FRAME, points, DELTA_FIN), color)
    e.only_on(craft.fin, tail)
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
            base = base + (tall - 13 / e.k) / 2
            aft = pixel_lettering(e, "American", front, base, BLUE, BILLBOARD, 2)
            e.hidden.append((front - 2.6, aft + .5))    # windows would muddle the letters
        else:
            lettering(e, "American", front, base, tall, .27, "slate", .245 * e.k)
        _flight_symbol(e, s, y, 1.75)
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


# -- everyone else, for now ----------------------------------------------------
def plain(tail_paint):
    """The right shape in made-up paint: white, with a tail in the airline's color."""
    def dress(e, craft):
        e.shape(craft.fin, tail_paint)
        return tail_paint
    return dress


# livery name: (painter, what a shape must have to wear it)
LIVERIES = {"delta": (delta, "DELTA"), "american": (american, "BILLBOARD"),
            "american-eagle": (eagle, "SMALL")}

# Callsign prefix to livery. Regionals that fly for several airlines, such as
# Republic and SkyWest, are left out until their flight numbers are mapped.
AIRLINES = {"DAL": "delta", "AAL": "american", "PDT": "american-eagle",
            "ENY": "american-eagle", "JIA": "american-eagle"}


def livery_for(callsign, craft):
    name = AIRLINES.get(callsign[:3])
    if name and hasattr(craft, LIVERIES[name][1]):
        return name
    return ""
