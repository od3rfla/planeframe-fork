// The e-ink look: the browser's version of the Pi's poster.py. Six inks, one
// dot at a time. The planes are the Pi's own drawings (see make_data.py).
import {fit, lettering, load, layoutFor, ready, seeded, stamp, tags, themeFor, write} from "./draw.js";

const BLACK = 0, WHITE = 1, YELLOW = 2, RED = 3, EDGE = 4, BLUE = 5, GREEN = 6, TAIL = 7, CLEAR = 255;
const COLORS = {[BLACK]: "#1c1b1e", [WHITE]: "#ece9de", [YELLOW]: "#e2be26", [RED]: "#aa2a24", [BLUE]: "#2a4e8e", [GREEN]: "#3a704a"};
const FILLS = {...COLORS, [EDGE]: "#ff00ff", [TAIL]: "#00ffff"};     // the last two are filled in here
const THEMES = {                         // sky top, sky bottom, sun, far hills, near hills
  dawn: [BLUE, YELLOW, WHITE, BLUE, BLACK], day: [BLUE, WHITE, YELLOW, GREEN, BLUE],
  sunset: [RED, YELLOW, WHITE, RED, BLACK], night: [BLACK, BLUE, WHITE, BLUE, BLACK]};
const HILLS = {tall: [[372, 26], [404, 16]], wide: [[232, 20], [254, 11]]};
const BAYER = [0, 32, 8, 40, 2, 34, 10, 42, 48, 16, 56, 24, 50, 18, 58, 26, 12, 44, 4, 36, 14, 46, 6, 38, 60, 28, 52, 20, 62, 30, 54, 22,
  3, 35, 11, 43, 1, 33, 9, 41, 51, 19, 59, 27, 49, 17, 57, 25, 15, 47, 7, 39, 13, 45, 5, 37, 63, 31, 55, 23, 61, 29, 53, 21];
const SHARP = 4;                         // screen pixels to a dot, so dots stay square when resized

const rgb = (c) => [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16));
const near = (list) => (r, g, b) => list.reduce((best, [ink, c]) => {
  const far = (c[0] - r) ** 2 + (c[1] - g) ** 2 + (c[2] - b) ** 2;
  return far < best[1] ? [ink, far] : best;
}, [WHITE, Infinity])[0];
const inkOf = near(Object.entries(FILLS).map(([ink, c]) => [Number(ink), rgb(c)]));
// Which ink stands for an airline's own color.
export const nearestInk = (color) => near([[RED, [200, 30, 40]], [BLUE, [30, 70, 150]], [GREEN, [30, 130, 70]],
  [YELLOW, [250, 200, 30]], [BLACK, [15, 15, 20]]])(...rgb(color));

function accentFor(details, theme, rng) {
  for (const color of details.colors || []) {
    const ink = nearestInk(color);
    if (ink !== BLACK || theme !== "night") { return ink; }
  }
  return rng.pick([RED, BLUE, GREEN]);
}

function surface(width, height) {
  const canvas = Object.assign(document.createElement("canvas"), {width, height});
  return canvas.getContext("2d", {willReadFrequently: true});
}

const pictures = new Map();              // name -> {width, height, dots}
export function pictureName(picture, wide) {
  const stem = picture.simple ? "simple-" + picture.simple : picture.file.replace(/^.*\/|\.svg$/g, "");
  return `/ink/${stem}-${wide ? "wide" : "tall"}.png`;
}
async function planeDots(name) {
  if (!pictures.has(name)) {
    const img = await load(name), d = surface(img.width, img.height);
    d.drawImage(img, 0, 0);
    const {data} = d.getImageData(0, 0, img.width, img.height), dots = new Uint8Array(img.width * img.height);
    for (let i = 0; i < dots.length; i++) {
      dots[i] = data[i * 4 + 3] < 128 ? CLEAR : inkOf(data[i * 4], data[i * 4 + 1], data[i * 4 + 2]);
    }
    if (pictures.size > 30) { pictures.clear(); }
    pictures.set(name, {width: img.width, height: img.height, dots});
  }
  return pictures.get(name);
}

class Page {
  constructor(width, height) {
    Object.assign(this, {width, height, dots: new Uint8Array(width * height).fill(WHITE), pen: surface(width, height)});
  }

  // Draws smoothly to one side, then keeps only whole dots.
  lay(paint) {
    const {pen, width, height, dots} = this;
    pen.clearRect(0, 0, width, height);
    paint(pen);
    const {data} = pen.getImageData(0, 0, width, height);
    for (let i = 0; i < dots.length; i++) {
      if (data[i * 4 + 3] >= 128) { dots[i] = inkOf(data[i * 4], data[i * 4 + 1], data[i * 4 + 2]); }
    }
  }

  box(x0, y0, x1, y1, ink) {
    for (let y = Math.max(0, y0); y < Math.min(y1, this.height); y++) {
      this.dots.fill(ink, y * this.width + Math.max(0, x0), y * this.width + Math.min(x1, this.width));
    }
  }

  frame(x0, y0, x1, y1) {
    this.box(x0, y0, x1, y0 + 2, BLACK); this.box(x0, y1 - 2, x1, y1, BLACK);
    this.box(x0, y0, x0 + 2, y1, BLACK); this.box(x1 - 2, y0, x1, y1, BLACK);
  }

  place({width, height, dots}, x, y, swap) {
    const left = x - (width >> 1) - width % 2, top = y - (height >> 1);
    for (let j = 0; j < height; j++) {
      for (let i = 0; i < width; i++) {
        const ink = dots[j * width + i], a = left + i, b = top + j;
        if (ink !== CLEAR && a >= 0 && a < this.width && b >= 0 && b < this.height) {
          this.dots[b * this.width + a] = swap[ink] ?? ink;
        }
      }
    }
  }

  show(canvas) {
    const small = surface(this.width, this.height), image = small.createImageData(this.width, this.height);
    const table = Object.fromEntries(Object.entries(COLORS).map(([ink, c]) => [ink, rgb(c)]));
    this.dots.forEach((ink, i) => image.data.set([...table[ink], 255], i * 4));
    small.putImageData(image, 0, 0);
    canvas.width = this.width * SHARP;
    canvas.height = this.height * SHARP;
    const d = canvas.getContext("2d");
    d.imageSmoothingEnabled = false;
    d.drawImage(small.canvas, 0, 0, canvas.width, canvas.height);
  }
}

function scene(page, L, theme, rng, hills) {
  const [top, bottom, sunInk, ...hillInks] = THEMES[theme], [x0, y0, x1, y1] = L.art, night = theme === "night";
  const x = Math.round(night ? rng.pick(L.moonX) : rng.between(...L.sunX));
  const y = Math.round(night ? L.moonY : rng.between(...L.sunY));
  for (let b = y0; b < y1; b++) {
    for (let a = x0; a < x1; a++) {
      let level = (b - y0) / (y1 - y0) * 64;
      if (!night && Math.trunc((Math.atan2(b - y, a - x) + Math.PI) * 5.4) & 1) { level += 14; }
      page.dots[b * page.width + a] = level > BAYER[(b & 7) * 8 + (a & 7)] + .5 ? bottom : top;
    }
  }
  if (night) {
    for (let i = 0; i < 70; i++) {
      const a = Math.round(rng.between(x0 + 4, x1 - 5)), b = Math.round(rng.between(y0 + 4, L.stars)), size = rng.pick([1, 1, 2]);
      page.box(a, b, a + size, b + size, rng.pick([WHITE, WHITE, YELLOW]));
    }
    page.lay((d) => {                    // the outer edge, then a flatter one back
      const rad = Math.PI / 180, r = L.moonR;
      const from = [x + r * Math.cos(70 * rad), y - r * Math.sin(70 * rad)];
      d.fillStyle = COLORS[sunInk];
      d.beginPath(); d.arc(x, y, r, -70 * rad, -290 * rad, true);
      const end = [x + r * Math.cos(290 * rad), y - r * Math.sin(290 * rad)], long = Math.hypot(from[0] - end[0], from[1] - end[1]);
      for (let i = 1; i < 30; i++) {
        const t = i / 30, bow = Math.sin(Math.PI * t) * r * .72;
        d.lineTo(end[0] + (from[0] - end[0]) * t + (from[1] - end[1]) / long * bow,
                 end[1] + (from[1] - end[1]) * t - (from[0] - end[0]) / long * bow);
      }
      d.fill();
    });
  } else {
    page.lay((d) => { d.fillStyle = COLORS[sunInk]; d.beginPath(); d.arc(x, y, L.sunR, 0, 7); d.fill(); });
    page.lay((d) => {
      d.fillStyle = COLORS[WHITE];
      for (const [across, down, size] of L.clouds) {
        const cx = rng.between(...across), cy = rng.between(...down);
        for (const [dx, dy, w] of [[0, 0, 1], [.22, -.13, .55], [-.18, .12, .8]]) {
          d.beginPath();
          d.roundRect(cx + dx * size - size * w / 2, cy + dy * size - size * .07, size * w, size * .14, size * .07);
          d.fill();
        }
      }
    });
  }
  hills.forEach(([base, swing], i) => page.lay((d) => {
    const [a, b, c] = [0, 0, 0].map(() => rng.between(0, 6.3));
    d.fillStyle = COLORS[hillInks[i]];
    d.beginPath(); d.moveTo(x0, y1);
    for (let h = x0; h <= x1 + 3; h += 3) {
      d.lineTo(h, base - swing * (.55 * Math.sin(3.1 * h / 400 + a) + .3 * Math.sin(7.3 * h / 400 + b)
                                  + .15 * Math.sin(17 * h / 400 + c)));
    }
    d.lineTo(x1 + 3, y1); d.fill();
  }));
}

// Takes the same things as draw() in draw.js.
export async function drawInk(canvas, rules, flight, {wide, place}) {
  const L = layoutFor(wide), {plane, details} = flight, theme = themeFor(new Date(flight.at * 1000).getHours());
  const rng = seeded(`${plane.hex}|${plane.callsign}|${flight.at}`), accent = accentFor(details, theme, rng);
  const [dots] = await Promise.all([planeDots(pictureName(rules.picture(plane, details), wide)), ready()]);
  const page = new Page(L.width, L.height), [x0, y0, x1, y1] = L.art;
  scene(page, L, theme, rng, HILLS[wide ? "wide" : "tall"]);
  page.place(dots, L.plane[0], L.plane[1], {[EDGE]: theme === "night" ? WHITE : BLACK, [TAIL]: accent});
  // Clear anything that strayed past the picture, then frame it.
  page.box(0, 0, L.width, y0, WHITE); page.box(0, y1, L.width, L.height, WHITE);
  page.box(0, 0, x0, L.height, WHITE); page.box(x1, 0, L.width, L.height, WHITE);
  page.frame(x0, y0, x1, y1);
  let left = x0;
  tags(flight, rules, place).forEach((text, i) => {
    if (!text) { return; }
    const set = fit(page.pen, text, "Bebas", 22, i ? x1 - left - 20 : 330, 12), right = left + Math.round(set.wide) + 20;
    page.box(left, y0, right, y0 + 28, i ? RED : flight.catch ? YELLOW : BLACK);
    if (!i) { page.frame(left, y0, right, y0 + 28); }
    page.lay((d) => write(d, set, left + 10, y0 + 14.5, "left", COLORS[!i && flight.catch ? BLACK : WHITE]));
    left = right;
  });
  const words = rules.words(plane, details);
  page.lay((d) => lettering(d, L, words, COLORS[accent === YELLOW ? RED : accent], stamp(flight.at, flight.catch),
                            {ink: COLORS[BLACK], soft: COLORS[BLACK]}));
  page.show(canvas);
  return words;
}
