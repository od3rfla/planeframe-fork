"""Draws a travel-poster postcard in the six inks the panel has.

Everything is original geometry; no one's artwork or photos are copied. The
types in shapes.py are true to scale, with real liveries; the rest are
simpler stand-ins until they get the same treatment.
Shapes are painted straight in palette colors, so nothing is blurred by a
later conversion; blends are made from dot patterns, like old print.
"""
import math
import os
import random
import re
import time
from collections import namedtuple

from PIL import Image, ImageDraw, ImageFont

from . import aircraft
from .cities import with_code

PANEL = (400, 600)                       # the e-ink panel, held upright

# Palette positions are the panel's own color codes. 4 does not exist.
BLACK, WHITE, YELLOW, RED, BLUE, GREEN = 0, 1, 2, 3, 5, 6
CODES = (BLACK, WHITE, YELLOW, RED, BLUE, GREEN)
# Roughly how the inks look in daylight, for previews on a normal screen.
INK = {BLACK: (28, 27, 30), WHITE: (236, 233, 222), YELLOW: (226, 190, 38),
       RED: (170, 42, 36), BLUE: (42, 78, 142), GREEN: (58, 112, 74)}

FONTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")
TITLE = "BebasNeue-Regular.ttf"
TEXT = "BarlowCondensed-SemiBold.ttf"

# Where everything goes. `art` is the picture; words go below it as
# (middle height, largest size, smallest size). In the wide layout the last
# three stack up on the right, so theirs start with a line height instead.
Layout = namedtuple("Layout", "width height art sun_x sun_y sun_r moon_x moon_y moon_r stars clouds "
                              "hills far_hills plane headline line facts stamp")
PORTRAIT = Layout(
    400, 600, (14, 14, 386, 432), (150, 270), (225, 265), 62, (90, 310), 92, 40, 300,
    (((70, 130), (95, 125), 96), ((300, 340), (128, 146), 70)),
    ((372, 26), (404, 16)), ((356, 26), (384, 20), (410, 14)), (200, 226, 352),
    (482, 92, 30), (532, 21, 12), (556, 19, 12), (582, 15, 10))
LANDSCAPE = Layout(
    600, 400, (14, 14, 586, 272), (210, 390), (138, 160), 60, (250, 430), 58, 28, 190,
    (((205, 265), (48, 60), 84), ((455, 525), (56, 72), 66)),
    ((232, 20), (254, 11)), ((222, 20), (240, 14), (257, 9)), (300, 150, 470),
    (337, 100, 30), (28, 24, 12), (23, 20, 12), (24, 15, 10))
LAYOUTS = {"portrait": PORTRAIT, "landscape": LANDSCAPE}

# sky top, sky bottom, sun, far hills, near hills
THEMES = {
    "dawn": (BLUE, YELLOW, WHITE, BLUE, BLACK),
    "day": (BLUE, WHITE, YELLOW, GREEN, BLUE),
    "sunset": (RED, YELLOW, WHITE, RED, BLACK),
    "night": (BLACK, BLUE, WHITE, BLUE, BLACK),
}

BAYER = (0, 32, 8, 40, 2, 34, 10, 42, 48, 16, 56, 24, 50, 18, 58, 26,
         12, 44, 4, 36, 14, 46, 6, 38, 60, 28, 52, 20, 62, 30, 54, 22,
         3, 35, 11, 43, 1, 33, 9, 41, 51, 19, 59, 27, 49, 17, 57, 25,
         15, 47, 7, 39, 13, 45, 5, 37, 63, 31, 55, 23, 61, 29, 53, 21)

CATCH = "Today's best catch"           # for a plane that has already gone

FOUR_ENGINES = re.compile(r"A34|A38|B74|B70|A124|IL76|IL96|C17|B52")
HELICOPTER = re.compile(r"EC\d|H1[2-7]\d|A109|A139|A169|A189|B06|B407|B412|B429|"
                        r"R22|R44|R66|S76|S92|AS\d|UH|H60|H47|H64|MI\d|EH10|NH90")
PROP_TWIN = re.compile(r"AT[4-7]|DH8|SF34|SB20|JS|E120|D328|F50|C130|C30J|A400|"
                       r"BE20|B190|B350|BE9|DHC6|AN\d|P3$|CN35|C295")
LIGHT = re.compile(r"C1[5-9]\d|C20\d|C208|P28|PA\d|SR2|DA\d|BE3|BE5|M20|RV\d|"
                   r"PC12|S22T|TBM|DR4|GLID|C42")
REAR_ENGINES = re.compile(r"CRJ|E13|E14|E45|MD8|MD9|B71|F70|F100|GL[F5-7]|GLEX|"
                          r"CL\d|C25|C5\d|C6\d|C7\d|F2TH|F900|FA\d|LJ|H25|E55|E50|BE40|PC24|HDJT")
WIDE = re.compile(r"A3[0-9][0-9]?$|B7[4678]|A33|A34|A35|A38|MD11|DC10|C17|IL96")
NARROW_AIRBUS = re.compile(r"A(318|319|320|321|19N|20N|21N)")


def kind_of(code, category=""):
    code = code or ""
    if category.startswith("heli") or HELICOPTER.match(code):
        return "helicopter"
    if LIGHT.match(code):
        return "light"
    if category == "turboprop" or PROP_TWIN.match(code):
        return "prop"
    if FOUR_ENGINES.match(code):
        return "quad"
    if REAR_ENGINES.match(code):
        return "rear"
    if category == "wide" or (WIDE.match(code) and not NARROW_AIRBUS.match(code)):
        return "wide"
    return "narrow"


def nearest_ink(hex_color):
    """Map an airline color to an ink that shows up on a white fuselage."""
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    pure = {RED: (200, 30, 40), BLUE: (30, 70, 150), GREEN: (30, 130, 70),
            YELLOW: (250, 200, 30), BLACK: (15, 15, 20)}
    return min(pure, key=lambda k: sum((x - y) ** 2 for x, y in zip(pure[k], (r, g, b))))


def font(name, size):
    return ImageFont.truetype(os.path.join(FONTS, name), size)


def fit(draw, text, name, size, room, smallest=12):
    """Largest font that keeps text inside `room` pixels, trimming if needed."""
    while size > smallest and draw.textlength(text, font=font(name, size)) > room:
        size -= 1
    chosen = font(name, size)
    while text and draw.textlength(text, font=chosen) > room:
        text = text[:-1].rstrip()
    return text, chosen


def new_canvas(size=PANEL):
    img = Image.new("P", size, WHITE)
    table = []
    for i in range(256):
        table += INK.get(i, INK[WHITE])
    img.putpalette(table)
    return img


def _sky(img, theme, sun, rays, layout):
    top, bottom = THEMES[theme][:2]
    x0, y0, x1, y1 = layout.art
    px = img.load()
    height = y1 - y0
    for y in range(y0, y1):
        base = (y - y0) / height * 64
        dy = y - sun[1]
        row = (y & 7) * 8
        for x in range(x0, x1):
            level = base
            if rays and int((math.atan2(dy, x - sun[0]) + math.pi) * rays) & 1:
                level += 14
            px[x, y] = bottom if level > BAYER[row + (x & 7)] + 0.5 else top


def _hills(draw, rng, color, base, swing, layout):
    x0, _, x1, y1 = layout.art
    a, b, c = (rng.uniform(0, 6.3) for _ in range(3))
    points = [(x0, y1)]
    for x in range(x0, x1 + 1, 3):
        t = x / 400
        points.append((x, base - swing * (0.55 * math.sin(3.1 * t + a)
                                          + 0.3 * math.sin(7.3 * t + b)
                                          + 0.15 * math.sin(17 * t + c))))
    points.append((x1, y1))
    draw.polygon(points, fill=color)


def _cloud(draw, x, y, size, color):
    for dx, dy, w in ((0, 0, 1.0), (0.22, -0.13, 0.55), (-0.18, 0.12, 0.8)):
        half, thick = size * w / 2, size * 0.07
        cx, cy = x + dx * size, y + dy * size
        draw.rounded_rectangle((cx - half, cy - thick, cx + half, cy + thick),
                               radius=thick, fill=color)


def _crescent(draw, center, r, color):
    outer, inner = [], []
    for i in range(31):                 # outer edge, then a flatter one back
        t = math.radians(70 + i * 220 / 30)
        outer.append((center[0] + r * math.cos(t), center[1] - r * math.sin(t)))
    (ax, ay), (bx, by) = outer[0], outer[-1]
    for i in range(1, 30):
        t = i / 30
        bow = math.sin(math.pi * t) * r * 0.72
        long = math.hypot(ax - bx, ay - by)
        inner.append((bx + (ax - bx) * t + (ay - by) / long * bow,
                      by + (ay - by) * t - (ax - bx) / long * bow))
    draw.polygon(outer + inner, fill=color)


class Pen:
    """Draws in aircraft units (length 1, nose at the right, y up), turned
    to the climb angle and placed on the page."""

    def __init__(self, draw, center, length, angle, thick=1):
        self.d, self.c, self.n, self.thick = draw, center, length, thick
        self.cos, self.sin = math.cos(angle), math.sin(angle)

    def at(self, x, y):
        x, y = (x - 0.5) * self.n, y * self.n
        return (self.c[0] + x * self.cos - y * self.sin,
                self.c[1] - x * self.sin - y * self.cos)

    def shape(self, points, fill, outline=BLACK, width=2):
        spots = [self.at(*p) for p in points]
        self.d.polygon(spots, fill=fill)
        if outline is not None:
            self.d.line(spots + spots[:2], fill=outline, width=round(width * self.thick),
                        joint="curve")

    def line(self, points, fill, width):
        self.d.line([self.at(*p) for p in points], fill=fill, width=round(width * self.thick),
                    joint="curve")

    def capsule(self, x, y, long, r, fill, outline=BLACK):
        pts = []
        for i in range(24):
            t = i / 24 * 2 * math.pi
            pts.append((x + math.copysign(abs(math.cos(t)) ** 0.5, math.cos(t)) * long / 2,
                        y + math.sin(t) * r))
        self.shape(pts, fill, outline)


def _body(r, nose=0.13, tail=0.30, droop=0.0):
    top = [(0.0, r * 0.95), (tail, r)]
    front = []
    for i in range(13):
        t = i / 12 * math.pi
        front.append((1 - nose + nose * math.sin(t), r * math.cos(t) - droop * math.sin(t)))
    return top + front + [(tail, -r), (0.10, -r * 0.15), (0.0, r * 0.45)]


def _airliner(pen, kind, accent):
    r = {"wide": 0.056, "quad": 0.056, "narrow": 0.050, "rear": 0.044,
         "prop": 0.052}[kind]
    prop, rear = kind == "prop", kind == "rear"
    # far wing and far tail, behind the body
    if prop:
        pen.shape([(0.60, r * .9), (0.55, r + .10), (0.50, r + .10), (0.49, r * .9)], WHITE)
    else:
        pen.shape([(0.62, r * .5), (0.44, r + .12), (0.40, r + .12), (0.46, r * .5)], WHITE)
    fin = 0.19 if not prop else 0.17
    pen.shape([(0.20, r * .9), (0.075, r + fin), (0.005, r + fin), (0.035, r * .9)], accent)
    if rear or prop:                                    # T-tail
        pen.shape([(0.10, r + fin), (0.02, r + fin - .012), (-0.06, r + fin + .004),
                   (-0.01, r + fin + .014)], WHITE)
    body = _body(r)
    pen.shape(body, WHITE)
    # belly color and cheat line
    pen.shape([(0.24, -r * .28), (0.965, -r * .28), (0.93, -r * .72), (0.87, -r * .97),
               (0.30, -r * .97), (0.16, -r * .5)], accent, outline=None)
    pen.shape(body, None)
    # cockpit and windows
    pen.shape([(0.925, r * .62), (0.962, r * .22), (0.918, r * .20), (0.905, r * .62)],
              BLACK, outline=None)
    spots = 24 if not prop else 15
    for i in range(spots):
        x = 0.21 + i * (0.65 / spots)
        a, b = pen.at(x, r * .22), pen.at(x + 0.010, r * .22)
        pen.d.line((a, b), fill=BLACK, width=round(3 * pen.thick))
    if kind == "quad":                                  # upper deck
        for i in range(6):
            x = 0.70 + i * 0.028
            pen.d.line((pen.at(x, r * .62), pen.at(x + .009, r * .62)), fill=BLACK,
                       width=round(2 * pen.thick))
    if not (rear or prop):
        pen.shape([(0.145, r * .55), (0.03, r * .12), (-0.045, r * .12), (0.04, r * .62)], WHITE)
    if rear:
        pen.capsule(0.215, r * .55, 0.15, 0.026, accent)
    # near wing, swept down towards us, with its engines
    if prop:
        pen.shape([(0.60, r * .95), (0.565, -.16), (0.50, -.16), (0.475, r * .95)], WHITE)
        pen.capsule(0.575, -.045, 0.17, 0.026, accent)
        pen.line([(0.668, .055), (0.668, -.145)], BLACK, 4)
    else:
        if kind == "quad":
            pen.capsule(0.475, -.165, 0.085, 0.024, accent)
        if not rear:
            pen.capsule(0.575 if kind != "quad" else 0.60, -.098,
                        0.115 if kind != "quad" else 0.095, 0.030, accent)
        pen.shape([(0.64, -r * .45), (0.345, -.235), (0.285, -.245), (0.30, -.215),
                   (0.405, -r * .75)], WHITE)
        pen.line([(0.60, -r * .75), (0.36, -.215)], accent, 2)


def _light(pen, accent):
    r = 0.062
    pen.shape([(0.19, r * .8), (0.05, .20), (-0.01, .20), (0.03, r * .5)], accent)
    pen.line([(0.62, -r), (0.55, -.15)], BLACK, 4)       # gear
    pen.line([(0.88, -r * .7), (0.89, -.15)], BLACK, 4)
    for x in (0.55, 0.89):
        pen.capsule(x, -.155, 0.06, 0.028, BLACK)
    body = [(0.0, r * .7), (0.40, r * .9), (0.50, .135), (0.68, .135), (0.76, r * .8),
            (0.95, r * .55), (0.985, 0), (0.95, -r * .75), (0.70, -r), (0.45, -r), (0.0, r * .15)]
    pen.shape(body, WHITE)
    pen.shape([(0.05, r * .30), (0.97, -r * .05), (0.95, -r * .55), (0.70, -r * .5)],
              accent, outline=None)
    pen.shape(body, None)
    pen.shape([(0.52, .118), (0.59, .118), (0.59, r * .85), (0.45, r * .85)], BLACK, None)
    pen.shape([(0.61, .118), (0.67, .118), (0.73, r * .85), (0.61, r * .85)], BLACK, None)
    pen.shape([(0.13, r * .6), (0.02, r * .25), (-0.06, r * .3), (0.03, r * .75)], WHITE)
    pen.shape([(0.74, .150), (0.70, .185), (0.40, .185), (0.36, .150)], WHITE)
    pen.line([(0.67, .14), (0.60, -r * .6)], BLACK, 3)
    pen.line([(0.99, .15), (0.99, -.15)], BLACK, 4)


def _helicopter(pen, accent):
    pen.shape([(0.05, .05), (0.02, .17), (-0.05, .17), (-0.03, .0)], accent)
    pen.shape([(0.0, .055), (0.50, .10), (0.50, .0), (0.0, .025)], WHITE)
    pen.line([(0.52, -.17), (0.92, -.17), (0.96, -.145)], BLACK, 4)
    for x in (0.60, 0.80):
        pen.line([(x, -.09), (x, -.17)], BLACK, 4)
    body = [(0.42, .10), (0.55, .135), (0.76, .135), (0.88, .09), (0.965, .0),
            (0.95, -.06), (0.85, -.10), (0.55, -.10), (0.45, -.04)]
    pen.shape(body, WHITE)
    pen.shape([(0.43, .0), (0.955, -.02), (0.94, -.06), (0.85, -.10), (0.55, -.10),
               (0.46, -.05)], accent, None)
    pen.shape(body, None)
    pen.shape([(0.79, .115), (0.88, .075), (0.945, .0), (0.79, .0)], BLACK, None)
    pen.shape([(0.66, .10), (0.76, .10), (0.76, .015), (0.66, .015)], BLACK, None)
    pen.shape([(0.54, .135), (0.74, .135), (0.70, .185), (0.58, .185)], accent)
    pen.line([(0.64, .18), (0.64, .235)], BLACK, 5)
    pen.line([(0.10, .235), (1.18, .235)], BLACK, 4)
    pen.line([(-0.02, .19), (-0.02, .01)], BLACK, 3)


def stand_in(d, kind, accent, layout=PORTRAIT, scale=1):
    """A simpler aircraft, for types with no true-to-scale shape yet."""
    size = {"wide": 340, "quad": 344, "narrow": 312, "rear": 296, "prop": 286}.get(kind, 232)
    tilt = math.radians({"helicopter": -4, "light": 8}.get(kind, 14))
    x, y, wide = layout.plane
    pen = Pen(d, ((x + 4) * scale, y * scale), size * wide / 352 * scale, tilt, scale)
    if kind == "light":
        _light(pen, accent)
    elif kind == "helicopter":
        _helicopter(pen, accent)
    else:
        _airliner(pen, kind, accent)


def theme_for(hour):
    if 5 <= hour < 8:
        return "dawn"
    if 8 <= hour < 17:
        return "day"
    return "sunset" if 17 <= hour < 20 else "night"


def _accent(details, theme, rng):
    for color in details.get("colors", []):
        ink = nearest_ink(color)
        if not (ink == BLACK and theme == "night"):
            return ink
    return rng.choice([RED, BLUE, GREEN] if theme != "sunset" else [BLUE, GREEN, RED])


# One pixel up for every eight along gives the fuselage clean, even steps.
CLIMB = math.degrees(math.atan(1 / 8))


def plane_width(shape, layout):
    """How many pixels long to draw a true-to-scale aircraft."""
    craft = aircraft.SHAPES[shape]
    # past this size small lettering loses its crisp pixel version
    wide = max(352, min(layout.plane[2], int(craft.length * (aircraft.CLOSE - .1))))
    return round(wide * craft.SIZE)


def draw_poster(plane, details, place="Home", theme="auto", layout=PORTRAIT):
    """Return an image using only the six panel colors."""
    hour = plane.get("hour")
    if hour is None:
        hour = time.localtime(plane.get("closest_at", time.time())).tm_hour
    if theme == "auto":
        theme = theme_for(hour)
    rng = random.Random("%s|%s|%s" % (plane["hex"], plane["callsign"],
                                      plane.get("closest_at", 0)))
    sun_ink, far, near = THEMES[theme][2:]
    x0, y0, x1, y1 = layout.art

    img = new_canvas((layout.width, layout.height))
    d = ImageDraw.Draw(img)
    d.fontmode = "1"                    # crisp text, no gray edges

    sun_r = layout.sun_r if theme != "night" else layout.moon_r
    sun = (rng.randint(*layout.sun_x), rng.randint(*layout.sun_y))
    if theme == "night":
        sun = (rng.choice(layout.moon_x), layout.moon_y)
    _sky(img, theme, sun, 0 if theme == "night" else 5.4, layout)
    if theme == "night":
        for _ in range(70):
            x, y = rng.randint(x0 + 4, x1 - 5), rng.randint(y0 + 4, layout.stars)
            size = rng.choice((0, 0, 1))
            d.rectangle((x, y, x + size, y + size), fill=rng.choice((WHITE, WHITE, YELLOW)))
    if theme == "night":
        _crescent(d, sun, sun_r, sun_ink)
    else:
        d.ellipse((sun[0] - sun_r, sun[1] - sun_r, sun[0] + sun_r, sun[1] + sun_r),
                  fill=sun_ink)
        for across, down, size in layout.clouds:
            _cloud(d, rng.randint(*across), rng.randint(*down), size, WHITE)
    for color, (base, swing) in zip((far, near), layout.hills):
        _hills(d, rng, color, base, swing, layout)

    kind = kind_of(plane["type"], details.get("category", ""))
    accent = _accent(details, theme, rng)
    shape = aircraft.shape_for(plane["type"])
    if shape:
        kind = "true to scale"
        paint = {RED: "red", BLUE: "blue", GREEN: "green", YELLOW: "yellow",
                 BLACK: "dark"}[accent]
        x, y, _ = layout.plane
        art, mask = aircraft.draw(
            shape, aircraft.livery_for(
                plane["callsign"], aircraft.SHAPES[shape], details.get("sold_by", ""), shape),
            plane_width(shape, layout), CLIMB, paint, WHITE if theme == "night" else BLACK)
        img.paste(art, (x - art.width // 2 - art.width % 2, y - art.height // 2), mask)
    if kind != "true to scale":
        stand_in(d, kind, accent, layout)

    # Paint over anything that strayed past the picture, then frame it.
    for box in ((0, 0, layout.width, y0 - 1), (0, y1, layout.width, layout.height),
                (0, 0, x0 - 1, layout.height), (x1, 0, layout.width, layout.height)):
        d.rectangle(box, fill=WHITE)
    d.rectangle((x0, y0, x1 - 1, y1 - 1), outline=BLACK, width=2)

    label, f = fit(d, tag(plane, place), TITLE, 22, 330)
    wide = d.textlength(label, font=f)
    catch = plane.get("catch")           # gold, so it stands out from the usual black
    d.rectangle((x0, y0, x0 + wide + 20, y0 + 28), fill=YELLOW if catch else BLACK,
                outline=BLACK, width=2)
    d.text((x0 + 10, y0 + 15), label, font=f, fill=BLACK if catch else WHITE, anchor="lm")
    if plane.get("badge"):
        left = x0 + wide + 20
        label, f = fit(d, plane["badge"].upper(), TITLE, 22, x1 - left - 20)
        d.rectangle((left, y0, left + d.textlength(label, font=f) + 20, y0 + 28), fill=RED)
        d.text((left + 10, y0 + 15), label, font=f, fill=WHITE, anchor="lm")

    _words(d, plane, details, accent, layout)
    return img


def flight_number(plane, details):
    """What the ticket says, such as AA1612, or else the callsign."""
    match = re.fullmatch(r"[A-Z]{3}(\d{1,4})", plane["callsign"])
    line = aircraft.sold_as(plane["callsign"], details.get("sold_by", "")) or details.get("iata", "")
    return line + match.group(1) if match and line else plane["callsign"]


def tag(plane, place):
    """The label in the corner of the picture."""
    return (CATCH if plane.get("catch") else "Seen over " + place).upper()


def stamp(plane):
    """When the plane was where the postcard shows it, in local time."""
    start = "Seen: " if plane.get("catch") else "Live as of: "
    if plane.get("stamp"):
        return start + plane["stamp"]
    when = time.localtime(plane.get("closest_at") or time.time())
    zone = time.strftime("%Z", when)
    if " " in zone:                      # Windows spells it out
        zone = "".join(word[0] for word in zone.split())
    return start + time.strftime("%A %m.%d at %H:%M:%S ", when) + zone


def words(plane, details):
    """The headline, the line under it, and the small facts."""
    brand = aircraft.BRANDS.get(
        aircraft.brand_for(plane["callsign"], details.get("sold_by", ""), plane["type"]))
    airline, kind = brand or details.get("airline", ""), details.get("type_name") or plane["type"]
    flight = flight_number(plane, details)
    if details.get("destination"):
        headline = details.get("far") or details["destination"]
        line = "%s to %s" % (with_code(details["origin"], details.get("org")),
                             with_code(details["destination"], details.get("dst")))
        facts = [airline, flight, kind]
    else:                                # no route known: the airline leads
        headline = airline or plane["reg"] or flight or "Passing by"
        line = kind or "Unknown aircraft"
        facts = [x for x in (flight, plane["reg"]) if x != headline]
    facts.append("{:,} ft".format(plane["alt"]))
    return headline, line, " \u2022 ".join(dict.fromkeys(x for x in facts if x))


def split_name(text):
    """A name in two parts of the most even length, or just itself."""
    parts = text.split()
    if len(parts) < 2:
        return [text]
    return min(([" ".join(parts[:i]), " ".join(parts[i:])] for i in range(1, len(parts))),
               key=lambda pair: max(map(len, pair)))


def set_words(d, plane, details, layout, scale=1):
    """Yields (role, text, font, x, y, anchor) for everything under the picture.
    Tall postcards center it. Wide ones put the headline on the left and the
    rest in a column on the right."""
    headline, line, facts = words(plane, details)

    def size(text, name, spot, room):
        return fit(d, text, name, round(spot[1] * scale), room * scale, round(spot[2] * scale))
    if layout.width < layout.height:
        for role, text, name, spot in (
                ("headline", headline.upper(), TITLE, layout.headline),
                ("line", line.upper(), TEXT, layout.line), ("facts", facts, TEXT, layout.facts),
                ("stamp", stamp(plane), TEXT, layout.stamp)):
            text, f = size(text, name, spot, layout.width - 32)
            yield role, text, f, layout.width / 2 * scale, spot[0] * scale, "mm"
        return
    left, _, right, low = layout.art
    parts = facts.split(" \u2022 ")       # four facts sit better two by two
    rows = [parts[:2], parts[2:]] if len(parts) > 2 else [parts]
    column = [("line", line.upper(), layout.line)]
    column += [("facts", " \u2022 ".join(row), layout.facts) for row in rows]
    column.append(("stamp", stamp(plane), layout.stamp))
    column = [(role, *size(text, TEXT, spot, 300), spot[0]) for role, text, spot in column]
    widest = max(d.textlength(text, font=f) for _, text, f, _ in column) / scale
    room, center = right - left - widest - 24, layout.headline[0]
    text, f = size(headline.upper(), TITLE, layout.headline, room)
    # A long name may read larger on two lines.
    halves, two = split_name(headline.upper()), (0, 62, 30)
    longest = max(halves, key=lambda half: d.textlength(half, font=f))
    _, stacked = size(longest, TITLE, two, room)
    if len(halves) == 2 and stacked.size > f.size * 1.15:
        gap = stacked.size / scale * .43
        for half, y in zip(halves, (center - gap, center + gap)):
            yield "headline", half, stacked, left * scale, y * scale, "lm"
    else:
        yield "headline", text, f, left * scale, center * scale, "lm"
    middle = (low + layout.height) / 2
    y = middle - sum(step for *_, step in column) / 2
    for role, text, f, step in column:   # here a spot's first number is its line height
        yield role, text, f, right * scale, (y + step / 2) * scale, "rm"
        y += step


def _words(d, plane, details, accent, layout):
    for role, text, f, x, y, anchor in set_words(d, plane, details, layout):
        ink = BLACK if role != "line" else accent if accent != YELLOW else RED
        d.text((round(x), round(y)), text, font=f, fill=ink, anchor=anchor)


def export_designs(folder, part=0, parts=1, only=()):
    """Every true-to-scale aircraft, for use in other projects. Several can
    share the work: each takes one of the `parts`. `only` is as for
    `aircraft.designs`."""
    for kind, livery in list(aircraft.designs(only))[part::parts]:
        stem = os.path.join(folder, "%s-%s" % (livery or "blank", aircraft.FILE_NAMES[kind]))
        with open(stem + ".svg", "w", encoding="utf-8") as fh:
            fh.write(aircraft.svg(kind, livery))
        art, mask = aircraft.draw(kind, livery, 1200, 0, "white")
        sheet = new_canvas(art.size)
        sheet.paste(art)
        picture = sheet.convert("RGBA")
        picture.putalpha(mask)
        picture.save(stem + ".png", optimize=True)
        yield stem


def test_pattern():
    """Six bars, a border and corner marks: proves wiring, colors and
    which way is up before any art is involved."""
    img = new_canvas()
    d = ImageDraw.Draw(img)
    d.fontmode = "1"
    names = ("BLACK", "WHITE", "YELLOW", "RED", "BLUE", "GREEN")
    for i, (code, name) in enumerate(zip(CODES, names)):
        d.rectangle((0, i * 100, 400, i * 100 + 99), fill=code)
        d.text((200, i * 100 + 50), name, font=font(TITLE, 48),
               fill=WHITE if code in (BLACK, RED, BLUE, GREEN) else BLACK, anchor="mm")
    d.rectangle((0, 0, 399, 599), outline=RED, width=4)
    d.text((16, 14), "TOP LEFT", font=font(TITLE, 22), fill=WHITE)
    return img


def pack(img, flipped=False):
    """Two pixels per byte, left pixel first: what the panel wants. A wide
    picture is turned on its side, since the panel itself is tall."""
    if img.size == PANEL[::-1]:
        img = img.transpose(Image.ROTATE_90)
    if img.mode != "P" or img.size != PANEL:
        raise ValueError("expected a %dx%d palette image" % PANEL)
    if flipped:
        img = img.transpose(Image.ROTATE_180)
    raw = img.tobytes()
    if set(raw) - set(CODES):
        raise ValueError("image uses a color the panel does not have")
    return bytes((raw[i] << 4) | raw[i + 1] for i in range(0, len(raw), 2))
