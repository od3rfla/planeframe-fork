"""What flew over, kept on the Pi for 30 days and then deleted."""
import json
import sqlite3
import threading
import time

KEEP_S = 30 * 86400
SAME_VISIT_S = 45 * 60

# "Airliners" means an airline-style callsign: three letters, then a digit.
AIRLINE_CALLSIGN = "[A-Z][A-Z][A-Z][0-9]*"


class Store:
    def __init__(self, path):
        self.lock = threading.Lock()
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        # One connection, small rare writes: easy on an SD card.
        self.db.execute("PRAGMA synchronous=NORMAL")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS seen (
              id INTEGER PRIMARY KEY, hex TEXT, callsign TEXT, type TEXT,
              reg TEXT, alt INTEGER, speed INTEGER, dist REAL,
              closest_at INTEGER, last_at INTEGER, drawn INTEGER DEFAULT 0);
            CREATE INDEX IF NOT EXISTS seen_last ON seen(last_at);
            CREATE INDEX IF NOT EXISTS seen_hex ON seen(hex, last_at);
            CREATE TABLE IF NOT EXISTS facts (key TEXT PRIMARY KEY, value TEXT);
            CREATE TABLE IF NOT EXISTS firsts (key TEXT PRIMARY KEY, id INTEGER, at INTEGER);
        """)
        # Added later: files from older versions gain these columns here.
        have = {row[1] for row in self.db.execute("PRAGMA table_info(seen)")}
        for name, kind in (("climb", "INTEGER"), ("track", "INTEGER"), ("lat", "REAL"),
                           ("lon", "REAL"), ("now_dist", "REAL"),
                           ("org", "TEXT"), ("dst", "TEXT"),
                           ("now_alt", "INTEGER"), ("details", "TEXT")):
            if name not in have:
                self.db.execute("ALTER TABLE seen ADD COLUMN %s %s" % (name, kind))
        self.db.commit()

    def record(self, planes, now=None):
        now = int(now or time.time())
        with self.lock, self.db:
            for p in planes:
                row = self.db.execute(
                    "SELECT * FROM seen WHERE hex=? AND last_at>? "
                    "ORDER BY last_at DESC LIMIT 1",
                    (p["hex"], now - SAME_VISIT_S)).fetchone()
                if row is None or (row["callsign"] and p["callsign"]
                                   and row["callsign"] != p["callsign"]):
                    self.db.execute(
                        "INSERT INTO seen(hex,callsign,type,reg,alt,speed,dist,"
                        "closest_at,last_at,climb,track,lat,lon,now_dist,now_alt) "
                        "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (p["hex"], p["callsign"], p["type"], p["reg"], p["alt"],
                         p["speed"], p["dist"], now, now, p.get("climb"),
                         p.get("track"), p.get("lat"), p.get("lon"), p["dist"], p["alt"]))
                elif p["dist"] < row["dist"]:
                    self.db.execute(
                        "UPDATE seen SET callsign=?,type=?,reg=?,alt=?,speed=?,"
                        "dist=?,closest_at=?,last_at=?,climb=?,track=?,lat=?,lon=?,"
                        "now_dist=?,now_alt=? WHERE id=?",
                        (p["callsign"] or row["callsign"], p["type"] or row["type"],
                         p["reg"] or row["reg"], p["alt"], p["speed"], p["dist"],
                         now, now, p.get("climb"), p.get("track"), p.get("lat"),
                         p.get("lon"), p["dist"], p["alt"], row["id"]))
                else:
                    self.db.execute(
                        "UPDATE seen SET last_at=?, now_dist=?, now_alt=?, callsign=CASE WHEN callsign='' "
                        "THEN ? ELSE callsign END WHERE id=?",
                        (now, p["dist"], p["alt"], p["callsign"], row["id"]))
            self.db.execute("DELETE FROM seen WHERE last_at<?", (now - KEEP_S,))

    def _where(self, show):
        return " AND callsign GLOB '%s'" % AIRLINE_CALLSIGN if show == "airliners" else ""

    def recent(self, show="all", since=None, limit=50, keep=None):
        """Latest sightings, newest first. `keep` is an optional extra test."""
        since = int(since if since is not None else time.time() - 86400)
        with self.lock:
            rows = self.db.execute(
                "SELECT * FROM seen WHERE last_at>=?" + self._where(show) +
                " ORDER BY closest_at DESC LIMIT ?",
                (since, 5000 if keep else limit)).fetchall()
        found = [r for r in map(dict, rows) if keep is None or keep(r)]
        return found[:limit]

    def get_flight(self, row_id):
        with self.lock:
            row = self.db.execute("SELECT * FROM seen WHERE id=?", (row_id,)).fetchone()
        return dict(row) if row else None

    def set_details(self, row_id, details):
        """What was looked up about a flight. Codes are blank if not known."""
        with self.lock, self.db:
            self.db.execute("UPDATE seen SET org=?, dst=?, details=? WHERE id=?", (
                details.get("org", ""), details.get("dst", ""), json.dumps(details), row_id))

    def note_firsts(self, keys):
        """Remember who was first. `keys` holds (key, sighting id, when), oldest
        first; a key already taken stays as it is. Kept for good, unlike
        sightings, or a yearly visitor would be "first" every year."""
        with self.lock, self.db:
            self.db.executemany("INSERT OR IGNORE INTO firsts VALUES(?,?,?)", keys)

    def firsts(self):
        """({sighting id: [keys it was first with]}, when the first one was)."""
        with self.lock:
            rows = self.db.execute("SELECT key, id, at FROM firsts ORDER BY key").fetchall()
        found = {}
        for key, row_id, _ in rows:
            found.setdefault(row_id, []).append(key)
        return found, min((r[2] for r in rows), default=None)

    def tally(self):
        """(callsign, type, how many) for everything on record, with callsigns
        cut down to the airline and one digit."""
        with self.lock:
            return [tuple(r) for r in self.db.execute(
                "SELECT substr(callsign,1,4), type, COUNT(*) FROM seen GROUP BY 1, 2")]

    def count(self, show="all", since=None, keep=None):
        return len(self.recent(show, since, 5000, keep))

    def pick(self, show, now, keep, special):
        """The best plane of the last day not drawn yet: `special` ones first,
        then fresh ones and close passes."""
        rows = [r for r in self.recent(show, now - 86400, 1000, keep) if not r["drawn"]]

        def score(r):
            return special(r) + 1 - (now - r["closest_at"]) / 86400 - r["dist"] / 10
        return max(rows, key=score) if rows else None

    def mark_drawn(self, row_id):
        with self.lock, self.db:
            self.db.execute("UPDATE seen SET drawn=1 WHERE id=?", (row_id,))

    def get(self, key, default=""):
        with self.lock:
            row = self.db.execute("SELECT value FROM facts WHERE key=?", (key,)).fetchone()
        return row[0] if row else default

    def put(self, key, value):
        with self.lock, self.db:
            self.db.execute("INSERT OR REPLACE INTO facts VALUES(?,?)", (key, str(value)))
