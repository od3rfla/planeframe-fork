"""Where flight data comes from.

This is the only file that knows about the data providers. Live positions
come from adsb.fi, whose volunteers cover far more places; route, airport and
airline names come from FlightPortrait. To switch, write another class with
the same methods: nearby(), route() and details().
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

    def route(self, callsign):
        """(origin, destination) airport codes, or None."""
        if not re.fullmatch(r"[A-Z0-9]{2,12}", callsign):
            return None
        data = self._optional("/v1/flights/" + callsign)
        route = data.get("route")
        if not (isinstance(route, list) and len(route) >= 2):
            legs = data.get("legs")
            first = legs[0] if isinstance(legs, list) and legs else {}
            route = [first.get("org"), first.get("dst")] if isinstance(first, dict) else []
        ends = [clean(route[0], 4).upper(), clean(route[-1], 4).upper()] if route else []
        if len(ends) == 2 and all(re.fullmatch(r"[A-Z0-9]{3,4}", e) for e in ends):
            return tuple(ends)
        return None

    def details(self, plane, lat, lon):
        """Extra words and colors for the one plane being drawn. `far` is
        the end of the trip farther from home: the poster's headline."""
        out = {"origin": "", "destination": "", "far": "", "airline": "",
               "type_name": "", "category": "", "colors": []}
        route = self.route(plane["callsign"])
        if route:
            away = {}
            for key, code in zip(("origin", "destination"), route):
                port = self._optional("/v1/airports/" + urllib.parse.quote(code))
                out[key] = clean(port.get("municipality"), 24) or code
                spot = _num(port.get("lat")), _num(port.get("lon"))
                away[key] = -1 if None in spot else distance_nm(lat, lon, *spot)
            arriving = away["origin"] > away["destination"]
            out["far"] = out["origin" if arriving else "destination"]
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


DEMO = [
    ({"hex": "000001", "callsign": "DMO101", "type": "A359", "reg": "DE-MO1",
      "alt": 11800, "speed": 290, "dist": 2.4, "hour": 18},
     {"origin": "Singapore", "destination": "London", "airline": "Demo Airways",
      "type_name": "Airbus A350-900", "category": "wide", "colors": ["#1D4886"]}),
    ({"hex": "000002", "callsign": "DMO202", "type": "B738", "reg": "DE-MO2",
      "alt": 6200, "speed": 240, "dist": 1.1, "hour": 11},
     {"origin": "Lisbon", "destination": "Rio de Janeiro", "airline": "Demo Airways",
      "type_name": "Boeing 737-800", "category": "narrow", "colors": ["#C8102E"]}),
    ({"hex": "000003", "callsign": "DMO303", "type": "B744", "reg": "DE-MO3",
      "alt": 31000, "speed": 470, "dist": 5.0, "hour": 23},
     {"origin": "New York", "destination": "Reykjavik", "airline": "Demo Cargo",
      "type_name": "Boeing 747-400", "category": "wide", "colors": ["#FFCC00"]}),
    ({"hex": "000004", "callsign": "", "type": "C172", "reg": "DE-MO4",
      "alt": 1800, "speed": 95, "dist": 0.6, "hour": 6},
     {"origin": "", "destination": "", "airline": "",
      "type_name": "Cessna 172 Skyhawk", "category": "", "colors": []}),
    ({"hex": "000005", "callsign": "DMO505", "type": "AT76", "reg": "DE-MO5",
      "alt": 9000, "speed": 210, "dist": 3.0, "hour": 13},
     {"origin": "Nantes", "destination": "Ajaccio", "airline": "Demo Regional",
      "type_name": "ATR 72-600", "category": "turboprop", "colors": ["#2E8B57"]}),
    ({"hex": "000006", "callsign": "", "type": "EC35", "reg": "DE-MO6",
      "alt": 900, "speed": 110, "dist": 0.4, "hour": 19},
     {"origin": "", "destination": "", "airline": "",
      "type_name": "Eurocopter EC135", "category": "helicopter", "colors": []}),
]
