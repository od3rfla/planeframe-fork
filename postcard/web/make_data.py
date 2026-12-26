"""Writes what the web version shares with the Pi version, so the two agree:

    python web/make_data.py qatar    (from the postcard folder)

Run it again whenever a shape, a livery or an airline changes. Name the
liveries or shape codes that changed, and only their e-ink pictures are redrawn.
With no names it redraws them all, which takes minutes.
"""
import json
import multiprocessing
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from PIL import Image, ImageDraw  # noqa: E402

from postcard import aircraft, cities, liveries, poster, rarity  # noqa: E402

PUBLIC = os.path.join(HERE, "public")
KINDS = ("wide", "quad", "narrow", "rear", "prop", "light", "helicopter")
# Codes that share a drawing with another code.
SAME = {"A19N": "A319", "B37M": "B737", "B77L": "B772", "A21X": "A21N", "E75S": "E75L", "E45X": "E145",
        "C150": "C172", "C152": "C172", "C175": "C172", "C182": "C172", "C205": "C172", "C206": "C172", "C207": "C172", "C185": "C180",
        "SR20": "SR22", "S22T": "SR22",
        "P28B": "P28A", "BE33": "BE36", "BE20": "B350", "BE30": "B350", "R66": "R44", "B06": "B407"}


def data():
    drawn = {}                           # shape -> {livery: file}
    for kind, livery in aircraft.designs():
        if livery:
            drawn.setdefault(kind, {})[livery] = "%s-%s" % (livery, aircraft.FILE_NAMES[kind])
    shapes = {kind: name for kind, name in aircraft.FILE_NAMES.items() if kind != "B74F"}
    shapes.update({code: aircraft.FILE_NAMES[same] for code, same in SAME.items()})
    for code, same in SAME.items():
        drawn[code] = drawn.get(same, {})
    return {
        "climb": poster.CLIMB,
        "shapes": shapes, "designs": drawn,
        # private planes always wear the same paint, whoever flies them
        "private": {code: drawn[code][aircraft.SHAPES[code].PRIVATE] for code in drawn
                    if hasattr(aircraft.SHAPES[code], "PRIVATE")},
        # how big they are drawn, and how steeply they climb, next to an airliner
        "looks": {code: [craft.SIZE, craft.LEAN] for code, craft in aircraft.SHAPES.items() if hasattr(craft, "PRIVATE")},
        "airlines": liveries.AIRLINES, "soldBy": liveries.SOLD_BY, "brands": liveries.BRANDS,
        "flownAs": liveries.FLOWN_AS,
        "parents": rarity.PARENTS, "shared": cities.CITY, "fixed": cities.FIXED,
        "patterns": {
            "private": aircraft.LOOKALIKE.pattern, "helicopter": poster.HELICOPTER.pattern,
            "light": poster.LIGHT.pattern, "prop": poster.PROP_TWIN.pattern,
            "quad": poster.FOUR_ENGINES.pattern, "rear": poster.REAR_ENGINES.pattern,
            "wide": poster.WIDE.pattern, "narrow": poster.NARROW_AIRBUS.pattern},
    }


def write_simple(folder):
    """The stand-ins, as a base picture and a mask to fill with the airline's color."""
    own, k, layout = 9, 5, poster.PORTRAIT
    for kind in KINDS:
        layer = Image.new("L", (layout.width * k, layout.height * k), 255)
        poster.stand_in(ImageDraw.Draw(layer), kind, own, layout, k)
        box = layer.point([255 if v != 255 else 0 for v in range(256)]).getbbox()
        layer = layer.crop(box)
        base = Image.new("RGBA", layer.size, (0, 0, 0, 0))
        for ink, color in ((poster.BLACK, (31, 29, 34, 255)), (poster.WHITE, (255, 255, 255, 255)),
                           (own, (255, 255, 255, 255))):
            base.paste(color, (0, 0), layer.point([255 if v == ink else 0 for v in range(256)]))
        tint = Image.new("RGBA", layer.size, (0, 0, 0, 0))
        tint.paste((0, 0, 0, 255), (0, 0), layer.point([255 if v == own else 0 for v in range(256)]))
        size = tuple(round(v * 2 / k) for v in layer.size)
        base.resize(size, Image.LANCZOS).save(os.path.join(folder, kind + ".png"), optimize=True)
        tint.resize(size, Image.LANCZOS).save(os.path.join(folder, kind + "-tint.png"), optimize=True)


# E-ink art keeps two colors open for the browser to fill in: the outline, which
# is white at night, and an unknown airline's tail.
EDGE, TAIL = 4, 7
INKS = {**poster.INK, EDGE: (255, 0, 255), TAIL: (0, 255, 255)}
LOOKS = {"tall": poster.PORTRAIT, "wide": poster.LANDSCAPE}


def _save_ink(art, stem, look):
    """`art` holds ink numbers, with 255 for see-through."""
    order = sorted(INKS)
    sheet = art.point([order.index(v) if v in INKS else len(order) for v in range(256)])
    sheet = Image.frombytes("P", art.size, sheet.tobytes())
    sheet.putpalette([v for ink in order for v in INKS[ink]] + [0, 0, 0])
    sheet.save(os.path.join(PUBLIC, "ink", "%s-%s.png" % (stem, look)), optimize=True, bits=4,
               transparency=len(order))


def ink_plane(kind, livery, look):
    """The Pi's own e-ink drawing of a plane, dot for dot."""
    wide = poster.plane_width(kind, LOOKS[look])
    art, mask = aircraft.draw(kind, livery, wide, poster.CLIMB, "blue", EDGE)
    art = Image.frombytes("L", art.size, art.tobytes())
    if not livery:                       # whatever changes with the tail paint is the tail
        other, _ = aircraft.draw(kind, livery, wide, poster.CLIMB, "green", EDGE)
        a, b = art.tobytes(), other.tobytes()
        art = Image.frombytes("L", art.size, bytes(TAIL if x != y else x for x, y in zip(a, b)))
    return Image.composite(art, Image.new("L", art.size, 255), mask)


def ink_stand_in(kind, look):
    layout = LOOKS[look]
    page = Image.new("L", (layout.width, layout.height), 255)
    poster.stand_in(ImageDraw.Draw(page), kind, TAIL, layout)
    x, y, _ = layout.plane               # keep the plane's spot in the middle
    left, top, right, low = page.point([255] * 255 + [0]).getbbox()
    across, down = max(x - left, right - x), max(y - top, low - y)
    return page.crop((x - across, y - down, x + across, y + down))


def ink_stems(only=()):
    """Every e-ink picture: its name, and what is in it."""
    for kind, livery in aircraft.designs(only):
        yield (livery + "-" if livery else "") + aircraft.FILE_NAMES[kind], kind, livery


def _write_ink(job):
    stem, kind, livery = job
    for look in LOOKS:
        _save_ink(ink_plane(kind, livery, look), stem, look)


def write_ink(only=()):
    with multiprocessing.Pool() as pool:
        for _ in pool.imap_unordered(_write_ink, list(ink_stems(only)), chunksize=4):
            pass
    for kind in () if only else KINDS:
        for look in LOOKS:
            _save_ink(ink_stand_in(kind, look), "simple-" + kind, look)


def main(only=()):
    list(aircraft.designs(only))         # a mistyped name stops here, before any writing
    for name in ("plain", "simple", "ink"):
        os.makedirs(os.path.join(PUBLIC, name), exist_ok=True)
    with open(os.path.join(HERE, "src", "data.json"), "w", encoding="utf-8") as fh:
        json.dump(data(), fh, indent=0, sort_keys=True)
        fh.write("\n")
    for kind, name in aircraft.FILE_NAMES.items():
        with open(os.path.join(PUBLIC, "plain", name + ".svg"), "w", encoding="utf-8") as fh:
            fh.write(aircraft.svg(kind, "", "accent"))
    if not only:
        write_simple(os.path.join(PUBLIC, "simple"))
    write_ink(only)


if __name__ == "__main__":
    main(sys.argv[1:])
