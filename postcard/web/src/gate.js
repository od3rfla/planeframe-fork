// The invite. One secret, INVITE, opens the door; changing it closes the door
// on everyone who used the old one.
export const COOKIE = "__Host-postcard";
const DAYS = 180, text = new TextEncoder();

export const ready = (env) => typeof env.INVITE === "string" && env.INVITE.length >= 16;

async function key(env) {
  return crypto.subtle.importKey("raw", text.encode("postcard cookie " + env.INVITE),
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
