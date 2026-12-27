import ctypes, json, os, sqlite3, string, uuid
from contextlib import contextmanager
from pathlib import Path, PureWindowsPath
from . import discovery

KNOWN = {  # Windows Known Folder GUIDs
    "Documents": "FDD39AD0-238F-46AF-ADB4-6C85480369C7",
    "Downloads": "374DE290-123F-4565-9164-39C4925E467B",
    "Desktop": "B4BFCC3A-DB2C-424C-B029-7FE99A87C641",
    "Pictures": "33E28130-4E1E-4676-835A-98395C3BC3BB",
    "Music": "4BD8D571-6D19-48D3-BE97-422220080E43",
    "Videos": "18989B1D-99B5-455B-841C-AB7C74E4DDFC"}

def known_folders():
    """Actual (possibly redirected) locations; Windows only."""
    if os.name != "nt":
        return {}
    found = {}
    for name, guid in KNOWN.items():
        raw = (ctypes.c_byte * 16).from_buffer_copy(uuid.UUID(guid).bytes_le)
        out = ctypes.c_wchar_p()
        if ctypes.windll.shell32.SHGetKnownFolderPath(raw, 0, None, ctypes.byref(out)) == 0:
            if os.path.isdir(out.value):
                found[name] = out.value
        ctypes.windll.ole32.CoTaskMemFree(out)
    return found

def drives():
    if os.name != "nt":
        return []
    k = ctypes.windll.kernel32
    mask = k.GetLogicalDrives()
    return [{"id": c, "type": k.GetDriveTypeW(f"{c}:\\"), "ready": os.path.isdir(f"{c}:\\")}
            for i, c in enumerate(string.ascii_uppercase) if mask >> i & 1]

class Config:
    """Settings and paired devices, persisted in SQLite."""
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.data = {"port": 8789, "password": None, "shares": {}, "tokens": {},
                     "server_id": uuid.uuid4().hex}
        with self._db() as db:
            db.execute("CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY, v TEXT)")
            stored = {k: json.loads(v) for k, v in db.execute("SELECT * FROM kv")}
        self.data.update(stored)
        # Older installations get one stable identity exactly once.
        if not stored.get("server_id"):
            self.data["server_id"] = uuid.uuid4().hex
            self.save()

    @contextmanager
    def _db(self):
        db = sqlite3.connect(self.path)
        try:
            with db:
                yield db
        finally:
            db.close()

    def save(self):
        with self._db() as db:
            db.executemany("REPLACE INTO kv VALUES(?,?)",
                           [(k, json.dumps(v)) for k, v in list(self.data.items())])

    def paired_devices(self):
        return [{"id": k[:12], "name": v} for k, v in list(self.data["tokens"].items())]

    def revoke(self, device_id):
        keys = [k for k in list(self.data["tokens"]) if k[:12] == device_id]
        for key in keys:
            self.data["tokens"].pop(key, None)
        self.save()
        return bool(keys)

    def set_enabled(self, sid, enabled):
        self.data["shares"][sid]["enabled"] = enabled
        self.save()

    def unshare(self, sid):
        self.data["shares"].pop(sid, None)
        self.save()

    def enabled(self):
        return {k: v for k, v in list(self.data["shares"].items()) if v.get("enabled", True)}

    def share(self, name, folder):
        p = Path(folder).resolve(strict=True)
        if not p.is_dir():
            raise ValueError("Choose an existing folder or drive")
        is_drive_root = p == Path(p.anchor)
        if is_drive_root:
            # Whole-system-drive sharing is intentionally forbidden. Other local or
            # removable drive roots may be shared explicitly by the user.
            system_drive = os.environ.get("SystemDrive", "C:").rstrip("\\/").upper()
            drive_root = str(p).rstrip("\\/").upper()
            if drive_root == system_drive:
                raise ValueError("Sharing the Windows system drive is disabled. Select a folder instead.")
            if os.name == "nt" and not os.path.isdir(str(p)):
                raise ValueError("Drive is not currently available")
        elif discovery.is_protected(p, include_parents=True):
            raise ValueError("System and application folders cannot be shared")
        for sid, share in self.data["shares"].items():
            if share["path"] == str(p):
                return sid
        sid = uuid.uuid4().hex[:8]
        self.data["shares"][sid] = {"name": name, "path": str(p)}
        self.save()
        return sid

    def resolve(self, sid, rel=""):
        """Canonical path inside an enabled share, else PermissionError."""
        share = self.enabled().get(sid)
        if not share:
            raise FileNotFoundError(sid)
        root = Path(share["path"])
        # check the text first: resolving a UNC path would contact that host
        if PureWindowsPath(rel).anchor or ":" in rel or "\0" in rel:
            raise PermissionError("Invalid path")
        target = (root / rel).resolve(strict=True)
        # resolve() follows symlinks/junctions, so escapes fail here
        if not target.is_relative_to(root) or discovery.is_protected(target):
            raise PermissionError(rel)
        return target
