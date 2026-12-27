import io, zipfile
import pytest
from fastapi.testclient import TestClient
from backend import discovery
from backend.core import Config
from backend.logs import setup_logging, log
from backend.server import create_app, hash_password


def test_protected(tmp_path, monkeypatch):
    system = tmp_path / "sys"
    system.mkdir()
    monkeypatch.setattr(discovery, "protected_roots", lambda: [system.resolve()])
    cfg = Config(tmp_path / "c.db")
    for folder in (system, tmp_path):
        with pytest.raises(ValueError):
            cfg.share("x", folder)
    assert discovery.subfolders(tmp_path)["folders"] == []


def test_zip_search_unpair_log(tmp_path):
    root = tmp_path / "share"
    root.mkdir()
    (root / "a.txt").write_bytes(b"x" * 600_000)
    cfg = Config(tmp_path / "c.db")
    cfg.data["password"] = hash_password("pw")
    sid = cfg.share("S", root)
    app = create_app(cfg)
    c = TestClient(app)
    token = c.post("/api/v1/auth/login", json={"password": "pw"}).json()["token"]
    c.headers["Authorization"] = f"Bearer {token}"
    r = c.get("/api/v1/zip", params={"directory_id": sid})
    assert zipfile.ZipFile(io.BytesIO(r.content)).testzip() is None
    assert c.get("/api/v1/transfers").json()[0]["status"] == "complete"
    app.state.search_seconds = 0
    assert c.get("/api/v1/search", params={"q": "a"}).headers["x-search-truncated"] == "true"
    assert c.delete("/api/v1/devices/me").status_code == 200
    assert c.get("/api/v1/shared-directories").status_code == 401
    handler = setup_logging(tmp_path / "logs")
    log.info("hello")
    handler.flush()
    assert "hello" in (tmp_path / "logs" / "server.log").read_text()
    for name in ("chandulan", "uvicorn.error"):
        log.manager.getLogger(name).removeHandler(handler)
    handler.close()
