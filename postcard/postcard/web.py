"""The control page. Home network only, behind a password.

Plain http: fine on your own Wi-Fi, not for the internet. Requests from
public addresses are refused even if a router port is opened by mistake.
"""
import html
import ipaddress
import logging
import secrets
import threading
import time
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from .settings import HOURS, Invalid
from .source import CREDITS

log = logging.getLogger("postcard.web")

MAX_FORM = 4096
SESSION_S = 7 * 86400
MAX_SESSIONS = 20
MAX_CLIENTS = 8
TRIES, LOCK_S = 5, 300
TAILSCALE = ipaddress.ip_network("100.64.0.0/10")

STYLE = """
:root{--paper:#f4f0e3;--ink:#1c1b1e;--red:#aa2a24;--blue:#2a4e8e;--line:#cfc8b4}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);
font:17px/1.45 system-ui,sans-serif}main{max-width:960px;margin:auto;padding:20px 16px 48px}
h1{font-size:30px;margin:4px 0 18px;letter-spacing:.02em}h2{font-size:19px;margin:0 0 12px}
.cols{display:grid;gap:28px;grid-template-columns:minmax(0,1fr)}
@media(min-width:760px){.cols{grid-template-columns:340px minmax(0,1fr)}}
img{width:100%;max-width:400px;height:auto;display:block;border:1px solid var(--line);
box-shadow:0 6px 18px #0002}label{display:block;margin:0 0 14px;font-weight:600}
input,select{display:block;width:100%;margin-top:4px;padding:10px;font:inherit;color:inherit;
background:#fff;border:1px solid #8d8775;border-radius:6px}.two{display:grid;gap:0 14px;
grid-template-columns:1fr 1fr}button{font:inherit;font-weight:700;padding:11px 18px;border:0;
border-radius:6px;background:var(--red);color:#fff;cursor:pointer}
button.quiet{background:none;color:var(--blue);padding:11px 4px;text-decoration:underline}
:focus-visible{outline:3px solid var(--blue);outline-offset:2px}
.row{display:flex;gap:12px;flex-wrap:wrap;margin:14px 0}.note{padding:11px 14px;margin:0 0 18px;
background:#fff;border-left:4px solid var(--blue)}.bad{border-color:var(--red)}
small{font-weight:400;color:#55513f}.scroll{overflow-x:auto}table{border-collapse:collapse;
width:100%;font-size:15px}td,th{text-align:left;padding:7px 10px 7px 0;white-space:nowrap;
border-bottom:1px solid var(--line)}section{margin:0 0 34px}.button{display:inline-block;padding:11px 18px;border:1px solid var(--blue);border-radius:6px;
color:var(--blue);font-weight:700;text-decoration:none}.watch{max-width:400px;margin:auto}
.wide{max-width:900px}.wide img{max-width:none}
footer{font-size:13px;color:#55513f}
"""


def allowed_address(text):
    try:
        ip = ipaddress.ip_address(text.split("%")[0])
    except ValueError:
        return False
    ip = getattr(ip, "ipv4_mapped", None) or ip
    return (ip.is_private or ip.is_loopback or ip.is_link_local
            or (ip.version == 4 and ip in TAILSCALE)) and not ip.is_unspecified


class Guard:
    """Sessions and login limits, in memory: a restart signs everyone out."""

    def __init__(self, clock=time.monotonic):
        self.clock, self.lock = clock, threading.Lock()
        self.sessions, self.fails = {}, []

    def locked(self):
        with self.lock:
            now = self.clock()
            self.fails = [t for t in self.fails if now - t < LOCK_S]
            return len(self.fails) >= TRIES

    def failed(self):
        with self.lock:
            self.fails.append(self.clock())

    def start(self):
        token = secrets.token_urlsafe(32)
        with self.lock:
            self.fails.clear()
            while len(self.sessions) >= MAX_SESSIONS:
                self.sessions.pop(min(self.sessions, key=self.sessions.get))
            self.sessions[token] = self.clock() + SESSION_S
        return token

    def valid(self, token):
        with self.lock:
            ends = self.sessions.get(token)
            return ends is not None and self.clock() < ends

    def end(self, token):
        with self.lock:
            self.sessions.pop(token, None)


def esc(value):
    return html.escape(str(value), quote=True)


def _page(title, body, reload=""):
    return ("<!doctype html><html lang=en><meta charset=utf-8>"
            + ("<meta http-equiv=refresh content='%s'>" % reload if reload else "") +
            "<meta name=viewport content='width=device-width,initial-scale=1'>"
            "<meta name=apple-mobile-web-app-capable content=yes>"
            "<meta name=apple-mobile-web-app-title content=Postcard>"
            "<title>%s</title><link rel=stylesheet href=/style.css><main>%s</main></html>"
            % (esc(title), body)).encode()


def _options(pairs, chosen):
    return "".join("<option value='%s'%s>%s</option>" % (
        esc(v), " selected" if v == chosen else "", esc(t)) for v, t in pairs)


def login_page(note=""):
    return _page("Sign in", "<h1>Flight postcard</h1>%s<form method=post action=/login>"
                 "<label>Password<input type=password name=password required autofocus "
                 "autocomplete=current-password></label><button>Sign in</button></form>"
                 % ("<p class='note bad' role=alert>%s</p>" % esc(note) if note else ""))


def _picture(app):
    if not app.has_picture():
        return "<p class=note>Nothing drawn yet.</p>"
    return ("<img src='/current.png?%s' alt='The postcard now on the screen'>"
            % esc(app.store.get("last_refresh", "0")))


def _credits():
    return "<br>".join("<a href='%s' rel=noreferrer>%s</a>" % (esc(url), esc(text))
                       for text, url in CREDITS)


def watch_page(app):
    """Just the picture. It reloads itself, so it suits a spare screen."""
    return _page("Flight postcard", "<div class='watch%s'>%s<p>%s</p><p><a href=/>Settings</a></p>"
                 "<footer>%s</footer></div>" % (
                     " wide" if app.settings.load()["orientation"] == "landscape" else "",
                     _picture(app), esc(app.status), _credits()), "10")


def home_page(app, note="", bad=False, reload=""):
    s = app.settings.load()
    match = app.wanted_flight(s)
    clock = [(h, "%02d:00" % h) for h in range(24)]
    rows = "".join(
        "<tr><td>%s<td>%s<td>%s<td>%s<td>%s<td>%s ft<td>%s nm" % (
            time.strftime("%a %H:%M", time.localtime(r["closest_at"])),
            esc(r["callsign"] or "-"), esc(r["type"] or "-"), esc(r["reg"] or "-"),
            esc("%s to %s" % (r["org"], r["dst"]) if r["org"] else "-"),
            "{:,}".format(r["alt"]), r["dist"]) for r in app.store.recent(s["show"], limit=40, keep=match))
    where = lambda v: "" if v is None else esc(v)
    return _page("Flight postcard", """
<h1>Flight postcard</h1>%(note)s<p class=note>%(status)s</p>
<div class=cols><section><h2>On the screen</h2>%(picture)s
<div class=row><form method=post action=/draw><button>Draw a new one</button></form>
<a class=button href=/watch>Watch live</a></div>
</section><section><h2>Settings</h2><form method=post action=/settings>
<div class=two><label>Latitude<input name=lat inputmode=text value='%(lat)s' placeholder=1.35></label>
<label>Longitude<input name=lon inputmode=text value='%(lon)s' placeholder=103.82></label></div>
<div class=two><label>Place on poster<input name=place maxlength=18 value='%(place)s'></label>
<label>Colors<select name=theme>%(theme)s</select></label>
<label>Distance <small>nautical miles</small>
<input name=radius_nm type=number min=1 max=50 value='%(radius)s'></label>
<label>New postcard every<select name=hours_between>%(hours)s</select></label>
<label>Quiet from<select name=quiet_from>%(qf)s</select></label>
<label>Quiet until<select name=quiet_to>%(qt)s</select></label>
</div>
<h2>Screen</h2><div class=two>
<label>Screen type<select name=screen>%(screen)s</select></label>
<label>LCD model<select name=lcd_model>%(lcd_model)s</select></label>
<label>Orientation<select name=orientation>%(orientation)s</select></label>
<label>Which way up<select name=turn>%(turn)s</select></label></div>
<h2>Which flights</h2><div class=two>
<label>Airport <small>code</small>
<input name=airport maxlength=4 autocapitalize=characters autocomplete=off value='%(airport)s'
placeholder=Any></label>
<label>Direction<select name=way>%(way)s</select></label>
<label>Lowest height <small>feet</small><input name=min_ft type=number min=0 max=60000 step=any
value='%(min_ft)s' placeholder=Any></label>
<label>Highest height <small>feet</small><input name=max_ft type=number min=0 max=60000 step=any
value='%(max_ft)s' placeholder=Any></label>
<label>Show<select name=show>%(show)s</select></label></div>
<button>Save</button></form></section></div>
<section><h2>Last 24 hours: %(count)s</h2><div class=scroll><table>
<tr><th>Closest<th>Flight<th>Type<th>Registration<th>Route<th>Height<th>Distance</tr>%(rows)s</table></div>
</section><form method=post action=/logout><button class=quiet>Sign out</button></form>
<footer>%(credits)s</footer>""" % {
        "note": "<p class='note%s' role=status>%s</p>" % (" bad" if bad else "", esc(note))
                if note else "",
        "status": esc(app.status), "picture": _picture(app),
        "lat": where(s["lat"]), "lon": where(s["lon"]), "place": esc(s["place"]),
        "radius": s["radius_nm"],
        "hours": _options([(h, "%d hour%s" % (h, "" if h == 1 else "s") if h else
                            "Live") for h in HOURS],
                          s["hours_between"]),
        "qf": _options(clock, s["quiet_from"]), "qt": _options(clock, s["quiet_to"]),
        "show": _options([("airliners", "Airline flights"), ("all", "Everything")], s["show"]),
        "theme": _options([("auto", "By time of day"), ("dawn", "Dawn"), ("day", "Day"),
                           ("sunset", "Sunset"), ("night", "Night")], s["theme"]),
        "airport": esc(s["airport"]), "min_ft": where(s["min_ft"]), "max_ft": where(s["max_ft"]),
        "screen": _options([("eink", "E-ink, six inks"), ("lcd", "LCD, full color")], s["screen"]),
        "lcd_model": _options([("g", "Generic 3.5 inch"), ("a", "Waveshare (A)"),
                               ("b", "Waveshare (B)"), ("b2", "Waveshare (B) V2")], s["lcd_model"]),
        "orientation": _options([("portrait", "Portrait"), ("landscape", "Landscape")],
                                s["orientation"]),
        "turn": _options([("upright", "Normal"), ("flipped", "Upside down")], s["turn"]),
        "way": _options([("in", "Arriving there"), ("out", "Departing from there"),
                         ("either", "Either")], s["way"]),
        "count": app.store.count(s["show"], keep=match), "rows": rows,
        "credits": _credits()}, reload)


class Handler(BaseHTTPRequestHandler):
    app = guard = None
    only_here = ()                      # laptop mode: names this page answers to
    timeout = 10                        # a stalled visitor is dropped
    server_version, sys_version = "postcard", ""

    def log_message(self, fmt, *args):
        pass                            # no visitor log to leak

    def reply(self, code, body=b"", kind="text/html; charset=utf-8", extra=()):
        self.send_response(code)
        for name, value in (
                ("Content-Type", kind), ("Content-Length", str(len(body))),
                ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"),
                ("Referrer-Policy", "same-origin"), ("Connection", "close"),
                ("Content-Security-Policy",
                 "default-src 'none'; img-src 'self'; style-src 'self'; "
                 "form-action 'self'; base-uri 'none'; frame-ancestors 'none'"), *extra):
            self.send_header(name, value)
        self.end_headers()
        self.close_connection = True
        if self.command != "HEAD":
            self.wfile.write(body)

    def go_home(self, *extra):
        self.reply(303, extra=(("Location", "/"),) + extra)

    def token(self):
        try:
            cookie = SimpleCookie(self.headers.get("Cookie", ""))
        except CookieError:
            return ""
        return cookie["session"].value if "session" in cookie else ""

    def signed_in(self):
        if self.only_here:              # this computer only; no password needed
            return self.headers.get("Host") in self.only_here
        return self.guard.valid(self.token())

    def do_GET(self):
        if not allowed_address(self.client_address[0]):
            return self.reply(403, b"Home network only.", "text/plain")
        path = urlsplit(self.path).path
        if path == "/style.css":
            return self.reply(200, STYLE.encode(), "text/css")
        if not self.signed_in():
            return self.reply(200 if path == "/" else 401, login_page())
        if path == "/":
            return self.reply(200, home_page(self.app))
        if path == "/watch":
            return self.reply(200, watch_page(self.app))
        if path == "/current.png" and self.app.has_picture():
            with open(self.app.picture_path, "rb") as fh:
                return self.reply(200, fh.read(), "image/png")
        return self.reply(404, b"Not found.", "text/plain")

    def do_POST(self):
        if not allowed_address(self.client_address[0]):
            return self.reply(403, b"Home network only.", "text/plain")
        # Another website must not be able to press our buttons.
        origin = self.headers.get("Origin")
        if origin is None or urlsplit(origin).netloc != self.headers.get("Host"):
            return self.reply(403, b"Cross-site request refused.", "text/plain")
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            length = -1
        if not 0 <= length <= MAX_FORM:
            return self.reply(413, b"Form too large.", "text/plain")
        raw = self.rfile.read(length).decode("utf-8", "replace")
        form = {k: v[0] for k, v in parse_qs(raw, max_num_fields=20).items()}
        path = urlsplit(self.path).path

        if path == "/login":
            if self.guard.locked():
                return self.reply(429, login_page("Too many tries. Wait five minutes."))
            if not self.app.settings.check_password(form.get("password", "")):
                self.guard.failed()
                log.warning("wrong password from %s", self.client_address[0])
                return self.reply(401, login_page("That password is not right."))
            return self.go_home(("Set-Cookie", "session=%s; HttpOnly; SameSite=Strict; "
                                 "Path=/; Max-Age=%d" % (self.guard.start(), SESSION_S)))
        if not self.signed_in():
            return self.reply(401, login_page("Please sign in again."))
        if path == "/logout":
            self.guard.end(self.token())
            return self.go_home(("Set-Cookie", "session=; Path=/; Max-Age=0"))
        if path == "/draw":
            return self.reply(200, home_page(self.app, self.app.request_draw(), reload="7;url=/"))
        if path == "/settings":
            try:
                self.app.settings.save(form)
            except Invalid as err:
                return self.reply(400, home_page(self.app, str(err), bad=True))
            self.app.changed.set()
            return self.reply(200, home_page(self.app, "Saved."))
        return self.reply(404, b"Not found.", "text/plain")


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, app, laptop=False):
        names = ()
        if laptop:
            address = ("127.0.0.1", address[1])      # invisible to the network
            names = ("127.0.0.1:%d" % address[1], "localhost:%d" % address[1])
        handler = type("BoundHandler", (Handler,),
                       {"app": app, "guard": Guard(), "only_here": names})
        self.slots = threading.BoundedSemaphore(MAX_CLIENTS)
        super().__init__(address, handler)

    def process_request(self, request, client_address):
        if not self.slots.acquire(blocking=False):
            return self.shutdown_request(request)
        try:
            super().process_request(request, client_address)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()

    def handle_error(self, request, client_address):
        log.debug("connection problem", exc_info=True)
