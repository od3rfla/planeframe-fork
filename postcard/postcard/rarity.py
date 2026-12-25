"""How special a plane is in this particular sky.

Nothing here knows which airlines are common. It counts what has flown over in
the last 30 days, so the answer suits wherever the postcard lives.
"""
import json
import math
import re
from collections import Counter

from . import aircraft
from .poster import kind_of

BIG = 3.0                                # what being a widebody is worth
AIRLINE, TYPE = .6, .2                   # and each halving in how common it is
LIMIT = 7                                # one in 128 is as rare as it gets
# A regional counts as the airline it flies for.
PARENTS = {"american-eagle": "american", "delta-connection": "delta",
           "united-express": "united", "air-canada-express": "air-canada"}


def airline_of(callsign, kind=""):
    """A name to count by; "" for planes with no airline. Private jet companies
    have airline-style callsigns, but nobody waits to spot one."""
    if hasattr(aircraft.SHAPES.get(aircraft.shape_for(kind)), "PRIVATE") or not (callsign[:3].isalpha() and callsign[3:4].isdigit()):
        return ""
    brand = aircraft.brand_for(callsign, kind=kind)
    return PARENTS.get(brand, brand) or callsign[:3]


def is_big(plane):
    return kind_of(plane["type"]) in ("wide", "quad")


def has_livery(plane):
    """Whether its postcard would show the airline's own paint."""
    sold_by = ""
    if plane["callsign"][:3] in ("RPA", "SKW", "ASH"):     # these fly for several airlines
        sold_by = json.loads(plane.get("details") or "{}").get("sold_by", "")
    return aircraft.painted(plane["callsign"], plane["type"], sold_by)


class Rarity:
    def __init__(self, tally=()):
        """`tally` holds (callsign, type, how many) rows."""
        self.airlines, self.types, self.total = Counter(), Counter(), 0
        for callsign, kind, count in tally:
            self.airlines[airline_of(callsign, kind)] += count
            self.types[kind] += count
            self.total += count

    def _bits(self, counter, key):
        # the extra 20 stops the first few sightings from swinging things
        return min(LIMIT, -math.log2((counter[key] + 1) / (self.total + 20)))

    @staticmethod
    def has_airline(plane):
        return re.match(r"[A-Z]{3}\d", plane["callsign"]) is not None

    def score(self, plane):
        """Higher is more special. A plane that would be drawn plain, because
        its airline has no livery here, never goes ahead of a painted one."""
        if not has_livery(plane):
            return 0.0
        name = airline_of(plane["callsign"], plane["type"])
        return (BIG * is_big(plane) + AIRLINE * (self._bits(self.airlines, name) if name else 0)
                + TYPE * self._bits(self.types, plane["type"]))

    def reason(self, plane):
        """Why it is worth a look, in a word or two, or ""."""
        if not has_livery(plane):
            return ""
        if is_big(plane):
            return "Big jet"
        name = airline_of(plane["callsign"], plane["type"])
        if name and self.total >= 100 and self.airlines[name] / self.total < .03:
            return "Rare here"
        return ""
