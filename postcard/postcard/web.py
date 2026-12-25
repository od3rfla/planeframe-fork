"""The control page. Home network only, behind a password.

Plain http: fine on your own Wi-Fi, not for the internet. Requests from
public addresses are refused even if a router port is opened by mistake.
"""
import html
import ipaddress
import json
import logging
import os
import re
import secrets
import threading
import time
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from .poster import words
from .rarity import airline_of
from .settings import DEFAULTS, HOURS, Invalid
from .source import CREDITS

log = logging.getLogger("postcard.web")

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "page.js")
MAX_FORM = 4096
SESSION_S = 7 * 86400
MAX_SESSIONS = 20
MAX_CLIENTS = 8
TRIES, LOCK_S = 5, 300
TAILSCALE = ipaddress.ip_network("100.64.0.0/10")

STYLE = """
:root{--paper:#f4f0e3;--card:#fffdf7;--ink:#1c1b1e;--soft:#5b5645;--red:#aa2a24;--blue:#2a4e8e;
--line:#d9d2be}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);
font:17px/1.45 system-ui,sans-serif}main{max-width:1000px;margin:auto;padding:16px 16px 48px}
a{color:var(--blue)}h1{font-size:28px;margin:0 0 4px}h2{font-size:19px;margin:0 0 12px}
nav{display:flex;gap:4px;margin:0 0 20px;border-bottom:1px solid var(--line)}
nav a{padding:10px 14px;color:var(--soft);text-decoration:none;font-weight:600;
border-bottom:3px solid transparent;margin-bottom:-1px}
nav a[aria-current]{color:var(--ink);border-color:var(--red)}
.cols{display:grid;gap:28px;grid-template-columns:minmax(0,1fr)}
@media(min-width:760px){.cols{grid-template-columns:360px minmax(0,1fr)}}
img{width:100%;height:auto;display:block;border:1px solid var(--line);box-shadow:0 6px 18px #0002}
.now{align-self:start}.soft{color:var(--soft);font-size:15px;margin:0 0 16px}
label{display:block;margin:0 0 14px;font-weight:600}
input,select{display:block;width:100%;margin-top:4px;padding:10px;font:inherit;font-weight:400;
color:inherit;background:#fff;border:1px solid #8d8775;border-radius:6px}
fieldset{border:1px solid var(--line);background:var(--card);border-radius:10px;margin:0 0 18px;
padding:16px 16px 4px}legend{font-weight:700;font-size:18px;padding:0 6px}
.two{display:grid;gap:0 14px;grid-template-columns:repeat(2,minmax(0,1fr));align-items:end}
details{margin:0 0 14px}summary{cursor:pointer;color:var(--blue);font-weight:600;margin:0 0 12px}
button{font:inherit;font-weight:700;padding:11px 18px;border:1px solid var(--red);
border-radius:6px;background:var(--red);color:#fff;cursor:pointer}
button.quiet{background:none;border-color:transparent;color:var(--blue);padding:11px 4px;
text-decoration:underline}
button.pick{background:none;color:var(--blue);border-color:var(--blue);padding:7px 14px;font-size:15px}
.button{display:inline-block;padding:11px 18px;border:1px solid var(--blue);border-radius:6px;
font-weight:700;text-decoration:none}
:focus-visible{outline:3px solid var(--blue);outline-offset:2px}
.row{display:flex;gap:12px;flex-wrap:wrap;margin:14px 0}.note{padding:11px 14px;margin:0 0 18px;
background:#fff;border-left:4px solid var(--blue)}.bad{border-color:var(--red)}
small{font-weight:400;color:var(--soft)}
.sky{list-style:none;margin:0;padding:0;border-top:1px solid var(--line)}
.sky li{display:flex;gap:14px;align-items:center;justify-content:space-between;padding:11px 4px;
border-bottom:1px solid var(--line)}.sky div{min-width:0}.sky b,.sky span{display:block}
.sky b{overflow-wrap:anywhere}.sky span{color:var(--soft);font-size:15px}.sky form{flex:none}
.sky .out b{font-weight:400;color:var(--soft)}
.tag{display:inline-block;margin-left:8px;padding:1px 8px;border-radius:99px;font-size:12px;
font-style:normal;font-weight:700;background:#f3d98a;color:#4a3800;vertical-align:1px}
.tag.on{background:var(--red);color:#fff}
.doing{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 16px;
margin:0 0 24px;display:grid;grid-template-columns:auto minmax(0,1fr);gap:6px 18px}
.doing dt{font-weight:700}.doing dd{margin:0;overflow-wrap:anywhere;font-variant-numeric:tabular-nums}
.doing .bad{color:var(--red);font-weight:700}
.recent{list-style:none;margin:0;padding:0;font-size:15px}.recent li{display:flex;gap:12px;padding:3px 0}
.recent time{color:var(--soft);font-variant-numeric:tabular-nums}
.saved{color:var(--soft);font-size:15px;margin-left:12px}
.frame{margin:0;background:#000;overflow:hidden;cursor:none}
.frame img{width:100vw;height:100vh;object-fit:contain;border:0;box-shadow:none}
.frame p{position:fixed;left:50%;bottom:14px;transform:translateX(-50%);margin:0;padding:6px 14px;
border-radius:99px;background:#000c;color:#fff;font-size:14px;white-space:nowrap}
footer{font-size:13px;color:var(--soft);margin-top:32px}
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
            + ("<noscript><meta http-equiv=refresh content='%s'></noscript>" % reload
               if reload else "") +
            "<meta name=viewport content='width=device-width,initial-scale=1'>"
            "<meta name=apple-mobile-web-app-capable content=yes>"
            "<meta name=apple-mobile-web-app-title content=Postcard>"
            "<title>%s</title><link rel=stylesheet href=/style.css>"
            "<script src=/page.js defer></script><main>%s</main></html>"
            % (esc(title), body)).encode()


def _options(pairs, chosen):
    return "".join("<option value='%s'%s>%s</option>" % (
        esc(v), " selected" if str(v) == str(chosen) else "", esc(t)) for v, t in pairs)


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


def _nav(here):
    return "<nav>%s</nav>" % "".join(
        "<a href='%s'%s>%s</a>" % (path, " aria-current=page" if path == here else "", name)
        for path, name in (("/", "Now"), ("/settings", "Settings")))


def _credits():
    return "<br>".join("<a href='%s' rel=noreferrer>%s</a>" % (esc(url), esc(text))
                       for text, url in CREDITS)


def frame_page(app):
    """Only the picture, edge to edge, for trying it on a small screen."""
    return ("<!doctype html><html lang=en><meta charset=utf-8>"
            "<noscript><meta http-equiv=refresh content=5></noscript>"
            "<meta name=viewport content='width=device-width,initial-scale=1'>"
            "<meta name=apple-mobile-web-app-capable content=yes>"
            "<title>Postcard</title><link rel=stylesheet href=/style.css>"
            "<script src=/page.js defer></script><body class=frame>"
            "<img id=frame-picture data-picture='%s' src='/current.png?%s' alt='The postcard'>"
            "<p id=hint>Click for full screen</p></html>"
            % ((esc(app.store.get("last_refresh", "0")),) * 2)).encode()


def _sky(app, s):
    """Every flight overhead, with the words its postcard would have."""
    rarity, match, shown = app.rarity(), app.wanted_flight(s), app.shown_id()
    rows = []
    for r in app.overhead():
        fits = match(r) and (s["show"] == "all" or airline_of(r["callsign"]) != "")
        rows.append((not fits, -app.special(r), r))
    rows.sort(key=lambda x: x[:2])
    out = []
    for filtered, _, r in rows:
        headline, line, facts = words(r, json.loads(r["details"] or "{}"))
        # with a route, the route says it all; without one, name and aircraft
        title = line if " to " in line and r["org"] else headline
        about = facts if title == line else " \u2022 ".join((line, facts))
        reason = app.first(r) or rarity.reason(r)
        tag = ("<em class='tag on'>On screen</em>" if r["id"] == shown else
               "<em class=tag>%s</em>" % esc(reason) if reason else "")
        out.append("<li%s><div><b>%s%s</b><span>%s</span><span>%s nm away%s</span></div>"
                   "<form method=post action=/show><input type=hidden name=id value=%d>"
                   "<button class=pick aria-label='Show %s'>Show</button></form></li>" % (
                       " class=out" if filtered else "", esc(title), tag, esc(about),
                       r["now_dist"], ", outside your filters" if filtered else "", r["id"],
                       esc(r["callsign"] or r["reg"] or "this plane")))
    return len(out), "".join(out)


def home_page(app, signed=True):
    """What it is doing, what is on the screen, and what is in the sky."""
    s = app.settings.load()
    if s["lat"] is None:
        body = "<p class=note>To begin, <a href=/settings>set where you are</a>.</p>"
        return _page("Flight postcard", "<h1>Flight postcard</h1>" + _nav("/") + body)
    count, sky = _sky(app, s)
    doing = "".join("<dt%s>%s</dt><dd>%s</dd>" % (
        " class=bad" if label == "Trouble" else "", esc(label), esc(text))
        for label, text in app.doing())
    recent = "".join("<li><time>%s</time><span>%s</span></li>" % (
        time.strftime("%H:%M:%S", time.localtime(when)), esc(what)) for when, what in app.recent)
    wide = s["orientation"] == "landscape"
    return _page("Flight postcard", """<h1>Flight postcard</h1>%s<div id=live>
<dl class=doing id=doing>%s</dl>
<div class=cols><section class=now><div id=picture>%s</div>
<div class=row><form method=post action=/draw><button>Draw another</button></form>
<a class=button id=frame-link href=/frame target=postcard data-width=%d data-height=%d>Borderless view</a></div>
<h2>Recent activity</h2><ul class=recent id=recent>%s</ul></section>
<section id=sky><h2>In the sky now: %d</h2>
<p class=soft>Most special first. Pick one to put it on the screen for five minutes.</p>
%s</section></div></div>
%s<footer>%s</footer>""" % (
        _nav("/"), doing, _picture(app), 480 if wide else 320, 320 if wide else 480,
        recent or "<li>Nothing yet.</li>", count,
        "<ul class=sky>%s</ul>" % sky if sky else "<p>Nothing overhead at the moment.</p>",
        "<form method=post action=/logout><button class=quiet>Sign out</button></form>"
        if signed else "", _credits()), "10")


def settings_page(app, note="", bad=False, typed=None):
    """`typed` is what the owner entered, kept when something needs fixing."""
    s = dict(app.settings.load(), **(typed or {}))
    clock = [(h, "%02d:00" % h) for h in range(24)]

    def pick(label, name, pairs):
        return "<label>%s<select name=%s>%s</select></label>" % (
            label, name, _options(pairs, s[name]))

    def box(label, name, extra=""):
        value = "" if s[name] is None else esc(s[name])
        return "<label>%s<input name=%s value='%s' %s></label>" % (label, name, value, extra)

    def group(title, *fields):
        return "<fieldset><legend>%s</legend><div class=two>%s</div></fieldset>" % (
            title, "".join(fields))
    feet = "type=number min=0 max=60000 step=any placeholder=Any"
    return _page("Settings", "<h1>Flight postcard</h1>%s%s<form method=post action=/settings autocomplete=off>"
                 "%s<button>Save</button><span class=saved>%s</span></form>" % (
        _nav("/settings"),
        "<p class='note%s' role=status>%s</p>" % (" bad" if bad else "", esc(note)) if note else "",
        group("Where you are",
              box("Latitude", "lat", "placeholder=1.35"),
              box("Longitude", "lon", "placeholder=103.82"),
              box("Distance <small>nautical miles</small>", "radius_nm", "type=number min=1 max=50"),
              box("Name on the postcard", "place", "maxlength=18"))
        + group("Which flights",
                box("Airport <small>code</small>", "airport",
                    "maxlength=4 autocapitalize=characters autocomplete=off placeholder=Any"),
                pick("Direction", "way", [("in", "Arriving there"), ("out", "Departing from there"),
                                          ("either", "Either")]),
                box("Lowest height <small>feet</small>", "min_ft", feet),
                box("Highest height <small>feet</small>", "max_ft", feet),
                pick("Show", "show", [("airliners", "Airline flights"), ("all", "Everything")]))
        + group("When",
                pick("New postcard every", "hours_between", [
                    (h, "%d hour%s" % (h, "" if h == 1 else "s") if h else "Live") for h in HOURS]),
                "<span></span>",
                pick("Quiet from", "quiet_from", clock), pick("Quiet until", "quiet_to", clock))
        + group("Look",
                pick("Screen", "screen", [("eink", "E-ink, six inks"), ("lcd", "LCD, full color")]),
                pick("Shape", "orientation", [("portrait", "Portrait"), ("landscape", "Landscape")]),
                pick("Colors", "theme", [("auto", "By time of day"), ("dawn", "Dawn"), ("day", "Day"),
                                         ("sunset", "Sunset"), ("night", "Night")]))
        .replace("</div></fieldset>", "</div><details><summary>If the screen looks wrong</summary>"
                 "<div class=two>%s%s</div></details></fieldset>" % (
                     pick("Which way up", "turn", [("upright", "Normal"), ("flipped", "Upside down")]),
                     pick("LCD model", "lcd_model", [
                         ("g", "Generic 3.5 inch"), ("a", "Waveshare (A)"), ("b", "Waveshare (B)"),
                         ("b2", "Waveshare (B) V2")]))),
        time.strftime("Last saved %A at %H:%M:%S", time.localtime(app.settings.saved_at()))
        if app.settings.saved_at() else "Not saved yet"))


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
                 "default-src 'none'; img-src 'self'; style-src 'self'; script-src 'self'; "
                 "connect-src 'self'; "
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
        path, _, query = self.path.partition("?")
        if path == "/page.js":
            with open(SCRIPT, "rb") as fh:
                return self.reply(200, fh.read(), "text/javascript; charset=utf-8")
        if path == "/style.css":
            return self.reply(200, STYLE.encode(), "text/css")
        if not self.signed_in():
            return self.reply(200 if path == "/" else 401, login_page())
        if path == "/":
            return self.reply(200, home_page(self.app, not self.only_here))
        if path == "/settings":
            return self.reply(200, settings_page(self.app, "Saved." if query == "saved" else ""))
        if path == "/frame":
            return self.reply(200, frame_page(self.app))
        if path == "/state":
            return self.reply(200, json.dumps({
                "picture": self.app.store.get("last_refresh", "0"), "dark": self.app.dark,
            }).encode(), "application/json")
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
            self.app.status = self.app.request_draw()
            return self.go_home()
        if path == "/show":
            number = form.get("id", "")
            if not re.fullmatch(r"[0-9]{1,15}", number):
                return self.reply(400, b"Which flight?", "text/plain")
            self.app.status = self.app.request_flight(int(number))
            return self.go_home()
        if path == "/settings":
            try:
                self.app.settings.save(form)
            except Invalid as err:
                typed = {k: v for k, v in form.items() if k in DEFAULTS}
                return self.reply(400, settings_page(self.app, str(err), True, typed))
            self.app.changed.set()
            self.app.note("Settings saved")
            # Going to a fresh page means a reload cannot send old settings again.
            return self.reply(303, extra=(("Location", "/settings?saved"),))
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
