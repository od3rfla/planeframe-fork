"""Writes what the web version shares with the Pi version, so the two agree:

    python web/make_data.py          (from the postcard folder)

Run it again whenever a shape, a livery or an airline changes.
"""
import json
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
        "C150": "C172", "C152": "C172", "C175": "C172", "C182": "C172", "C205": "C172", "C206": "C172", "C207": "C172",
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


def main():
    for name in ("plain", "simple"):
        os.makedirs(os.path.join(PUBLIC, name), exist_ok=True)
    with open(os.path.join(HERE, "src", "data.json"), "w", encoding="utf-8") as fh:
        json.dump(data(), fh, indent=0, sort_keys=True)
        fh.write("\n")
    for kind, name in aircraft.FILE_NAMES.items():
        with open(os.path.join(PUBLIC, "plain", name + ".svg"), "w", encoding="utf-8") as fh:
            fh.write(aircraft.svg(kind, "", "accent"))
    write_simple(os.path.join(PUBLIC, "simple"))


if __name__ == "__main__":
    main()
