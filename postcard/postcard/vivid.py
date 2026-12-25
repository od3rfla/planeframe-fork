"""The same postcard in full color, for an LCD, a phone or a laptop.

Uses the e-ink poster's layouts, so both stay in step, painted 1.6 times as
large with smooth edges. A 320x480 LCD shows it at half size.
"""
import math
import random
import time

from PIL import Image, ImageColor, ImageDraw

from . import aircraft, poster

F = 1.6                                  # layout units to pixels
FINE = 2                                 # the picture is painted this much larger
PAPER, INK = "#f6f1e4", "#1f1d22"

# sky from top to horizon, light rays, sun, then hills from far to near
THEMES = {
    "dawn": (("#31457f", "#c97f8f", "#ffd3a1"), "#ffe9c7", "#fff3d6",
             ("#8c7fa6", "#5a5f8f", "#2c3358")),
    "day": (("#2b7cc4", "#7dbbe6", "#d9effa"), "#ffffff", "#ffd34d",
            ("#8fbf9a", "#4f9a6b", "#2b6a52")),
    "sunset": (("#5a2b66", "#e0573f", "#ffc653"), "#ffe08a", "#fff0c2",
               ("#b5475a", "#7a2f55", "#341c3b")),
    "night": (("#060a1c", "#14264f", "#2f4f86"), None, "#f4efdc",
              ("#223a69", "#152648", "#0a1329")),
}


def _mix(a, b, share):
    return tuple(round(x + (y - x) * share)
                 for x, y in zip(ImageColor.getrgb(a), ImageColor.getrgb(b)))


def _sky(size, colors):
    """A smooth three-color blend, one row at a time, then stretched."""
    strip = Image.new("RGB", (1, size[1]))
    for y in range(size[1]):
        t = y / (size[1] - 1) * 2
        strip.putpixel((0, y), _mix(colors[0], colors[1], t) if t < 1
                       else _mix(colors[1], colors[2], t - 1))
    return strip.resize(size)


def accent_for(details, rng):
    """The airline's own color, if it has one that shows on white."""
    for color in details.get("colors", []):
        if sum(ImageColor.getrgb(color)) < 560:
            return color
    return rng.choice(("#b3262e", "#1d4f91", "#23704b"))


def draw(plane, details, place="Home", theme="auto", layout=poster.PORTRAIT):
    """Return a full-color picture, 640x960 or 960x640."""
    hour = plane.get("hour")
    if hour is None:
        hour = time.localtime(plane.get("closest_at", time.time())).tm_hour
    if theme == "auto":
        theme = poster.theme_for(hour)
    # the same seed as the e-ink poster, so the same flight looks related
    rng = random.Random("%s|%s|%s" % (plane["hex"], plane["callsign"],
                                      plane.get("closest_at", 0)))
    sky, rays, sun_color, hills = THEMES[theme]
    accent = accent_for(details, rng)
    k = F * FINE
    x0, y0, x1, y1 = layout.art

    def at(x, y):
        return (x - x0) * k, (y - y0) * k

    art = _sky((round((x1 - x0) * k), round((y1 - y0) * k)), sky)
    d = ImageDraw.Draw(art)
    sun = (rng.randint(*layout.sun_x), rng.randint(*layout.sun_y))
    if theme == "night":
        sun = (rng.choice(layout.moon_x), layout.moon_y)
        for _ in range(90):
            x, y, r = rng.uniform(x0, x1), rng.uniform(y0, layout.stars + 20), rng.choice((.4, .5, .7, 1.0))
            d.ellipse((*at(x - r, y - r), *at(x + r, y + r)),
                      fill=rng.choice(("#ffffff", "#cfdcf5", "#ffe9b0")))
        halo, r = Image.new("L", art.size, 0), layout.moon_r * 1.85
        ImageDraw.Draw(halo).ellipse((*at(sun[0] - r, sun[1] - r), *at(sun[0] + r, sun[1] + r)),
                                     fill=26)
        art.paste(sun_color, (0, 0), halo)
        moon = [at(*p) for p in _crescent(sun, layout.moon_r - 2)]
        d.polygon(moon, fill=sun_color)
    else:
        beams = Image.new("L", art.size, 0)
        b = ImageDraw.Draw(beams)
        for i in range(17):              # every other slice of the sky is lighter
            a = math.radians(i * 360 / 17)
            c = math.radians((i + .5) * 360 / 17)
            b.polygon([at(*sun), at(sun[0] + 700 * math.cos(a), sun[1] + 700 * math.sin(a)),
                       at(sun[0] + 700 * math.cos(c), sun[1] + 700 * math.sin(c))], fill=46)
        art.paste(rays, (0, 0), beams)
        for r, strength in ((layout.sun_r + 24, 60), (layout.sun_r + 12, 90), (layout.sun_r, 255)):
            disc = Image.new("L", art.size, 0)
            ImageDraw.Draw(disc).ellipse((*at(sun[0] - r, sun[1] - r),
                                          *at(sun[0] + r, sun[1] + r)), fill=strength)
            art.paste(sun_color, (0, 0), disc)
        cloud = _mix("#ffffff", sky[2], .12)
        for across, down, size in layout.clouds:
            poster._cloud(d, *at(rng.randint(*across), rng.randint(*down)), size * k, cloud)
    for color, (base, swing) in zip(hills, layout.far_hills):
        a, b, c = (rng.uniform(0, 6.3) for _ in range(3))
        ridge = [at(x, base - swing * (.55 * math.sin(3.1 * x / 400 + a)
                                       + .3 * math.sin(7.3 * x / 400 + b)
                                       + .15 * math.sin(17 * x / 400 + c)))
                 for x in range(x0, x1 + 4, 3)]
        d.polygon([at(x0, y1 + 4)] + ridge + [at(x1 + 4, y1 + 4)], fill=color)

    _aircraft(art, plane, details, accent, "#e8edf7" if theme == "night" else INK, k, layout)

    page = Image.new("RGB", (round(layout.width * F), round(layout.height * F)), PAPER)
    small = art.resize((round((x1 - x0) * F), round((y1 - y0) * F)), Image.BOX)
    left, top = round(x0 * F), round(y0 * F)
    page.paste(small, (left, top))
    d = ImageDraw.Draw(page)
    d.rectangle((left, top, left + small.width - 1, top + small.height - 1), outline=INK, width=3)
    _words(d, plane, details, place, accent, left, top, layout)
    return page


def _crescent(center, r):
    points = []

    class Catch:                         # reuse the poster's crescent
        @staticmethod
        def polygon(found, fill):
            points.extend(found)
    poster._crescent(Catch, center, r, None)
    return points


def _aircraft(art, plane, details, accent, edge, k, layout):
    (x0, y0), (x, y, wide) = layout.art[:2], layout.plane
    shape = aircraft.shape_for(plane["type"])
    if shape:
        livery = aircraft.livery_for(plane["callsign"], aircraft.SHAPES[shape],
                                     details.get("sold_by", ""), shape)
        if poster.kind_of(plane["type"]) == "light":
            wide *= poster.LIGHT_SIZE
        picture, mask = aircraft.draw_color(shape, livery, round(wide * k), poster.CLIMB, accent, edge)
        box = mask.getbbox()
        picture, mask = picture.crop(box), mask.crop(box)
        spot = (round((x - x0) * k - picture.width / 2), round((y - y0) * k - picture.height / 2))
        return art.paste(picture, spot, mask)
    # The simpler stand-ins are drawn in ink numbers, then colored.
    own = 9
    layer = Image.new("L", (round(layout.width * k), round(layout.height * k)), 255)
    poster.stand_in(ImageDraw.Draw(layer), poster.kind_of(plane["type"], details.get("category", "")),
                    own, layout, k)
    layer = layer.crop((round(x0 * k), round(y0 * k),
                        round(x0 * k) + art.width, round(y0 * k) + art.height))
    for ink, color in ((poster.BLACK, INK), (poster.WHITE, "#ffffff"), (own, accent)):
        art.paste(color, (0, 0), layer.point([255 if v == ink else 0 for v in range(256)]))


def _words(d, plane, details, place, accent, left, top, layout):
    room = 330 * F
    first = ("#f5bd35", INK) if plane.get("catch") else (INK, PAPER)     # gold for the best catch
    for text, (color, ink) in ((poster.tag(plane, place), first),
                               (plane.get("badge", "").upper(), ("#aa2a24", PAPER))):
        if text:
            label, chosen = poster.fit(d, text, poster.TITLE, round(22 * F), room)
            wide = d.textlength(label, font=chosen) + 20 * F
            d.rectangle((left, top, left + wide, top + 28 * F), fill=color)
            d.text((left + 10 * F, top + 15 * F), label, font=chosen, fill=ink, anchor="lm")
            left += wide
            room = layout.art[2] * F - left - 20 * F
    colors = {"line": accent, "stamp": "#6b665c"}
    for role, text, chosen, x, y, anchor in poster.set_words(d, plane, details, layout, F):
        d.text((x, y), text, font=chosen, fill=colors.get(role, INK), anchor=anchor)


def test_pattern():
    """Bars with their names: proves the wiring, the colors and which way is up."""
    img = Image.new("RGB", (640, 960))
    d = ImageDraw.Draw(img)
    bars = (("RED", "#ff0000"), ("GREEN", "#00ff00"), ("BLUE", "#0000ff"), ("YELLOW", "#ffff00"),
            ("WHITE", "#ffffff"), ("BLACK", "#000000"))
    for i, (name, color) in enumerate(bars):
        d.rectangle((0, i * 160, 640, i * 160 + 159), fill=color)
        d.text((320, i * 160 + 80), name, font=poster.font(poster.TITLE, 80), anchor="mm",
               fill="#ffffff" if name in ("RED", "BLUE", "BLACK") else "#000000")
    d.text((20, 14), "TOP LEFT", font=poster.font(poster.TITLE, 44), fill="#ffffff")
    return img
