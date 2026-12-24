"""Where flight data comes from.

This is the only file that knows about the data providers. Live positions
come from adsb.fi, whose volunteers cover far more places; route, airport and
airline names come from FlightPortrait. To switch, write another class with
the same methods: nearby() and details().
"""
import json
import math
import re
import urllib.error
import urllib.parse
import urllib.request

from .settings import clean

CREDIT_SHORT = "Live data: adsb.fi. Routes: FlightPortrait, ODbL"
CREDITS = (                             # both ask for a credit and a link
    ("Live flight data: adsb.fi, for personal non-commercial use",
     "https://adsb.fi/"),
    ("Routes: (c) FlightPortrait network feeders and credited sources, ODbL 1.0",
     "https://flightportrait.com/network"),
)

LOW_FT, NEAR_NM = 6000, 45
MAX_BODY = 3 * 1024 * 1024


class Unavailable(Exception):
    """The provider could not answer. Wait `retry` seconds."""

    def __init__(self, why, retry=60):
        super().__init__(why)
        self.retry = retry


class NotFound(Exception):
    pass


def distance_nm(lat1, lon1, lat2, lon2):
    a, b = math.radians(lat1), math.radians(lat2)
    h = (math.sin((b - a) / 2) ** 2 + math.cos(a) * math.cos(b)
         * math.sin(math.radians(lon2 - lon1) / 2) ** 2)
    return 2 * 3440.065 * math.asin(min(1.0, math.sqrt(h)))


def _num(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return value if math.isfinite(value) else None


class FlightSource:
    live = "https://opendata.adsb.fi/api/v3/lat/%.1f/lon/%.1f/dist/%d"
    names = "https://data.flightportrait.com"
    # Names the program, not its owner.
    agent = "flight-postcard/0.1"

    def __init__(self):
        self.airports = {}

    def _get(self, url):
        request = urllib.request.Request(
            url, headers={"User-Agent": self.agent})
        try:
            with urllib.request.urlopen(request, timeout=20) as reply:
                body = reply.read(MAX_BODY + 1)
        except urllib.error.HTTPError as err:
            if err.code == 404:
                raise NotFound(url) from None
            try:
                retry = int(err.headers.get("Retry-After", 60))
            except ValueError:
                retry = 60
            raise Unavailable("HTTP %d" % err.code,
                              max(30, min(retry, 3600))) from None
        except (OSError, ValueError) as err:
            if "CERTIFICATE_VERIFY_FAILED" in str(err):
                raise Unavailable("this Python has no security certificates; on a Mac, "
                                  "run Install Certificates in its Applications folder") from None
            raise Unavailable(type(err).__name__) from None
        if len(body) > MAX_BODY:
            raise Unavailable("reply too large")
        try:
            data = json.loads(body)
        except ValueError:
            raise Unavailable("reply was not JSON") from None
        if not isinstance(data, dict):
            raise Unavailable("unexpected reply")
        return data

    def nearby(self, lat, lon, radius_nm):
        """Airborne aircraft within radius, nearest first.

        The provider only learns a point rounded to 0.1 degree (up to about
        8 km off). We ask for a wider circle around that and measure the real
        distance here, on the Pi.
        """
        ask_lat, ask_lon = round(lat, 1), round(lon, 1)
        slack = distance_nm(lat, lon, ask_lat, ask_lon)
        data = self._get(self.live % (
            ask_lat, ask_lon, math.ceil(radius_nm + slack)))
        rows = data.get("ac")
        if not isinstance(rows, list):
            raise Unavailable("unexpected reply")
        found = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            hex_id = clean(row.get("hex"), 8).lower()
            alt = _num(row.get("alt_baro"))     # "ground" becomes None
            rlat, rlon = _num(row.get("lat")), _num(row.get("lon"))
            if not re.fullmatch(r"~?[0-9a-f]{6}", hex_id) or None in (alt, rlat, rlon):
                continue
            away = distance_nm(lat, lon, rlat, rlon)
            if away > radius_nm:
                continue
            found.append({
                "hex": hex_id,
                "callsign": re.sub(r"[^A-Z0-9]", "", clean(row.get("flight"), 12).upper()),
                "type": re.sub(r"[^A-Z0-9]", "", clean(row.get("t"), 4).upper()),
                "reg": re.sub(r"[^A-Z0-9-]", "", clean(row.get("r"), 10).upper()),
                "alt": int(alt),
                "speed": int(_num(row.get("gs")) or 0),
                "dist": round(away, 1),
            })
        found.sort(key=lambda a: a["dist"])
        return found

    def _optional(self, path):
        try:
            return self._get(self.names + path)
        except NotFound:
            return {}

    def airport(self, code):
        """(city, position or None), remembered to save lookups."""
        if code not in self.airports:
            port = self._optional("/v1/airports/" + urllib.parse.quote(code))
            spot = _num(port.get("lat")), _num(port.get("lon"))
            if len(self.airports) > 500:
                self.airports.clear()
            self.airports[code] = (clean(port.get("municipality"), 24) or code,
                                   None if None in spot else spot)
        return self.airports[code]

    def known_routes(self, callsign):
        """Airport pairs this flight number has flown, likeliest first."""
        if not re.fullmatch(r"[A-Z0-9]{2,12}", callsign):
            return []
        data = self._optional("/v1/flights/" + callsign)
        pairs, route, legs = [], data.get("route"), data.get("legs")
        if isinstance(route, list) and len(route) >= 2:
            pairs.append((route[0], route[-1]))
        for leg in legs if isinstance(legs, list) else ():
            if isinstance(leg, dict):
                pairs.append((leg.get("org"), leg.get("dst")))
        good = []
        for pair in pairs:
            pair = tuple(clean(code, 4).upper() for code in pair)
            if all(re.fullmatch(r"[A-Z0-9]{3,4}", c) for c in pair) and pair not in good:
                good.append(pair)
        return good[:5]

    def route(self, callsign, lat, lon, alt):
        """The first known route that could really pass over home. These come
        from flight history, and airlines reuse numbers, so a plane landing
        here can be listed between two cities a thousand miles away."""
        for org, dst in self.known_routes(callsign):
            (from_city, a), (to_city, b) = self.airport(org), self.airport(dst)
            if a is None or b is None:
                continue
            to_home, onward = distance_nm(*a, lat, lon), distance_nm(lat, lon, *b)
            if alt < LOW_FT and min(to_home, onward) > NEAR_NM:
                continue                 # low planes are using a nearby airport
            if to_home + onward <= distance_nm(*a, *b) * 1.15 + 80:
                return from_city, to_city, from_city if to_home > onward else to_city
        return None

    def details(self, plane, lat, lon):
        """Extra words and colors for the one plane being drawn. `far` is
        the end of the trip farther from home: the poster's headline."""
        out = {"origin": "", "destination": "", "far": "", "airline": "",
               "type_name": "", "category": "", "colors": []}
        route = self.route(plane["callsign"], lat, lon, plane["alt"])
        if route:
            out["origin"], out["destination"], out["far"] = route
        match = re.match(r"([A-Z]{3})\d", plane["callsign"])
        if match:
            line = self._optional("/v1/airlines/" + match.group(1))
            out["airline"] = clean(line.get("name"), 32)
            colors = line.get("palette")
            if isinstance(colors, list):
                out["colors"] = [c for c in colors[:4] if isinstance(c, str)
                                  and re.fullmatch(r"#[0-9A-Fa-f]{6}", c)]
        if plane["type"]:
            kind = self._optional("/v1/types/" + plane["type"])
            out["type_name"] = clean(kind.get("name"), 32)
            out["category"] = clean(kind.get("category"), 16).lower()
        return out


def _demo(callsign, kind, reg, alt, hour, origin, destination, airline, name, category=""):
    return ({"hex": "0000%02d" % hour, "callsign": callsign, "type": kind, "reg": reg,
             "alt": alt, "speed": 280, "dist": 2.0, "hour": hour},
            {"origin": origin, "destination": destination, "far": destination,
             "airline": airline, "type_name": name, "category": category, "colors": []})


# Made-up flights for samples and tests.
DEMO = [
    _demo("AAL100", "A321", "N100AA", 8400, 18, "Chicago", "Phoenix",
          "American Airlines", "Airbus A321"),
    _demo("DAL200", "A21N", "N200DL", 11200, 11, "Chicago", "Atlanta",
          "Delta Air Lines", "Airbus A321neo"),
    _demo("AAL300", "B38M", "N300AA", 31000, 23, "Boston", "Miami",
          "American Airlines", "Boeing 737 MAX 8"),
    _demo("PDT400", "E145", "N400PD", 6200, 6, "Chicago", "Ithaca",
          "Piedmont Airlines", "Embraer ERJ-145"),
    _demo("JIA500", "CRJ9", "N500JA", 9000, 13, "Chicago", "Nashville",
          "PSA Airlines", "Bombardier CRJ900"),
    _demo("", "EC35", "N600MH", 900, 19, "", "", "", "Eurocopter EC135", "helicopter"),
]
