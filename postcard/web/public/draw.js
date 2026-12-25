// Draws the postcard on a canvas: the browser's version of the Pi's vivid.py.
import {badge} from "./brain.js";

const PAPER = "#f6f1e4", INK = "#1f1d22", RED = "#aa2a24", GOLD = "#f5bd35", PLAIN = /#003a70/gi;
const PORTRAIT = {
  width: 400, height: 600, art: [14, 14, 386, 432], sunX: [150, 270], sunY: [225, 265], sunR: 62,
  moonX: [90, 310], moonY: 92, moonR: 40, stars: 300,
  clouds: [[[70, 130], [95, 125], 96], [[300, 340], [128, 146], 70]],
  hills: [[356, 26], [384, 20], [410, 14]], plane: [200, 226, 352],
  headline: [482, 92, 30], line: [532, 21, 12], facts: [556, 19, 12], stamp: [582, 15, 10]};
const LANDSCAPE = {
  width: 600, height: 400, art: [14, 14, 586, 272], sunX: [210, 390], sunY: [138, 160], sunR: 60,
  moonX: [250, 430], moonY: 58, moonR: 28, stars: 190,
  clouds: [[[205, 265], [48, 60], 84], [[455, 525], [56, 72], 66]],
  hills: [[222, 20], [240, 14], [257, 9]], plane: [300, 150, 470],
  headline: [337, 100, 30], line: [28, 24, 12], facts: [23, 20, 12], stamp: [24, 15, 10]};
const THEMES = {                         // sky from top to horizon, rays, sun, hills from far to near
  dawn: [["#31457f", "#c97f8f", "#ffd3a1"], "#ffe9c7", "#fff3d6", ["#8c7fa6", "#5a5f8f", "#2c3358"]],
  day: [["#2b7cc4", "#7dbbe6", "#d9effa"], "#ffffff", "#ffd34d", ["#8fbf9a", "#4f9a6b", "#2b6a52"]],
  sunset: [["#5a2b66", "#e0573f", "#ffc653"], "#ffe08a", "#fff0c2", ["#b5475a", "#7a2f55", "#341c3b"]],
  night: [["#060a1c", "#14264f", "#2f4f86"], null, "#f4efdc", ["#223a69", "#152648", "#0a1329"]]};

export const layoutFor = (wide) => wide ? LANDSCAPE : PORTRAIT;

export function themeFor(hour) {
  if (hour >= 5 && hour < 8) { return "dawn"; }
  if (hour >= 8 && hour < 17) { return "day"; }
  return hour >= 17 && hour < 20 ? "sunset" : "night";
}

export function seeded(text) {                  // the same flight always gets the same sky
  let h = 1779033703;
  for (const c of text) { h = Math.imul(h ^ c.codePointAt(0), 3432918353); h = h << 13 | h >>> 19; }
  const next = () => {
    h = h + 0x6d2b79f5 | 0;
    let t = Math.imul(h ^ h >>> 15, 1 | h);
    t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
    return ((t ^ t >>> 14) >>> 0) / 4294967296;
  };
  return {between: (a, b) => a + (b - a) * next(), pick: (list) => list[Math.floor(next() * list.length)]};
}

const rgb = (c) => [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16));
function accentFor(details, rng) {
  const own = (details.colors || []).find((c) => rgb(c).reduce((a, b) => a + b) < 560);
  return own || rng.pick(["#b3262e", "#1d4f91", "#23704b"]);
}

const pictures = new Map();
export function load(url) {
  return new Promise((done, fail) => {
    const img = new Image();
    img.onload = () => done(img);
    img.onerror = () => fail(new Error("no picture"));
    img.src = url;
  });
}
async function planePicture(file, tint, wide) {
  const id = file + (tint || "") + wide;
  if (!pictures.has(id)) {
    const make = async () => {
      const got = await fetch(file);
      if (!got.ok) { throw new Error("no picture"); }
      let text = await got.text();
      if (tint) { text = text.replace(PLAIN, tint); }
      const [w, h] = /viewBox="0 0 ([\d.]+) ([\d.]+)"/.exec(text).slice(1).map(Number);
      // A size of its own, or some browsers draw it blurred or not at all.
      text = text.replace("<svg ", `<svg width="${wide}" height="${wide * h / w}" `);
      const url = URL.createObjectURL(new Blob([text], {type: "image/svg+xml"}));
      try { return await load(url); } finally { setTimeout(() => URL.revokeObjectURL(url), 5000); }
    };
    if (pictures.size > 30) { pictures.clear(); }
    pictures.set(id, make());
    pictures.get(id).catch(() => pictures.delete(id));
  }
  return pictures.get(id);
}

let fonts;
export const ready = () => (fonts = fonts || Promise.all([document.fonts.load("40px Bebas"), document.fonts.load("20px Barlow")]));

export function fit(d, text, family, size, room, least) {
  for (; size > least; size--) {
    d.font = `${size}px ${family}`;
    if (d.measureText(text).width <= room) { break; }
  }
  d.font = `${size}px ${family}`;
  while (text && d.measureText(text).width > room) { text = text.slice(0, -1).trimEnd(); }
  return {text, size, family, wide: d.measureText(text).width};
}

export function write(d, set, x, y, align, color) {
  d.font = `${set.size}px ${set.family}`;
  const m = d.measureText(set.family === "Bebas" ? "H" : "x");      // center on the letters themselves
  d.textAlign = align;
  d.textBaseline = "alphabetic";
  d.fillStyle = color;
  d.fillText(set.text, x, y + (set.family === "Bebas" ? m.actualBoundingBoxAscent / 2 : set.size * .33));
}

const DAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
export function stamp(at, isCatch) {
  const t = new Date(at * 1000), two = (n) => String(n).padStart(2, "0");
  const zone = new Intl.DateTimeFormat("en-US", {timeZoneName: "short"}).formatToParts(t)
    .find((p) => p.type === "timeZoneName").value;
  return `${isCatch ? "Seen" : "Live as of"}: ${DAYS[t.getDay()]} ${two(t.getMonth() + 1)}.${two(t.getDate())}`
    + ` at ${two(t.getHours())}:${two(t.getMinutes())}:${two(t.getSeconds())} ${zone}`;
}

function scene(d, L, theme, rng) {
  const [sky, rays, sunColor, hills] = THEMES[theme], [x0, y0, x1, y1] = L.art;
  const blend = d.createLinearGradient(0, y0, 0, y1);
  sky.forEach((c, i) => blend.addColorStop(i / 2, c));
  d.fillStyle = blend;
  d.fillRect(x0, y0, x1 - x0, y1 - y0);
  const disc = (x, y, r, color, alpha = 1) => {
    d.globalAlpha = alpha;
    d.fillStyle = color;
    d.beginPath(); d.arc(x, y, r, 0, 7); d.fill();
    d.globalAlpha = 1;
  };
  if (theme === "night") {
    for (let i = 0; i < 90; i++) {
      disc(rng.between(x0, x1), rng.between(y0, L.stars + 20), rng.pick([.4, .5, .7, 1]),
           rng.pick(["#ffffff", "#cfdcf5", "#ffe9b0"]));
    }
    const x = rng.pick(L.moonX), y = L.moonY, r = L.moonR - 2, rad = Math.PI / 180, outer = [];
    disc(x, y, L.moonR * 1.85, sunColor, .1);
    for (let i = 0; i <= 30; i++) {
      const t = (70 + i * 220 / 30) * rad;
      outer.push([x + r * Math.cos(t), y - r * Math.sin(t)]);
    }
    const [ax, ay] = outer[0], [bx, by] = outer[30], long = Math.hypot(ax - bx, ay - by);
    for (let i = 1; i < 30; i++) {
      const t = i / 30, bow = Math.sin(Math.PI * t) * r * .72;
      outer.push([bx + (ax - bx) * t + (ay - by) / long * bow, by + (ay - by) * t - (ax - bx) / long * bow]);
    }
    d.fillStyle = sunColor;
    d.beginPath(); outer.forEach((p) => d.lineTo(...p)); d.fill();
  } else {
    const x = rng.between(...L.sunX), y = rng.between(...L.sunY);
    d.globalAlpha = .18;
    d.fillStyle = rays;
    for (let i = 0; i < 17; i++) {
      const a = i * 2 * Math.PI / 17, c = (i + .5) * 2 * Math.PI / 17;
      d.beginPath(); d.moveTo(x, y);
      d.lineTo(x + 700 * Math.cos(a), y + 700 * Math.sin(a));
      d.lineTo(x + 700 * Math.cos(c), y + 700 * Math.sin(c)); d.fill();
    }
    disc(x, y, L.sunR + 24, sunColor, .235); disc(x, y, L.sunR + 12, sunColor, .35); disc(x, y, L.sunR, sunColor);
    d.fillStyle = `rgb(${rgb(sky[2]).map((v) => Math.round(255 * .88 + v * .12)).join()})`;
    for (const [across, down, size] of L.clouds) {
      const cx = rng.between(...across), cy = rng.between(...down);
      for (const [dx, dy, w] of [[0, 0, 1], [.22, -.13, .55], [-.18, .12, .8]]) {
        d.beginPath();
        d.roundRect(cx + dx * size - size * w / 2, cy + dy * size - size * .07, size * w, size * .14, size * .07);
        d.fill();
      }
    }
  }
  L.hills.forEach(([base, swing], i) => {
    const [a, b, c] = [0, 0, 0].map(() => rng.between(0, 6.3));
    d.fillStyle = hills[i];
    d.beginPath(); d.moveTo(x0, y1 + 4);
    for (let x = x0; x < x1 + 4; x += 3) {
      d.lineTo(x, base - swing * (.55 * Math.sin(3.1 * x / 400 + a) + .3 * Math.sin(7.3 * x / 400 + b)
                                  + .15 * Math.sin(17 * x / 400 + c)));
    }
    d.lineTo(x1 + 4, y1 + 4); d.fill();
  });
}

async function aircraft(L, picture, accent, climb, scale, night) {
  const [x, y, room] = L.plane, wide = room * (picture.size || 1);
  if (picture.simple) {
    const [base, mask] = await Promise.all(["", "-tint"].map((s) => load(`/simple/${picture.simple}${s}.png`)));
    const paint = document.createElement("canvas");
    [paint.width, paint.height] = [mask.width, mask.height];
    const p = paint.getContext("2d");
    p.drawImage(mask, 0, 0);
    p.globalCompositeOperation = "source-in";
    p.fillStyle = accent;
    p.fillRect(0, 0, paint.width, paint.height);
    const k = wide / 352 / 2;            // drawn twice as large, for a plane 352 across
    return (d) => [base, paint].forEach((i) =>
      d.drawImage(i, x - i.width * k / 2, y - i.height * k / 2, i.width * k, i.height * k));
  }
  const img = await planePicture(picture.file, picture.tint ? accent : "", Math.round(wide * scale));
  const high = wide * img.height / img.width;
  return (d) => {
    d.save();
    d.translate(x, y);
    d.rotate(-climb * (picture.lean ?? 1) * Math.PI / 180);
    if (night) { d.shadowColor = "#e8edf7"; d.shadowBlur = 2.5 * scale; }
    d.drawImage(img, -wide / 2, -high / 2, wide, high);
    d.restore();
  };
}

export function lettering(d, L, words, accent, when, {ink, soft} = {ink: INK, soft: "#6b665c"}) {
  const {headline, line, facts} = words;
  if (L.width < L.height) {
    for (const [text, family, spot, color] of [
      [headline.toUpperCase(), "Bebas", L.headline, ink], [line.toUpperCase(), "Barlow", L.line, accent],
      [facts.join(" \u2022 "), "Barlow", L.facts, ink], [when, "Barlow", L.stamp, soft]]) {
      write(d, fit(d, text, family, spot[1], L.width - 32, spot[2]), L.width / 2, spot[0], "center", color);
    }
    return;
  }
  const [left, , right, low] = L.art;
  const rows = facts.length > 2 ? [facts.slice(0, 2), facts.slice(2)] : [facts];
  const column = [[line.toUpperCase(), L.line, accent], ...rows.map((r) => [r.join(" \u2022 "), L.facts, ink]),
                  [when, L.stamp, soft]].map(([text, spot, color]) => ({set: fit(d, text, "Barlow", spot[1], 300, spot[2]), step: spot[0], color}));
  const room = right - left - Math.max(...column.map((c) => c.set.wide)) - 24;
  const one = fit(d, headline.toUpperCase(), "Bebas", L.headline[1], room, L.headline[2]);
  const parts = headline.toUpperCase().split(/\s+/);
  const halves = parts.slice(1).map((_, i) => [parts.slice(0, i + 1).join(" "), parts.slice(i + 1).join(" ")])
    .sort((a, b) => Math.max(...a.map((s) => s.length)) - Math.max(...b.map((s) => s.length)))[0];
  const two = halves && Math.min(...halves.map((h) => fit(d, h, "Bebas", 62, room, 30).size));
  if (two && two > one.size * 1.15) {
    halves.forEach((h, i) => write(d, fit(d, h, "Bebas", two, room, 30), left, L.headline[0] + (i ? .43 : -.43) * two, "left", ink));
  } else {
    write(d, one, left, L.headline[0], "left", ink);
  }
  let y = (low + L.height) / 2 - column.reduce((a, c) => a + c.step, 0) / 2;
  for (const {set, step, color} of column) { write(d, set, right, y + step / 2, "right", color); y += step; }
}

// The labels in the corner: where it was seen, then anything special about it.
export function tags({plane, details, catch: isCatch}, rules, place) {
  return [isCatch ? "TODAY'S BEST CATCH" : ("Seen over " + place).toUpperCase(), badge(plane, details, rules).toUpperCase()];
}

// `flight` is {plane, details, at, catch}. Resolves once the whole card is up.
export async function draw(canvas, rules, flight, {wide, place, wideAt = 2}) {
  const L = layoutFor(wide), {plane, details} = flight;
  const theme = themeFor(new Date(flight.at * 1000).getHours());
  const rng = seeded(`${plane.hex}|${plane.callsign}|${flight.at}`), accent = accentFor(details, rng);
  const fly = await aircraft(L, rules.picture(plane, details), accent, rules.data.climb, wideAt, theme === "night");
  await ready();
  canvas.width = L.width * wideAt;
  canvas.height = L.height * wideAt;
  const d = canvas.getContext("2d");
  d.scale(wideAt, wideAt);
  d.fillStyle = PAPER;
  d.fillRect(0, 0, L.width, L.height);
  const [x0, y0, x1, y1] = L.art;
  d.save();
  d.beginPath(); d.rect(x0, y0, x1 - x0, y1 - y0); d.clip();
  scene(d, L, theme, rng);
  fly(d);
  d.restore();
  d.strokeStyle = INK;
  d.lineWidth = 2;
  d.strokeRect(x0 + 1, y0 + 1, x1 - x0 - 2, y1 - y0 - 2);
  let left = x0;
  const [seen, special] = tags(flight, rules, place);
  for (const [text, back, front] of [
    [seen, flight.catch ? GOLD : INK, flight.catch ? INK : PAPER],
    [special, RED, PAPER]]) {
    if (!text) { continue; }
    const set = fit(d, text, "Bebas", 22, left === x0 ? 330 : x1 - left - 20, 12);
    d.fillStyle = back;
    d.fillRect(left, y0, set.wide + 20, 28);
    write(d, set, left + 10, y0 + 14.5, "left", front);
    left += set.wide + 20;
  }
  const words = rules.words(plane, details);
  lettering(d, L, words, accent, stamp(flight.at, flight.catch));
  return words;
}
