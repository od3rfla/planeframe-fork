"""Ties it together: listen for flights, decide when to draw, draw."""
import io
import logging
import os
import threading
import time

from . import poster
from .settings import Settings, write_private
from .source import FlightSource, Unavailable, uses_airport
from .store import Store

log = logging.getLogger("postcard")

LISTEN_EVERY_S = 60
LIVE_LISTEN_S = 20              # live mode looks more often, to catch planes passing
LIVE_REDRAW_S = 120
MIN_REDRAW_S = 180              # what Waveshare asks for; holds whoever is asking
OVERHEAD_NM = 2.5
LOOKUPS = 4                     # new flight numbers looked up at a time
RETRY_S = 600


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
        self.wanted = threading.Event()
        self.stop = threading.Event()
        self.changed = threading.Event()     # new settings: look again soon
        self.not_before = 0
        self.port = None                     # (as typed, usual code, position)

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

    def _look_up(self, s, now):
        """Find the airport, then the routes of planes overhead now."""
        if not self.port or self.port[0] != s["airport"]:
            _, spot, code = self.source.airport(s["airport"])
            self.port = s["airport"], code, spot
        fresh = [r for r in self.store.recent(s["show"], now - 120, 1000)
                 if r["org"] is None]
        for row in sorted(fresh, key=lambda r: r["dist"])[:LOOKUPS]:
            self.store.set_trip(row["id"], *self.source.trip(row, s["lat"], s["lon"]))

    # -- listening ---------------------------------------------------------
    def listen_once(self):
        """Fetch what is overhead now. Returns seconds to wait."""
        s = self.settings.load()
        if s["lat"] is None:
            self.status = "Set your latitude and longitude to begin."
            return 5
        try:
            planes = self.source.nearby(s["lat"], s["lon"], s["radius_nm"])
        except Unavailable as err:
            self.status = "Flight data is unavailable (%s). Trying again soon." % err
            log.warning("flight data unavailable: %s", err)
            return max(LISTEN_EVERY_S, err.retry)
        now = self.clock()
        self.store.record(planes, now)
        said = ["%d overhead at %s." % (
            len(planes), time.strftime("%H:%M", time.localtime(now)))]
        if s["airport"]:
            try:
                self._look_up(s, now)
            except Unavailable as err:
                log.warning("routes unavailable: %s", err)
                said.append("Routes are unavailable for now, so the airport filter may miss some.")
            else:
                if not self.port[2]:
                    said.append("No airport called %s was found." % s["airport"])
        if s["airport"] or s["min_ft"] is not None or s["max_ft"] is not None:
            said.append("%d in the last 24 hours match your filters." % self.store.count(
                s["show"], now - 86400, self.wanted_flight(s)))
        if in_quiet_hours(time.localtime(now).tm_hour, s["quiet_from"], s["quiet_to"]):
            said.append("Quiet until %02d:00, so nothing draws unless you ask." % s["quiet_to"])
        self.status = "Listening. " + " ".join(said)
        return LISTEN_EVERY_S if s["hours_between"] else LIVE_LISTEN_S

    # -- drawing -----------------------------------------------------------
    def _since(self, what):
        """Seconds since "last_refresh" (screen touched) or "last_draw" (success)."""
        gone = self.clock() - float(self.store.get(what, "0"))
        return gone if gone >= 0 else 1e9    # the clock jumped back: ignore

    def request_draw(self):
        wait = self.rest - self._since("last_refresh")
        self.wanted.set()
        if wait > 0:
            return "Will draw in about %d seconds, to be gentle on the screen." % (wait + 1)
        return "Drawing now. A real screen takes about half a minute."

    def _passing(self, s, now):
        """Live mode: the latest matching plane that is overhead, or has just
        been as close as it will get. One still on its way in is left to come."""
        def ready(row):
            gone = row["last_at"] < now - 2 * LIVE_LISTEN_S
            near = row["now_dist"] is not None and (
                row["now_dist"] <= OVERHEAD_NM or row["now_dist"] > row["dist"] + .2)
            return not row["drawn"] and (gone or near) and match(row)
        match = self.wanted_flight(s)
        rows = self.store.recent(s["show"], now - LIVE_REDRAW_S - 60, 1000, ready)
        return max(rows, key=lambda r: (r["closest_at"], -r["dist"])) if rows else None

    def draw_if_due(self):
        """Draw when asked or when it is time. True if the screen changed."""
        now, s = self.clock(), self.settings.load()
        asked, live = self.wanted.is_set(), not s["hours_between"]
        if self._since("last_refresh") < self.rest:
            return False
        if not asked:
            hour = time.localtime(now).tm_hour
            if in_quiet_hours(hour, s["quiet_from"], s["quiet_to"]):
                return False
            if live:
                if self._since("last_refresh") < LIVE_REDRAW_S:
                    return False
            elif (self._since("last_draw") < s["hours_between"] * 3600
                    or now < self.not_before):
                return False
        self.wanted.clear()
        if s["lat"] is None:
            return False
        match = self.wanted_flight(s)
        plane = self._passing(s, now) if live else None
        if plane is None and (asked or not live):
            plane = self.store.pick(s["show"], now, match)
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
            details = {}
        count = self.store.count(s["show"], now - 86400, match)
        img = poster.draw_poster(plane, details, count, s["place"], s["theme"])
        self.not_before = now + RETRY_S
        # Noted before the screen starts, so a crash cannot cause rapid redraws.
        self.store.put("last_refresh", now)
        self.panel.show(poster.pack(img))
        out = io.BytesIO()
        img.convert("RGB").save(out, "PNG")
        write_private(self.picture_path, out.getvalue())
        self.store.mark_drawn(plane["id"])
        self.store.put("last_draw", now)
        self.status = "Drew %s." % (plane["callsign"] or plane["reg"] or "a flight")
        return True

    # -- running -----------------------------------------------------------
    def _listen_forever(self):
        while not self.stop.is_set():
            try:
                wait = self.listen_once()
            except Exception:
                log.exception("listening failed")
                wait = RETRY_S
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
                self.status = "Drawing failed: %s" % err
            self.stop.wait(2)
