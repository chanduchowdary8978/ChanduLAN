import ipaddress, logging, socket, threading, time
import uvicorn
from .server import create_app


def lan_ip():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("10.255.255.255", 1))  # sends no packets
            return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"


class ServerController:
    """Start/stop the HTTP server and advertise it on the local network using mDNS."""
    SERVICE_TYPE = "_chandulan._tcp.local."

    def __init__(self, config):
        self.config, self.server = config, None
        self.zeroconf = None
        self.service_info = None

    def _start_discovery(self, host, port):
        # A loopback-only test/server instance must not be advertised to other devices.
        if ipaddress.ip_address(host).is_loopback:
            return
        from zeroconf import IPVersion, ServiceInfo, Zeroconf

        zc = Zeroconf(ip_version=IPVersion.V4Only)
        instance = f"ChanduLAN-{socket.gethostname()}"
        info = ServiceInfo(
            self.SERVICE_TYPE,
            f"{instance}.{self.SERVICE_TYPE}",
            addresses=[socket.inet_aton(host)],
            port=port,
            properties={b"app": b"ChanduLAN", b"api": b"1",
                        b"server_id": self.config.data["server_id"].encode("ascii")},
            server=f"{socket.gethostname()}.local.",
        )
        try:
            zc.register_service(info, allow_name_change=True)
        except Exception:
            zc.close()
            raise
        self.zeroconf, self.service_info = zc, info
        logging.getLogger("chandulan").info(
            "Advertising %s at %s:%s using mDNS", info.name, host, port
        )

    def _stop_discovery(self):
        zc, info = self.zeroconf, self.service_info
        self.zeroconf = self.service_info = None
        if zc:
            try:
                if info:
                    zc.unregister_service(info)
            finally:
                zc.close()

    def start(self, host=None):
        if self.server:
            return
        host, port = host or lan_ip(), self.config.data["port"]
        sock = socket.socket()
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((host, port))
        except OSError as e:
            sock.close()
            raise RuntimeError(f"Cannot use {host}:{port}: {e}") from e
        self.server = uvicorn.Server(uvicorn.Config(create_app(self.config), log_config=None,
                                     access_log=False, timeout_graceful_shutdown=3))
        self.thread = threading.Thread(target=self.server.run, kwargs={"sockets": [sock]}, daemon=True)
        self.thread.start()
        while not self.server.started and self.thread.is_alive():
            time.sleep(0.02)
        if not self.server.started:
            self.server = None
            raise RuntimeError("ChanduLAN HTTP server failed to start")
        self.url = f"http://{host}:{port}"
        try:
            self._start_discovery(host, port)
        except Exception:
            # Keep the HTTP server usable if local-network discovery is unavailable.
            logging.getLogger("chandulan").exception("mDNS advertisement could not start")
        logging.getLogger("chandulan").info("Server listening on %s", self.url)

    def refresh_network(self):
        """Rebind and refresh mDNS advertisement if the LAN IP changed."""
        if self.server and self.url != f"http://{lan_ip()}:{self.config.data['port']}":
            self.stop()
            self.start()
            return True
        return False

    def stop(self):
        if self.server:
            logging.getLogger("chandulan").info("Server stopping")
            self._stop_discovery()
            self.server.should_exit = True
            self.thread.join(10)
            self.server = None
