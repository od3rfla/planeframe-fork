"""Run from the postcard folder: python3 -m unittest"""
import http.client
import importlib.util
import json
import os
import sqlite3
import stat
import tempfile
import threading
import time
import unittest
from unittest import mock
from urllib.parse import urlencode
from xml.etree import ElementTree

from PIL import Image, ImageChops, ImageColor, ImageDraw

from postcard import aircraft, cities, lcd, poster, source, vivid, web
from postcard.app import App, in_quiet_hours
from postcard.rarity import Rarity
from postcard.panel import FRAME_BYTES, NoPanel, Panel, PanelError, Screens
from postcard.settings import DEFAULTS, Invalid, Settings, clean, validate
from postcard.store import Store

# ONLY=qatar (or ONLY="qatar A359") draws just those in the two tests that
# otherwise draw every design.
ONLY = os.environ.get("ONLY", "").split()
time_strftime = time.strftime
GOOD = dict(DEFAULTS, lat=1.35, lon=103.82)


def plane(hex_id="76cd06", callsign="SIA123", dist=2.0, **more):
    return dict({"hex": hex_id, "callsign": callsign, "type": "A359", "reg": "9V-ABC",
                 "alt": 6000, "speed": 280, "dist": dist}, **more)


class FakeSource:
    def __init__(self, planes=(), error=None):
        self.planes, self.error = list(planes), error

    def nearby(self, *_):
        if self.error:
            raise self.error
        return self.planes

    def details(self, *_):
        if self.error:
            raise self.error
        return dict(source.DEMO[0][1])


class FakePanel:
    def __init__(self, broken=False):
        self.frames, self.broken = [], broken

    def show(self, frame):
        self.frames.append(frame)
        if self.broken:
            raise PanelError("cable")


class PosterTests(unittest.TestCase):
    def test_every_theme_and_demo_uses_only_panel_colors(self):
        for p, d in source.DEMO:
            for theme in poster.THEMES:
                img = poster.draw_poster(p, d, "Home", theme)
                self.assertEqual(len(poster.pack(img)), FRAME_BYTES)

    def test_landscape_fits_the_same_panel(self):
        for (p, d), theme in zip(source.DEMO[-4:], poster.THEMES):
            img = poster.draw_poster(p, d, "Home", theme, poster.LANDSCAPE)
            self.assertEqual(img.size, (600, 400))
            self.assertEqual(len(poster.pack(img)), FRAME_BYTES)
            self.assertNotEqual(poster.pack(img), poster.pack(img, True))
        img = poster.new_canvas((600, 400))
        img.putpixel((599, 0), poster.RED)              # top right becomes top left
        self.assertEqual(poster.pack(img)[0], 0x31)
        self.assertEqual(poster.pack(img, True)[-1], 0x13)

    def test_wide_postcards_set_words_in_two_columns(self):
        for scale in (1, vivid.F):
            for city in ("Rome", "Fort Lauderdale", "Dallas-Fort Worth Metroplex", "Llanfairpwllgwyn"):
                p, d = source.DEMO[0]
                d = dict(d, origin="Salt Lake City", destination=city, far=city)
                canvas = ImageDraw.Draw(Image.new("L", (10, 10)))
                heads, column = [], []
                for role, text, f, x, y, anchor in poster.set_words(
                        canvas, p, d, poster.LANDSCAPE, scale):
                    box = canvas.textbbox((x, y), text, font=f, anchor=anchor)
                    (heads if role == "headline" else column).append(box)
                self.assertEqual(len(column), 4)
                self.assertLess(max(b[2] for b in heads), min(b[0] for b in column))
                self.assertLessEqual(max(b[2] for b in column), 587 * scale)
                for boxes in (heads, column):           # inside the band, never overlapping
                    self.assertGreater(boxes[0][1], 272 * scale)
                    self.assertLess(boxes[-1][3], 400 * scale)
                    for above, below in zip(boxes, boxes[1:]):
                        self.assertLessEqual(above[3], below[1] + 1)
                self.assertEqual(len(heads), 2 if city.startswith(("Fort", "Dallas")) else 1)

    def test_words(self):
        p, d = source.DEMO[9]                           # Republic, sold as United
        self.assertEqual(poster.words(p, d), (
            "Savannah", "Chicago to Savannah", "United Express \u2022 UA700 \u2022 Embraer E175 \u2022 8,800 ft"))
        self.assertEqual(poster.words(plane(callsign="BAW6E"), {"airline": "British Airways", "iata": "BA"}),
                         ("British Airways", "A359", "BAW6E \u2022 9V-ABC \u2022 6,000 ft"))
        self.assertEqual(poster.words(plane(callsign="N123AB", reg="N123AB"), {})[::2],
                         ("N123AB", "6,000 ft"))

    def test_flight_numbers(self):
        for callsign, sold_by, iata, want in (
                ("AAL1612", "AA", "AA", "AA1612"), ("RPA4449", "AA", "YX", "AA4449"),
                ("PDT5900", "", "PT", "AA5900"), ("JZA8613", "", "QK", "AC8613"),
                ("RPA4449", "", "YX", "YX4449"), ("BAW6E", "", "BA", "BAW6E"),
                ("SIA123", "", "", "SIA123"), ("N12AB", "", "", "N12AB")):
            self.assertEqual(poster.flight_number({"callsign": callsign},
                                                  {"sold_by": sold_by, "iata": iata}), want)

    def test_stamp_uses_local_time(self):
        when = time.mktime((2026, 12, 24, 18, 5, 9, 0, 0, -1))
        with mock.patch.object(poster.time, "strftime", side_effect=lambda f, t=None: (
                "Eastern Standard Time" if f == "%Z" else time_strftime(f, t))):
            self.assertEqual(poster.stamp({"closest_at": when}),
                             "Live as of: Thursday 12.24 at 18:05:09 EST")
        self.assertEqual(poster.stamp({"stamp": "now"}), "Live as of: now")

    def test_left_pixel_goes_first(self):
        img = poster.new_canvas()
        img.putpixel((0, 0), poster.RED)
        img.putpixel((1, 0), poster.BLUE)
        self.assertEqual(poster.pack(img)[0], 0x35)

    def test_long_and_empty_words_still_draw(self):
        d = dict(source.DEMO[0][1], destination="W" * 24, origin="W" * 24, airline="W" * 32)
        for layout in poster.LAYOUTS.values():
            poster.draw_poster(plane(), d, "W" * 18, layout=layout)
            poster.draw_poster(plane(callsign="", type="", reg=""), {}, layout=layout)

    def test_plane_shapes(self):
        for code, kind in {"A359": "wide", "B738": "narrow", "A20N": "narrow",
                           "A388": "quad", "B744": "quad", "B77W": "wide", "B789": "wide",
                           "CRJ9": "rear", "AT76": "prop", "C172": "light",
                           "EC35": "helicopter", "": "narrow", "BCS3": "narrow"}.items():
            self.assertEqual(poster.kind_of(code), kind, code)


class WebVersionTests(unittest.TestCase):
    WEB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web")

    def test_it_has_the_latest_rules_and_shapes(self):
        """If this fails, run: python web/make_data.py"""
        spec = importlib.util.spec_from_file_location("make_data", os.path.join(self.WEB, "make_data.py"))
        make = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(make)
        with open(os.path.join(self.WEB, "src", "data.json"), encoding="utf-8") as fh:
            self.assertEqual(json.load(fh), json.loads(json.dumps(make.data())))
        for kind, name in aircraft.FILE_NAMES.items():
            with open(os.path.join(self.WEB, "public", "plain", name + ".svg"), encoding="utf-8") as fh:
                self.assertEqual(fh.read(), aircraft.svg(kind, "", "accent"), kind)
        # one e-ink drawing of every shape is enough to notice a stale set
        worn = {}
        for stem, kind, livery in make.ink_stems():
            if livery or kind not in worn:
                worn[kind] = stem, livery
        with tempfile.TemporaryDirectory() as folder:
            real, make.PUBLIC = make.PUBLIC, folder
            os.mkdir(os.path.join(folder, "ink"))
            for kind, (stem, livery) in worn.items():
                make._save_ink(make.ink_plane(kind, livery, "tall"), stem, "tall")
                name = os.path.join("ink", stem + "-tall.png")
                with Image.open(os.path.join(folder, name)) as new, Image.open(os.path.join(real, name)) as old:
                    self.assertEqual(new.convert("RGBA").tobytes(), old.convert("RGBA").tobytes(), stem)


class AircraftTests(unittest.TestCase):
    LENGTHS = {"B748": 76.3, "A388": 72.7, "A319": 33.84, "A320": 37.57, "A321": 44.51, "A20N": 37.57, "A21N": 44.51,
               "B737": 33.63, "B738": 39.47, "B739": 42.11, "B38M": 39.47, "B39M": 42.11,
               "E145": 29.87, "CRJ7": 32.31, "CRJ9": 36.24, "E170": 29.90, "E75L": 31.68, "E295": 41.50,
               "B712": 37.81, "B788": 56.72, "B789": 62.81,
               "BCS1": 35.00, "BCS3": 38.71, "B752": 47.32, "B763": 54.94, "A306": 54.08,
               "C750": 22.05, "C172": 8.28, "C180": 7.85, "SR22": 7.92, "PC12": 14.40, "C208": 12.68, "P28A": 7.16, "BE35": 8.05, "BE36": 8.38, "B350": 14.22,
               "R44": 11.66 - .73, "B407": 12.70 - .82,      # to the hub of the tail rotor "B753": 54.47, "B764": 61.37, "B78X": 68.28, "B772": 63.73,
               "B77W": 73.86, "A332": 58.82, "A333": 63.66, "A339": 63.66, "A359": 66.80,
               "A35K": 73.79, "B744": 70.66, "CRJ2": 26.77, "MD11": 61.21}

    def test_published_lengths(self):
        for kind, length in self.LENGTHS.items():
            craft = aircraft.SHAPES[kind]
            reach = [craft.place(s) for s, _ in craft.body + craft.fin + craft.tailplane
                     + [p for part, _ in tuple(craft.below) + tuple(craft.above) for p in part]]
            self.assertAlmostEqual(max(reach), length, delta=.35, msg=kind)
            self.assertAlmostEqual(min(reach), 0, places=1)

    def test_a_longer_cabin_leaves_the_wing_alone(self):
        for kind in self.LENGTHS:
            craft = aircraft.SHAPES[kind]
            for part in (craft.wing, craft.nacelle):
                if part:
                    built, drawn = ([s for s, _ in part], [craft.place(s) for s, _ in part])
                    self.assertAlmostEqual(max(drawn) - min(drawn), max(built) - min(built), places=2, msg=kind)

    def test_wings_taper_in_one_clean_sweep(self):
        def thick(wing, s):
            ys = [y1 + (y2 - y1) * (s - s1) / (s2 - s1)
                  for (s1, y1), (s2, y2) in zip(wing, wing[1:] + wing[:1]) if min(s1, s2) <= s < max(s1, s2)]
            return max(ys) - min(ys)
        for kind in self.LENGTHS:
            craft = aircraft.SHAPES[kind]
            if not (craft.engine_first and craft.nacelle) or hasattr(craft, "PRIVATE"):
                continue
            wing = [tuple(p) for p in craft.wing]
            cores = [craft.core] + ([craft.OUTER["core"]] if craft.OUTER else [])
            front = max(s for core in cores for s, _ in core)
            aft = front + .55 * (max(s for s, _ in wing) - front)
            a, b = thick(wing, front), thick(wing, aft)
            for share in (.25, .5, .75):       # no flap or kink bulging between the ends
                here = thick(wing, front + share * (aft - front))
                self.assertAlmostEqual(here, a + (b - a) * share, delta=.12 * a, msg=(kind, share))

    def test_twin_jets_carry_their_engines_ahead_of_the_wing(self):
        for kind in self.LENGTHS:
            craft = aircraft.SHAPES[kind]
            if craft.engine_first and craft.nacelle and not craft.OUTER and not hasattr(craft, "PRIVATE"):
                self.assertTrue(craft.ENGINES_LAST, kind)       # and in front of it
                self.assertLessEqual(min(s for s, _ in craft.nacelle), min(s for s, _ in craft.wing) + .1, kind)

    def test_every_design_fits_the_postcard_in_panel_inks(self):
        for kind, livery in aircraft.designs(ONLY):
            art, mask = aircraft.draw(kind, livery, 354, 10)
            self.assertLess(art.width, 372, kind)
            self.assertFalse(set(art.tobytes()) - set(poster.CODES))
            left, top, right, low = mask.getbbox()
            self.assertTrue(left > 0 and top > 0 and right < art.width and low < art.height)

    def test_airlines_get_their_own_paint(self):
        for callsign, kind, livery in (
                ("DAL1", "A21N", "delta"), ("DAL1", "B739", "delta"), ("AAL1", "A321", "american"),
                ("PDT1", "E145", "american-eagle"), ("JIA1", "CRJ9", "american-eagle"),
                ("UAL1", "B789", "united"), ("SWA1", "B738", "southwest"),
                ("FFT1", "A21N", "frontier"), ("AAL1", "B788", "american"),
                ("DAL1", "B712", "delta"), ("EDV1", "CRJ9", "delta-connection"),
                ("AAL1", "E145", ""), ("SWA1", "A320", ""), ("RPA1", "E75L", ""),
                ("JBU1", "BCS3", "jetblue"), ("AAY1", "A319", "allegiant"), ("AAY1", "B38M", "allegiant"),
                ("ASA1", "B739", "alaska"), ("ASA1", "B789", "alaska-787"), ("UPS1", "A306", "ups"), ("FDX1", "B752", "fedex"),
                ("BAW1", "B77W", "british-airways"), ("QTR1", "A359", "qatar"),
                ("BEL515", "A333", "brussels-airlines"), ("RAM218", "B788", "royal-air-maroc"),
                ("RJA279", "B788", "royal-jordanian"), ("SVA35", "B789", "saudia"),
                ("EIN1", "A21N", "aer-lingus"), ("DLH1", "A359", "lufthansa"),
                ("OCN1", "A333", "discover"), ("ICE1", "B38M", "icelandair"), ("ACA1", "B789", "air-canada"),
                ("JZA1", "CRJ9", "air-canada-express"), ("AMX1", "B38M", "aeromexico"),
                ("SCX1", "B738", "sun-country"), ("MXY1", "BCS3", "breeze"),
                ("GTI1", "B744", "atlas"), ("JSX1", "E145", "jsx"), ("FDX1", "MD11", "fedex"),
                ("UAE1", "A388", "emirates"), ("CCA1", "B748", "air-china"),
                ("VIR1", "A35K", "virgin-atlantic"), ("AFR1", "A359", "air-france"),
                ("KLM1", "B78X", "klm"), ("SWR1", "B77W", "swiss"), ("THY1", "B77W", "turkish"),
                ("SIA1", "A359", "singapore"), ("ANA1", "B77W", "ana"), ("KAL1", "B77W", "korean"),
                ("ANZ1", "B789", "air-new-zealand"),
                ("EJA1", "C750", "private"), ("N137ME", "C172", "skyhawk"), ("N180GB", "C180", "skywagon"),
                ("N7SA", "SR22", "cirrus"), ("CNS128", "PC12", "pilatus"),
                ("N728MV", "C208", "caravan"), ("N6848J", "P28A", "cherokee"), ("N1", "BE35", "bonanza"), ("N2BH", "BE36", "bonanza-36"),
                ("N826UP", "B350", "king-air"), ("N944SA", "R44", "robinson"), ("N407NY", "B407", "bell"), ("VOI1", "A20N", "volaris"), ("EVA1", "B77W", "eva-air"),
                ("CAL1", "B77L", "china-airlines"), ("JAL1", "B789", "japan-airlines"),
                ("CPA1", "A359", "cathay-pacific"), ("CPA1", "B748", "cathay-pacific"),
                ("QXE1", "E75L", "alaska"), ("ASA1", "E75L", "alaska"),
                ("AVA1", "A20N", "avianca"), ("CMP1", "B39M", "copa"), ("PAL1", "A35K", "philippine-airlines"),
                ("SJX1", "A359", "starlux"), ("QFA1", "B789", "qantas"), ("TZP1", "B788", "zipair"),
                ("POE1", "E295", "porter"),
                ("SAS1", "A359", "sas"), ("ITY1", "A339", "ita-airways"), ("ELY1", "B789", "el-al"),
                ("WJA1", "B38M", "westjet"), ("HVN1", "A359", "vietnam-airlines"),
                ("CES1", "B77W", "china-eastern"), ("CSN1", "B77W", "china-southern"),
                ("FBU1", "A359", "french-bee"), ("FJI1", "A359", "fiji-airways"),
                ("BWA1", "B38M", "caribbean"), ("LAN1", "B788", "latam"), ("TAM1", "B789", "latam"), ("ETD1", "A35K", "etihad"),
                ("AIC1", "A359", "air-india"), ("TAP1", "A21N", "tap"), ("APZ1", "B789", "air-premia"),
                ("FIN1", "A359", "finnair"), ("KQA1", "B788", "kenya-airways"), ("MSR1", "B789", "egyptair"),
                ("ETH1", "B789", "ethiopian"), ("AEA1", "B789", "air-europa"), ("DJT1", "A21N", "la-compagnie"),
                ("AUA1", "B789", "austrian"), ("IBE1", "A359", "iberia"),
                ("ROU1", "B38M", ""), ("", "A320", "")):
            self.assertEqual(aircraft.livery_for(callsign, aircraft.SHAPES[kind]), livery)
            poster.pack(poster.draw_poster(plane(callsign=callsign, type=kind), {}))

    def test_freight_747_8s_have_the_short_upper_deck(self):
        for livery, high in (("korean", 5.1), ("ups", 4.4)):
            craft = aircraft.shape_worn("B748", livery)
            self.assertAlmostEqual(max(y for s, y in craft.body if s > 21), high, delta=.25)
        self.assertGreater(len(list(aircraft.SHAPES["B748"].window_spots())), 100)
        self.assertLess(len(list(aircraft.shape_worn("B748", "ups").window_spots())), 10)

    def test_a_postcard_can_wear_two_tags(self):
        p, d = plane(type="A388", callsign="UAE1", stamp="now", closest_at=1), {}
        for draw in (poster.draw_poster, vivid.draw):
            for layout in poster.LAYOUTS.values():
                plain = draw(p, d, "A very long place", layout=layout)
                both = draw(dict(p, badge="First Airbus A380-800 Superjumbo"), d, "A very long place",
                            layout=layout)
                box = ImageChops.difference(plain.convert("RGB"), both.convert("RGB")).getbbox()
                self.assertLess(box[3], plain.height * .12)
                self.assertLessEqual(box[2], layout.art[2] * plain.width / layout.width)

    def test_tail_paint_meets_the_fin_without_a_step(self):
        for kind, livery, color in (("A359", "lufthansa", "#003366"), ("A320", "lufthansa", "#003366"),
                                    ("B752", "fedex", "#4d148c"), ("B744", "atlas", "#003366")):
            img, _ = aircraft.draw_color(kind, livery, 1400, 0, "#003a70", "#1c1b1e")
            img, want = img.convert("RGB"), ImageColor.getrgb(color)
            craft, k = aircraft.SHAPES[kind], 1400 / aircraft.SHAPES[kind].length
            rows = [max((x for x in range(0, 560) if img.getpixel((x, y)) == want), default=None)
                    for y in range(8, img.height - 8)]
            rows = [r for r in rows if r is not None][:int((craft.crown - craft.keel + 6) * k)]
            steps = [b - a for a, b in zip(rows, rows[1:])]
            self.assertLess(max(steps), 14, kind + livery)      # never jumps ahead...
            self.assertGreater(min(steps), -14, kind + livery)  # ...or cuts back

    def test_shortened_bodies_do_not_fold_back(self):
        for kind in ("A319", "B737", "CRJ7", "BCS1", "A332"):
            craft = aircraft.SHAPES[kind]
            placed = [(craft.place(s), s) for s, _ in craft.body]
            for (at, s), (nxt, t) in zip(placed, placed[1:]):
                self.assertGreaterEqual((nxt - at) * (t - s), -1e-6, kind)

    def test_the_best_catch_tag_is_gold(self):
        p = plane(type="A388", callsign="UAE1", stamp="now", closest_at=1)
        for draw, gold in ((poster.draw_poster, None), (vivid.draw, (245, 189, 53))):
            for layout in poster.LAYOUTS.values():
                usual, catch = (draw(q, {}, layout=layout).convert("RGB") for q in (p, dict(p, catch=True)))
                at = (round((layout.art[0] + 5) * usual.width / layout.width),
                      round((layout.art[1] + 5) * usual.height / layout.height))
                self.assertLess(max(usual.getpixel(at)), 60)
                red, green, blue = catch.getpixel(at)
                self.assertTrue(red > 180 and green > 150 and blue < 90)
                self.assertIn(catch.getpixel(at), (gold or catch.getpixel(at),))

    def test_wordmarks_are_crisp(self):
        from postcard.drawing import MARKS, hinted
        for name in MARKS:
            if name in ("alaska-tail", "hawaiian-tail", "hawaiian-flowers", "hawaiian-lei",
                        "copa-globe", "pal-sun", "kangaroo", "carnival",
                        "falcon", "falcon-head", "co"):
                continue                 # pictures, never drawn as lettering
            dots = hinted(name, 12)
            self.assertGreater(len(dots), 20, name)
        rows = [y for _, y in hinted("fedex", 14)]
        self.assertEqual(min(rows), 0)                    # no stray pixels below the line
        bottom = [x for x, y in hinted("fedex", 14) if y == 0]
        self.assertGreater(len(bottom), 20)               # and it stands squarely on it
        middles = {middle for _, middle in hinted("delta", 8).values()}
        self.assertEqual(len(middles), 5)                 # each letter climbs in one piece

    def test_private_jets_share_a_shape(self):
        for code in ("C68A", "C700", "C56X", "CL60", "GLF5", "LJ35", "C750"):
            self.assertEqual(aircraft.shape_for(code), "C750", code)
        for code in ("C172", "C130", "C17", "B738", "E170", "EC35", "CRJ2", ""):
            self.assertNotEqual(aircraft.shape_for(code), "C750", code)

    def test_small_planes_share_shapes(self):
        for code, same in (("C152", "C172"), ("C182", "C172"), ("C185", "C180"), ("S22T", "SR22"), ("SR20", "SR22"), ("P28B", "P28A"),
                           ("BE20", "B350"), ("BE33", "BE36"), ("R66", "R44"), ("B06", "B407")):
            self.assertIs(aircraft.SHAPES[aircraft.shape_for(code)], aircraft.SHAPES[same])
        for code in ("C172", "S22T", "PC12"):
            self.assertEqual(poster.kind_of(code), "light")
        self.assertEqual(aircraft.shape_for("M20P"), "")

    def test_regionals_wear_the_colors_of_whoever_sold_the_ticket(self):
        jet = aircraft.SHAPES["E75L"]
        for sold_by, livery in (("AA", "american-eagle"), ("DL", "delta-connection"),
                                ("UA", "united-express"), ("AS", "alaska"), ("", "")):
            self.assertEqual(aircraft.livery_for("RPA4449", jet, sold_by), livery)
        legs = [{"flight": "UA5625"}, {"flight": "UA3574"}, {"flight": 5}, None]
        self.assertEqual(source.FlightSource.sold_by("RPA3574", {"legs": legs}), "UA")
        mixed = {"legs": [{"flight": "UA1"}, {"flight": "AA2"}]}
        self.assertEqual(source.FlightSource.sold_by("RPA9", mixed), "")

    def test_alaskas_partners_go_by_the_right_name(self):
        ticket = {"airline": "Alaska Airlines", "iata": "AS"}
        for callsign, kind, details, name, number in (
                ("QXE2102", "E75L", {"airline": "Horizon Air", "iata": "QX"}, "Alaska Airlines", "AS2102"),
                ("SKW3012", "E75L", {"airline": "SkyWest", "iata": "OO", "sold_by": "AS"}, "Alaska Airlines", "AS3012"),
                ("ASA830", "A332", ticket, "Hawaiian Airlines", "AS830"),
                ("HAL11", "A332", {"airline": "Hawaiian Airlines", "iata": "HA"}, "Hawaiian Airlines", "HA11"),
                ("ASA1", "B738", ticket, "Alaska Airlines", "AS1")):
            p = plane(callsign=callsign, type=kind)
            self.assertEqual(poster.words(p, details)[0], name)
            self.assertEqual(poster.flight_number(p, details), number)
        for kind, livery in (("A332", "hawaiian"), ("A21N", "hawaiian"), ("B712", "hawaiian"),
                             ("B738", "alaska"), ("B789", "alaska-787")):
            self.assertEqual(aircraft.livery_for("ASA1", aircraft.SHAPES[kind], "", kind), livery)

    def test_exports_are_valid_and_can_share_a_page(self):
        ids = []
        for kind, livery in aircraft.designs(ONLY):
            root = ElementTree.fromstring(aircraft.svg(kind, livery))
            ids += [e.get("id") for e in root.iter() if e.get("id")]
        self.assertEqual(len(ids), len(set(ids)))


class SourceTests(unittest.TestCase):
    def ask(self, reply, lat=1.352, lon=103.821, radius=10):
        src = source.FlightSource()
        with mock.patch.object(src, "_get", return_value=reply) as get:
            return src.nearby(lat, lon, radius), get.call_args[0][0]

    def test_exact_location_is_never_sent(self):
        _, path = self.ask({"ac": []}, 1.35217, 103.81984)
        self.assertRegex(path, r"/lat/1\.4/lon/103\.8/dist/\d+$")

    def test_bad_rows_are_dropped_and_text_is_scrubbed(self):
        ok = {"hex": "76cd06", "flight": "SIA1<b>", "t": "A359", "r": "9V'\"", "lat": 1.35,
              "lon": 103.82, "alt_baro": 5000, "gs": 200, "dst": 1}
        rows = [ok, "x", {}, dict(ok, alt_baro="ground"), dict(ok, hex="../../x"),
                dict(ok, lat=None), dict(ok, lat=9.0), dict(ok, alt_baro=True)]
        found, _ = self.ask({"ac": rows})
        self.assertEqual(len(found), 1)
        self.assertEqual((found[0]["callsign"], found[0]["reg"]), ("SIA1B", "9V"))

    def test_hostile_details_are_scrubbed(self):
        src = source.FlightSource()
        for bad in ({}, {"route": ["../", "x"]}, {"route": 5}, {"legs": [None]},
                    {"name": 7, "palette": ["red;", 3], "municipality": "\x1b[31mHi\n"}):
            with mock.patch.object(src, "_get", return_value=bad):
                out = src.details(plane(), 1.35, 103.82)
            self.assertEqual(out["colors"], [])
            self.assertNotIn("\x1b", "".join(v for v in out.values() if isinstance(v, str)))

    PORTS = {"SIN": ("Singapore", 1.35, 103.99), "LHR": ("London", 51.47, -0.45),
             "ORD": ("Chicago", 41.98, -87.90), 
             "DFW": ("Dallas", 32.9, -97.04)}

    def details(self, lat, lon, flight, alt=6000):
        src = source.FlightSource()

        def reply(url):
            name, a, o = self.PORTS.get(url[-3:], ("", None, None))
            return dict(flight, municipality=name, lat=a, lon=o)
        with mock.patch.object(src, "_get", side_effect=reply):
            return src.details(plane(alt=alt), lat, lon)

    def test_headline_is_the_far_end(self):
        flight = {"route": ["LHR", "SIN"]}
        self.assertEqual(self.details(1.35, 103.82, flight)["far"], "London")
        self.assertEqual(self.details(51.5, -0.1, flight)["far"], "Singapore")

    def test_impossible_routes_are_replaced_or_dropped(self):
        flight = {"route": ["SIN", "LHR"], "legs": [{"org": "DFW", "dst": "ORD"}]}
        self.assertEqual(self.details(41.9, -87.8, flight)["far"], "Dallas")
        self.assertEqual(self.details(41.9, -87.8, {"route": ["SIN", "LHR"]})["origin"], "")

    def test_low_planes_use_a_nearby_airport(self):
        flight = {"route": ["LHR", "DFW"]}             # passes over Chicago
        self.assertEqual(self.details(41.9, -87.8, flight, 35000)["far"], "London")
        self.assertEqual(self.details(41.9, -87.8, flight, 900)["far"], "")

    def test_motion_settles_the_direction(self):
        spot = (1.35, 103.99)                          # 10 nm east of the plane
        def row(climb, track, org="", dst="", alt=3000):
            return plane(alt=alt, climb=climb, track=track, lat=1.35, lon=103.82,
                         org=org, dst=dst)
        uses = lambda r, way: source.uses_airport(r, "SIN", spot, way)
        self.assertTrue(uses(row(-800, 90), "in"))                 # no route: judged by eye
        self.assertFalse(uses(row(-800, 270), "in"))               # landing somewhere else
        self.assertTrue(uses(row(900, 270), "out"))
        self.assertFalse(uses(row(0, 90), "either"))
        self.assertTrue(uses(row(-800, 270, "SIN", "LHR"), "in"))  # number reused coming back
        self.assertTrue(uses(row(0, 90, "LHR", "SIN", 30000), "in"))
        self.assertFalse(uses(row(-800, 90, "LHR", "SYD"), "in"))
        self.assertFalse(uses(dict(row(-800, 90), org=None), "in"))

    def test_route_agrees_with_climb(self):
        flight = {"legs": [{"org": "SIN", "dst": "LHR"}, {"org": "DFW", "dst": "SIN"}]}
        src = source.FlightSource()

        def reply(url):
            name, a, o = self.PORTS.get(url[-3:], ("", None, None))
            return dict(flight, municipality=name, lat=a, lon=o)
        with mock.patch.object(src, "_get", side_effect=reply):
            down = src.details(plane(climb=-900, lat=1.35, lon=103.82), 1.35, 103.82)
            up = src.details(plane(climb=900, lat=1.35, lon=103.82), 1.35, 103.82)
        self.assertEqual((up["org"], up["dst"]), ("SIN", "LHR"))
        self.assertEqual((down["org"], down["dst"]), ("DFW", "SIN"))

    def test_city_names(self):
        for code, given, want in (
                ("JFK", "New York", "New York"), ("IAD", "Dulles", "Washington"),
                ("STN", "London, Essex", "London"), ("MXP", "Ferno (VA)", "Milan"),
                ("CDG", "Paris (Roissy-en-France, Val-d'Oise)", "Paris"),
                ("OSL", "Oslo (Gardermoen)", "Oslo"), ("PVD", "Providence/Warwick", "Providence"),
                ("CVG", "Cincinnati / Covington", "Cincinnati"), ("RFD", "Chicago/Rockford", "Rockford"),
                ("PBI", "", "West Palm Beach"), ("EWR", "Newark", "Newark"), ("XYZ", "", "XYZ")):
            self.assertEqual(cities.city(code, given), want)
        self.assertEqual(cities.with_code("New York", "LGA"), "New York (LGA)")
        for code in ("EWR", "BOS", "", None):
            self.assertEqual(cities.with_code("Somewhere", code), "Somewhere")

    def test_shared_cities_show_the_airport_in_the_route_only(self):
        src = source.FlightSource()
        ports = {"JFK": ("New York", 40.64, -73.78), "IAD": ("Dulles", 38.94, -77.46)}

        def reply(url):
            name, a, o = ports.get(url[-3:], ("", None, None))
            return {"route": ["JFK", "IAD"], "municipality": name, "lat": a, "lon": o, "iata": url[-3:]}
        with mock.patch.object(src, "_get", side_effect=reply):
            d = src.details(plane(alt=20000), 39.9, -75.2)
        headline, line, _ = poster.words(plane(), d)
        self.assertEqual(line, "New York (JFK) to Washington (IAD)")
        self.assertIn(headline, ("New York", "Washington"))

    def test_clean(self):
        self.assertEqual(clean("a\x00b\u202e  c\n" + "z" * 99, 6), "ab czz")


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.s = Store(":memory:")

    def test_one_visit_is_one_row_at_its_closest(self):
        now = int(time.time())
        for i, dist in enumerate((8, 2, 6)):
            self.s.record([plane(dist=dist)], now - 300 + i * 60)
        rows = self.s.recent()
        self.assertEqual([(r["dist"], r["closest_at"]) for r in rows], [(2, now - 240)])

    def test_older_files_are_upgraded(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "flights.db")
            old = sqlite3.connect(path)
            old.execute("CREATE TABLE seen (id INTEGER PRIMARY KEY, hex TEXT, callsign TEXT, "
                        "type TEXT, reg TEXT, alt INTEGER, speed INTEGER, dist REAL, "
                        "closest_at INTEGER, last_at INTEGER, drawn INTEGER DEFAULT 0)")
            old.execute("INSERT INTO seen(hex,callsign,type,alt,dist,closest_at,last_at) "
                        "VALUES('76cd06','SIA1','A359',5000,2,?,?)", (time.time(),) * 2)
            old.commit()
            old.close()
            for _ in range(2):
                store = Store(path)
                store.record([plane("aaaaaa", "SIA2")])
                self.assertEqual(store.count(), 2)
                store.db.close()

    def test_filter_pick_and_expiry(self):
        now = int(time.time())
        self.s.record([plane(), plane("abc123", "N123AB", 0.1)], now)
        def pick():
            return self.s.pick("airliners", now, None, Rarity(self.s.tally()).score)
        self.assertEqual(pick()["callsign"], "SIA123")
        self.s.mark_drawn(pick()["id"])
        self.assertIsNone(pick())
        self.s.record([], now + 31 * 86400)
        self.assertEqual(self.s.count("all", 0), 0)


class SettingsTests(unittest.TestCase):
    def test_rejects_nonsense(self):
        for bad in ({"lat": "nan", "lon": "0"}, {"lat": "91", "lon": "0"}, {"lat": "1"},
                    {"radius_nm": "999"}, {"theme": "x"}, {"hours_between": "5"},
                    {"airport": "<b>"}, {"airport": "TOOLONG"}, {"way": "up"},
                    {"min_ft": "5000", "max_ft": "4000"}, {"max_ft": "-1"}, {"screen": "tv"}, {"lcd_model": "z"}, {"orientation": "tilted"}):
            with self.assertRaises(Invalid):
                validate(bad)

    def test_password(self):
        with tempfile.TemporaryDirectory() as folder:
            s = Settings(folder)
            self.assertFalse(s.check_password(""))
            with self.assertRaises(Invalid):
                s.set_password("short")
            s.set_password("correct horse")
            self.assertTrue(s.check_password("correct horse"))
            self.assertFalse(s.check_password("correct horsf"))
            self.assertEqual(stat.S_IMODE(os.stat(s.password_path).st_mode), 0o600)
            with open(s.password_path) as fh:
                self.assertNotIn("correct", fh.read())


class AppTests(unittest.TestCase):
    def make(self, panel=None, src=None):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.now = time.mktime((2026, 6, 1, 12, 0, 0, 0, 0, -1))
        app = App(folder.name, panel or FakePanel(), src or FakeSource([plane()]),
                  clock=lambda: self.now)
        app.settings.save(GOOD)
        return app

    def test_draws_on_time_then_waits(self):
        app = self.make()
        self.assertFalse(app.draw_if_due())             # nothing seen yet
        app.listen_once()
        self.assertTrue(app.draw_if_due())
        self.assertTrue(app.has_picture())
        app.store.record([plane("aaaaaa", "SIA9")], self.now)
        self.assertFalse(app.draw_if_due())
        self.now += 6 * 3600
        self.assertTrue(app.draw_if_due())

    def test_button_never_beats_screen_rest(self):
        app = self.make()
        app.store.record([plane(), plane("aaaaaa", "SIA9")], self.now)
        self.assertTrue(app.draw_if_due())
        app.request_draw()
        self.now += 100
        self.assertFalse(app.draw_if_due())
        self.now += 81
        self.assertTrue(app.draw_if_due())

    def test_quiet_hours(self):
        self.assertTrue(in_quiet_hours(23, 22, 7) and in_quiet_hours(3, 22, 7))
        self.assertFalse(in_quiet_hours(7, 22, 7) or in_quiet_hours(5, 5, 5))
        app = self.make()
        self.now += 11 * 3600
        app.listen_once()
        self.assertFalse(app.draw_if_due())
        app.request_draw()
        self.assertTrue(app.draw_if_due())

    def test_broken_screen_is_retried_slowly(self):
        app = self.make(FakePanel(broken=True))
        app.listen_once()
        with self.assertRaises(PanelError):
            app.draw_if_due()
        self.assertFalse(app.draw_if_due())
        self.now += 599
        self.assertFalse(app.draw_if_due())
        self.now += 2
        app.panel.broken = False
        self.assertTrue(app.draw_if_due())

    def live(self, **settings):
        app = self.make()
        app.settings.save(dict(GOOD, hours_between=0, **settings))
        return app

    def test_live_waits_for_the_closest_point_then_two_minutes(self):
        app = self.live()
        app.source.planes = [plane(dist=8)]
        self.assertEqual(app.listen_once(), 20)
        self.assertFalse(app.draw_if_due())             # still on its way
        self.now += 20
        app.source.planes = [plane(dist=5)]
        app.listen_once()
        self.assertFalse(app.draw_if_due())
        self.now += 20
        app.source.planes = [plane(dist=6)]
        app.listen_once()
        self.assertTrue(app.draw_if_due())              # it has passed
        app.source.planes = [plane("aaaaaa", "SIA9", 1), plane(dist=7)]
        self.now += 119
        app.rest = 3                                    # as on a laptop
        app.listen_once()
        self.assertFalse(app.draw_if_due())
        self.now += 2
        self.assertTrue(app.draw_if_due())
        self.now += 130
        app.listen_once()
        self.assertFalse(app.draw_if_due())             # never the same visit twice

    def test_live_prefers_the_special_plane(self):
        app = self.live()
        app.store.record([plane("aaaaaa", "AAL9", 1, type="A321"),
                          plane("bbbbbb", "BAW6", 2, type="A35K")], self.now)
        self.assertTrue(app.draw_if_due())
        self.assertEqual(app.status, "Drew BAW6.")

    def test_special_planes_cut_in_on_an_lcd_only(self):
        for screen, cuts in (("lcd", True), ("eink", False)):
            app = self.live(screen=screen)
            app.store.record([plane("aaaaaa", "AAL9", 1, type="A321")], self.now)
            self.assertTrue(app.draw_if_due())
            self.now += 20
            app.store.record([plane("bbbbbb", "BAW6", 1, type="A35K"),
                              plane("cccccc", "AAL8", 1, type="A321")], self.now)
            self.assertFalse(app.draw_if_due())         # too soon even for that
            self.now += 15
            self.assertEqual(app.draw_if_due(), cuts)
            self.now += 40
            self.assertFalse(app.draw_if_due())         # the ordinary one waits

    def test_a_flight_picked_by_hand_shows_as_it_is_now_and_stays(self):
        app = self.live(screen="lcd", max_ft=9000)
        app.source.planes = [plane("aaaaaa", "AAL9", 1, type="A321", alt=2000)]
        app.listen_once()
        self.assertTrue(app.draw_if_due())
        self.now += 20
        app.source.planes = [plane("aaaaaa", "AAL9", 4, type="A321", alt=7000),
                             plane("bbbbbb", "BAW6", 1, type="A35K")]
        app.listen_once()
        row = next(r for r in app.overhead() if r["callsign"] == "AAL9")
        self.assertEqual((row["alt"], row["now_dist"]), (7000, 4))
        app.request_flight(row["id"])
        self.assertTrue(app.draw_if_due())
        shown = json.loads(app.store.get("last_shown"))[0]
        self.assertEqual((shown["callsign"], shown["alt"], shown["closest_at"]),
                         ("AAL9", 7000, int(self.now)))
        self.assertEqual(app.shown_id(), row["id"])
        self.now += 100
        self.assertFalse(app.draw_if_due())             # even a special one waits
        self.now += 21                                  # two minutes in all
        app.listen_once()
        self.assertTrue(app.draw_if_due())
        self.assertEqual(app.status, "Drew BAW6.")
        self.assertIn("no longer", app.request_flight(999))

    def test_it_says_what_it_is_doing(self):
        app = self.live(screen="lcd", airport="ORD", way="in", max_ft=9000)
        app.source.airport = lambda code: ("Chicago", (1.35, 103.99), "ORD")
        said = lambda: dict(app.doing())
        self.assertEqual(said()["Listening"], "Starting up")
        self.assertEqual(said()["Looking for"], "Airline flights arriving at ORD, below 9,000 ft, within 10 nm")
        app.source.details = lambda *_: dict(source.DEMO[0][1], origin="London", org="LHR",
                                                 destination="Chicago", dst="ORD", iata="SQ")
        app.source.planes = [plane(dist=8)]
        app.listen_once()
        self.now += 5
        self.assertEqual(said()["Listening"], "1 plane overhead, checked 5 s ago")
        self.assertEqual(said()["Coming up"], "SQ123, London (LHR) to Chicago (ORD), 8.0 nm away")
        self.assertEqual(said()["Next"], "Waiting for a plane to come close")
        app.request_flight(app.overhead()[0]["id"])
        self.assertEqual(said()["Next"], "Drawing now")
        self.assertTrue(app.draw_if_due())
        self.now += 60
        self.assertEqual(said()["On screen"], "SQ123, London (LHR) to Chicago (ORD), for 1 min 0 s")
        self.assertEqual(said()["Next"], "Keeping the flight you picked for 1 min 0 s")
        self.assertEqual([what for _, what in app.recent],
                         ["Drew SQ123, London (LHR) to Chicago (ORD) (you picked it)", "You picked SQ123, London (LHR) to Chicago (ORD)"])
        self.now += 61
        self.assertEqual(said()["Next"], "Waiting for a plane to come close")
        app.source.error = source.Unavailable("HTTP 503", 900)
        app.listen_once()
        self.assertIn("HTTP 503", said()["Trouble"])
        app.source.error = None
        app.listen_once()
        self.assertNotIn("Trouble", said())

    def test_best_catch_comes_back_when_it_is_quiet(self):
        app = self.live(screen="lcd")
        start = self.now
        app.store.record([plane("aaaaaa", "BAW6", 1, type="A35K")], self.now)
        self.assertTrue(app.draw_if_due())
        self.now += 200
        app.store.record([plane("bbbbbb", "AAL9", 1, type="A321")], self.now)
        self.assertTrue(app.draw_if_due())
        self.now += 500
        self.assertFalse(app.draw_if_due())             # not quiet for long enough
        self.now += 101
        self.assertTrue(app.draw_if_due())
        shown = json.loads(app.store.get("last_shown"))[0]
        self.assertEqual((shown["callsign"], shown["closest_at"]), ("BAW6", int(start)))
        self.assertEqual(shown["badge"], "")
        self.assertTrue(poster.stamp(shown).startswith("Seen: "))
        self.assertEqual(poster.tag(shown, "Home"), "TODAY'S BEST CATCH")
        self.assertIn("(today's best catch)", dict(app.doing())["On screen"])
        self.assertIn("BAW6", dict(app.doing())["Best today"])
        self.now += 5000
        self.assertFalse(app.draw_if_due())             # once is enough
        app.store.record([plane("cccccc", "AAL8", 1, type="A321")], self.now)
        self.assertTrue(app.draw_if_due())              # and any live plane beats it
        self.assertEqual(app.status, "Drew AAL8.")

    def test_no_best_catch_on_an_ordinary_day_or_the_day_after(self):
        app = self.live(screen="lcd")
        app.store.record([plane("bbbbbb", "AAL9", 1, type="A321")], self.now)
        self.assertIsNone(app.best_catch(app.settings.load(), self.now))
        app.store.record([plane("aaaaaa", "BAW6", 1, type="A35K")], self.now)
        self.assertEqual(app.best_catch(app.settings.load(), self.now)["callsign"], "BAW6")
        self.assertIsNone(app.best_catch(app.settings.load(), self.now + 86400))

    def test_firsts_are_noted_once_and_only_after_learning(self):
        app = self.live(screen="lcd")
        details = lambda row, *_: {"airline": "Airline " + row["callsign"][:3], "type_name": "Type " + row["type"]}
        app.source.details = details

        def hear(hex_, callsign, kind):
            self.now += 1
            app.source.planes = [plane(hex_, callsign, 1, type=kind)]
            app.listen_once()
            return app.first(app.overhead()[0])
        self.assertEqual(hear("aaaaaa", "AAL9", "A321"), "")        # everything is new today
        self.now += 4 * 86400
        self.assertEqual(hear("bbbbbb", "AAL8", "A321"), "")
        self.assertEqual(hear("cccccc", "ENY8", "A321"), "")        # a regional is not a new airline
        self.assertEqual(hear("dddddd", "BAW6", "A35K"), "First Airline BAW")
        self.assertGreater(app.special(app.overhead()[0]), app.rarity().score(app.overhead()[0]) + 1)
        self.assertTrue(app.draw_if_due())
        self.assertEqual(json.loads(app.store.get("last_shown"))[0]["badge"], "First Airline BAW")
        self.assertEqual(hear("eeeeee", "AAL7", "B789"), "First Type B789")
        self.now += 40 * 86400                          # long after sightings are deleted
        self.assertEqual(hear("ffffff", "BAW7", "A35K"), "")

    def test_live_never_beats_screen_rest(self):
        app = self.live()
        app.store.record([plane(dist=1)], self.now)
        self.assertTrue(app.draw_if_due())
        self.now += 179
        app.store.record([plane("aaaaaa", "SIA9", 1)], self.now)
        self.assertFalse(app.draw_if_due())
        self.now += 1
        self.assertTrue(app.draw_if_due())

    def test_switching_to_the_lcd_repaints_the_same_plane(self):
        app = self.make()
        app.listen_once()
        self.assertTrue(app.draw_if_due())
        self.now += 181
        self.assertFalse(app.draw_if_due())             # e-ink keeps its picture
        app.settings.save(dict(GOOD, screen="lcd"))
        self.assertTrue(app.draw_if_due())
        self.assertEqual(app.panel.frames[-1].size, (320, 480))
        with Image.open(app.picture_path) as picture:
            self.assertEqual(picture.size, (640, 960))
        self.now += 4
        self.assertFalse(app.draw_if_due())
        app.settings.save(GOOD)
        self.assertFalse(app.draw_if_due())             # e-ink still gets its rest
        self.now += 180
        self.assertTrue(app.draw_if_due())
        self.assertEqual(len(app.panel.frames[-1]), FRAME_BYTES)

    def test_turning_the_picture_repaints_it(self):
        app = self.make()
        app.listen_once()
        self.assertTrue(app.draw_if_due())
        for change in ({"orientation": "landscape"}, {"orientation": "landscape", "turn": "flipped"}):
            self.now += 181
            app.settings.save(dict(GOOD, **change))
            self.assertTrue(app.draw_if_due())
            self.assertEqual(len(app.panel.frames[-1]), FRAME_BYTES)
        self.assertEqual(len(set(app.panel.frames)), 3)
        self.now += 181
        self.assertFalse(app.draw_if_due())

    def test_lcd_needs_no_rest_but_e_ink_does(self):
        app = self.make()
        app.settings.save(dict(GOOD, screen="lcd"))
        app.store.record([plane(), plane("aaaaaa", "SIA9")], self.now)
        self.assertTrue(app.draw_if_due())
        app.request_draw()
        self.now += 4
        self.assertTrue(app.draw_if_due())

    def test_lcd_goes_black_in_quiet_hours(self):
        app = self.make()
        app.settings.save(dict(GOOD, screen="lcd"))
        app.store.record([plane(), plane("aaaaaa", "SIA9")], self.now)
        app.draw_if_due()
        self.now += 11 * 3600                            # 23:00
        frames = app.panel.frames
        self.assertFalse(app.draw_if_due())
        self.assertEqual(frames[-1].getextrema(), ((0, 0),) * 3)
        shown = len(frames)
        app.draw_if_due()
        self.assertEqual(len(frames), shown)            # black once, not over and over
        app.store.record([plane("bbbbbb", "SIA7")], self.now)
        app.request_draw()
        self.assertTrue(app.draw_if_due())              # asked: lights up for a while
        self.now += 300
        app.draw_if_due()
        self.assertNotEqual(frames[-1].getextrema(), ((0, 0),) * 3)
        self.now += 400
        app.draw_if_due()
        self.assertEqual(frames[-1].getextrema(), ((0, 0),) * 3)
        self.now += 8 * 3600                             # morning
        self.assertTrue(app.draw_if_due())
        self.assertNotEqual(frames[-1].getextrema(), ((0, 0),) * 3)

    def test_lcd_picture_returns_after_a_restart(self):
        app = self.make()
        app.settings.save(dict(GOOD, screen="lcd"))
        app.listen_once()
        self.assertTrue(app.draw_if_due())
        again = App(os.path.dirname(app.picture_path), FakePanel(), app.source,
                    clock=lambda: self.now)
        self.now += 4
        self.assertTrue(again.draw_if_due())
        self.now += 4
        self.assertFalse(again.draw_if_due())

    def test_live_ignores_old_flights_and_quiet_hours(self):
        app = self.live()
        app.store.record([plane(dist=1)], self.now)
        self.now += 600
        self.assertFalse(app.draw_if_due())
        self.now += 11 * 3600
        app.store.record([plane("aaaaaa", "SIA9", 1)], self.now)
        self.assertFalse(app.draw_if_due())

    def test_height_filter(self):
        app = self.live(min_ft=1000, max_ft=5000)
        app.store.record([plane(dist=1), plane("aaaaaa", "SIA8", 1, alt=900)], self.now)
        self.assertFalse(app.draw_if_due())
        app.store.record([plane("bbbbbb", "SIA9", 1, alt=3000)], self.now)
        self.assertTrue(app.draw_if_due())

    def test_airport_filter(self):
        app = self.live(airport="WSSS", way="in")
        trips = {"SIA1": ("LHR", "SIN"), "SIA2": ("SIN", "LHR"), "SIA3": ("LHR", "SYD")}
        app.source.airport = lambda code: ("Singapore", (1.35, 103.99), "SIN")
        app.source.details = lambda row, lat, lon: dict(zip(("org", "dst"), trips[row["callsign"]]))
        app.source.planes = [plane("%06d" % i, "SIA%d" % i, 1) for i in (1, 2, 3)]
        app.listen_once()
        names = lambda way: [r["callsign"] for r in app.store.recent(
            since=0, keep=app.wanted_flight(dict(app.settings.load(), way=way)))]
        self.assertEqual(names("in"), ["SIA1"])
        self.assertEqual(names("out"), ["SIA2"])
        self.assertEqual(sorted(names("either")), ["SIA1", "SIA2"])

    def test_unknown_airport_says_so(self):
        app = self.live(airport="XQZ")
        app.source.airport = lambda code: (code, None, code)
        app.source.details = lambda row, lat, lon: {}
        app.listen_once()
        self.assertIn("No airport called XQZ", app.status)
        self.assertFalse(app.draw_if_due())

    def test_outage(self):
        app = self.make()
        app.listen_once()
        app.source.error = source.Unavailable("HTTP 503", 900)
        self.assertEqual(app.listen_once(), 900)
        self.assertFalse(app.draw_if_due())
        app.request_draw()                              # asked: draw with less detail
        self.assertTrue(app.draw_if_due())


class RarityTests(unittest.TestCase):
    SKY = [("AAL1", "A321", 400), ("PDT5", "E145", 200), ("FFT2", "A20N", 250), ("DAL3", "B739", 120),
           ("AMX6", "B38M", 6), ("BAW6", "A35K", 6), ("N12A", "C172", 40)]

    def score(self, callsign, kind, sky=None):
        return Rarity(self.SKY if sky is None else sky).score({"callsign": callsign, "type": kind})

    def test_big_and_uncommon_come_first(self):
        order = [("BAW66", "A35K"), ("AMX608", "B38M"), ("DAL33", "B739"), ("FFT22", "A20N"),
                 ("AAL11", "A321")]
        self.assertEqual(sorted(order, key=lambda f: -self.score(*f)), order)
        self.assertGreater(self.score("AAL11", "B789"), self.score("FFT22", "A20N"))

    def test_regionals_count_as_their_airline(self):
        same = [(c.replace("PDT", "AAL"), kind, count) for c, kind, count in self.SKY]
        self.assertEqual(self.score("PDT5900", "E145"), self.score("PDT5900", "E145", same))

    def test_a_new_sky_has_no_favorites_but_size(self):
        self.assertEqual(self.score("AAL11", "A321", []), self.score("AMX608", "B38M", []))
        self.assertGreater(self.score("AAL11", "B772", []), self.score("AMX608", "B38M", []))

    def test_an_airline_with_no_livery_gets_no_head_start(self):
        self.assertLess(self.score("XQZ5", "B77W"), self.score("AAL11", "A321"))
        self.assertLess(self.score("XQZ5", "B77W", []), self.score("AAL11", "A321", []))
        self.assertEqual(Rarity(self.SKY).reason({"callsign": "XQZ5", "type": "B77W"}), "")
        partner = {"callsign": "SKW9", "type": "E75L"}
        self.assertEqual(Rarity(self.SKY).score(partner), 0)
        self.assertGreater(Rarity(self.SKY).score(dict(partner, details='{"sold_by": "UA"}')), 0)

    def test_private_jets_are_not_rare_airlines(self):
        self.assertLess(self.score("EJA917", "C68A"), self.score("FFT22", "A20N"))
        self.assertEqual(Rarity(self.SKY).reason({"callsign": "EJA917", "type": "C68A"}), "")

    def test_reasons(self):
        rarity = Rarity(self.SKY)
        for callsign, kind, want in (("AAL11", "B789", "Big jet"), ("AMX608", "B38M", "Rare here"),
                                     ("AAL11", "A321", ""), ("N12AB", "C172", ""), ("", "", "")):
            self.assertEqual(rarity.reason({"callsign": callsign, "type": kind}), want)
        self.assertEqual(Rarity().reason({"callsign": "AMX608", "type": "B38M"}), "")


class LcdTests(unittest.TestCase):
    class Hardware:
        def __init__(self): self.sent, self.released = [], False
        def reset(self, level): pass
        def sleep(self, seconds): pass
        def send(self, is_data, data): self.sent.append((is_data, bytes(data)))
        def release(self): self.released = True

    def test_colors_become_the_lcds_own_bytes(self):
        for color, want in (((255, 0, 0), b"\xf8\x00"), ((0, 255, 0), b"\x07\xe0"),
                            ((0, 0, 255), b"\x00\x1f"), ((0, 0, 0), b"\x00\x00"),
                            ((255, 255, 255), b"\xff\xff")):
            raw = lcd.to_565(Image.new("RGB", (320, 480), color))
            self.assertEqual(len(raw), 320 * 480 * 2)
            self.assertEqual(set(raw[i:i + 2] for i in range(0, 4000, 2)), {want}, color)
        with self.assertRaises(ValueError):
            lcd.to_565(Image.new("RGB", (400, 600)))

    def test_start_up_happens_once(self):
        hw = self.Hardware()
        screen = lcd.Lcd("a", False, hw)
        for _ in range(2):
            screen.show(Image.new("RGB", (320, 480)))
        commands = [d for is_data, d in hw.sent if not is_data]
        self.assertTrue(all(len(c) == 2 and c[0] == 0 for c in commands))   # sent as 16 bits
        self.assertEqual([c[1] for c in commands].count(0x11), 1)
        self.assertEqual([c[1] for c in commands].count(0x2C), 2)
        pixels = [d for is_data, d in hw.sent if is_data and len(d) > 100]
        self.assertEqual(sum(map(len, pixels)), 2 * 320 * 480 * 2)
        self.assertLessEqual(max(map(len, pixels)), 4096)

    def test_flipping_and_models(self):
        for flipped, want in ((False, 0x88), (True, 0x48)):
            for model in lcd.MODELS:
                hw = self.Hardware()
                lcd.Lcd(model, flipped, hw).show(Image.new("RGB", (320, 480)))
                at = hw.sent.index((0, b"\x00\x36"))
                self.assertEqual(hw.sent[at + 1], (1, bytes((0, want))))

    def test_only_one_screen_holds_the_pins(self):
        hw, made = self.Hardware(), []
        eink, color = dict(DEFAULTS), dict(DEFAULTS, screen="lcd")
        with mock.patch("postcard.lcd.LcdHardware", lambda: hw), \
                mock.patch("postcard.panel.PiHardware", lambda: made.append(1)):
            screens = Screens()
            first = screens.select(color)
            self.assertIs(screens.select(color), first)
            self.assertFalse(hw.released)
            screens.select(eink)
        self.assertTrue(hw.released)
        self.assertEqual(made, [1])


class VividTests(unittest.TestCase):
    def test_every_theme_and_kind_draws(self):
        kinds = ("A20N", "B744", "C172", "EC35", "DH8D", "A388", "MD88", "")
        for theme in vivid.THEMES:
            for kind in kinds:
                img = vivid.draw(plane(type=kind), {"colors": ["#ffffff", "#aa1122"]}, "Home", theme)
                self.assertEqual((img.mode, img.size), ("RGB", (640, 960)))
            wide = vivid.draw(plane(type=kinds[0]), {}, "Home", theme, poster.LANDSCAPE)
            self.assertEqual(wide.size, (960, 640))
            self.assertEqual(len(lcd.to_565(wide.reduce(2))), 320 * 480 * 2)

    def test_accent_shows_up_on_white(self):
        rng = mock.Mock(choice=lambda c: c[0])
        self.assertEqual(vivid.accent_for({"colors": ["#ffffff", "#123456"]}, rng), "#123456")
        self.assertEqual(vivid.accent_for({}, rng), "#b3262e")


class PanelTests(unittest.TestCase):
    class Hardware:
        def __init__(self, stuck_after=None):
            self.sent, self.is_open, self.stuck = [], False, stuck_after

        def open(self): self.is_open = True
        def close(self): self.is_open = False
        def reset(self, level): pass
        def send(self, is_data, data): self.sent.append((is_data, data))
        def sleep(self, seconds): pass
        def ready(self): return self.stuck is None or (0, self.stuck) not in self.sent

    def test_full_sequence(self):
        hw = self.Hardware()
        Panel(hw).show(b"\x11" * FRAME_BYTES)
        codes = [d[0] for is_data, d in hw.sent if not is_data]
        self.assertEqual(codes[-6:], [0x10, 0x04, 0x06, 0x12, 0x02, 0x07])
        self.assertFalse(hw.is_open)

    def test_stuck_screen_gives_up_and_powers_down(self):
        hw = self.Hardware(stuck_after=b"\x12")
        with self.assertRaises(PanelError):
            Panel(hw).show(b"\x11" * FRAME_BYTES)
        self.assertIn((0, b"\x02"), hw.sent)
        self.assertFalse(hw.is_open)


class WebTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.app = App(folder.name, NoPanel(), FakeSource())
        self.app.settings.set_password("correct horse")
        self.server = web.Server(("127.0.0.1", 0), self.app)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def ask(self, method, path, form=None, cookie="", origin="same", length=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        self.addCleanup(c.close)
        headers = {"Cookie": cookie}
        if origin:
            headers["Origin"] = "http://127.0.0.1:%d" % self.port if origin == "same" else origin
        if length:
            headers["Content-Length"] = str(length)
        c.request(method, path, urlencode(form) if form is not None else None, headers)
        r = c.getresponse()
        return r.status, r.read().decode("utf-8", "replace"), r

    def login(self):
        code, _, r = self.ask("POST", "/login", {"password": "correct horse"})
        self.assertEqual(code, 303)
        raw = r.getheader("Set-Cookie")
        self.assertIn("HttpOnly", raw)
        self.assertIn("SameSite=Strict", raw)
        return raw.split(";")[0]

    def test_nothing_without_a_password(self):
        self.app.settings.save(dict(GOOD, place="SecretSpot"))
        self.assertNotIn("SecretSpot", self.ask("GET", "/")[1])
        self.assertEqual(self.ask("GET", "/current.png")[0], 401)
        for path in ("/frame", "/state"):
            self.assertEqual(self.ask("GET", path)[0], 401)
        self.assertEqual(self.ask("GET", "/settings")[0], 401)
        for path in ("/draw", "/settings", "/show"):
            self.assertEqual(self.ask("POST", path, {})[0], 401)
        self.assertFalse(self.app.wanted.is_set())

    def test_settings_and_escaping(self):
        cookie = self.login()
        self.app.store.record([plane(callsign="<script>x")], time.time())
        form = dict(lat="1.3", lon="103.8", place="<b>'Hi", radius_nm="5", hours_between="4",
                    quiet_from="1", quiet_to="2", show="all", theme="day")
        code, _, reply = self.ask("POST", "/settings", form, cookie)
        self.assertEqual((code, reply.getheader("Location")), (303, "/settings?saved"))
        body = self.ask("GET", "/settings?saved", cookie=cookie)[1]
        self.assertIn("Saved.", body)
        self.assertIn("Last saved", body)
        self.assertIn("autocomplete=off", body)
        self.assertEqual(self.app.settings.load()["radius_nm"], 5)
        self.assertNotIn("<script>", body)
        self.assertNotIn("<b>", body)
        code, body, _ = self.ask("POST", "/settings", dict(form, lat="<x", radius_nm="9"), cookie)
        self.assertEqual(code, 400)
        self.assertIn("value='&lt;x'", body)          # what was typed is kept, safely
        self.assertIn("value='9'", body)
        live = dict(form, screen="lcd", lcd_model="b", turn="flipped", orientation="landscape", hours_between="0", airport="sin", way="either", min_ft="", max_ft="9000")
        self.assertEqual(self.ask("POST", "/settings", live, cookie)[0], 303)
        saved = self.app.settings.load()
        self.assertEqual([saved[k] for k in ("hours_between", "airport", "way", "min_ft", "max_ft")],
                         [0, "SIN", "either", None, 9000])
        self.assertEqual([saved[k] for k in ("screen", "lcd_model", "turn", "orientation")],
                         ["lcd", "b", "flipped", "landscape"])
        body = self.ask("GET", "/settings", cookie=cookie)[1]
        for want in ("value='lcd' selected", "value='0' selected", "value='landscape' selected",
                     "value='SIN'", "value='9000'", "value='b' selected"):
            self.assertIn(want, body)

    def test_other_websites_cannot_press_buttons(self):
        cookie = self.login()
        for origin in ("http://evil.example", None, "null"):
            self.assertEqual(self.ask("POST", "/draw", {}, cookie, origin)[0], 403)
        self.assertFalse(self.app.wanted.is_set())
        self.assertEqual(self.ask("POST", "/draw", {}, cookie)[0], 303)
        self.assertTrue(self.app.wanted.is_set())

    def test_the_sky_list(self):
        cookie = self.login()
        self.assertIn("set where you are", self.ask("GET", "/", cookie=cookie)[1])
        self.app.settings.save(dict(GOOD, max_ft=5000))
        self.app.source.planes = [plane("aaaaaa", "AAL<9>", 1, type="A321", alt=7000),
                                  plane("bbbbbb", "BAW6", 2, type="A35K", alt=3000)]
        self.app.source.details = lambda row, *_: (
            {} if row["hex"] == "aaaaaa" else
            {"org": "LHR", "dst": "ORD", "origin": "London", "destination": "Chicago<b>",
             "far": "London", "airline": "British Airways", "iata": "BA", "type_name": "A350"})
        self.app.listen_once()
        body = self.ask("GET", "/", cookie=cookie)[1]
        self.assertIn("In the sky now: 2", body)
        self.assertIn("London (LHR) to Chicago&lt;b&gt; (ORD)", body)
        self.assertIn("British Airways \u2022 BA6 \u2022 A350 \u2022 3,000 ft", body)
        self.assertNotIn("<9>", body)
        self.assertIn("Big jet", body)
        self.assertLess(body.index("London"), body.index("outside your filters"))
        row = next(r for r in self.app.overhead() if r["callsign"] == "BAW6")
        self.assertEqual(self.ask("POST", "/show", {"id": row["id"]}, cookie)[0], 303)
        self.assertEqual(self.app.chosen, row["id"])
        for bad in ("", "x", "-1", "1;drop", "9" * 40):
            self.assertEqual(self.ask("POST", "/show", {"id": bad}, cookie)[0], 400)

    def test_the_borderless_view(self):
        cookie = self.login()
        self.app.settings.save(dict(GOOD, screen="lcd", quiet_from=0, quiet_to=0))
        self.app.source.planes = [plane()]
        self.app.listen_once()
        self.assertTrue(self.app.draw_if_due())
        body = self.ask("GET", "/frame", cookie=cookie)[1]
        state = json.loads(self.ask("GET", "/state", cookie=cookie)[1])
        self.assertIn("current.png?" + state["picture"], body)
        self.assertFalse(state["dark"])
        self.assertNotIn("<nav", body)
        code, script, reply = self.ask("GET", "/page.js")
        self.assertEqual(code, 200)
        self.assertIn("requestFullscreen", script)
        policy = reply.getheader("Content-Security-Policy")
        self.assertIn("script-src 'self'", policy)
        self.assertNotIn("unsafe", policy)

    def test_guessing_is_limited(self):
        for _ in range(5):
            self.assertEqual(self.ask("POST", "/login", {"password": "nope"})[0], 401)
        self.assertEqual(self.ask("POST", "/login", {"password": "correct horse"})[0], 429)

    def test_logout_and_size_limit(self):
        cookie = self.login()
        self.ask("POST", "/logout", {}, cookie)
        self.assertEqual(self.ask("POST", "/draw", {}, cookie)[0], 401)
        self.assertEqual(self.ask("POST", "/login", {}, length=10 ** 9)[0], 413)

    def test_laptop_mode_is_private_to_this_computer(self):
        server = web.Server(("", 0), self.app, laptop=True)
        self.addCleanup(server.server_close)
        self.assertEqual(server.server_address[0], "127.0.0.1")
        handler = server.RequestHandlerClass
        fake = mock.Mock(spec=handler, only_here=("localhost:8080",))
        for host, ok in (("localhost:8080", True), ("evil.example:8080", False)):
            fake.headers = {"Host": host}
            self.assertIs(handler.signed_in(fake), ok)

    def test_home_network_only(self):
        for ok in ("192.168.1.9", "10.0.0.2", "::1", "fe80::1%wlan0", "::ffff:192.168.0.3",
                   "100.100.1.1"):
            self.assertTrue(web.allowed_address(ok), ok)
        for bad in ("8.8.8.8", "::ffff:8.8.8.8", "2606:4700::1111", "junk"):
            self.assertFalse(web.allowed_address(bad), bad)


if __name__ == "__main__":
    unittest.main()
