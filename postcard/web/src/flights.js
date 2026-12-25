// Flight data, cleaned up and made sense of. The same rules as the Pi's
// source.py; no Cloudflare in here, so it can be tested on its own.
import data from "./data.json" with {type: "json"};

const LOW_FT = 6000, NEAR_NM = 45, NAMES = "https://data.flightportrait.com";
// Where the Worker looks when nobody nearby is running a feed. adsb.lol allows
// 500 requests a day for each address. FlightPortrait hears fewer places.
export const LIVE = [
  {name: "adsb.lol", url: (lat, lon, r) => `https://api.adsb.lol/v2/point/${lat}/${lon}/${r}`},
  {name: "FlightPortrait", url: (lat, lon, r) => `${NAMES}/v2/point/${lat}/${lon}/${r}`},
];

export function clean(value, limit = 40) {
  if (typeof value !== "string") { return ""; }
  return value.replace(/[^\x20-\x7e\xa1-\u024f]/g, "").replace(/\s+/g, " ").trim().slice(0, limit);
}

const num = (v) => (typeof v === "number" && Number.isFinite(v) ? v : null);
const rad = (d) => d * Math.PI / 180;

export function distance(lat1, lon1, lat2, lon2) {
  const a = rad(lat1), b = rad(lat2);
  const h = Math.sin((b - a) / 2) ** 2
    + Math.cos(a) * Math.cos(b) * Math.sin(rad(lon2 - lon1) / 2) ** 2;
  return 2 * 3440.065 * Math.asin(Math.min(1, Math.sqrt(h)));
}

export function planes(reply) {
  if (!reply || !Array.isArray(reply.ac)) { throw new Error("unexpected reply"); }
  const found = [];
  for (const row of reply.ac) {
    if (!row || typeof row !== "object") { continue; }
    const hex = clean(row.hex, 8).toLowerCase(), alt = num(row.alt_baro);
    const lat = num(row.lat), lon = num(row.lon);
    if (!/^~?[0-9a-f]{6}$/.test(hex) || alt === null || lat === null || lon === null) { continue; }
    found.push({
      hex, lat, lon, alt: Math.trunc(alt),
      callsign: clean(row.flight, 12).toUpperCase().replace(/[^A-Z0-9]/g, ""),
      type: clean(row.t, 4).toUpperCase().replace(/[^A-Z0-9]/g, ""),
      reg: clean(row.r, 10).toUpperCase().replace(/[^A-Z0-9-]/g, ""),
      climb: Math.trunc(num(row.baro_rate) || num(row.geom_rate) || 0),
    });
  }
  return found;
}

function motion(plane, spot) {
  const away = distance(plane.lat, plane.lon, ...spot);
  if (away > 30 || plane.alt > 4000 + 450 * away || Math.abs(plane.climb) < 300) { return ""; }
  return plane.climb < 0 ? "in" : "out";
}

export function soldBy(callsign, flight) {
  const digits = callsign.replace(/\D/g, ""), seen = [];
  for (const leg of Array.isArray(flight.legs) ? flight.legs : []) {
    const number = clean(leg && leg.flight, 8).toUpperCase();
    if (/^[A-Z0-9]{2}\d{1,4}$/.test(number)) {
      if (number.slice(2) === digits) { return number.slice(0, 2); }
      seen.push(number.slice(0, 2));
    }
  }
  return seen.length && new Set(seen).size === 1 ? seen[0] : "";
}

export function knownRoutes(flight) {
  const pairs = [];
  if (Array.isArray(flight.route) && flight.route.length >= 2) {
    pairs.push([flight.route[0], flight.route.at(-1)]);
  }
  for (const leg of Array.isArray(flight.legs) ? flight.legs : []) {
    if (leg && typeof leg === "object") { pairs.push([leg.org, leg.dst]); }
  }
  const good = new Map();
  for (const pair of pairs.map((p) => p.map((c) => clean(c, 4).toUpperCase()))) {
    if (pair.every((c) => /^[A-Z0-9]{3,4}$/.test(c))) { good.set(pair.join(), pair); }
  }
  return [...good.values()].slice(0, 5);
}

export function cityOf(code, given) {
  const plain = (given || "").split(/[(/,]/)[0].trim();
  return data.shared[code] || data.fixed[code] || plain || code;
}

// `ask(path)` returns a reply from the names service, or {} if it has nothing.
export async function airport(ask, code) {
  const port = await ask(NAMES + "/v1/airports/" + encodeURIComponent(code));
  const lat = num(port.lat), lon = num(port.lon);
  const usual = clean(port.iata, 4).toUpperCase() || code;
  return {code: usual, city: cityOf(usual, clean(port.municipality, 40)).slice(0, 24),
          spot: lat === null || lon === null ? null : [lat, lon]};
}

// The first known route that could really pass over this spot. Airlines reuse
// numbers, so what is on record can be a different trip.
async function legsOver(ask, flight, lat, lon, plane) {
  for (const [org, dst] of knownRoutes(flight)) {
    const a = await airport(ask, org), b = await airport(ask, dst);
    if (!a.spot || !b.spot) { continue; }
    const toHere = distance(...a.spot, lat, lon), onward = distance(lat, lon, ...b.spot);
    if (plane.alt < LOW_FT && Math.min(toHere, onward) > NEAR_NM) { continue; }
    if (motion(plane, a.spot) === "in" || motion(plane, b.spot) === "out") { continue; }
    if (toHere + onward <= distance(...a.spot, ...b.spot) * 1.15 + 80) {
      return [a, b, toHere > onward ? a : b];
    }
  }
  return null;
}

export async function details(ask, plane, lat, lon) {
  const out = {org: "", dst: "", origin: "", destination: "", far: "", airline: "", iata: "",
               typeName: "", category: "", colors: [], soldBy: ""};
  const known = /^[A-Z0-9]{2,12}$/.test(plane.callsign);
  const flight = known ? await ask(NAMES + "/v1/flights/" + plane.callsign) : {};
  out.soldBy = soldBy(plane.callsign, flight);
  const route = await legsOver(ask, flight, lat, lon, plane);
  if (route) {
    [out.origin, out.destination, out.far] = route.map((p) => p.city);
    [out.org, out.dst] = route.map((p) => p.code);
  }
  if (/^[A-Z]{3}\d/.test(plane.callsign)) {
    const line = await ask(NAMES + "/v1/airlines/" + plane.callsign.slice(0, 3));
    const code = clean(line.iata, 2).toUpperCase();
    out.airline = clean(line.name, 32);
    out.iata = /^[A-Z0-9]{2}$/.test(code) ? code : "";
    out.colors = (Array.isArray(line.palette) ? line.palette.slice(0, 4) : [])
      .filter((c) => typeof c === "string" && /^#[0-9A-Fa-f]{6}$/.test(c));
  }
  if (plane.type) {
    const kind = await ask(NAMES + "/v1/types/" + plane.type);
    out.typeName = clean(kind.name, 32);
    out.category = clean(kind.category, 16).toLowerCase();
  }
  return out;
}
