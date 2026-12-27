import hashlib, hmac, mimetypes, os, secrets, time
from .discovery import is_link
from .logs import log
from .zipstream import ZipResponse, zip_chunks

mimetypes.add_type("video/x-matroska", ".mkv")
mimetypes.add_type("video/webm", ".webm")
from typing import Literal
from pathlib import Path
from fastapi import FastAPI, Depends, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, Field
import threading
from .monitor import Monitor, Tracking, token_key

def hash_password(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 200_000)
    return f"{salt}:{digest.hex()}"

class Login(BaseModel):
    password: str = Field(max_length=256)
    device_name: str = Field("Android", max_length=200)

def create_app(config):
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    tokens = config.data["tokens"]  # sha256(token) -> device name
    monitor = app.state.monitor = Monitor(config.path)
    failures, attempts_lock = {}, threading.Lock()
    app.add_middleware(Tracking, monitor=monitor, tokens=tokens)

    def auth(authorization: str = Header("")):
        if token_key(authorization.removeprefix("Bearer ")) not in tokens:
            raise HTTPException(401, "Not authorized")

    for error, code in ((FileNotFoundError, 404), (PermissionError, 403), (NotADirectoryError, 400)):
        app.add_exception_handler(error, lambda r, e, c=code: JSONResponse({"detail": "Unavailable"}, c))

    @app.get("/api/v1/health")
    def health():
        return {"status": "ok", "server_id": config.data["server_id"], "api": 1}

    @app.post("/api/v1/auth/login")
    def login(body: Login, request: Request):
        ip = request.client.host
        with attempts_lock:  # count before hashing so parallel guesses can't slip through
            recent = [t for t in failures.get(ip, []) if time.time() - t < 60]
            if len(recent) >= 5:
                raise HTTPException(429, "Too many attempts, wait a minute")
            failures[ip] = recent + [time.time()]
        stored = config.data["password"]
        if not stored or not hmac.compare_digest(hash_password(body.password, stored.split(":")[0]), stored):
            raise HTTPException(401, "Wrong password")
        failures.pop(ip, None)
        token = secrets.token_urlsafe(32)
        tokens[token_key(token)] = body.device_name[:60]
        log.info("Device paired from %s", ip)
        config.save()
        return {"token": token}

    app.state.search_seconds = 5.0

    @app.delete("/api/v1/devices/me", dependencies=[Depends(auth)])
    def unpair(authorization: str = Header("")):
        config.revoke(token_key(authorization.removeprefix("Bearer "))[:12])
        monitor.devices.pop(token_key(authorization.removeprefix("Bearer ")), None)
        return {"removed": True}

    def share_display_name(share):
        """Return a visible label even for legacy drive-root shares with an empty name."""
        configured = str(share.get("name") or "").strip()
        if configured:
            return configured
        root = Path(share.get("path") or "")
        drive = root.drive.rstrip(":\\/")
        if drive:
            return f"{drive.upper()} Drive"
        return root.name or str(root)

    @app.get("/api/v1/shared-directories", dependencies=[Depends(auth)])
    def shares():
        return [{"id": k, "name": share_display_name(v)}
                for k, v in config.enabled().items()]

    def drive_of(share):
        return Path(share["path"]).drive.rstrip(":") or "root"

    # Only drives and folders that contain enabled shares are revealed
    @app.get("/api/v1/drives", dependencies=[Depends(auth)])
    def drive_list():
        return [{"id": d} for d in sorted({drive_of(v) for v in config.enabled().values()})]

    @app.get("/api/v1/drives/{drive_id}/directories", dependencies=[Depends(auth)])
    def drive_dirs(drive_id: str):
        return [{"id": k, "name": share_display_name(v), "available": os.path.isdir(v["path"])}
                for k, v in config.enabled().items() if drive_of(v) == drive_id]

    @app.get("/api/v1/server/info", dependencies=[Depends(auth)])
    def info():
        return {"name": "Chandu LAN", "api": 1, "port": config.data["port"],
                "server_id": config.data["server_id"]}

    @app.get("/api/v1/server/status", dependencies=[Depends(auth)])
    def status():
        active = sum(t["status"] == "active" for t in list(monitor.transfers.values()))
        return {"running": True, "active_transfers": active}

    @app.get("/api/v1/devices", dependencies=[Depends(auth)])
    def devices(authorization: str = Header("")):
        own = monitor.devices.get(token_key(authorization.removeprefix("Bearer ")))
        return [{**own, "connected": time.time() - own["last_seen"] < 30}] if own else []

    @app.get("/api/v1/transfers", dependencies=[Depends(auth)])
    def transfers(authorization: str = Header("")):
        key = token_key(authorization.removeprefix("Bearer "))
        return [{k: v for k, v in t.items() if k != "owner"}
                for t in list(monitor.transfers.values()) if t["owner"] == key]

    @app.get("/api/v1/history", dependencies=[Depends(auth)])
    def history(authorization: str = Header(""), limit: int = Query(500, ge=1, le=2000),
                q: str = Query("", max_length=200), period: Literal["all", "day", "week", "month"] = "all"):
        key = token_key(authorization.removeprefix("Bearer "))
        rows = monitor.history(key, limit, q, period)
        for row in rows: row.pop("owner", None)
        return rows

    @app.get("/api/v1/stats", dependencies=[Depends(auth)])
    def stats(authorization: str = Header(""), period: Literal["all", "day", "week", "month"] = "all"):
        key = token_key(authorization.removeprefix("Bearer "))
        return monitor.stats(key, period)

    @app.get("/api/v1/search", dependencies=[Depends(auth)])
    def search(response: Response, q: str = Query(min_length=1), limit: int = Query(100, ge=1, le=500)):
        found = []
        deadline = time.monotonic() + app.state.search_seconds
        for sid, share in config.enabled().items():
            for base, dirs, names in os.walk(share["path"]):
                entries = dirs + names
                dirs[:] = [d for d in dirs if not is_link(os.path.join(base, d))]
                for name in entries:
                    if time.monotonic() >= deadline:
                        response.headers["X-Search-Truncated"] = "true"
                        return found
                    if q.lower() not in name.lower():
                        continue
                    rel = (Path(base) / name).relative_to(share["path"]).as_posix()
                    try:
                        p = config.resolve(sid, rel)
                    except OSError:
                        continue
                    found.append({"directory_id": sid, "path": rel, "name": name, "is_dir": p.is_dir()})
                    if len(found) >= limit:
                        return found
        return found

    @app.get("/api/v1/files", dependencies=[Depends(auth)])
    def files(directory_id: str, path: str = "", offset: int = 0, limit: int = 200,
              sort: Literal["name", "size", "modified"] = "name", descending: bool = False):
        folder = config.resolve(directory_id, path)
        items = []
        for name in os.listdir(folder):
            rel = (Path(path) / name).as_posix()
            try:
                p = config.resolve(directory_id, rel)
                st = p.stat()
            except OSError:
                continue
            items.append({"name": name, "path": rel, "is_dir": p.is_dir(),
                          "extension": p.suffix.lower(), "size": st.st_size, "modified": int(st.st_mtime)})
        items.sort(key=lambda i: i["name"].lower() if sort == "name" else i[sort], reverse=descending)
        items.sort(key=lambda i: not i["is_dir"])
        offset, limit = max(offset, 0), min(max(limit, 1), 500)
        return {"total": len(items), "items": items[offset:offset + limit]}

    # FileResponse streams in chunks and handles Range (200/206/416)
    @app.get("/api/v1/download", dependencies=[Depends(auth)])
    def download(directory_id: str, path: str):
        p = config.resolve(directory_id, path)
        if not p.is_file():
            raise HTTPException(404, "Not a file")
        return FileResponse(p, filename=p.name)

    @app.get("/api/v1/stream", dependencies=[Depends(auth)])
    def stream(directory_id: str, path: str):
        p = config.resolve(directory_id, path)
        if not p.is_file():
            raise HTTPException(404, "Not a file")
        return FileResponse(p, content_disposition_type="inline", filename=p.name)

    @app.get("/api/v1/zip", dependencies=[Depends(auth)])
    def zipped(directory_id: str, path: str = ""):
        folder = config.resolve(directory_id, path)
        if not folder.is_dir():
            raise HTTPException(400, "Not a folder")
        return ZipResponse(zip_chunks(config, directory_id, path), f"{folder.name}.zip")

    return app
