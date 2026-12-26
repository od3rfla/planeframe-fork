// Run with: npm test
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import test from "node:test";
import {HOLD_S, Memory, Rules, badge, census, choose, follow, overhead, rescope} from "../public/brain.js";
import {nearestInk, pictureName} from "../public/ink.js";
import {LIVE, clean, details, distance, knownRoutes, planes, soldBy} from "../src/flights.js";
import {COOKIE, admitted, feedKey, feedSite, feedSpot, opens, pass, ready} from "../src/gate.js";

const data = JSON.parse(readFileSync(new URL("../src/data.json", import.meta.url)));
const rules = new Rules(data), INVITE = "a-long-enough-invite";
const at = {lat: 1.35, lon: 103.82}, T = 1800000000;
const plane = (hex, callsign, type, more = {}) =>
  ({hex, callsign, type, reg: "9V-ABC", alt: 5000, climb: 0, lat: 1.35, lon: 103.83, details: {}, ...more});

test("the invite opens the door, and nothing else does", async () => {
  const env = {INVITE}, cookie = (await pass(env)).split(";")[0];
  assert.ok(ready(env));
  for (const bad of [{}, {INVITE: ""}, {INVITE: "short"}]) { assert.ok(!ready(bad)); }
  assert.ok(await opens(env, INVITE));
  for (const bad of ["", "a", INVITE + "x", INVITE.toUpperCase()]) { assert.ok(!await opens(env, bad)); }
  assert.ok(await admitted(env, "other=1; " + cookie));
  const [until, sign] = cookie.slice(COOKIE.length + 1).split(".");
  for (const bad of [null, "", "x=1", `${COOKIE}=`, `${COOKIE}=${until}.${"0".repeat(64)}`,
                     `${COOKIE}=${Number(until) + 1}.${sign}`, `${COOKIE}=${until}.`]) {
    assert.ok(!await admitted(env, bad), String(bad));
  }
  assert.ok(!await admitted({INVITE: "another-long-invite"}, cookie), "a new invite ends old passes");
  assert.ok(!await admitted(env, cookie, Date.now() + 181 * 86400000), "passes run out");
  assert.match(await pass(env), /HttpOnly; Secure; SameSite=Lax/);
});

test("bad flight rows are dropped and text is scrubbed", () => {
  const good = {hex: "76CDB1", flight: "SIA1<b>", t: "A359", r: "9V-SMA", alt_baro: 9000, lat: 1.3, lon: 103.8};
  const found = planes({ac: [good, null, 5, {...good, alt_baro: "ground"}, {...good, lat: "x"}, {...good, hex: "zz"}]});
  assert.equal(found.length, 1);
  assert.equal(found[0].callsign, "SIA1B");
  assert.throws(() => planes({}));
  assert.equal(clean("a\u202e\n b\u0000"), "a b");
});

test("routes and tickets", async () => {
  assert.equal(soldBy("RPA4449", {legs: [{flight: "AA4449"}]}), "AA");
  assert.deepEqual(knownRoutes({route: ["SIN", "LHR"], legs: [{org: "SIN", dst: "LHR"}, {org: "<x>", dst: 3}]}), [["SIN", "LHR"]]);
  const replies = {"/v1/flights/SIA1": {route: ["SIN", "LHR"]}, "/v1/airports/SIN": {municipality: "Singapore", iata: "SIN", lat: 1.36, lon: 103.99},
                   "/v1/airports/LHR": {municipality: "London", iata: "LHR", lat: 51.47, lon: -.45},
                   "/v1/airlines/SIA": {name: "Singapore Airlines", iata: "SQ", palette: ["#123456", "red;"]}, "/v1/types/A359": {name: "Airbus A350-900"}};
  const got = await details(async (url) => replies[new URL(url).pathname] || {}, plane("76cdb1", "SIA1", "A359"), at.lat, at.lon);
  assert.deepEqual([got.org, got.dst, got.far, got.iata, got.colors], ["SIN", "LHR", "London", "SQ", ["#123456"]]);
  assert.equal(rules.words(plane("76cdb1", "SIA1", "A359"), got).line, "Singapore to London (LHR)");
});

test("every picture named exists in the repository", () => {
  const designs = new URL("../../designs/", import.meta.url), here = new URL("../public/", import.meta.url);
  for (const worn of Object.values(data.designs)) {
    for (const name of Object.values(worn)) { readFileSync(new URL(name + ".svg", designs)); }
  }
  for (const name of Object.values(data.shapes)) { readFileSync(new URL(`plain/${name}.svg`, here)); }
  for (const kind of ["wide", "quad", "narrow", "rear", "prop", "light", "helicopter"]) {
    for (const end of ["", "-tint"]) { readFileSync(new URL(`simple/${kind}${end}.png`, here)); }
  }
  const picture = (c, t, d = {}) => rules.picture(plane("aaaaaa", c, t), d);
  assert.equal(picture("ASA1", "B789").file, "/planes/alaska-787-787-9.svg");
  assert.equal(picture("ASA1", "B738").file, "/planes/alaska-737-800.svg");
  assert.equal(picture("RPA1", "E75L", {soldBy: "UA"}).file, "/planes/united-express-e175.svg");
  assert.deepEqual(picture("ROU1", "A320"), {file: "/plain/a320.svg", tint: true});
  assert.equal(picture("EJA1", "GLF6").file, "/planes/private-citation-x.svg");
  assert.equal(picture("", "M20P").simple, "light");
  assert.deepEqual(picture("N137ME", "C182"), {file: "/planes/skyhawk-cessna-172.svg", size: .8, lean: 1});
  assert.deepEqual(picture("N407NY", "B06"), {file: "/planes/bell-bell-407.svg", size: 1, lean: -.5});
  assert.equal(picture("CNS128", "PC12").file, "/planes/pilatus-pilatus-pc12.svg");
  assert.equal(rules.airline(plane("aaaaaa", "CNS128", "PC12")), "");
});

test("every plane has an e-ink picture, tall and wide", () => {
  const here = new URL("../public", import.meta.url), codes = Object.entries(data.shapes);
  const all = Object.values(data.designs).flatMap((worn) => Object.values(worn)).map((name) => ({file: `/planes/${name}.svg`}));
  all.push(...codes.map(([, name]) => ({file: `/plain/${name}.svg`, tint: true})));
  all.push(...["wide", "quad", "narrow", "rear", "prop", "light", "helicopter"].map((simple) => ({simple})));
  for (const picture of all) {
    for (const wide of [false, true]) { readFileSync(new URL(here + pictureName(picture, wide))); }
  }
  assert.equal(pictureName({file: "/planes/ita-airways-a330-900neo.svg"}, true), "/ink/ita-airways-a330-900neo-wide.png");
  assert.deepEqual(["#0033a0", "#c8102e", "#00843d", "#ffcc00", "#111111"].map(nearestInk), [5, 3, 6, 2, 0]);
});

test("Alaska's partners go by the right name", () => {
  const horizon = plane("aaaaaa", "QXE2102", "E75L"), hawaiian = {...plane("bbbbbb", "ASA830", "A332"), first: "airline hawaiian"};
  const ticket = {airline: "Alaska Airlines", iata: "AS"};
  assert.equal(rules.number(horizon, {airline: "Horizon Air", iata: "QX"}), "AS2102");
  assert.equal(rules.brand("SKW3012", "AS", "E75L"), "alaska");
  assert.equal(rules.airlineName(hawaiian, ticket), "Hawaiian Airlines");
  assert.equal(rules.number(hawaiian, ticket), "AS830");
  assert.equal(badge(hawaiian, ticket, rules), "First Hawaiian Airlines");
  assert.equal(rules.picture(hawaiian, ticket).file, "/planes/hawaiian-a330-200.svg");
  assert.equal(rules.picture(horizon, {}).file, "/planes/alaska-e175.svg");
  assert.equal(rules.airline(hawaiian), "hawaiian");
  assert.equal(rules.airline(plane("cccccc", "ASA1", "B738")), "alaska");
});

test("a new range keeps the planes already heard", () => {
  const home = {lat: 40, lon: -74}, at = (hex, miles) => ({hex, callsign: "UAL" + hex, lat: 40 + miles * .868976 / 60, lon: -74});
  const sky = [at("a", 3), at("b", 8), at("c", 25)], ids = (flights) => overhead(flights, 100).map((f) => f.hex).sort().join("");
  const ten = follow(new Map(), sky, home, 10 * .868976, 100);
  ten.get("aUALa").shown = true;
  const thirty = rescope(ten, sky, home, 30 * .868976, 100), five = rescope(thirty, sky, home, 5 * .868976, 100);
  assert.deepEqual([ids(ten), ids(thirty), ids(five)], ["ab", "abc", "a"]);
  assert.ok(five.get("aUALa").shown, "it remembers what was already on the postcard");
});

test("the page says how many planes are beyond its range", () => {
  assert.equal(census(2, 30, 10).title, "In the sky now: 2 within 10 miles, 28 farther out");
  assert.equal(census(5, 5, 30).title, "In the sky now: 5 within 30 miles");
  assert.equal(census(0, 1, 5).empty, "Nothing within 5 miles right now. One plane is farther out.");
  assert.equal(census(0, 0, 5).empty, "Nothing in range right now.");
});

test("small planes come up by themselves only when asked for", () => {
  const memory = new Memory(rules), skyhawk = plane("cccccc", "N137ME", "C172");
  const one = follow(new Map(), [skyhawk], at, 10, T);
  assert.equal(choose(one, memory, null, T, null), null);
  assert.equal(choose(one, memory, null, T, null, true).plane.callsign, "N137ME");
  const both = follow(new Map(), [skyhawk, plane("aaaaaa", "AAL9", "A321")], at, 10, T);
  assert.equal(choose(both, memory, null, T, null, true).plane.callsign, "AAL9", "airliners still go first");
});

test("special planes first, then best catch, and picks stay up", () => {
  const memory = new Memory(rules), hour = 3600;
  for (let i = 0; i < 300; i++) { memory.meet(plane("b" + i, "AAL" + i, "A321"), T - 5 * 86400 + i); }
  let sky = follow(new Map(), [plane("aaaaaa", "AAL9", "A321"), plane("bbbbbb", "BAW6", "A35K")], at, 10, T);
  for (const f of sky.values()) { f.first = memory.meet(f, T); }
  const big = [...sky.values()].find((f) => f.callsign === "BAW6");
  assert.equal(memory.reason(big), "First time seen");
  assert.equal(badge(big, {airline: "British Airways"}, rules), "First British Airways");
  assert.equal(memory.meet(big, T + 60), big.first, "reopening the page is not a new visit");
  assert.equal(choose(sky, memory, null, T, null).plane.callsign, "BAW6");
  big.shown = true;
  const shown = {id: big.id, at: T, holdUntil: T + HOLD_S, score: memory.score(big)};
  assert.equal(choose(sky, memory, shown, T + HOLD_S - 1, null), null, "held");
  assert.equal(choose(sky, memory, shown, T + HOLD_S + 1, null).plane.callsign, "AAL9", "last heard as the hold began, and still remembered");
  sky.get("aaaaaaAAL9").shown = true;
  const best = {plane: big}, other = {id: "x", at: T, holdUntil: 0, score: 0};
  assert.equal(choose(sky, memory, other, T + 500, best), null);
  assert.deepEqual(choose(sky, memory, other, T + 601, best), {plane: big, catch: true});
  assert.equal(choose(sky, memory, {...other, id: big.id}, T + hour, best), null, "once is enough");
  assert.equal(overhead(follow(sky, [], at, 10, T + 20), T + 20).length, 0);
  assert.ok(Math.abs(distance(40.64, -73.78, 33.94, -118.41) - 2146) < 10);
});

test("an airline with no livery gets no head start", () => {
  const memory = new Memory(rules), jumbo = plane("aaaaaa", "XQZ5", "B77W"), usual = plane("bbbbbb", "AAL9", "A321");
  for (let i = 0; i < 300; i++) { memory.meet(plane("b" + i, "AAL" + i, "A321"), T - 5 * 86400 + i); }
  const sky = follow(new Map(), [jumbo, usual], at, 10, T);
  for (const f of sky.values()) { f.first = memory.meet(f, T); }
  assert.equal(choose(sky, memory, null, T, null).plane.callsign, "AAL9");
  sky.get("bbbbbbAAL9").shown = true;
  assert.equal(choose(sky, memory, null, T, null).plane.callsign, "XQZ5", "but it still gets its turn");
  assert.equal(memory.reason(sky.get("aaaaaaXQZ5")), "");
  const express = plane("cccccc", "SKW9", "E75L");
  assert.ok(!rules.painted(express, {}) && rules.painted(express, {soldBy: "UA"}));
});

test("nothing is a first on a new device", () => {
  const memory = new Memory(rules);
  assert.equal(memory.meet(plane("aaaaaa", "BAW6", "A35K"), T), "");
  assert.equal(memory.meet(plane("aaaaab", "QTR6", "A359"), T + 4 * 86400), "", "too few flights to know");
});

test("only a rounded spot is ever asked about", () => {
  for (const {url} of LIVE) { assert.match(url(1.4, 103.8, 35), /^https:\/\/[a-z.]+\/[a-z0-9/]+\/1\.4\/(lon\/)?103\.8\/(dist\/)?35$/); }
});

test("feeds can use another address than the page", () => {
  const page = "https://planes.example.com", other = "https://postcard.example.workers.dev";
  assert.equal(feedSite({}, page), page);
  for (const given of [other, other + "/", ` ${other}/#an-invite `, "postcard.example.workers.dev"]) { assert.equal(feedSite({FEED_SITE: given}, page), other); }
  for (const bad of ["http://postcard.example.workers.dev", "https://", "not an address", "ozayexamplepaste1234"]) { assert.equal(feedSite({FEED_SITE: bad}, page), page); }
});

test("a feed key works for its own spot only", async () => {
  const env = {INVITE}, key = await feedKey(env, 1.4, -103.8);
  assert.deepEqual(await feedSpot(env, key), {lat: 1.4, lon: -103.8});
  for (const bad of ["", "x", key.replace("1.4", "1.5"), key.slice(0, -1) + (key.endsWith("0") ? "1" : "0"), key + "0"]) {
    assert.equal(await feedSpot(env, bad), null);
  }
  assert.equal(await feedSpot({INVITE: "another-long-invite"}, key), null);
  assert.equal(await feedSpot(env, key, Date.now() + 181 * 86400000), null);
  assert.ok(!await admitted(env, `${COOKIE}=${key.split("_").slice(2).join(".")}`), "and is not a pass");
});
