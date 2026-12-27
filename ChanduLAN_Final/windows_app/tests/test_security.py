import pytest
from fastapi.testclient import TestClient
from backend.core import Config
from backend.server import create_app, hash_password


def test_paths_and_device_isolation(tmp_path):
    root = tmp_path / "share"
    root.mkdir()
    (root / "a.txt").write_text("a")
    cfg = Config(tmp_path / "c.db")
    cfg.data["password"] = hash_password("pw")
    sid = cfg.share("S", root)
    for bad in (r"\\host\share", "C:/x", "a.txt:stream", "/etc", "a\0"):
        with pytest.raises(PermissionError):
            cfg.resolve(sid, bad)
    c = TestClient(create_app(cfg))

    def pair():
        token = c.post("/api/v1/auth/login", json={"password": "pw"}).json()["token"]
        return {"Authorization": f"Bearer {token}"}

    first, second = pair(), pair()
    c.get("/api/v1/download", params={"directory_id": sid, "path": "a.txt"}, headers=first)
    assert len(c.get("/api/v1/transfers", headers=first).json()) == 1
    assert c.get("/api/v1/transfers", headers=second).json() == []
