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

from .cities import city
from .settings import clean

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


def motion(plane, spot):
    """"in" if this plane looks to be landing at the airport at `spot`, "out"
    if it looks to be leaving it, "" if its height and climb do not say."""
    if plane.get("lat") is None or plane.get("lon") is None:
        return ""
    away = distance_nm(plane["lat"], plane["lon"], *spot)
    climb = plane.get("climb") or 0
    if away > 30 or plane["alt"] > 4000 + 450 * away or abs(climb) < 300:
        return ""
    return "in" if climb < 0 else "out"


def lined_up(plane, spot, way):
    """Is it pointing at the airport (or, leaving, away from it)?"""
    away = distance_nm(plane["lat"], plane["lon"], *spot)
    if away < 6:
        return True
    if plane.get("track") is None:
        return False
    a, b = math.radians(plane["lat"]), math.radians(spot[0])
    turn = math.radians(spot[1] - plane["lon"])
    bearing = math.degrees(math.atan2(
        math.sin(turn) * math.cos(b),
        math.cos(a) * math.sin(b) - math.sin(a) * math.cos(b) * math.cos(turn)))
    if way == "out":
        bearing += 180
    return abs((plane["track"] - bearing + 180) % 360 - 180) <= 45


def uses_airport(plane, code, spot, way):
    """Does this flight arrive at ("in"), leave ("out") or use ("either") the
    airport? A known route decides whether it does. What the plane is doing
    decides which way, since airlines reuse numbers for the trip back."""
    if plane.get("org") is None:
        return False                     # not looked up yet
    doing = motion(plane, spot)
    if plane["org"] and code not in (plane["org"], plane["dst"]):
        return False
    if plane["org"]:
        doing = doing or ("in" if code == plane["dst"] else "out")
    elif doing and not lined_up(plane, spot, doing):
        doing = ""
    return bool(doing) and way in ("either", doing)


class FlightSource:
    live = "https://opendata.adsb.fi/api/v3/lat/%.1f/lon/%.1f/dist/%d"
    names = "https://data.flightportrait.com"
    # Names the program, not its owner.
    agent = "flight-postcard/0.1"

    def __init__(self):
        self.airports, self.names_seen = {}, {}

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
                "climb": int(_num(row.get("baro_rate")) or _num(row.get("geom_rate")) or 0),
                "track": None if _num(row.get("track")) is None else int(row["track"]) % 360,
                "lat": rlat,
                "lon": rlon,
            })
        found.sort(key=lambda a: a["dist"])
        return found

    def _optional(self, path):
        try:
            return self._get(self.names + path)
        except NotFound:
            return {}

    def _named(self, path):
        """An airline or aircraft type. These do not change, so ask once."""
        if path not in self.names_seen:
            if len(self.names_seen) > 500:
                self.names_seen.clear()
            self.names_seen[path] = self._optional(path)
        return self.names_seen[path]

    def airport(self, code):
        """(city, position or None, usual code), remembered to save lookups."""
        if code not in self.airports:
            port = self._optional("/v1/airports/" + urllib.parse.quote(code))
            spot = _num(port.get("lat")), _num(port.get("lon"))
            if len(self.airports) > 500:
                self.airports.clear()
            usual = clean(port.get("iata"), 4).upper() or code
            self.airports[code] = (city(usual, clean(port.get("municipality"), 40))[:24],
                                   None if None in spot else spot, usual)
        return self.airports[code]

    def flight(self, callsign):
        """What is on record for a flight number; {} if nothing."""
        if not re.fullmatch(r"[A-Z0-9]{2,12}", callsign):
            return {}
        return self._optional("/v1/flights/" + callsign)

    @staticmethod
    def sold_by(callsign, data):
        """Two-letter airline on the ticket: Republic 4449 is sold as AA4449."""
        digits, seen = re.sub(r"\D", "", callsign), []
        legs = data.get("legs")
        for leg in legs if isinstance(legs, list) else ():
            number = clean(leg.get("flight"), 8).upper() if isinstance(leg, dict) else ""
            if re.fullmatch(r"[A-Z0-9]{2}\d{1,4}", number):
                if number[2:] == digits:
                    return number[:2]
                seen.append(number[:2])
        return seen[0] if seen and len(set(seen)) == 1 else ""

    @staticmethod
    def known_routes(data):
        """Airport pairs this flight number has flown, likeliest first."""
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

    def legs_over(self, data, lat, lon, plane):
        """The first known route that could really pass over home. These come
        from flight history, and airlines reuse numbers, so a plane landing
        here can be listed between two cities a thousand miles away."""
        for org, dst in self.known_routes(data):
            (_, a, _), (_, b, _) = self.airport(org), self.airport(dst)
            if a is None or b is None:
                continue
            to_home, onward = distance_nm(*a, lat, lon), distance_nm(lat, lon, *b)
            if plane["alt"] < LOW_FT and min(to_home, onward) > NEAR_NM:
                continue                 # low planes are using a nearby airport
            if motion(plane, a) == "in" or motion(plane, b) == "out":
                continue                 # going the other way
            if to_home + onward <= distance_nm(*a, *b) * 1.15 + 80:
                return org, dst, org if to_home > onward else dst
        return None

    def details(self, plane, lat, lon):
        """Words and colors for one plane. `far` is the end of the trip
        farther from home: the poster's headline. `org` and `dst` are codes."""
        out = {"org": "", "dst": "", "origin": "", "destination": "", "far": "", "airline": "",
               "iata": "", "type_name": "", "category": "", "colors": [], "sold_by": ""}
        flight = self.flight(plane["callsign"])
        out["sold_by"] = self.sold_by(plane["callsign"], flight)
        route = self.legs_over(flight, lat, lon, plane)
        if route:
            out["origin"], out["destination"], out["far"] = (
                self.airport(code)[0] for code in route)
            out["org"], out["dst"] = (self.airport(code)[2] for code in route[:2])
        match = re.match(r"([A-Z]{3})\d", plane["callsign"])
        if match:
            line = self._named("/v1/airlines/" + match.group(1))
            out["airline"] = clean(line.get("name"), 32)
            code = clean(line.get("iata"), 2).upper()
            out["iata"] = code if re.fullmatch(r"[A-Z0-9]{2}", code) else ""
            colors = line.get("palette")
            if isinstance(colors, list):
                out["colors"] = [c for c in colors[:4] if isinstance(c, str)
                                  and re.fullmatch(r"#[0-9A-Fa-f]{6}", c)]
        if plane["type"]:
            kind = self._named("/v1/types/" + plane["type"])
            out["type_name"] = clean(kind.get("name"), 32)
            out["category"] = clean(kind.get("category"), 16).lower()
        return out


IATA = {"AAL": "AA", "SWA": "WN", "UAL": "UA", "DAL": "DL", "FFT": "F9", "JBU": "B6", "UPS": "5X",
        "ASA": "AS", "BAW": "BA", "EIN": "EI", "SCX": "SY", "JSX": "XE"}     # for the samples below


def _demo(number, callsign, kind, reg, alt, hour, origin, destination, airline, name,
          category="", sold_by=""):
    return ({"hex": "%06d" % number, "callsign": callsign, "type": kind, "reg": reg,
             "alt": alt, "speed": 280, "dist": 2.0, "hour": hour,
             "stamp": "Thursday 12.24 at %02d:05:09 CST" % hour},
            {"origin": origin, "destination": destination, "far": destination,
             "airline": airline, "type_name": name, "category": category, "colors": [],
             "sold_by": sold_by, "iata": IATA.get(callsign[:3], "")})


# Made-up flights for samples and tests.
DEMO = [
    _demo(1, "AAL100", "B789", "N100AA", 9400, 18, "Chicago", "London",
          "American Airlines", "Boeing 787-9"),
    _demo(2, "SWA200", "B738", "N200WN", 7200, 11, "Chicago", "Denver",
          "Southwest Airlines", "Boeing 737-800"),
    _demo(3, "UAL300", "B39M", "N300UA", 31000, 23, "Boston", "San Francisco",
          "United Airlines", "Boeing 737 MAX 9"),
    _demo(4, "DAL400", "A21N", "N400DL", 11200, 13, "Chicago", "Atlanta",
          "Delta Air Lines", "Airbus A321neo"),
    _demo(5, "FFT500", "A20N", "N500FR", 6100, 18, "Chicago", "Orlando",
          "Frontier Airlines", "Airbus A320neo"),
    _demo(10, "JBU150", "BCS3", "N150JB", 9900, 23, "Boston", "Fort Myers",
          "JetBlue Airways", "Airbus A220-300"),
    _demo(11, "UPS250", "A306", "N250UP", 7800, 6, "Louisville", "Hartford",
          "UPS Airlines", "Airbus A300-600F"),
    _demo(12, "ASA350", "B739", "N350AS", 8700, 13, "Chicago", "Seattle",
          "Alaska Airlines", "Boeing 737-900ER"),
    _demo(6, "PDT600", "E145", "N600PD", 6200, 19, "Chicago", "Ithaca",
          "Piedmont Airlines", "Embraer ERJ-145"),
    _demo(7, "RPA700", "E75L", "N700YX", 8800, 22, "Chicago", "Savannah",
          "Republic Airways", "Embraer E175", sold_by="UA"),
    _demo(8, "DAL800", "B712", "N800AT", 5400, 17, "Chicago", "Memphis",
          "Delta Air Lines", "Boeing 717-200"),
    _demo(13, "BAW650", "A35K", "G-BAAA", 5200, 18, "Chicago", "Reykjavik",
          "British Airways", "Airbus A350-1000"),
    _demo(14, "EIN450", "A21N", "EI-AAA", 6800, 12, "Boston", "Dublin",
          "Aer Lingus", "Airbus A321neo"),
    _demo(15, "SCX550", "B738", "N550SY", 7400, 23, "Chicago", "Minneapolis",
          "Sun Country Airlines", "Boeing 737-800"),
    _demo(16, "JSX950", "E145", "N950JX", 5900, 14, "Chicago", "Dallas",
          "JSX", "Embraer ERJ-145"),
    _demo(9, "", "EC35", "N900MH", 900, 9, "", "", "", "Eurocopter EC135", "helicopter"),
]
