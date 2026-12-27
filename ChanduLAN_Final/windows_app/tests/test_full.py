import shutil, socket, time
from concurrent.futures import ThreadPoolExecutor
import httpx, pytest
from backend.controller import ServerController
from backend.core import Config
from backend.server import hash_password

@pytest.fixture
def live(tmp_path):
    root = tmp_path / "share"
    root.mkdir()
    with open(root / "big.bin", "wb") as f:
        f.truncate(200 * 1024 * 1024)
    (root / "a.txt").write_text("hi")
    cfg = Config(tmp_path / "c.db")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        cfg.data["port"] = s.getsockname()[1]
    cfg.data["password"] = hash_password("pw")
    sid = cfg.share("S", root)
    server = ServerController(cfg)
    server.start("127.0.0.1")
    c = httpx.Client(base_url=server.url + "/api/v1", timeout=30)
    c.headers["Authorization"] = "Bearer " + c.post("/auth/login", json={"password": "pw"}).json()["token"]
    yield c, sid, cfg, server, root
    server.stop()

def test_api(live):
    c, sid, cfg, _, _ = live
    for url in ("health", "server/info", "server/status", "devices", "drives", "drives/root/directories", "shared-directories"):
        assert c.get("/" + url).status_code == 200, url
    items = c.get("/files", params={"directory_id": sid, "sort": "size", "descending": True}).json()["items"]
    assert [i["name"] for i in items] == ["big.bin", "a.txt"]
    assert c.get("/search", params={"q": "A.T"}).json()[0]["path"] == "a.txt"

def test_concurrent_large_and_disconnect(live):
    c, sid, *_ = live
    q = {"directory_id": sid, "path": "big.bin"}
    def fetch(_):
        with c.stream("GET", "/download", params=q) as r:
            return sum(len(b) for b in r.iter_bytes())
    with ThreadPoolExecutor(4) as pool:
        assert list(pool.map(fetch, range(4))) == [200 * 1024 * 1024] * 4
    with c.stream("GET", "/stream", params=q) as r:
        next(r.iter_bytes())
    time.sleep(1)
    states = [t["status"] for t in c.get("/transfers").json()]
    assert states == ["complete"] * 4 + ["interrupted"]

def test_removal_restart_conflict_ratelimit(live):
    c, sid, cfg, server, root = live
    with pytest.raises(RuntimeError):
        ServerController(cfg).start("127.0.0.1")
    server.stop()
    server.start("127.0.0.1")
    assert c.get("/shared-directories").status_code == 200  # pairing survives restart
    cfg.set_enabled(sid, False)
    assert c.get("/files", params={"directory_id": sid}).status_code == 404
    cfg.set_enabled(sid, True)
    shutil.rmtree(root)  # stands in for a removed folder or drive
    assert c.get("/files", params={"directory_id": sid}).status_code == 404
    codes = [c.post("/auth/login", json={"password": "x"}).status_code for _ in range(6)]
    assert codes == [401] * 5 + [429]
