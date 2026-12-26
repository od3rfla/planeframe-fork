// The invite. One secret, INVITE, opens the door; changing it closes the door
// on everyone who used the old one.
export const COOKIE = "__Host-postcard";
const DAYS = 180, text = new TextEncoder();

export const ready = (env) => typeof env.INVITE === "string" && env.INVITE.length >= 16;

async function key(env, use = "cookie") {
  return crypto.subtle.importKey("raw", text.encode(`postcard ${use} ` + env.INVITE),
                                 {name: "HMAC", hash: "SHA-256"}, false, ["sign", "verify"]);
}

const hex = (buffer) => [...new Uint8Array(buffer)].map((b) => b.toString(16).padStart(2, "0")).join("");

async function same(a, b) {              // compares digests, so timing says nothing
  const [x, y] = await Promise.all([a, b].map((v) => crypto.subtle.digest("SHA-256", text.encode(v))));
  const p = new Uint8Array(x), q = new Uint8Array(y);
  let off = 0;
  for (let i = 0; i < p.length; i++) { off |= p[i] ^ q[i]; }
  return off === 0;
}

export const opens = (env, code) => same(String(code).slice(0, 200), env.INVITE);

export async function pass(env, now = Date.now()) {
  const until = String(Math.floor(now / 1000) + DAYS * 86400);
  const sign = hex(await crypto.subtle.sign("HMAC", await key(env), text.encode(until)));
  return `${COOKIE}=${until}.${sign}; Path=/; Max-Age=${DAYS * 86400}; HttpOnly; Secure; SameSite=Lax`;
}

export async function admitted(env, header, now = Date.now()) {
  const found = (header || "").split(/;\s*/).find((c) => c.startsWith(COOKIE + "="));
  const match = found && /^(\d{10,12})\.([0-9a-f]{64})$/.exec(found.slice(COOKIE.length + 1));
  if (!match || Number(match[1]) * 1000 < now) { return false; }
  const sign = Uint8Array.from(match[2].match(/../g), (b) => parseInt(b, 16));
  return crypto.subtle.verify("HMAC", await key(env), sign, text.encode(match[1]));
}

// Where feeds send their planes. A custom domain can sit behind Cloudflare's bot
// check, which a command cannot pass, so FEED_SITE may name another address.
export function feedSite(env, origin) {
  const given = String(env.FEED_SITE || "").trim();
  if (!given) { return origin; }
  try {
    const url = new URL(/^https?:/i.test(given) ? given : "https://" + given);
    // A name with no dot is a typo or a stray paste, not an address.
    return url.protocol === "https:" && url.hostname.includes(".") ? url.origin : origin;
  } catch { return origin; }
}

// A feed key lets one computer send planes for one rounded spot, and no more.
const FEED_DAYS = 180;

export async function feedKey(env, lat, lon, now = Date.now()) {
  const what = `${lat}_${lon}_${Math.floor(now / 1000) + FEED_DAYS * 86400}`;
  return what + "_" + hex(await crypto.subtle.sign("HMAC", await key(env, "feed"), text.encode(what))).slice(0, 40);
}

export async function feedSpot(env, given, now = Date.now()) {
  const match = /^((-?\d{1,2}(?:\.\d)?)_(-?\d{1,3}(?:\.\d)?)_(\d{10,12}))_([0-9a-f]{40})$/.exec(given);
  if (!match || Number(match[4]) * 1000 < now) { return null; }
  const sign = hex(await crypto.subtle.sign("HMAC", await key(env, "feed"), text.encode(match[1]))).slice(0, 40);
  return await same(sign, match[5]) ? {lat: Number(match[2]), lon: Number(match[3])} : null;
}
