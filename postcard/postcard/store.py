"""What flew over, kept on the Pi for 30 days and then deleted."""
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
        """)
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
                        "closest_at,last_at) VALUES(?,?,?,?,?,?,?,?,?)",
                        (p["hex"], p["callsign"], p["type"], p["reg"], p["alt"],
                         p["speed"], p["dist"], now, now))
                elif p["dist"] < row["dist"]:
                    self.db.execute(
                        "UPDATE seen SET callsign=?,type=?,reg=?,alt=?,speed=?,"
                        "dist=?,closest_at=?,last_at=? WHERE id=?",
                        (p["callsign"] or row["callsign"], p["type"] or row["type"],
                         p["reg"] or row["reg"], p["alt"], p["speed"], p["dist"],
                         now, now, row["id"]))
                else:
                    self.db.execute(
                        "UPDATE seen SET last_at=?, callsign=CASE WHEN callsign='' "
                        "THEN ? ELSE callsign END WHERE id=?",
                        (now, p["callsign"], row["id"]))
            self.db.execute("DELETE FROM seen WHERE last_at<?", (now - KEEP_S,))

    def _where(self, show):
        return " AND callsign GLOB '%s'" % AIRLINE_CALLSIGN if show == "airliners" else ""

    def recent(self, show="all", since=None, limit=50):
        since = int(since if since is not None else time.time() - 86400)
        with self.lock:
            rows = self.db.execute(
                "SELECT * FROM seen WHERE last_at>=?" + self._where(show) +
                " ORDER BY closest_at DESC LIMIT ?", (since, limit)).fetchall()
        return [dict(r) for r in rows]

    def count(self, show="all", since=None):
        since = int(since if since is not None else time.time() - 86400)
        with self.lock:
            return self.db.execute(
                "SELECT COUNT(*) FROM seen WHERE last_at>=?" + self._where(show),
                (since,)).fetchone()[0]

    def pick(self, show, now=None):
        """The best plane not drawn yet. Close passes win, and so do aircraft
        types this sky rarely sees."""
        now = int(now or time.time())
        rows = [r for r in self.recent(show, now - 86400, 1000) if not r["drawn"]]
        if not rows:
            return None
        with self.lock:
            common = dict(self.db.execute(
                "SELECT type, COUNT(*) FROM seen GROUP BY type").fetchall())

        def score(r):
            rarity = 3.0 / (common.get(r["type"], 1) ** 0.5)
            fresh = 1.0 - (now - r["closest_at"]) / 86400
            return rarity + fresh - r["dist"] / 10.0 + (0.5 if r["type"] else 0)
        return max(rows, key=score)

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
