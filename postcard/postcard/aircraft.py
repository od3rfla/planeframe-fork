"""Puts a livery on a shape: the one entry point the rest of the code uses."""
import math
import re

from PIL import Image, ImageDraw

from .drawing import CLOSE, LINE, ColorEasel, Easel, VectorEasel
from .liveries import BRANDS, FREIGHT, LIVERIES, brand_for, livery_for, plain, sold_as
from .shapes import FILE_NAMES, SHAPES

__all__ = ["BRANDS", "CLOSE", "FILE_NAMES", "LIVERIES", "SHAPES", "brand_for", "designs", "draw",
           "draw_color",           "livery_for", "painted", "shape_for", "sold_as", "svg"]


def shape_worn(kind, livery):
    """The 747-8 freighter shares a type code with the passenger one."""
    return SHAPES["B74F" if kind == "B748" and livery in FREIGHT else kind]


def draw(kind, livery, wide, tilt, tail_paint="blue", edge=0):
    """Panel inks and a mask, `wide` pixels from nose to tail."""
    craft = shape_worn(kind, livery)
    return _paint(Easel(craft, wide, tilt * craft.LEAN), livery, tail_paint).finish(edge)


def draw_color(kind, livery, wide, tilt, accent, edge):
    """Full color and a mask, for a screen that has it."""
    craft = shape_worn(kind, livery)
    return _paint(ColorEasel(craft, wide, tilt * craft.LEAN, accent), livery, "accent").finish(edge)


def svg(kind, livery, tail_paint="white"):
    """The same drawing as a scalable file, in full color."""
    e = VectorEasel(shape_worn(kind, livery), 1500, 0)
    e.name = "%s-%s" % (livery or "blank", FILE_NAMES[kind])
    return _paint(e, livery, tail_paint).document()


# Private jets close enough to share the Citation X drawing: slim, swept
# wing, engines on the tail, high tailplane.
LOOKALIKE = re.compile(r"C(25|5[0-9]|56|68|70|75)|CL(30|35|60)|GLF|G280|GLEX|GL[57]T|GA[5-8]C|"
                       r"LJ|E(50|55|545|35L)|H25|BE4|BE40|HDJT|PC24|E5")


def shape_for(code):
    """The true-to-scale shape to use for an aircraft type code, or ""."""
    if code in SHAPES:
        return code
    return "C750" if LOOKALIKE.match(code) else ""


def painted(callsign, kind, sold_by=""):
    """Whether this flight would be drawn in its own livery."""
    shape = shape_for(kind)
    return bool(shape and livery_for(callsign, SHAPES[shape], sold_by, shape))


def designs(only=()):
    """Every (shape, livery) pair worth exporting. `only` narrows it to those
    liveries or shape codes, so a change to one airline redraws just that one."""
    unknown = set(only) - set(LIVERIES) - set(FILE_NAMES)
    if unknown:
        raise ValueError("no such livery or shape: " + ", ".join(sorted(unknown)))
    for kind in FILE_NAMES:
        for name in [""] + [n for n, (_, _, fleet) in LIVERIES.items() if kind in fleet.split()]:
            if not only or kind in only or name in only:
                yield kind, name


def _paint(e, livery, tail_paint):
    craft = e.craft
    _wheels(e, craft.gear)
    _propeller(e, craft)
    _parts(e, craft.below)
    if e.outlined:                       # first, so paint hides the half that falls inside
        for edge in (craft.fin, craft.body):
            e.line(edge + edge[:1], "dark", 6)
    e.shape(craft.fin, "white")
    e.shape(craft.body, "white")
    dress = LIVERIES[livery][0] if livery else plain(tail_paint)
    engine = dress(e, craft)
    _openings(e, craft)
    if craft.tailplane:
        e.shape(craft.tailplane, "shade" if craft.engine_first else "white")
        e.line(craft.tailplane + craft.tailplane[:1], "dark", LINE)
    if craft.engine_first and not craft.ENGINES_LAST:
        _engine(e, craft, engine)
    _parts(e, craft.above)
    _wheels(e, craft.wheels)
    if craft.strut:
        e.shape(craft.strut, "white")
        e.line(craft.strut + craft.strut[:1], "dark", LINE)
    if craft.split:
        e.shape(craft.split, "white")
        e.hairline(craft.split + craft.split[:1])
    if craft.wing:
        _wing(e, craft)
    if craft.fence:
        e.shape(craft.fence, e.tip or "white")
        e.hairline(craft.fence + craft.fence[:1])
    if not craft.engine_first or craft.ENGINES_LAST:
        _engine(e, craft, engine)
    if e.late:
        e.late()
    return e


def _clear_of(shapes, line):
    """The stretches of a line that none of these outlines cover."""
    def covered(x, y):
        return any(sum((y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1
                       for (x1, y1), (x2, y2) in zip(shape, list(shape[1:]) + [shape[0]])) % 2 for shape in shapes)
    if not shapes:
        return [line]
    runs, run = [], []
    for (x1, y1), (x2, y2) in zip(line, line[1:]):
        steps = max(1, round(math.dist((x1, y1), (x2, y2)) / .1))
        for n in range(steps + 1):
            point = x1 + (x2 - x1) * n / steps, y1 + (y2 - y1) * n / steps
            if covered(*point):
                runs, run = runs + [run], []
            else:
                run.append(point)
    return [r for r in runs + [run] if len(r) > 1]


def _wing(e, craft):
    e.shape(craft.wing, "white")
    if e.k > CLOSE:
        e.shape(craft.under, "shade")
    if e.tip and craft.TIP is not None:
        e.only_on(craft.wing, lambda: e.shape([(0, craft.TIP), (0, 9), (99, 9), (99, craft.TIP)],
                                              e.tip))
        if craft.split:
            e.shape(craft.split, e.tip)
    engines = [part for part in (craft.nacelle, craft.OUTER["nacelle"] if craft.OUTER else ()) if part]
    for run in _clear_of(engines if craft.engine_first and craft.ENGINES_LAST else [], craft.wing + craft.wing[:1]):
        e.hairline(run)


def _wheels(e, wheels):
    for leg, foot in wheels:
        if len(foot) == 3:               # a bare tire
            s, y, r = foot
            foot = [(s + r * math.cos(n * math.pi / 10), y + r * math.sin(n * math.pi / 10)) for n in range(20)]
            hub = [(s + (a - s) * .45, y + (b - y) * .45) for a, b in foot]
            parts = (leg, "white"), (foot, "dark"), (hub, "metal")
        else:
            parts = (leg, "white"), (foot, "white")
        for points, paint in parts:
            e.shape(points, paint)
            e.line(list(points) + list(points[:1]), "dark", LINE)


def _parts(e, parts):
    for points, paint in parts:
        e.shape(points, paint)
        if paint != "dark":
            e.line(points + points[:1], "dark", LINE)


def _propeller(e, craft):
    if craft.prop:
        s, low, high = craft.prop
        e.shape([(s - .02, low), (s - .07, low / 2), (s - .04, 0), (s - .07, high / 2), (s - .02, high),
                 (s + .03, high), (s + .06, high / 2), (s + .04, 0), (s + .06, low / 2), (s + .03, low)], "dark")


def _engine(e, craft, paint):
    if not craft.nacelle:
        return
    inner = {part: getattr(craft, part) for part in ("nacelle", "lip", "core", "pylon")}
    for engine in (inner, craft.OUTER):
        if not engine:
            continue
        if engine["core"]:
            e.shape(engine["core"], "metal")
            e.line(engine["core"], "dark", LINE)
        if engine["pylon"] and not craft.ENGINES_LAST:
            e.shape(engine["pylon"], "white")
        e.shape(engine["nacelle"], paint)
        if engine["lip"]:
            e.shape(engine["lip"], "metal" if paint in ("silver", "white", "royal") else "white")
        if e.badge:
            e.badge(engine["nacelle"])
        e.line(list(engine["nacelle"]) + list(engine["nacelle"][:1]), "dark", LINE)


def _openings(e, craft):
    # Whole windows only: none half hidden by the wing or a tail engine.
    cover = Image.new("L", e.img.size, 0)
    pen = ImageDraw.Draw(cover)
    for part in (craft.wing, craft.nacelle, craft.OUTER["nacelle"] if craft.OUTER else []):
        if not part:
            continue
        outline = [e.at(*p) for p in part + part[:1]]
        pen.polygon(outline, fill=255)
        pen.line(outline, fill=255, width=round(3.4 * e.big), joint="curve")
    for s, low, high, wide in craft.window_spots():
        if any(a < s < b and low >= min(above, default=-99) for a, b, *above in e.hidden):
            continue
        half = wide / 2
        pane = [(s - half, low), (s + half, low), (s + half, high), (s - half, high)]
        if not any(cover.getpixel(tuple(map(int, e.at(*p, fixed=True)))) for p in pane):
            e.shape(pane, "dark", fixed=True)
    if e.k > CLOSE:                      # smaller than this, doors turn to dust
        for s, across, low, high in craft.doors:
            s = s if craft.DOORS_AS_BUILT else craft.place(s)
            e.line([(s, low), (s, high), (s + across, high), (s + across, low), (s, low)],
                   "metal", 1.2, fixed=True)
    for pane in craft.panes:
        e.shape(pane, craft.GLASS)
    if e.k > CLOSE:
        for post in craft.POSTS:
            e.line(post, "metal", 1.2)
