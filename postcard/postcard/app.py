"""Ties it together: listen for flights, decide when to draw, draw."""
import io
import logging
import os
import threading
import time

from . import poster
from .settings import Settings, write_private
from .source import FlightSource, Unavailable
from .store import Store

log = logging.getLogger("postcard")

LISTEN_EVERY_S = 60
MIN_REDRAW_S = 180              # protects the screen, whoever is asking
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
        self.not_before = 0

    def has_picture(self):
        return os.path.exists(self.picture_path)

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
        self.store.record(planes, self.clock())
        self.status = "Listening. %d overhead at %s." % (
            len(planes), time.strftime("%H:%M", time.localtime(self.clock())))
        return LISTEN_EVERY_S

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

    def draw_if_due(self):
        """Draw when asked or when it is time. True if the screen changed."""
        now, s = self.clock(), self.settings.load()
        asked = self.wanted.is_set()
        if self._since("last_refresh") < self.rest:
            return False
        if not asked:
            hour = time.localtime(now).tm_hour
            if (self._since("last_draw") < s["hours_between"] * 3600 or now < self.not_before
                    or in_quiet_hours(hour, s["quiet_from"], s["quiet_to"])):
                return False
        self.wanted.clear()
        if s["lat"] is None:
            return False
        plane = self.store.pick(s["show"], now)
        if plane is None:
            if asked:
                self.status = "No new flights to draw yet."
            return False
        try:
            details = self.source.details(plane, s["lat"], s["lon"])
        except Unavailable as err:
            if not asked:                # no rush: wait for the full story
                self.not_before = now + max(RETRY_S, err.retry)
                return False
            details = {}
        count = self.store.count(s["show"], now - 86400)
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
            self.stop.wait(wait)

    def run(self):
        threading.Thread(target=self._listen_forever, daemon=True).start()
        while not self.stop.is_set():
            try:
                self.draw_if_due()
            except Exception as err:
                log.exception("drawing failed")
                self.status = "Drawing failed: %s" % err
            self.stop.wait(2)
