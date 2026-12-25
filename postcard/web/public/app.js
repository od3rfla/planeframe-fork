// The page itself: where you are, the flights overhead, and the postcard.
import {FEED_NM, HOLD_S, Memory, Rules, badge, choose, distance, follow, overhead} from "./brain.js";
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
// As an app on a phone's home screen there are no tabs to open.
const APP = matchMedia("(display-mode: standalone)").matches || navigator.standalone === true;
const SOLO = new URLSearchParams(location.search).has("full");
document.documentElement.classList.toggle("solo", SOLO);

const save = () => store.put("settings", settings);
const isWide = () => settings.wide ?? innerWidth > innerHeight;

// -- where you are
function setup(open) {
  const known = settings.lat !== null;
  $("setup").hidden = !open;
  $("live").hidden = !known || (feedOpen && !flights.size);
  $("settings-button").hidden = open || !known;
  $("setup-title").textContent = known ? "Settings" : "Where are you?";
  $("options").hidden = !known;
  $("feed-reminder").hidden = !settings.fed;
  $("locate").textContent = known ? "Use where I am now" : "Use my location";
  $("locate").className = known ? "second" : "";
  $("spot").textContent = known ? `Showing planes near ${here()}. To change that, pick one:`
    : "This page draws the planes flying over you as travel posters. First, tell it where to look.";
  $("place").value = settings.place === "Home" ? "" : settings.place;
  $("place").placeholder = "Home";
  $("radius").value = settings.radius;
  $("small").checked = settings.small;
}
const here = () => `${settings.place === "Home" ? "home" : settings.place} (${settings.lat.toFixed(1)}, ${settings.lon.toFixed(1)})`;

function complain(text) {
  $("setup-note").textContent = text;
  $("setup-note").hidden = !text;
}

// `name` is what to call the new spot. A name typed by hand is only kept when
// the move is a small one: the postcard must not name the last place.
function settle(lat, lon, name) {
  const moved = settings.lat === null || distance(settings.lat, settings.lon, lat, lon) > FEED_NM;
  if (moved || settings.named === "auto") { Object.assign(settings, {place: name, named: "auto"}); }
  Object.assign(settings, {lat, lon});
  save(); complain(""); setup(false);
  [flights, shown, best, lastLook, source] = [new Map(), null, null, 0, null];
  memory.box.best = null;                // it was seen from somewhere else
  store.put("memory", memory.box);
  $("airport").value = "";
  feedWanted = true; closeFeed(); list(); caption();
  look();
}

$("locate").addEventListener("click", () => {
  if (!navigator.geolocation) { complain("This browser cannot share a location. Try an airport code."); return; }
  $("locate").disabled = true;
  navigator.geolocation.getCurrentPosition(
    ({coords}) => { $("locate").disabled = false; settle(coords.latitude, coords.longitude, "Home"); },
    () => { $("locate").disabled = false; complain("Your location was not shared. Try an airport code."); },
    {timeout: 15000, maximumAge: 600000});
});
$("airport-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    const reply = await fetch("/api/airport?code=" + encodeURIComponent($("airport").value.trim()));
    const port = await reply.json();
    if (!reply.ok) { complain(port.error); return; }
    settle(...port.spot, port.city.slice(0, 18));
  } catch { complain("That did not go through. Try again."); }
});
$("place").addEventListener("change", () => {
  settings.place = $("place").value.replace(/\s+/g, " ").trim().slice(0, 18) || "Home";
  settings.named = "hand";
  save(); redraw();
});
$("radius").addEventListener("change", () => { settings.radius = Number($("radius").value); save(); flights = new Map(); list(); look(); });
$("small").addEventListener("change", () => { settings.small = $("small").checked; save(); look(); });
$("settings-button").addEventListener("click", () => setup(true));
$("setup-done").addEventListener("click", () => setup(false));

// -- a feed from this person's own computer
const WINDOWS = /Windows/.test(navigator.userAgent), PHONE = /Android|iPhone|iPad/.test(navigator.userAgent)
  || (navigator.maxTouchPoints > 1 && /Macintosh/.test(navigator.userAgent));
let feedOpen = false, feedWanted = true, feedAsked = false, source = null;     // where planes come from, once known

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
  $("feed-steps").hidden = PHONE;
  $("feed-again").hidden = true;
  $("feed-mac").setAttribute("aria-pressed", String(!windows));
  $("feed-win").setAttribute("aria-pressed", String(windows));
  $("feed-open").textContent = windows ? "Click Start, type PowerShell, and open it." : "Press Command and Space, type Terminal, and press Return.";
  explain();
  try {
    const reply = await fetch(`/api/feed-key?lat=${settings.lat.toFixed(1)}&lon=${settings.lon.toFixed(1)}`);
    if (!reply.ok) { throw new Error(); }
    const got = await reply.json();
    $("feed-command").textContent = command(windows, location.origin, got);
    $("feed-spot").textContent = here();
  } catch { feedSays("The command could not be made. Reload the page to try again."); }
}
// Why these steps are on the screen: a first visit, a move, or a feed that stopped.
function explain() {
  const {fed} = settings, moved = fed && distance(fed.lat, fed.lon, settings.lat, settings.lon) > FEED_NM;
  const running = source === "feed", stopped = fed && !moved && !running && source !== null;
  $("feed-title").textContent = running ? "A flight feed is running" : moved ? "New location, new command" : stopped ? "Your flight feed has stopped" : "Start your flight feed";
  $("feed-why").textContent = running ? "Planes are coming in, so there is nothing to do. The steps are here in case you need them again."
    : moved ? `The feed you were using was for ${fed.place === "Home" ? "your last location" : fed.place}, so it cannot send planes for ${settings.place === "Home" ? "here" : settings.place}. If it runs on your computer, close its window${PHONE ? "." : ". Then run this new command."}`
    : stopped ? "Planes have stopped coming in for this spot. Check that the window running the command is still open and that computer is awake. If not, start it again."
      : "This site cannot always get live flights by itself, so your own computer can fetch them. It takes about a minute, and there is nothing to install.";
}
function feedSays(text) { $("feed-status").textContent = text; $("feed-status").hidden = !text; }
function closeFeed() { feedOpen = feedAsked = false; $("feed").hidden = true; $("feed-again").hidden = [null, "feed", "adsb.lol"].includes(source); $("live").hidden = settings.lat === null; }

$("feed-mac").addEventListener("click", () => openFeed(false));
$("feed-win").addEventListener("click", () => openFeed(true));
$("feed-close").addEventListener("click", () => { feedWanted = feedAsked && source === "feed"; closeFeed(); });
for (const id of ["feed-link", "feed-again"]) {
  $(id).addEventListener("click", () => { feedAsked = true; openFeed(); setup(false); $("feed").scrollIntoView({block: "nearest"}); });
}
$("feed-copy").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText($("feed-command").textContent);
    $("feed-copy").textContent = "Copied";
    setTimeout(() => { $("feed-copy").textContent = "Copy the command"; }, 2000);
  } catch { getSelection().selectAllChildren($("feed-command")); }
});

// Offers the feed when the site has nothing better, and says when it is working.
function minding(from) {
  const was = source === "feed";
  source = from;
  if (source === "feed") {
    if (feedOpen && (!feedAsked || !was)) { closeFeed(); }
    if (!settings.fed || settings.fed.lat !== settings.lat || settings.fed.lon !== settings.lon || settings.fed.place !== settings.place) {
      settings.fed = {lat: settings.lat, lon: settings.lon, place: settings.place};
      save();
    }
  } else if (feedWanted && !feedOpen && source !== "adsb.lol") {
    openFeed();
  }
  if (feedOpen) { explain(); }
  feedSays(source === "feed" ? "" : source === "FlightPortrait" ? "Until your feed is running, this page uses a backup source that misses many planes."
    : source ? "" : "Waiting for planes from your computer...");
  $("live").hidden = !source && !flights.size && feedOpen;
  $("feed-again").hidden = feedOpen || source === "feed" || source === "adsb.lol";
}

// -- the sky
async function look() {
  clearTimeout(timer);
  if (settings.lat === null || document.hidden || busy) { return; }
  busy = true;
  let wait = POLL_MS;
  const {lat, lon} = settings;
  try {
    // Rounded here, so the exact spot never leaves this device.
    const reply = await fetch(`/api/sky?lat=${settings.lat.toFixed(1)}&lon=${settings.lon.toFixed(1)}`);
    if (reply.status === 401) { location.replace("/join"); return; }
    const sky = await reply.json();
    if (lat !== settings.lat || lon !== settings.lon) { wait = 0; return; }        // they moved while it was looking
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
    caption();
    $("status").textContent = `Last checked at ${new Date().toLocaleTimeString()}` + ({
      feed: ", using a flight feed running nearby.",
      FlightPortrait: ", using a backup source that misses many planes. Run the flight feed to see them all."}[sky.source] || ".");
  } catch (error) {
    list(); caption();
    $("status").textContent = source === "" ? "" : error.message && !/fetch|JSON/i.test(error.message)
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
  shown = {id: f.id, picked: hold > 0, at: now(), holdUntil: now() + hold, score: isCatch ? -99 : memory.score(f),
           flight: {plane: f, details: f.details || {}, at: f.heard, catch: isCatch}};
  await redraw();
  list(); caption();
}

// What the postcard will do next, in words.
function caption() {
  $("now").classList.toggle("empty", !shown);
  $("why").textContent = !shown && source === "" ? "There are no live flights for this spot yet. Someone's computer nearby has to run the flight feed."
    : !shown ? settings.small ? "The first postcard appears when a plane flies over."
      : "The first postcard appears when an airline flight comes over. For small planes, press Show in the list or turn them on in Settings."
    : shown.flight.catch ? "It is quiet, so here is the best plane seen today. The next one overhead replaces it."
      : shown.picked && now() < shown.holdUntil ? "You picked this one. It stays for five minutes, then new planes take over."
        : "This changes by itself as planes fly over.";
}

function redrawLabel() {
  $("look").textContent = settings.look === "ink" ? "Color look" : "E-ink look";
  $("turn").textContent = isWide() ? "Make it tall" : "Make it wide";
}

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
  $("sky-title").textContent = lastLook ? `In the sky now: ${rows.length} within ${settings.radius} miles` : "In the sky now";
  $("sky").replaceChildren(...rows.map((f) => {
    const make = (tag, text, name) => Object.assign(document.createElement(tag), {textContent: text, className: name || ""});
    const words = rules.words(f, f.details || {}), routed = f.details && f.details.org;
    const li = document.createElement("li"), box = document.createElement("div");
    const title = make("b", routed ? words.line : words.headline);
    const why = shown && shown.id === f.id ? "On the postcard" : memory.reason(f) && badge(f, f.details || {}, rules) || memory.reason(f);
    if (why) { title.append(make("em", why, shown && shown.id === f.id ? "tag on" : "tag")); }
    box.append(title, make("span", (routed ? words.facts : [words.line, ...words.facts]).join(" \u2022 ")),
               make("span", `${(f.dist / MILE).toFixed(1)} miles away`));
    const button = make("button", "Show");
    button.setAttribute("aria-label", "Show " + (f.callsign || f.reg || "this plane"));
    button.addEventListener("click", () => { show(f, {hold: HOLD_S}); store.put("pick", shown); $("card").scrollIntoView({behavior: "smooth", block: "nearest"}); });
    li.append(box, button);
    return li;
  }));
  if (!rows.length) { $("sky").append(Object.assign(document.createElement("li"), {textContent: source === "" ? "Waiting for the flight feed." : lastLook ? "Nothing in range right now. Planes show up here by themselves." : "Looking for planes..."})); }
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
  if (!APP) {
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
  const old = {...settings};     // another tab changed something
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
if (APP) { $("full").textContent = "Full screen"; }
if (!navigator.canShare || !navigator.canShare({files: [new File([""], "postcard.png", {type: "image/png"})]})) { $("save").textContent = "Save picture"; }
setup(settings.lat === null);
redrawLabel(); caption();
list();
look();
