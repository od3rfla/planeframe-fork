"""Ties it together: listen for flights, decide when to draw, draw."""
import io
import json
import logging
import os
import threading
import time
from collections import deque

from PIL import Image

from . import aircraft, lcd, poster, vivid
from .rarity import Rarity, airline_of, has_livery
from .settings import Settings, write_private
from .source import FlightSource, Unavailable, uses_airport
from .store import Store

log = logging.getLogger("postcard")

LISTEN_EVERY_S = 60
LIVE_LISTEN_S = 20              # live mode looks more often, to catch planes passing
LIVE_REDRAW_S = 120
MIN_REDRAW_S = 180              # what Waveshare asks for; holds whoever is asking
LCD_REST_S = 3                  # an LCD does not mind being redrawn
AWAKE_S = 600                   # how long an LCD stays lit when asked in quiet hours
OVERHEAD_NM = 2.5
LOOKUPS = 6                     # new flight numbers looked up at a time
HOLD_S = 300                    # a flight picked by hand stays up this long
RARE_AFTER_S = 30               # an LCD may cut a plane short this soon...
RARE_BY = 2                     # ...for one this much more special
CATCH_AFTER_S = 600             # nothing new for this long: show the day's best again
LEARN_S = 3 * 86400             # everything is a first at first, so say so only later
FIRST = 2                       # how much being the first of its kind is worth
RETRY_S = 600


def span(seconds):
    """A wait in words: "45 s", "2 min 5 s", "3 h 10 min"."""
    seconds = max(0, int(seconds))
    if seconds < 60:
        return "%d s" % seconds
    if seconds < 3600:
        return "%d min %d s" % divmod(seconds, 60)
    return "%d h %d min" % (seconds // 3600, seconds % 3600 // 60)


def in_quiet_hours(hour, start, end):
    if start == end:
        return False
    return start <= hour < end if start < end else hour >= start or hour < end


class App:
    def __init__(self, folder, panel, source=None, clock=time.time, rest=MIN_REDRAW_S):
        os.makedirs(folder, mode=0o700, exist_ok=True)
        self.settings = Settings(folder)
        self.store = Store(os.path.join(folder, "flights.db"))
        self.picture_path = os.path.join(folder, "current.png")
        self.panel, self.clock, self.rest = panel, clock, rest
        self.source = source or FlightSource()
        self.status = "Starting up."
        self.recent = deque(maxlen=12)       # (when, what), for the control page
        self.busy, self.trouble, self.listen_at = "", "", 0
        self.wanted = threading.Event()
        self.stop = threading.Event()
        self.changed = threading.Event()     # new settings: look again soon
        self.not_before = 0
        self.dark, self.awake_until = False, 0       # an LCD goes black in quiet hours
        self.stale, self.repaint_after = True, 0     # an LCD forgets when power is lost
        self.port = None                     # (as typed, usual code, position)
        self.heard_at = 0                    # when planes were last heard from
        self.chosen, self.hold_until = None, 0       # a flight picked by hand
        self.shown_score = 1e9               # unknown after a restart: leave it be
        self.counted = 0, Rarity()
        self.firsts, self.began = self.store.firsts()
        self._find_firsts(self.store.recent("all", 0, 100000)[::-1])

    def note(self, what):
        """Add a line to the recent activity, once if it repeats."""
        if not self.recent or self.recent[0][1] != what:
            self.recent.appendleft((self.clock(), what))

    def has_picture(self):
        return os.path.exists(self.picture_path)

    # -- filters -----------------------------------------------------------
    def wanted_flight(self, s):
        """A test for flights that pass the owner's height and airport filters."""
        port = self.port

        def test(row):
            if s["min_ft"] is not None and row["alt"] < s["min_ft"]:
                return False
            if s["max_ft"] is not None and row["alt"] > s["max_ft"]:
                return False
            if not s["airport"]:
                return True
            return bool(port and port[0] == s["airport"] and port[2]
                        and uses_airport(row, port[1], port[2], s["way"]))
        return test

    def _look_up(self, s):
        """Find the airport, then details of planes overhead now, airlines
        first. True if some are left for next time."""
        if s["airport"] and (not self.port or self.port[0] != s["airport"]):
            _, spot, code = self.source.airport(s["airport"])
            self.port = s["airport"], code, spot
        fresh = [r for r in self.overhead() if r["details"] is None]
        fresh.sort(key=lambda r: (not r["callsign"][:3].isalpha(), r["now_dist"]))
        for row in fresh[:LOOKUPS]:
            self.store.set_details(row["id"], self.source.details(row, s["lat"], s["lon"]))
        return len(fresh) > LOOKUPS

    def overhead(self):
        """Every flight heard in the latest look at the sky, as it is now."""
        rows = [r for r in self.store.recent("all", self.heard_at, 1000)
                if r["last_at"] == self.heard_at] if self.heard_at else []
        return [self._as_of_now(r) for r in rows]

    @staticmethod
    def _as_of_now(row):
        return dict(row, alt=row["alt"] if row["now_alt"] is None else row["now_alt"],
                    closest_at=row["last_at"])

    def rarity(self):
        now = self.clock()
        if not 0 <= now - self.counted[0] < 300:
            self.counted = now, Rarity(self.store.tally())
        return self.counted[1]

    # -- first of its kind ---------------------------------------------------
    def _find_firsts(self, rows):
        """Note any airline or aircraft type that has not flown over before."""
        keys = []
        for r in rows:
            name = airline_of(r["callsign"], r["type"])
            keys += [("airline " + name, r["id"], r["closest_at"])] if name else []
            keys += [("type " + r["type"], r["id"], r["closest_at"])] if r["type"] else []
        if keys:
            self.store.note_firsts(keys)
            self.firsts, self.began = self.store.firsts()

    def first(self, plane, details=None):
        """What this flight was the first of, in words, or ""."""
        kinds = self.firsts.get(plane["id"])
        if not kinds or plane["closest_at"] - self.began < LEARN_S:
            return ""
        if details is None:
            details = json.loads(plane.get("details") or "{}")
        brand = aircraft.brand_for(plane["callsign"], details.get("sold_by", ""), plane["type"])
        airline = aircraft.BRANDS.get(brand) or details.get("airline")
        if kinds[0].startswith("airline") and airline:
            return "First %s" % airline
        if kinds[-1].startswith("type"):
            return "First %s" % (details.get("type_name") or plane["type"])
        return ""

    def special(self, plane):
        """How much this plane deserves the screen."""
        return self.rarity().score(plane) + (FIRST if has_livery(plane) and self.first(plane) else 0)

    def best_catch(self, s, now):
        """The most special flight since midnight that fits the settings, if
        any stood out."""
        t = time.localtime(now)
        midnight = time.mktime((t.tm_year, t.tm_mon, t.tm_mday, 0, 0, 0, 0, 0, -1))
        match, rarity = self.wanted_flight(s), self.rarity()
        rows = [r for r in self.store.recent(s["show"], midnight, 5000, match)
                if r["closest_at"] >= midnight and has_livery(r) and (rarity.reason(r) or self.first(r))]
        return max(rows, key=lambda r: (self.special(r), -r["dist"])) if rows else None

    def shown_id(self):
        """Which sighting is on the screen."""
        shown = json.loads(self.store.get("last_shown", "[{}]"))
        return shown[0].get("id")

    @staticmethod
    def _name(plane):
        """What to call a flight in a sentence."""
        details = json.loads(plane.get("details") or "{}")
        headline, line, _ = poster.words(plane, details)
        number = poster.flight_number(plane, details) or plane["reg"] or "a flight"
        return "%s, %s" % (number, line if details.get("org") else headline) \
            if headline != number else number

    # -- what it is doing, in words, for the control page --------------------
    def _next(self, s, now):
        """What happens next, and why."""
        since = self._since("last_refresh")
        if self.wanted.is_set():
            wait = self._rest(s) - since
            return "Drawing in %s, once the screen has rested" % span(wait) if wait > 0 else "Drawing now"
        if in_quiet_hours(time.localtime(now).tm_hour, s["quiet_from"], s["quiet_to"]):
            return "Quiet until %02d:00. Nothing changes unless you ask" % s["quiet_to"]
        if now < self.hold_until:
            return "Keeping the flight you picked for %s" % span(self.hold_until - now)
        if s["hours_between"]:
            wait = s["hours_between"] * 3600 - self._since("last_draw")
            return "Next postcard in %s" % span(wait) if wait > 0 else "Waiting for a new flight to draw"
        wait = max(LIVE_REDRAW_S, self._rest(s)) - since
        if wait > 0:
            return "This one can be replaced in %s" % span(wait) + (
                ", sooner by something special" if s["screen"] == "lcd" else "")
        return "Waiting for a plane to come close"

    def _coming_up(self, s, now):
        """The flight most likely to be drawn next."""
        if s["hours_between"]:
            return ""
        match = self.wanted_flight(s)
        plane = self._passing(s, now)
        if plane is None:
            rarity = self.rarity()
            rows = [r for r in self.overhead() if not r["drawn"] and match(r)
                    and (s["show"] == "all" or rarity.has_airline(r))
                    and r["now_dist"] <= r["dist"] + .2]        # still getting closer
            plane = max(rows, key=self.special) if rows else None
        if plane is None:
            return "Nothing on its way that fits your settings"
        return "%s, %s nm away" % (self._name(plane), plane["now_dist"])

    def doing(self):
        """Lines of (label, words) saying what is going on right now."""
        now, s = self.clock(), self.settings.load()
        if self.busy:
            listening = self.busy + "..."
        elif self.heard_at:
            count = len(self.overhead())
            listening = "%d plane%s overhead, checked %s ago" % (
                count, "" if count == 1 else "s", span(now - self.heard_at))
            if self.listen_at > now:
                listening += ", again in %s" % span(self.listen_at - now)
        else:
            listening = "Starting up"
        shown = json.loads(self.store.get("last_shown", "null"))
        screen = "Nothing yet"
        if shown:
            screen = "%s, for %s" % (self._name(dict(shown[0], details=json.dumps(shown[1]))),
                                     span(self._since("last_refresh")))
            if shown[0].get("catch"):
                screen += " (today's best catch)"
        if self.dark:
            screen = "Black for quiet hours"
        looking = "Airline flights" if s["show"] == "airliners" else "All flights"
        if s["airport"]:
            looking += {"in": " arriving at ", "out": " leaving ", "either": " using "}[s["way"]] + s["airport"]
        if s["min_ft"] is not None:
            looking += ", above {:,} ft".format(s["min_ft"])
        if s["max_ft"] is not None:
            looking += ", below {:,} ft".format(s["max_ft"])
        looking += ", within %d nm" % s["radius_nm"]
        lines = [("Listening", listening), ("On screen", screen), ("Next", self._next(s, now)),
                 ("Coming up", self._coming_up(s, now)), ("Looking for", looking)]
        best = self.best_catch(s, now) if s["lat"] is not None else None
        if best:
            lines.insert(-1, ("Best today", "%s, at %s" % (self._name(best), time.strftime(
                "%H:%M", time.localtime(best["closest_at"])))))
        if self.trouble:
            lines.insert(0, ("Trouble", self.trouble))
        return [line for line in lines if line[1]]

    # -- listening ---------------------------------------------------------
    def listen_once(self):
        """Fetch what is overhead now. Returns seconds to wait."""
        s = self.settings.load()
        if s["lat"] is None:
            self.status = "Set your latitude and longitude to begin."
            return 5
        self.busy = "Checking the sky"
        try:
            planes = self.source.nearby(s["lat"], s["lon"], s["radius_nm"])
        except Unavailable as err:
            self.status = "Flight data is unavailable (%s). Trying again soon." % err
            log.warning("flight data unavailable: %s", err)
            self.busy, self.trouble = "", self.status
            self.note("Flight data is unavailable")
            return max(LISTEN_EVERY_S, err.retry)
        now = self.clock()
        self.store.record(planes, now)
        self.heard_at, more, self.trouble = int(now), False, ""
        self._find_firsts(self.overhead())
        self.busy = "Looking up routes"
        said = ["%d overhead at %s." % (
            len(planes), time.strftime("%H:%M", time.localtime(now)))]
        try:
            more = self._look_up(s)
        except Unavailable as err:
            log.warning("routes unavailable: %s", err)
            said.append("Routes are unavailable for now.")
            self.trouble = "Routes are unavailable for now."
            self.note("Routes are unavailable")
        else:
            if s["airport"] and not self.port[2]:
                said.append("No airport called %s was found." % s["airport"])
                self.trouble = said[-1]
        self.busy = ""
        if in_quiet_hours(time.localtime(now).tm_hour, s["quiet_from"], s["quiet_to"]):
            said.append("Quiet until %02d:00, so nothing draws unless you ask." % s["quiet_to"])
        self.status = "Listening. " + " ".join(said)
        return LISTEN_EVERY_S if s["hours_between"] and not more else LIVE_LISTEN_S

    # -- drawing -----------------------------------------------------------
    def _since(self, what):
        """Seconds since "last_refresh" (screen touched) or "last_draw" (success)."""
        gone = self.clock() - float(self.store.get(what, "0"))
        return gone if gone >= 0 else 1e9    # the clock jumped back: ignore

    def _rest(self, s):
        return LCD_REST_S if s["screen"] == "lcd" else self.rest

    def request_draw(self):
        s = self.settings.load()
        wait = self._rest(s) - self._since("last_refresh")
        self.wanted.set()
        if wait > 0:
            return "Will draw in about %d seconds, to be gentle on the screen." % (wait + 1)
        return "Drawing now." if s["screen"] == "lcd" else \
            "Drawing now. A real screen takes about half a minute."

    def request_flight(self, row_id):
        """Show one flight, picked from the list."""
        row = self.store.get_flight(row_id)
        if row is None:
            return "That flight is no longer on record."
        self.chosen = row_id
        self.note("You picked %s" % self._name(row))
        return self.request_draw()

    def _panel(self, s):
        select = getattr(self.panel, "select", None)
        return select(s) if select else self.panel

    @staticmethod
    def _style(s):
        return " ".join((s["screen"], s["lcd_model"] if s["screen"] == "lcd" else "-",
                         s["orientation"], s["turn"]))

    def _paint(self, plane, details, s):
        """Draw one postcard, put it on the screen, and keep a copy."""
        layout = poster.LAYOUTS[s["orientation"]]
        if s["screen"] == "lcd":
            img = vivid.draw(plane, details, s["place"], s["theme"], layout)
            frame = img.reduce(2)
        else:
            img = poster.draw_poster(plane, details, s["place"], s["theme"], layout)
            frame = poster.pack(img, s["turn"] == "flipped")
        # Noted before the screen starts, so a crash cannot cause rapid redraws.
        self.store.put("last_refresh", self.clock())
        self._panel(s).show(frame)
        out = io.BytesIO()
        img.convert("RGB").save(out, "PNG")
        write_private(self.picture_path, out.getvalue())
        self.store.put("last_shown", json.dumps([plane, details]))
        self.store.put("last_style", self._style(s))
        self.stale = self.dark = False

    def _repaint(self, s, now):
        """Show the current postcard again: after switching screens, or when an
        LCD has been off. True if it did."""
        if now < self.repaint_after:
            return False
        lcd_lost_it = s["screen"] == "lcd" and self.stale
        if not lcd_lost_it and self.store.get("last_style") == self._style(s):
            return False
        shown = self.store.get("last_shown")
        if not shown:
            return False
        self.repaint_after = now + 60    # if this fails, do not try again at once
        self._paint(*json.loads(shown)[:2], s)
        self.repaint_after = 0
        self.note("Redrew the postcard to suit the screen")
        return True

    def _sleeping(self, s, now):
        """An LCD goes black in quiet hours. True while it is."""
        if s["screen"] != "lcd" or self.wanted.is_set() or now < self.awake_until \
                or not in_quiet_hours(time.localtime(now).tm_hour, s["quiet_from"], s["quiet_to"]):
            if self.dark:
                self.dark, self.stale = False, True
            return False
        if not self.dark:
            self.dark = True
            self.note("Went black for quiet hours")
            self._panel(s).show(Image.new("RGB", (lcd.WIDTH, lcd.HEIGHT)))
        return True

    def _passing(self, s, now):
        """Live mode: the most special matching plane that is overhead, or has
        just been as close as it will get. One on its way in is left to come."""
        def ready(row):
            gone = row["last_at"] < now - 2 * LIVE_LISTEN_S
            near = row["now_dist"] is not None and (
                row["now_dist"] <= OVERHEAD_NM or row["now_dist"] > row["dist"] + .2)
            return not row["drawn"] and (gone or near) and match(row)
        match = self.wanted_flight(s)
        rows = self.store.recent(s["show"], now - LIVE_REDRAW_S - 60, 1000, ready)
        return max(rows, key=lambda r: (self.special(r), r["closest_at"])) if rows else None

    def _worth_cutting_in(self, s, now):
        """An LCD can change at once, so a special plane need not wait its turn."""
        if s["screen"] != "lcd" or self._since("last_refresh") < RARE_AFTER_S:
            return False
        plane = self._passing(s, now)
        return plane and self.special(plane) >= self.shown_score + RARE_BY

    def draw_if_due(self):
        """Draw when asked or when it is time. True if the screen changed."""
        now, s = self.clock(), self.settings.load()
        asked, live = self.wanted.is_set(), not s["hours_between"]
        if self._since("last_refresh") < self._rest(s) or self._sleeping(s, now):
            return False
        if asked:
            self.awake_until = now + AWAKE_S
        elif self._repaint(s, now):
            return True
        if not asked:
            hour = time.localtime(now).tm_hour
            if in_quiet_hours(hour, s["quiet_from"], s["quiet_to"]):
                return False
            if live:
                if now < self.hold_until or (self._since("last_refresh") < LIVE_REDRAW_S
                                             and not self._worth_cutting_in(s, now)):
                    return False
            elif (self._since("last_draw") < s["hours_between"] * 3600
                    or now < self.not_before):
                return False
        self.wanted.clear()
        if s["lat"] is None:
            return False
        match = self.wanted_flight(s)
        chosen, self.chosen = self.chosen if asked else None, None
        plane = self.store.get_flight(chosen) if chosen else None
        if plane:                        # as it is now, not at its closest
            plane = self._as_of_now(plane)
        elif live:
            plane = self._passing(s, now)
            if plane is None and not asked and self.store.get("last_refresh") \
                    and self._since("last_refresh") >= CATCH_AFTER_S:
                plane = self.best_catch(s, now)
                gone = plane and plane["last_at"] < now - LIVE_REDRAW_S
                if gone and plane["id"] != self.shown_id():
                    plane["catch"] = True
                else:
                    plane = None
        if plane is None and (asked or not live):
            plane = self.store.pick(s["show"], now, match, self.special)
        if plane is None:
            if asked:
                self.status = "No new flights that match your settings yet."
            return False
        try:
            details = self.source.details(plane, s["lat"], s["lon"])
        except Unavailable as err:
            if not asked and not live:   # no rush: wait for the full story
                self.not_before = now + max(RETRY_S, err.retry)
                return False
            details = json.loads(plane.get("details") or "{}")
        self.not_before = now + RETRY_S
        self.busy = "Drawing"
        try:
            badge = self.first(plane, details)
            self._paint(dict(plane, details=None, badge=badge), details, s)
        finally:
            self.busy = ""
        self.hold_until = now + HOLD_S if chosen else 0
        catch = plane.get("catch")       # anything live may replace an old one
        self.shown_score = -99 if catch else self.special(plane)
        self.store.mark_drawn(plane["id"])
        self.store.put("last_draw", now)
        self.status = "Drew %s." % (plane["callsign"] or plane["reg"] or "a flight")
        reason = ("you picked it" if chosen else "today's best catch" if catch else
                  badge or self.rarity().reason(plane).lower())
        self.note("%s %s%s" % ("Brought back" if catch else "Drew", self._name(dict(plane, details=json.dumps(details))),
                                 " (%s)" % reason if reason else ""))
        return True

    # -- running -----------------------------------------------------------
    def _listen_forever(self):
        while not self.stop.is_set():
            try:
                wait = self.listen_once()
            except Exception:
                log.exception("listening failed")
                wait, self.busy = RETRY_S, ""
            self.listen_at = self.clock() + wait
            if wait > LISTEN_EVERY_S:        # the provider asked for a break
                self.stop.wait(wait)
            elif self.changed.wait(wait):
                self.changed.clear()
                self.stop.wait(2)

    def run(self):
        threading.Thread(target=self._listen_forever, daemon=True).start()
        while not self.stop.is_set():
            try:
                self.draw_if_due()
            except Exception as err:
                log.exception("drawing failed")
                self.status = self.trouble = "Drawing failed: %s" % err
                self.note(self.status)
            self.stop.wait(2)
