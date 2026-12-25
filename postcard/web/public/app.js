// The page itself: where you are, the flights overhead, and the postcard.
import {HOLD_S, Memory, Rules, badge, choose, follow, overhead} from "./brain.js";
import {draw} from "./draw.js";
import {drawInk} from "./ink.js";

const MILE = .868976;                    // in nautical miles
const $ = (id) => document.getElementById(id), POLL_MS = 30000;
const now = () => Math.floor(Date.now() / 1000);
const store = {
  get(key, other) { try { return JSON.parse(localStorage.getItem(key)) ?? other; } catch { return other; } },
  put(key, value) { try { localStorage.setItem(key, JSON.stringify(value)); } catch { /* private mode: fine */ } },
};
const settings = {lat: null, lon: null, place: "Home", radius: 10, wide: null, small: false, look: "color", ...store.get("settings", {})};
let rules, memory, flights = new Map(), shown = null, best = null, lastLook = 0, timer, awake, busy = false, drawing;
// Opened by Full screen: a tab with nothing in it but the postcard.
const SOLO = new URLSearchParams(location.search).has("full");
document.documentElement.classList.toggle("solo", SOLO);

const save = () => store.put("settings", settings);
const isWide = () => settings.wide ?? innerWidth > innerHeight;

// -- where you are
function setup(open) {
  $("setup").hidden = !open;
  $("live").hidden = settings.lat === null || (feedOpen && !flights.size);
  $("place-button").hidden = open || settings.lat === null;
  $("setup-done").hidden = settings.lat === null;
  $("feed-link").hidden = settings.lat === null;
  $("place-button").textContent = `Over ${settings.place}`;
  $("place").value = settings.place === "Home" ? "" : settings.place;
  $("place").placeholder = "Home";
  $("radius").value = settings.radius;
  $("small").checked = settings.small;
}

function complain(text) {
  $("setup-note").textContent = text;
  $("setup-note").hidden = !text;
}

function settle(lat, lon) {
  Object.assign(settings, {lat, lon});
  save(); complain(""); setup(false);
  [flights, shown, best] = [new Map(), null, null];
  feedWanted = true; closeFeed();
  look();
}

$("locate").addEventListener("click", () => {
  if (!navigator.geolocation) { complain("This browser cannot share a location. Try an airport code."); return; }
  $("locate").disabled = true;
  navigator.geolocation.getCurrentPosition(
    ({coords}) => { $("locate").disabled = false; settle(coords.latitude, coords.longitude); },
    () => { $("locate").disabled = false; complain("Your location was not shared. Try an airport code."); },
    {timeout: 15000, maximumAge: 600000});
});
$("airport-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    const reply = await fetch("/api/airport?code=" + encodeURIComponent($("airport").value.trim()));
    const port = await reply.json();
    if (!reply.ok) { complain(port.error); return; }
    if (settings.place === "Home") { settings.place = port.city.slice(0, 18); }
    settle(...port.spot);
  } catch { complain("That did not go through. Try again."); }
});
$("place").addEventListener("change", () => {
  settings.place = $("place").value.replace(/\s+/g, " ").trim().slice(0, 18) || "Home";
  save(); redraw();
});
$("radius").addEventListener("change", () => { settings.radius = Number($("radius").value); save(); flights = new Map(); look(); });
$("small").addEventListener("change", () => { settings.small = $("small").checked; save(); look(); });
$("place-button").addEventListener("click", () => setup(true));
$("setup-done").addEventListener("click", () => setup(false));

// -- a feed from this person's own computer
const WINDOWS = /Windows/.test(navigator.userAgent), PHONE = /Android|iPhone|iPad/.test(navigator.userAgent)
  || (navigator.maxTouchPoints > 1 && /Macintosh/.test(navigator.userAgent));
let feedOpen = false, feedWanted = true;

function command(windows, site, {key, lat, lon, radius}) {
  const from = `https://opendata.adsb.fi/api/v3/lat/${lat}/lon/${lon}/dist/${radius}`, to = `${site}/api/feed/${key}`;
  return windows
    ? `while(1){curl.exe -sfA flight-postcard -o "$env:TEMP\\sky.json" "${from}"; if($?){curl.exe -sX POST --data-binary "@$env:TEMP\\sky.json" "${to}"}; sleep 20}`
    : `while :; do curl -sfA flight-postcard "${from}" | curl -sX POST --data-binary @- "${to}"; sleep 20; done`;
}

async function openFeed(windows = WINDOWS) {
  feedOpen = true;
  $("feed").hidden = false;
  $("feed-phone").hidden = !PHONE;
  $("feed-mac").setAttribute("aria-pressed", String(!windows));
  $("feed-win").setAttribute("aria-pressed", String(windows));
  $("feed-open").textContent = windows ? "Click Start, type PowerShell, and open it." : "Press Command and Space, type Terminal, and press Return.";
  try {
    const reply = await fetch(`/api/feed-key?lat=${settings.lat.toFixed(1)}&lon=${settings.lon.toFixed(1)}`);
    if (!reply.ok) { throw new Error(); }
    const got = await reply.json();
    $("feed-command").textContent = command(windows, location.origin, got);
    $("feed-spot").textContent = `${got.lat}, ${got.lon} (rounded)`;
  } catch { $("feed-status").textContent = "The command could not be made. Reload the page to try again."; }
}
function closeFeed() { feedOpen = false; $("feed").hidden = true; $("live").hidden = settings.lat === null; }

$("feed-mac").addEventListener("click", () => openFeed(false));
$("feed-win").addEventListener("click", () => openFeed(true));
$("feed-close").addEventListener("click", () => { feedWanted = false; closeFeed(); });
$("feed-link").addEventListener("click", () => { feedWanted = true; setup(false); openFeed(); });
$("feed-copy").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText($("feed-command").textContent);
    $("feed-copy").textContent = "Copied";
    setTimeout(() => { $("feed-copy").textContent = "Copy"; }, 2000);
  } catch { getSelection().selectAllChildren($("feed-command")); }
});

// Offers the feed when the site has nothing better, and says when it is working.
function minding(source) {
  if (source === "feed") {
    if (feedOpen) { closeFeed(); }
  } else if (feedWanted && !feedOpen && source !== "adsb.lol") {
    openFeed();
  }
  $("feed-status").textContent = source === "FlightPortrait" ? "Showing a backup source for now. It misses many planes."
    : source ? "" : "Waiting for your computer...";
  $("live").hidden = !source && !flights.size && feedOpen;
}

// -- the sky
async function look() {
  clearTimeout(timer);
  if (settings.lat === null || document.hidden || busy) { return; }
  busy = true;
  let wait = POLL_MS;
  try {
    // Rounded here, so the exact spot never leaves this device.
    const reply = await fetch(`/api/sky?lat=${settings.lat.toFixed(1)}&lon=${settings.lon.toFixed(1)}`);
    if (reply.status === 401) { location.replace("/join"); return; }
    const sky = await reply.json();
    minding(reply.ok ? sky.source : "");
    if (feedOpen) { wait = 8000; }
    if (!reply.ok) { throw new Error(sky.error); }
    const t = lastLook = now();
    flights = follow(flights, sky.planes, settings, settings.radius * MILE, t);
    for (const f of flights.values()) {
      if (f.heard === t && !f.met) { f.met = true; f.first = memory.meet(f, t); }
    }
    remember(t);
    store.put("memory", memory.box);
    if (sky.source === "feed") { wait = 15000; }
    if (sky.more) { wait = 6000; }
    list();
    await next();
    $("status").textContent = `Checked at ${new Date().toLocaleTimeString()}${sky.source === "feed" ? ", from your feed" : ""}.`;
  } catch (error) {
    $("status").textContent = error.message && !/fetch|JSON/i.test(error.message)
      ? error.message : "Flight data is out of reach. It will try again.";
    wait = feedOpen ? 8000 : 45000;
  } finally {
    busy = false;
    timer = setTimeout(look, wait);
  }
}

function remember(t) {                   // the most special flight of the day
  const day = new Date().toDateString();
  best = best || memory.box.best;
  if (best && best.day !== day) { best = null; }
  for (const f of overhead(flights, t)) {
    if (f.details && memory.rules.airline(f) && memory.reason(f)) {
      const score = memory.score(f);
      if (!best || score > best.score || f.id === best.plane.id) { best = {day, score, plane: {...f}}; }
    }
  }
  memory.box.best = best;
}

async function next() {
  const pick = choose(flights, memory, shown, now(), best, settings.small);
  if (pick) { await show(pick.plane, {isCatch: pick.catch}); }
  if (!shown) { waiting(); }
}

function waiting() {
  const near = overhead(flights, lastLook).filter((f) => f.details && (settings.small || rules.airline(f)))
    .sort((a, b) => memory.score(b) - memory.score(a))[0];
  if (near) { show(near, {}); }          // better than an empty frame on the first visit
}

async function show(f, {isCatch = false, hold = 0}) {
  const live = flights.get(f.id);
  if (live) { live.shown = true; }
  shown = {id: f.id, at: now(), holdUntil: now() + hold, score: isCatch ? -99 : memory.score(f),
           flight: {plane: f, details: f.details || {}, at: f.heard, catch: isCatch}};
  await redraw();
  list();
}

function redrawLabel() { $("look").textContent = settings.look === "ink" ? "Color look" : "E-ink look"; }

async function redraw() {
  if (!shown) { return; }
  $("live").classList.toggle("wide", isWide());
  redrawLabel();
  drawing = Promise.resolve(drawing).then(async () => {              // one at a time, so the latest wins
    try {
      const words = await (settings.look === "ink" ? drawInk : draw)($("card"), rules, shown.flight, {wide: isWide(), place: settings.place});
      $("card").setAttribute("aria-label", `Postcard: ${words.headline}. ${words.line}. ${words.facts.join(", ")}.`);
      $("save").disabled = false;
      hint("");
    } catch { $("status").textContent = "That postcard could not be drawn."; }
  });
  await drawing;
}

function list() {
  const rows = overhead(flights, lastLook).sort((a, b) => memory.score(b) - memory.score(a));
  $("count").textContent = rows.length;
  $("sky").replaceChildren(...rows.map((f) => {
    const make = (tag, text, name) => Object.assign(document.createElement(tag), {textContent: text, className: name || ""});
    const words = rules.words(f, f.details || {}), routed = f.details && f.details.org;
    const li = document.createElement("li"), box = document.createElement("div");
    const title = make("b", routed ? words.line : words.headline);
    const why = shown && shown.id === f.id ? "On the postcard" : badge(f, f.details || {}, rules) || memory.reason(f);
    if (why) { title.append(make("em", why, shown && shown.id === f.id ? "tag on" : "tag")); }
    box.append(title, make("span", (routed ? words.facts : [words.line, ...words.facts]).join(" \u2022 ")),
               make("span", `${(f.dist / MILE).toFixed(1)} miles away`));
    const button = make("button", "Show");
    button.setAttribute("aria-label", "Show " + (f.callsign || f.reg || "this plane"));
    button.addEventListener("click", () => { show(f, {hold: HOLD_S}); store.put("pick", shown); $("card").scrollIntoView({behavior: "smooth", block: "nearest"}); });
    li.append(box, button);
    return li;
  }));
  if (!rows.length) { $("sky").append(Object.assign(document.createElement("li"), {textContent: "Nothing overhead at the moment."})); }
}

// -- the buttons
async function stayAwake() {
  try { awake = await navigator.wakeLock.request("screen"); } catch { /* not every browser can */ }
}
function hint(text) {
  $("hint").textContent = text;
  $("hint").hidden = !text || !SOLO;
}
const fill = async () => { try { await $("card").requestFullscreen(); } catch { /* iPhones: it already fills the page */ } };
$("full").addEventListener("click", async () => {
  // As an app on a phone's home screen there are no tabs to open.
  if (!matchMedia("(display-mode: standalone)").matches) {
    store.put("pick", shown);
    if (window.open("/?full", "_blank")) { return; }
  }
  stayAwake();
  try { await $("card").requestFullscreen(); } catch { $("card").classList.add("filling"); }     // iPhones
});
$("card").addEventListener("click", () => {
  if (document.fullscreenElement) { document.exitFullscreen(); if (SOLO) { return; } }
  if (SOLO) { fill(); return; }
  $("card").classList.remove("filling");
  if (awake) { awake.release(); awake = null; }
});
$("turn").addEventListener("click", () => { settings.wide = !isWide(); save(); redraw(); });
$("look").addEventListener("click", () => { settings.look = settings.look === "ink" ? "color" : "ink"; save(); redraw(); });
$("save").addEventListener("click", () => $("card").toBlob(async (blob) => {
  const file = new File([blob], "postcard.png", {type: "image/png"});
  if (navigator.canShare && navigator.canShare({files: [file]})) {
    try { await navigator.share({files: [file]}); } catch { /* they changed their mind */ }
    return;
  }
  const link = Object.assign(document.createElement("a"), {href: URL.createObjectURL(blob), download: file.name});
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 5000);
}));
document.addEventListener("visibilitychange", () => { if (!document.hidden) { look(); if (awake) { stayAwake(); } } });
addEventListener("resize", () => { if (settings.wide === null) { redraw(); } });

rules = new Rules(await (await fetch("/data.json")).json());
memory = new Memory(rules, store.get("memory", {}));
// Tabs open side by side share one place, look and memory of what has flown over.
addEventListener("storage", ({key}) => {
  if (key === "memory") { memory = new Memory(rules, store.get("memory", {})); best = memory.box.best; }
  if (key === "pick" && SOLO) { shown = store.get("pick", shown); redraw(); }
  if (key !== "settings") { return; }
  const old = {...settings};
  Object.assign(settings, store.get("settings", {}));
  if (old.lat !== settings.lat || old.lon !== settings.lon || old.radius !== settings.radius) {
    [flights, shown, best] = [new Map(), null, null];
    look();
  } else { redraw(); }
});
if (SOLO) {
  if (settings.lat === null) { location.replace("/"); }
  feedWanted = false;
  $("card").classList.add("filling");
  $("card").title = "Click to fill the whole screen, and again to leave";
  hint("Waiting for a plane");
  shown = store.get("pick", null);
  if (shown && now() - shown.at < 1800) { redraw(); } else { shown = null; }
  stayAwake();
}
setup(settings.lat === null);
redrawLabel();
list();
look();
