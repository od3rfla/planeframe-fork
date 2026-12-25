"""Settings the owner can change, and the password. Stored outside the code."""
import base64
import hashlib
import hmac
import json
import math
import os
import re
import secrets

DEFAULTS = {
    "lat": None,            # nothing is fetched until a location is set
    "lon": None,
    "place": "Home",        # printed on the poster: "SEEN OVER HOME"
    "radius_nm": 10,
    "hours_between": 6,     # 0 means live: draw planes as they pass
    "quiet_from": 22,       # no redraws from this hour...
    "quiet_to": 7,          # ...until this one. Equal means no quiet hours.
    "show": "airliners",
    "airport": "",          # only flights using this airport, such as "ORD"...
    "way": "in",            # ...arriving, departing or either
    "min_ft": None,
    "max_ft": None,
    "theme": "auto",
    "screen": "eink",       # or "lcd": full color, and no waiting between pictures
    "lcd_model": "g",       # which start-up values it needs; see lcd.py
    "orientation": "portrait",
    "turn": "upright",
}
SHOW = ("airliners", "all")
THEMES = ("auto", "dawn", "day", "sunset", "night")
SCREENS = ("eink", "lcd")
LCD_MODELS = ("g", "a", "b", "b2")
ORIENTATIONS = ("portrait", "landscape")
TURNS = ("upright", "flipped")
WAYS = ("in", "out", "either")
HOURS = (0, 1, 2, 3, 4, 6, 8, 12, 24)
MIN_PASSWORD = 10


class Invalid(ValueError):
    """A setting the owner typed that cannot be used; safe to show them."""


def clean(value, limit=40):
    """Plain printable text. Flight data comes from strangers' antennas, so
    nothing from it is stored or drawn without passing through here."""
    if not isinstance(value, str):
        return ""
    text = "".join(c for c in value if c.isprintable() and ord(c) < 0x250)
    return re.sub(r"\s+", " ", text).strip()[:limit]


def _number(raw, name, low, high, kind=float):
    try:
        value = kind(raw)
    except (TypeError, ValueError):
        raise Invalid("%s must be a number." % name) from None
    if not math.isfinite(value) or not low <= value <= high:
        raise Invalid("%s must be between %s and %s." % (name, low, high))
    return value


def validate(raw):
    """Return a complete, safe settings dict or raise Invalid."""
    out = dict(DEFAULTS)
    blank = (None, "")
    if raw.get("lat") in blank and raw.get("lon") in blank:
        out["lat"] = out["lon"] = None
    else:
        out["lat"] = _number(raw.get("lat"), "Latitude", -90, 90)
        out["lon"] = _number(raw.get("lon"), "Longitude", -180, 180)
    out["place"] = clean(raw.get("place", ""), 18) or DEFAULTS["place"]
    out["radius_nm"] = _number(raw.get("radius_nm", 10), "Distance", 1, 50, int)
    out["hours_between"] = _number(raw.get("hours_between", 6), "Hours", 0, 24, int)
    if out["hours_between"] not in HOURS:
        raise Invalid("Pick one of the listed redraw times.")
    out["quiet_from"] = _number(raw.get("quiet_from", 22), "Quiet hours", 0, 23, int)
    out["quiet_to"] = _number(raw.get("quiet_to", 7), "Quiet hours", 0, 23, int)
    out["airport"] = clean(raw.get("airport") or "", 8).upper()
    if not re.fullmatch(r"([A-Z]{3,4})?", out["airport"]):
        raise Invalid("Airport must be a 3 or 4 letter code, such as ORD.")
    for key, name in (("min_ft", "Lowest height"), ("max_ft", "Highest height")):
        if raw.get(key) not in blank:
            out[key] = _number(raw[key], name, 0, 60000, int)
    if None not in (out["min_ft"], out["max_ft"]) and out["min_ft"] >= out["max_ft"]:
        raise Invalid("Lowest height must be below highest height.")
    for key, allowed in (("show", SHOW), ("theme", THEMES), ("way", WAYS),
                         ("screen", SCREENS), ("lcd_model", LCD_MODELS), ("turn", TURNS),
                         ("orientation", ORIENTATIONS)):
        value = raw.get(key, DEFAULTS[key])
        if value not in allowed:
            raise Invalid("Unknown choice for %s." % key)
        out[key] = value
    return out


def write_private(path, data):
    """Replace a file in one step, readable by this user only."""
    tmp = "%s.%s.tmp" % (path, secrets.token_hex(4))
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


class Settings:
    def __init__(self, folder):
        self.path = os.path.join(folder, "settings.json")
        self.password_path = os.path.join(folder, "password.json")

    def load(self):
        try:
            with open(self.path, encoding="utf-8") as fh:
                return validate(json.load(fh))
        except FileNotFoundError:
            return dict(DEFAULTS)

    def saved_at(self):
        """When the owner last saved, or None."""
        try:
            return os.path.getmtime(self.path)
        except OSError:
            return None

    def save(self, raw):
        values = validate(raw)
        write_private(self.path, json.dumps(values, indent=1).encode())
        return values

    # The password is never stored, only a salted scrypt hash of it.
    @staticmethod
    def _hash(password, salt):
        return hashlib.scrypt(password.encode(), salt=salt, n=2 ** 14, r=8, p=1,
                              maxmem=64 * 1024 * 1024)

    def set_password(self, password):
        if len(password) < MIN_PASSWORD:
            raise Invalid("Use at least %d characters." % MIN_PASSWORD)
        salt = secrets.token_bytes(16)
        write_private(self.password_path, json.dumps({
            "salt": base64.b64encode(salt).decode(),
            "hash": base64.b64encode(self._hash(password, salt)).decode(),
        }).encode())

    def has_password(self):
        return os.path.exists(self.password_path)

    def check_password(self, password):
        try:
            with open(self.password_path, encoding="utf-8") as fh:
                saved = json.load(fh)
        except FileNotFoundError:
            return False
        got = self._hash(password, base64.b64decode(saved["salt"]))
        return hmac.compare_digest(got, base64.b64decode(saved["hash"]))
