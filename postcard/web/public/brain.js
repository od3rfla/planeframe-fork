// Decides what a flight is called, how special it is and which one to show.
// The same rules as the Pi's poster.py, rarity.py and app.py. No page in here,
// so it can be tested on its own.
export const HOLD_S = 120, TURN_S = 120, RARE_AFTER_S = 30, RARE_BY = 2, QUIET_S = 600, OVERHEAD_NM = 2.5;
export const FEED_NM = 10;               // a feed also serves people this close to its spot
export const LEARN_S = 3 * 86400, LEARN_FLIGHTS = 200, KEEP_S = 30 * 86400;

const rad = (d) => d * Math.PI / 180;
export function distance(lat1, lon1, lat2, lon2) {
  const a = rad(lat1), b = rad(lat2);
  const h = Math.sin((b - a) / 2) ** 2 + Math.cos(a) * Math.cos(b) * Math.sin(rad(lon2 - lon1) / 2) ** 2;
  return 2 * 3440.065 * Math.asin(Math.min(1, Math.sqrt(h)));
}

export class Rules {
  constructor(data) {
    this.data = data;
    this.is = Object.fromEntries(Object.entries(data.patterns).map(([k, v]) => [k, new RegExp("^(?:" + v + ")")]));
  }

  brand(callsign, soldBy = "", type = "") {
    const prefix = callsign.slice(0, 3);
    const known = (this.data.flownAs[prefix] || {})[type] || this.data.airlines[prefix] || "";
    return known || !["RPA", "SKW", "ASH"].includes(prefix) ? known : this.data.soldBy[soldBy] || "";
  }

  kind(type, category = "") {
    const is = this.is;
    if (category.startsWith("heli") || is.helicopter.test(type)) { return "helicopter"; }
    if (is.light.test(type)) { return "light"; }
    if (category === "turboprop" || is.prop.test(type)) { return "prop"; }
    if (is.quad.test(type)) { return "quad"; }
    if (is.rear.test(type)) { return "rear"; }
    return category === "wide" || (is.wide.test(type) && !is.narrow.test(type)) ? "wide" : "narrow";
  }

  isPrivate(type) {
    return Boolean(this.data.private[type]) || (!this.data.shapes[type] && this.is.private.test(type));
  }

  // Which picture to use: a painted plane, a plain one, or a simple stand-in.
  picture(plane, details) {
    const {designs, shapes} = this.data, type = plane.type;
    if (this.isPrivate(type)) {
      const like = this.data.private[type] ? type : "C750", [size, lean] = this.data.looks[like];
      return {file: "/planes/" + this.data.private[like] + ".svg", size, lean};
    }
    if (shapes[type]) {
      const has = designs[type] || {}, brand = this.brand(plane.callsign, details.soldBy, type);
      const worn = has[brand] || has[brand + "-" + type.slice(1, 3) + "7"];     // Alaska's 787s differ
      return worn ? {file: "/planes/" + worn + ".svg"} : {file: "/plain/" + shapes[type] + ".svg", tint: true};
    }
    return {simple: this.kind(type, details.category)};
  }

  // Whether its postcard would show the airline's own paint.
  painted(plane, details) {
    return (this.picture(plane, details || {}).file || "").startsWith("/planes/");
  }

  number(plane, details) {
    const match = /^[A-Z]{3}(\d{1,4})$/.exec(plane.callsign);
    const brand = this.brand(plane.callsign, details.soldBy);
    const sold = brand === "air-canada-express" ? "AC"
      : (Object.entries(this.data.soldBy).find(([, name]) => name === brand) || [""])[0];
    const line = sold || details.iata || "";
    return match && line ? line + match[1] : plane.callsign;
  }

  airlineName(plane, details) {
    return this.data.brands[this.brand(plane.callsign, details.soldBy, plane.type)] || details.airline || "";
  }

  words(plane, details) {
    const {shared} = this.data;
    const coded = (name, code) => (shared[code] ? `${name} (${code})` : name);
    const airline = this.airlineName(plane, details);
    const kind = details.typeName || plane.type, flight = this.number(plane, details);
    let headline, line, facts;
    if (details.destination) {
      headline = details.far || details.destination;
      line = `${coded(details.origin, details.org)} to ${coded(details.destination, details.dst)}`;
      facts = [airline, flight, kind];
    } else {
      headline = airline || plane.reg || flight || "Passing by";
      line = kind || "Unknown aircraft";
      facts = [flight, plane.reg].filter((x) => x !== headline);
    }
    facts.push(plane.alt.toLocaleString("en-US") + " ft");
    return {headline, line, facts: [...new Set(facts.filter(Boolean))]};
  }

  airline(plane) {
    const type = plane.type;
    if (this.isPrivate(type) || !/^[A-Z]{3}\d/.test(plane.callsign)) { return ""; }
    const brand = this.brand(plane.callsign, "", type);
    return this.data.parents[brand] || brand || plane.callsign.slice(0, 3);
  }
}

// What this device has seen. `box` is {began, days: {day: {key: count}}, firsts: {key: [id, at]}, best}.
export class Memory {
  constructor(rules, box = {}) {
    this.rules = rules;
    this.box = {began: 0, days: {}, firsts: {}, recent: {}, best: null, ...box};
    this.count();
  }

  count() {
    this.tally = {};
    this.total = 0;
    for (const day of Object.values(this.box.days)) {
      for (const [key, n] of Object.entries(day)) {
        this.tally[key] = (this.tally[key] || 0) + n;
        if (key.startsWith("type ")) { this.total += n; }
      }
    }
  }

  // Counts a flight once per visit, even if the page is opened again meanwhile.
  // Returns what it was the first of, or "".
  meet(plane, now) {
    const box = this.box, id = plane.hex + plane.callsign, held = box.recent[id];
    if (held && now - held.at < 2700) {
      held.at = now;
      return held.first;
    }
    for (const [old, {at}] of Object.entries(box.recent)) {
      if (now - at >= 2700) { delete box.recent[old]; }
    }
    const first = this.record(plane, now);
    box.recent[id] = {at: now, first};
    return first;
  }

  record(plane, now) {
    const box = this.box, day = String(Math.floor(now / 86400)), learned = this.learned(now);
    box.began = box.began || now;
    for (const old of Object.keys(box.days)) {
      if (Number(old) < day - KEEP_S / 86400) { delete box.days[old]; }
    }
    const today = box.days[day] = box.days[day] || {}, name = this.rules.airline(plane);
    let first = "";
    for (const key of [name && "airline " + name, "type " + plane.type]) {
      if (!key) { continue; }
      today[key] = (today[key] || 0) + 1;
      if (!box.firsts[key] && key !== "type ") {
        box.firsts[key] = 1;
        if (learned) { first = first || key; }
      }
    }
    this.count();
    return first;
  }

  learned(now) {
    return Boolean(this.box.began) && now - this.box.began >= LEARN_S && this.total >= LEARN_FLIGHTS;
  }

  bits(key) {
    return Math.min(7, -Math.log2(((this.tally[key] || 0) + 1) / (this.total + 20)));
  }

  big(plane) {
    return ["wide", "quad"].includes(this.rules.kind(plane.type));
  }

  // Higher is more special. A plane that would be drawn plain, because its
  // airline has no livery here, never goes ahead of a painted one.
  score(plane) {
    if (!this.rules.painted(plane, plane.details)) { return 0; }
    const name = this.rules.airline(plane);
    return (this.big(plane) ? 3 : 0) + (name ? .6 * this.bits("airline " + name) : 0)
      + .2 * this.bits("type " + plane.type) + (plane.first ? 2 : 0);
  }

  reason(plane) {
    if (!this.rules.painted(plane, plane.details)) { return ""; }
    if (plane.first) { return "First time seen"; }
    if (this.big(plane)) { return "Big jet"; }
    const name = this.rules.airline(plane);
    return name && this.total >= 100 && (this.tally["airline " + name] || 0) / this.total < .03 ? "Rare here" : "";
  }
}

export function badge(plane, details, rules) {
  if (!plane.first) { return ""; }
  const name = plane.first.startsWith("airline ") ? rules.airlineName(plane, details) : details.typeName || plane.type;
  return name ? "First " + name : "";
}

// Turns one look at the sky into flights that remember where they have been.
export function follow(before, planes, home, radius, now) {
  const next = new Map();
  for (const p of planes) {
    const dist = distance(home.lat, home.lon, p.lat, p.lon), id = p.hex + p.callsign, old = before.get(id);
    if (dist > radius) { continue; }
    const closest = Math.min(dist, old ? old.closest : Infinity);
    next.set(id, {...(old || {id, shown: false, first: ""}), ...p, details: p.details || (old && old.details),
                  dist, closest, met: old ? old.met : false, heard: now});
  }
  for (const [id, old] of before) {      // gone from view, but maybe just now
    if (!next.has(id) && now - old.heard < 3600) { next.set(id, old); }
  }
  return next;
}

// The same look at the sky, seen through a wider or narrower range.
export function rescope(before, planes, home, radius, now) {
  return follow(new Map([...before].filter(([, f]) => f.dist <= radius)), planes, home, radius, now);
}

// How many planes are in range, and how many were heard beyond it.
export function census(near, total, miles) {
  const far = Math.max(0, total - near), count = far.toLocaleString("en-US");
  return {
    title: `In the sky now: ${near} within ${miles} miles` + (far ? `, ${count} farther out` : ""),
    empty: far ? `Nothing within ${miles} miles right now. ${far === 1 ? "One plane is" : count + " planes are"} farther out.`
      : "Nothing in range right now.",
  };
}

export const overhead = (flights, now) => [...flights.values()].filter((f) => f.heard === now);

// The plane to draw next, if it is time: {plane, catch} or null. Without `small`,
// only airline flights come up by themselves.
export function choose(flights, memory, shown, now, best, small = false) {
  const since = now - (shown ? shown.at : 0);
  if (shown && now < shown.holdUntil) { return null; }
  const ready = [...flights.values()].filter((f) => !f.shown && f.details && (small || memory.rules.airline(f))
    && now - f.heard < TURN_S + 60
    && (now - f.heard > 40 || f.dist <= OVERHEAD_NM || f.dist > f.closest + .2));
  ready.sort((a, b) => memory.score(b) - memory.score(a) || b.heard - a.heard);
  const plane = ready[0];
  if (plane && (!shown || since >= TURN_S
      || (since >= RARE_AFTER_S && memory.score(plane) >= shown.score + RARE_BY))) {
    return {plane, catch: false};
  }
  if (!plane && shown && since >= QUIET_S && best && best.plane.id !== shown.id
      && now - best.plane.heard > TURN_S) {
    return {plane: best.plane, catch: true};
  }
  return null;
}
