// The server side of the web postcard: checks the invite, hands out the page,
// and fetches flights for everyone through one polite queue.
import {DurableObject} from "cloudflare:workers";
import {FEED_NM} from "../public/brain.js";
import {LIVE, airport, details, distance, planes} from "./flights.js";
import {admitted, feedKey, feedSite, feedSpot, opens, pass, ready} from "./gate.js";

const RADIUS_NM = 35;                    // always the same, so neighbors share an answer
const RADIUS_MILES = Math.round(RADIUS_NM * 1.15078);
const FRESH_MS = 28000;                  // how long one look at the sky lasts
const GAP_MS = 1200;                     // the sources are free: about one request a second
const MAX_WAITING = 20;
const LOOKUPS = 35;                      // to the names service, for each request
const AT_ONCE = 5, PATIENCE_MS = 4000;    // look several up together, and send what is ready
const FEED_MS = 75000, FEED_GAP_MS = 8000;       // a feed counts as live this long; no faster than this
const MAX_BODY = 3 * 1024 * 1024;
const OPEN = new Set(["/join", "/join.js", "/style.css", "/icon.svg", "/icon.png"]);
const SAFE = {
  "Content-Security-Policy": "default-src 'none'; img-src 'self' blob: data:; style-src 'self'; "
    + "script-src 'self'; connect-src 'self'; font-src 'self'; manifest-src 'self'; form-action 'self'; "
    + "base-uri 'none'; frame-ancestors 'none'",
  "Referrer-Policy": "no-referrer", "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY",
  "Permissions-Policy": "geolocation=(self), camera=(), microphone=()",
  "Strict-Transport-Security": "max-age=31536000", "X-Robots-Tag": "noindex, nofollow",
};

function reply(body, status = 200, headers = {}) {
  return new Response(body, {status, headers: {"Cache-Control": "no-store", ...SAFE, ...headers}});
}

const json = (value, status = 200) =>
  reply(JSON.stringify(value), status, {"Content-Type": "application/json"});

async function asset(env, request, path) {
  const found = await env.ASSETS.fetch(new Request(new URL(path, request.url), {headers: request.headers}));
  const out = new Response(found.body, found);
  for (const [name, value] of Object.entries(SAFE)) { out.headers.set(name, value); }
  out.headers.set("Cache-Control", /^\/(planes|plain|simple|ink|fonts)\//.test(path)
    ? "private, max-age=86400" : "private, no-cache");
  return out;
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url), path = url.pathname;
    if (!ready(env)) { return reply("Not set up yet: add a secret named INVITE.", 503); }
    if (path === "/api/join" && request.method === "POST") {
      const from = request.headers.get("Origin");
      if (from !== url.origin) { return reply("", 403); }
      const code = (await request.text()).slice(0, 300);
      return await opens(env, code)
        ? reply(null, 204, {"Set-Cookie": await pass(env)}) : json({error: "That invite does not work."}, 403);
    }
    if (path.startsWith("/api/feed/") && request.method === "POST") {
      return receive(env, request, path.slice("/api/feed/".length));
    }
    if (request.method !== "GET" && request.method !== "HEAD") { return reply("", 405); }
    if (OPEN.has(path)) { return asset(env, request, path === "/join" ? "/join.html" : path); }
    if (!await admitted(env, request.headers.get("Cookie"))) {
      return path === "/" ? reply(null, 302, {Location: "/join"}) : reply("", 401);
    }
    if (path === "/api/sky" || path === "/api/feed-key") {
      const lat = Number(url.searchParams.get("lat") || NaN), lon = Number(url.searchParams.get("lon") || NaN);
      if (!(Math.abs(lat) <= 90 && Math.abs(lon) <= 180)) { return json({error: "Where?"}, 400); }
      // Only a spot rounded to a tenth of a degree goes any further.
      const spot = [Number(lat.toFixed(1)), Number(lon.toFixed(1))];
      return path === "/api/sky" ? answer(env, "sky", ...spot)
        : json({key: await feedKey(env, ...spot), lat: spot[0], lon: spot[1], radius: RADIUS_NM,
                site: feedSite(env, url.origin)});
    }
    if (path === "/api/airport") {
      const code = (url.searchParams.get("code") || "").toUpperCase();
      return /^[A-Z0-9]{3,4}$/.test(code) ? answer(env, "port", code) : json({error: "Which airport?"}, 400);
    }
    return asset(env, request, path);
  },
};

// Planes sent by a friend's own computer. The reply is plain words, because it
// shows up in their Terminal window.
async function receive(env, request, key) {
  const say = (words, status) => reply(words + "\n", status, {"Content-Type": "text/plain"});
  const spot = await feedSpot(env, key);
  if (!spot) { return say("This command is out of date. Copy a new one from the website.", 403); }
  if (Number(request.headers.get("Content-Length") || 0) > MAX_BODY) { return say("Too much at once.", 413); }
  let list;
  try {
    const body = await request.text();
    if (body.length > MAX_BODY) { return say("Too much at once.", 413); }
    list = planes(JSON.parse(body)).slice(0, 400);
  } catch {
    return say("No flight data came through this time. Trying again shortly.", 400);
  }
  await env.SKY.get(env.SKY.idFromName("sky")).feed(spot.lat, spot.lon, list);
  return say(`Sent ${list.length} plane${list.length === 1 ? "" : "s"} within ${RADIUS_MILES} miles. Leave this window open.`, 200);
}

async function answer(env, what, ...args) {
  try {
    const {status, body} = await env.SKY.get(env.SKY.idFromName("sky"))[what](...args);
    return json(body, status);
  } catch {
    return json({error: "Flight data is unavailable for now."}, 502);
  }
}

// There is one of these for the whole site.
export class Sky extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env);
    this.skies = new Map();              // rounded spot -> {at, promise}
    this.feeds = new Map();              // rounded spot -> {at, lat, lon, list}
    this.names = new Map();              // address -> {until, value}
    this.known = new Map();              // plane + callsign + spot -> {at, value}
    this.line = Promise.resolve();
    this.waiting = 0;
    this.paused = new Map();             // source -> until when, after it says no
  }

  async get(url) {
    const got = await fetch(url, {headers: {"User-Agent": "flight-postcard/0.1"},
                                  signal: AbortSignal.timeout(12000)});
    if (got.status === 404) { return null; }
    if (!got.ok) {
      const error = new Error("HTTP " + got.status);
      error.retry = Math.min(3600, Math.max(30, Number(got.headers.get("Retry-After"))
        || Number(got.headers.get("X-RateLimit-Reset")) || 60));
      throw error;
    }
    const body = await got.text();
    if (body.length > MAX_BODY) { throw new Error("reply too large"); }
    const value = JSON.parse(body);
    if (!value || typeof value !== "object" || Array.isArray(value)) { throw new Error("unexpected reply"); }
    return value;
  }

  // The first source that answers. One that says no is left alone for a while.
  async first(lat, lon) {
    const why = [];
    for (const {name, url} of LIVE) {
      if (Date.now() < (this.paused.get(name) || 0)) { why.push(name + " is resting"); continue; }
      try {
        return {source: name, list: planes(await this.get(url(lat, lon, RADIUS_NM)) || {})};
      } catch (error) {
        why.push(`${name}: ${/^HTTP \d+$/.test(error.message) ? error.message : "no answer"}`);
        // A plain refusal is an answer: do not keep asking.
        this.paused.set(name, Date.now() + (error.message === "HTTP 403" ? 3600 : error.retry || 30) * 1000);
      }
    }
    throw new Error(why.join(", "));
  }

  // Looks at the sky go out one at a time with a pause after each.
  look(lat, lon) {
    if (this.waiting >= MAX_WAITING) { return Promise.reject(new Error("too many visitors at once")); }
    this.waiting++;
    const turn = this.line.then(async () => {
      try {
        return await this.first(lat, lon);
      } finally {
        this.waiting--;
      }
    });
    this.line = turn.catch(() => {}).then(() => new Promise((done) => setTimeout(done, GAP_MS)));
    return turn;
  }

  asker(budget) {
    return async (url) => {
      const held = this.names.get(url);
      if (held && held.until > Date.now()) { return held.value; }
      if (budget.left <= 0) { throw new Error("enough for now"); }
      budget.left--;
      if (this.names.size > 5000) { this.names.clear(); }
      const value = this.get(url).then((v) => v || {});     // shared by all who ask meanwhile
      this.names.set(url, {value, until: Date.now() + (url.includes("/flights/") ? 6 : 24 * 7) * 3600000});
      value.catch(() => this.names.delete(url));
      return value;
    };
  }

  feed(lat, lon, list) {
    const spot = lat + "," + lon, now = Date.now(), held = this.feeds.get(spot);
    if (held && now - held.at < FEED_GAP_MS) { return; }
    for (const [old, {at}] of this.feeds) { if (now - at > FEED_MS) { this.feeds.delete(old); } }
    if (this.feeds.size < 200 || held) { this.feeds.set(spot, {at: now, lat, lon, list}); }
  }

  // The nearest live feed that still covers this spot, or null.
  fed(lat, lon, now) {
    let best = null, least = FEED_NM;
    for (const feed of this.feeds.values()) {
      const away = distance(lat, lon, feed.lat, feed.lon);
      if (now - feed.at < FEED_MS && away <= least) { [best, least] = [feed, away]; }
    }
    return best;
  }

  async sky(lat, lon) {
    const spot = lat + "," + lon, now = Date.now(), feed = this.fed(lat, lon, now);
    let look = feed ? {at: feed.at, promise: Promise.resolve({source: "feed", list: feed.list})} : this.skies.get(spot);
    if (!feed && (!look || now - look.at > FRESH_MS)) {
      if (this.skies.size > 200) { this.skies.clear(); }
      look = {at: now, promise: this.look(lat, lon)};
      this.skies.set(spot, look);
      look.promise.catch(() => { if (this.skies.get(spot) === look) { this.skies.delete(spot); } });
    }
    let list, source;
    try {
      ({list, source} = await look.promise);
    } catch (error) {
      return {status: 503, body: {error: "No flight data yet.", why: error.message}};
    }
    const total = list.length;           // the page says how many are beyond its range
    const airline = (p) => /^[A-Z]{3}\d/.test(p.callsign), away = (p) => distance(lat, lon, p.lat, p.lon);
    list = [...list].sort((a, b) => airline(b) - airline(a) || away(a) - away(b)).slice(0, 80);
    const ask = this.asker({left: LOOKUPS}), until = Date.now() + PATIENCE_MS;
    const id = (plane) => plane.hex + plane.callsign + spot;
    const old = (plane) => (this.known.get(id(plane)) || {at: 0}).at < now - 3600000;
    const todo = list.filter(old);
    const worker = async () => {
      while (todo.length && Date.now() < until) {
        const plane = todo.shift();
        try {
          const value = await details(ask, plane, lat, lon);
          if (this.known.size > 5000) { this.known.clear(); }
          this.known.set(id(plane), {at: now, value});
        } catch { /* next time */ }
      }
    };
    await Promise.all(Array.from({length: AT_ONCE}, worker));
    const more = list.some(old);
    const out = list.map((plane) => ({...plane, details: (this.known.get(id(plane)) || {}).value || null}));
    return {status: 200, body: {at: look.at, source, more, total, planes: out}};
  }

  async port(code) {
    const found = await airport(this.asker({left: 1}), code);
    return found.spot ? {status: 200, body: found}
      : {status: 404, body: {error: "No airport called " + code + " was found."}};
  }
}
