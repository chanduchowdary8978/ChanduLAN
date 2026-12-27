"""Windows Service host for the ChanduLAN FastAPI backend.

Install with install_service.ps1 from an elevated PowerShell session.
The service is intentionally separate from the desktop GUI process.
"""
import json
import logging
import os
import threading
import time
from pathlib import Path

import servicemanager
import win32event
import win32service
import win32serviceutil

from backend.controller import ServerController
from backend.core import Config
from backend.logs import setup_logging


SETTINGS_FILE = Path(os.environ.get(
    "PROGRAMDATA", r"C:\ProgramData"
)) / "ChanduLAN" / "service.json"


class ChanduLANService(win32serviceutil.ServiceFramework):
    _svc_name_ = "ChanduLAN"
    _svc_display_name_ = "ChanduLAN Server"
    _svc_description_ = (
        "Runs the ChanduLAN file-sharing API and advertises it on the local network."
    )

    def __init__(self, args):
        super().__init__(args)
        self.stop_event = win32event.CreateEvent(None, 0, 0, None)
        self.controller = None
        self.log = logging.getLogger("chandulan.service")

    def SvcStop(self):
        self.ReportServiceStatus(win32service.SERVICE_STOP_PENDING)
        win32event.SetEvent(self.stop_event)

    def _load_settings(self):
        if not SETTINGS_FILE.is_file():
            raise RuntimeError(
                f"Service settings not found: {SETTINGS_FILE}. "
                "Run install_service.ps1 again."
            )
        settings = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        config_dir = Path(settings["config_dir"])
        log_dir = Path(settings["log_dir"])
        config_dir.mkdir(parents=True, exist_ok=True)
        log_dir.mkdir(parents=True, exist_ok=True)
        return config_dir, log_dir

    def SvcDoRun(self):
        servicemanager.LogInfoMsg("ChanduLAN service is starting.")
        config_dir, log_dir = self._load_settings()
        setup_logging(log_dir)
        self.log.info("Windows service starting")
        config = Config(config_dir / "config.db")
        if not config.data.get("password"):
            raise RuntimeError(
                "ChanduLAN has no configured password. Open the ChanduLAN desktop app, "
                "set a server password, then start the service again."
            )

        self.controller = ServerController(config)
        try:
            while win32event.WaitForSingleObject(self.stop_event, 5000) == win32event.WAIT_TIMEOUT:
                try:
                    if self.controller.server is None:
                        self.controller.start()
                    else:
                        self.controller.refresh_network()
                except Exception:
                    # Keep the service alive and retry. SCM recovery is reserved for
                    # process-level failures; transient Wi-Fi/bind failures are retried here.
                    self.log.exception("Server start/network refresh failed; retrying")
            self.log.info("Stop requested")
        finally:
            if self.controller is not None:
                try:
                    self.controller.stop()
                except Exception:
                    self.log.exception("Error while stopping HTTP/mDNS server")
            self.log.info("Windows service stopped")
            servicemanager.LogInfoMsg("ChanduLAN service stopped.")


if __name__ == "__main__":
    win32serviceutil.HandleCommandLine(ChanduLANService)
