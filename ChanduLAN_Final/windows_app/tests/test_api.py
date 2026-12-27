import io, os, zipfile
import pytest
from fastapi.testclient import TestClient
from backend.core import Config
from backend.server import create_app, hash_password

@pytest.fixture
def env(tmp_path):
    root = tmp_path / "share"
    (root / "sub").mkdir(parents=True)
    (root / "sub" / "v.mp4").write_bytes(b"0123456789")
    (tmp_path / "secret.txt").write_text("no")
    os.symlink(tmp_path / "secret.txt", root / "link")
    cfg = Config(tmp_path / "cfg.json")
    cfg.data["password"] = hash_password("pw")
    sid = cfg.share("Videos", root)
    c = TestClient(create_app(cfg))
    token = c.post("/api/v1/auth/login", json={"password": "pw"}).json()["token"]
    c.headers["Authorization"] = f"Bearer {token}"
    return c, sid, cfg, tmp_path

def test_auth(env):
    c = env[0]
    assert c.get("/api/v1/shared-directories", headers={"Authorization": ""}).status_code == 401
    assert c.post("/api/v1/auth/login", json={"password": "x"}).status_code == 401

def test_browse_and_escape(env):
    c, sid, _, _ = env
    names = [i["name"] for i in c.get("/api/v1/files", params={"directory_id": sid}).json()["items"]]
    assert names == ["sub"]
    for bad in ("../secret.txt", "link"):
        assert c.get("/api/v1/download", params={"directory_id": sid, "path": bad}).status_code == 403

def test_range(env):
    c, sid, _, _ = env
    q = {"directory_id": sid, "path": "sub/v.mp4"}
    assert c.get("/api/v1/stream", params=q).status_code == 200
    r = c.get("/api/v1/stream", params=q, headers={"Range": "bytes=2-5"})
    assert (r.status_code, r.content, r.headers["content-range"]) == (206, b"2345", "bytes 2-5/10")
    assert c.get("/api/v1/stream", params=q, headers={"Range": "bytes=50-"}).status_code == 416
    full = c.get("/api/v1/download", params=q)
    etag = full.headers["etag"]
    resumed = c.get("/api/v1/download", params=q,
                    headers={"Range": "bytes=5-", "If-Range": etag})
    assert resumed.status_code == 206
    assert resumed.content == b"56789"
    assert resumed.headers["content-range"] == "bytes 5-9/10"
    restarted = c.get("/api/v1/download", params=q,
                      headers={"Range": "bytes=5-", "If-Range": '"stale-validator"'})
    assert restarted.status_code == 200
    assert restarted.content == b"0123456789"

def test_zip_and_persistence(env):
    c, sid, cfg, tmp = env
    r = c.get("/api/v1/zip", params={"directory_id": sid})
    assert zipfile.ZipFile(io.BytesIO(r.content)).namelist() == ["sub/v.mp4"]
    assert sid in Config(tmp / "cfg.json").data["shares"]
    with pytest.raises(ValueError):
        cfg.share("root", "/")


def test_server_identity_is_persistent_and_exposed(env):
    c, _, cfg, tmp = env
    server_id = cfg.data["server_id"]
    assert len(server_id) == 32
    assert Config(tmp / "cfg.json").data["server_id"] == server_id
    health = c.get("/api/v1/health").json()
    assert health["server_id"] == server_id
    info = c.get("/api/v1/server/info").json()
    assert info["server_id"] == server_id

