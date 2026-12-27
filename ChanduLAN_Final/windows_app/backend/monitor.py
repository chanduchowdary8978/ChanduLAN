import asyncio, hashlib, ipaddress, logging, time, uuid, sqlite3, json, threading, os
from pathlib import Path
from urllib.parse import parse_qs

def token_key(token):
    return hashlib.sha256(token.encode()).hexdigest()

class Disconnected(Exception):
    pass

class Monitor:
    def __init__(self, db_path=None):
        self.devices, self.transfers = {}, {}
        self.db_path = Path(db_path) if db_path else Path(os.getenv("APPDATA", Path.home())) / "ChanduLAN" / "config.db"
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.db_lock = threading.RLock()
        with self._db() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS transfer_history (
                id TEXT PRIMARY KEY, owner TEXT NOT NULL, device TEXT NOT NULL, file TEXT,
                ip TEXT, direction TEXT, transfer_type TEXT, total INTEGER DEFAULT 0,
                transferred INTEGER DEFAULT 0, speed INTEGER DEFAULT 0, started REAL,
                finished REAL, duration REAL DEFAULT 0, status TEXT)""")
            db.execute("CREATE INDEX IF NOT EXISTS idx_transfer_owner_started ON transfer_history(owner, started DESC)")

    def _db(self):
        class DB:
            def __init__(self, path, lock): self.path, self.lock, self.conn = path, lock, None
            def __enter__(self):
                self.lock.acquire(); self.conn = sqlite3.connect(self.path, timeout=15); self.conn.row_factory = sqlite3.Row
                return self.conn
            def __exit__(self, typ, val, tb):
                try:
                    if typ: self.conn.rollback()
                    else: self.conn.commit()
                    self.conn.close()
                finally: self.lock.release()
        return DB(self.db_path, self.db_lock)

    def save_transfer(self, item):
        with self._db() as db:
            db.execute("""INSERT INTO transfer_history
                (id,owner,device,file,ip,direction,transfer_type,total,transferred,speed,started,finished,duration,status)
                VALUES (:id,:owner,:device,:file,:ip,:direction,:type,:total,:sent,:speed,:started,:finished,:duration,:status)
                ON CONFLICT(id) DO UPDATE SET total=excluded.total, transferred=excluded.transferred,
                speed=excluded.speed, finished=excluded.finished, duration=excluded.duration, status=excluded.status""",
                {**item, "transfer_type": item.get("type")})

    def history(self, owner=None, limit=500, search="", period="all"):
        clauses, args = [], []
        if owner: clauses.append("owner=?"); args.append(owner)
        if search: clauses.append("file LIKE ?"); args.append(f"%{search}%")
        seconds = {"day":86400, "week":604800, "month":2592000}.get(period)
        if seconds: clauses.append("started>=?"); args.append(time.time()-seconds)
        sql = "SELECT * FROM transfer_history" + (" WHERE " + " AND ".join(clauses) if clauses else "") + " ORDER BY started DESC LIMIT ?"
        args.append(max(1, min(int(limit), 2000)))
        with self._db() as db: return [dict(r) for r in db.execute(sql, args)]

    def stats(self, owner=None, period="all"):
        clauses, args = [], []
        if owner:
            clauses.append("owner=?"); args.append(owner)
        seconds = {"day": 86400, "week": 604800, "month": 2592000}.get(period)
        if seconds:
            clauses.append("started>=?"); args.append(time.time() - seconds)
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        with self._db() as db:
            row = db.execute("""SELECT COUNT(*) total,
                COALESCE(SUM(status='complete'),0) completed,
                COALESCE(SUM(status IN ('interrupted','failed')),0) failed,
                COALESCE(SUM(transferred),0) bytes,
                COALESCE(AVG(CASE WHEN status='complete' THEN speed END),0) avg_speed,
                COALESCE(SUM(CASE WHEN direction='server-to-device' THEN transferred ELSE 0 END),0) download_bytes,
                COALESCE(SUM(CASE WHEN direction='device-to-server' THEN transferred ELSE 0 END),0) upload_bytes
                FROM transfer_history""" + where, args).fetchone()
            daily = db.execute("""SELECT date(started, 'unixepoch', 'localtime') day,
                COUNT(*) transfers, COALESCE(SUM(transferred),0) bytes,
                COALESCE(SUM(status='complete'),0) completed
                FROM transfer_history""" + where + " GROUP BY date(started, 'unixepoch', 'localtime') ORDER BY day DESC LIMIT 31", args).fetchall()
        result = dict(row)
        result["daily"] = [dict(item) for item in daily]
        return result

class Tracking:
    """ASGI middleware: LAN-only guard, device activity, transfer progress."""
    def __init__(self, app, monitor, tokens):
        self.app, self.monitor, self.tokens = app, monitor, tokens

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        ip = (scope.get("client") or ("", 0))[0]
        try:
            public = ipaddress.ip_address(ip).is_global
        except ValueError:
            public = False
        if public:
            await send({"type": "http.response.start", "status": 403, "headers": []})
            return await send({"type": "http.response.body", "body": b""})
        auth = dict(scope["headers"]).get(b"authorization", b"").decode("latin-1")
        key = token_key(auth.removeprefix("Bearer "))
        device = None
        if key in self.tokens:
            device = self.monitor.devices.setdefault(key, {"name": self.tokens[key], "bytes": 0})
            device.update(ip=ip, last_seen=time.time(), activity=scope["path"])
        kind = scope["path"].rsplit("/", 1)[-1]
        if not device or kind not in ("download", "stream", "zip"):
            return await self.app(scope, receive, send)

        query = parse_qs(scope["query_string"].decode())
        item = {"id": uuid.uuid4().hex, "owner": key, "device": self.tokens[key],
                "file": query.get("path", [""])[0].rsplit("/", 1)[-1], "ip": ip,
                "direction": "server-to-device", "type": kind, "total": 0, "sent": 0,
                "speed": 0, "percent": 0, "status": "active", "started": time.time(),
                "finished": None, "duration": 0}
        gone, started = asyncio.Event(), time.monotonic()

        async def watch():
            while (await receive())["type"] != "http.disconnect":
                pass
            gone.set()

        async def tracked(message):
            if gone.is_set():
                raise Disconnected
            if message["type"] == "http.response.start":
                if message["status"] < 300:
                    item["total"] = int(dict(message["headers"]).get(b"content-length", 0))
                    self.monitor.transfers[item["id"]] = item
                    self.monitor.save_transfer(item)
                    for old in list(self.monitor.transfers)[:-100]:
                        del self.monitor.transfers[old]
            await send(message)
            if message["type"] == "http.response.body" and not message.get("more_body"):
                item["finished"] = True
            size = len(message.get("body", b""))
            item["sent"] += size
            device["bytes"] += size
            device["last_seen"] = time.time()
            item["speed"] = int(item["sent"] / max(time.monotonic() - started, 0.001))
            item["percent"] = round(100 * item["sent"] / item["total"], 1) if item["total"] else 0

        watcher = asyncio.create_task(watch())
        try:
            await self.app(scope, receive, tracked)
        except (Disconnected, OSError):
            pass
        finally:
            watcher.cancel()
            done = item.get("finished") and not gone.is_set() or item["total"] and item["sent"] >= item["total"]
            item["status"] = "complete" if done else "interrupted"
            item["finished"] = time.time()
            item["duration"] = max(0, time.monotonic() - started)
            self.monitor.save_transfer(item)
            if done:
                item["percent"] = 100
            logging.getLogger("chandulan").info("%s %s: %d bytes to %s", kind, item["status"], item["sent"], ip)
