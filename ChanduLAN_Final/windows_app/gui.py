import os, sys, threading
from time import monotonic
from pathlib import Path
from PySide6.QtCore import Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QIcon
from PySide6.QtWidgets import *
from backend.controller import ServerController, lan_ip
from backend.core import Config, known_folders
from backend.discovery import is_link, is_protected, subfolders, top_level_folders
from backend.logs import setup_logging, log
from backend.server import hash_password
from backend.monitor import Monitor

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def startup_command():
    # Use the windowless interpreter for source installs; packaged builds use their EXE.
    executable = Path(sys.executable)
    if not getattr(sys, "frozen", False):
        windowless = executable.with_name("pythonw.exe")
        if windowless.exists():
            executable = windowless
        return f'"{executable}" "{Path(__file__).resolve()}" --startup'
    return f'"{executable}" --startup'


APP_STYLE = """
QWidget { background: #f4f7fb; color: #172033; font-family: 'Segoe UI'; font-size: 10pt; }
QMainWindow { background: #f4f7fb; }
QLabel#Title { font-size: 22pt; font-weight: 700; color: #111827; }
QLabel#Subtitle { color: #64748b; font-size: 9pt; }
QFrame#Card { background: #ffffff; border: 1px solid #e5eaf2; border-radius: 14px; }
QLabel#CardCaption { color: #64748b; font-size: 9pt; font-weight: 600; }
QLabel#CardValue { color: #111827; font-size: 21pt; font-weight: 700; }
QListWidget#Navigation { background: #111c33; border: 0; border-radius: 14px; padding: 10px; color: #d8e2f2; }
QListWidget#Navigation::item { padding: 13px 12px; margin: 3px 0; border-radius: 8px; }
QListWidget#Navigation::item:selected { background: #244a83; color: #ffffff; font-weight: 700; }
QStackedWidget { background: #ffffff; border: 1px solid #e5eaf2; border-radius: 14px; }
QPushButton { background: #2563eb; color: white; border: 0; border-radius: 8px; padding: 9px 15px; font-weight: 600; }
QPushButton:hover { background: #1d4ed8; }
QPushButton:disabled { background: #cbd5e1; color: #64748b; }
QLineEdit, QSpinBox, QComboBox { background: #ffffff; border: 1px solid #d7dfeb; border-radius: 8px; padding: 8px 10px; selection-background-color: #2563eb; }
QTableWidget, QListWidget, QTreeWidget { background: #ffffff; border: 1px solid #e5eaf2; border-radius: 9px; gridline-color: #edf1f6; alternate-background-color: #f8fafc; }
QHeaderView::section { background: #f1f5f9; color: #475569; padding: 9px; border: 0; border-bottom: 1px solid #e2e8f0; font-weight: 700; }
QCheckBox { spacing: 8px; color: #334155; font-weight: 600; }
QStatusBar { background: #ffffff; color: #64748b; }
"""


class Window(QMainWindow):
    done = Signal(object, object)  # callback, result

    def __init__(self):
        super().__init__()
        self.setWindowTitle("ChanduLAN")
        self.resize(1120, 760)
        self.setMinimumSize(940, 650)
        self.setStyleSheet(APP_STYLE)
        data = Path(os.getenv("APPDATA", Path.home())) / "ChanduLAN" / "config.db"
        first = not data.exists()
        self.config = Config(data)
        self.history_store = Monitor(data)
        self.controller = ServerController(self.config)
        self.busy = self.quitting = False
        self.done.connect(lambda callback, result: callback(result))
        if first:  # offer personal folders, disabled until ticked
            for name, folder in known_folders().items():
                try:
                    self.config.set_enabled(self.config.share(name, folder), False)
                except (OSError, ValueError):
                    log.warning("Could not offer %s", name)
            self.config.save()

        root = QWidget()
        layout = QVBoxLayout(root)
        layout.setContentsMargins(24, 20, 24, 16)
        layout.setSpacing(14)
        header = QHBoxLayout()
        brand = QVBoxLayout()
        title = QLabel("ChanduLAN")
        title.setObjectName("Title")
        subtitle = QLabel("Private network file sharing · Windows host")
        subtitle.setObjectName("Subtitle")
        brand.addWidget(title)
        brand.addWidget(subtitle)
        header.addLayout(brand)
        header.addStretch(1)
        self.status = QLabel()
        self.status.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.status.setMinimumWidth(310)
        header.addWidget(self.status)
        layout.addLayout(header)
        self.port = QSpinBox()
        self.port.setRange(1024, 65535)
        self.port.setValue(self.config.data["port"])
        self.row(layout, QLabel("Server port"), self.port, ("Start server", self.start),
                 ("Stop server", self.stop), ("Set password", self.set_password))
        workspace = QHBoxLayout()
        self.navigation = QListWidget()
        self.navigation.setObjectName("Navigation")
        self.navigation.setFixedWidth(190)
        self.pages = QStackedWidget()
        workspace.addWidget(self.navigation)
        workspace.addWidget(self.pages, 1)
        layout.addLayout(workspace, 1)
        self.navigation.currentRowChanged.connect(self.pages.setCurrentIndex)

        # At-a-glance dashboard
        page, box = self.page(self.pages, "Overview")
        cards = QHBoxLayout()
        self.overview_values = {}
        for key, caption in (("total", "TOTAL TRANSFERS"), ("bytes", "DATA TRANSFERRED"),
                             ("completed", "COMPLETED"), ("failed", "FAILED / INTERRUPTED")):
            card = QFrame()
            card.setObjectName("Card")
            card_layout = QVBoxLayout(card)
            cap = QLabel(caption)
            cap.setObjectName("CardCaption")
            value = QLabel("0")
            value.setObjectName("CardValue")
            self.overview_values[key] = value
            card_layout.addWidget(cap)
            card_layout.addWidget(value)
            cards.addWidget(card)
        box.addLayout(cards)
        period_row = QHBoxLayout()
        period_row.addWidget(QLabel("Statistics period"))
        self.overview_period = QComboBox()
        for label, value in (("Today", "day"), ("Last 7 days", "week"),
                             ("Last 30 days", "month"), ("All time", "all")):
            self.overview_period.addItem(label, value)
        self.overview_period.setCurrentIndex(3)
        self.overview_period.currentIndexChanged.connect(self.refresh_history)
        period_row.addWidget(self.overview_period)
        period_row.addStretch(1)
        box.addLayout(period_row)
        self.overview_detail = QLabel("Uploads: 0 B  ·  Downloads: 0 B  ·  Average speed: 0 B/s")
        self.overview_detail.setObjectName("Subtitle")
        box.addWidget(self.overview_detail)
        box.addWidget(QLabel("Daily activity"))
        self.daily_table = self.table(box, ["Date", "Transfers", "Data transferred", "Completed"])
        self.daily_table.setMaximumHeight(270)

        page, box = self.page(self.pages, "Drives & Folders")
        self.shares = QListWidget()
        self.shares.itemChanged.connect(
            lambda i: self.config.set_enabled(i.data(Qt.UserRole), i.checkState() == Qt.Checked))
        box.addWidget(self.shares)
        self.row(box, ("Add folder", self.add_custom), ("Remove selected", self.remove_share))
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Discovered drives and folders", "Location"])
        self.tree.itemExpanded.connect(self.expand)
        box.addWidget(self.tree)
        self.row(box, ("Share selected drive / folder", self.share_selected), ("Rescan drives", self.scan))
        drive_hint = QLabel(r"Tip: Select D:\ or E:\ directly to share the entire drive. C:\ whole-drive sharing is disabled; protected system folders are blocked.")
        drive_hint.setWordWrap(True)
        drive_hint.setObjectName("Subtitle")
        box.addWidget(drive_hint)

        page, box = self.page(self.pages, "Devices")
        self.devices = self.table(box, ["ID", "Name", "IP", "Activity", "Bytes", "Last seen"])
        self.row(box, ("Revoke selected", self.revoke))
        page, box = self.page(self.pages, "Transfers")
        self.transfers = self.table(box, ["File", "IP", "Direction", "Size", "Sent", "Bytes/s", "%", "Status"])

        page, box = self.page(self.pages, "Transfer History")
        self.history_table = self.table(box, ["File", "Device", "Direction", "Size", "Transferred", "Started", "Duration", "Status"])
        self.history_period = QComboBox()
        self.history_period.addItem("All time", "all")
        self.history_period.addItem("Today", "day")
        self.history_period.addItem("Last 7 days", "week")
        self.history_period.addItem("Last 30 days", "month")
        self.history_period.currentIndexChanged.connect(self.refresh_history)
        self.history_search = QLineEdit()
        self.history_search.setPlaceholderText("Search transfer history by file name")
        self.history_search.textChanged.connect(self.refresh_history)
        box.insertWidget(0, self.history_period)
        box.insertWidget(1, self.history_search)

        page, box = self.page(self.pages, "Browse")
        self.where = QLabel()
        self.query = QLineEdit()
        self.query.setPlaceholderText("Search file names in enabled folders")
        self.query.returnPressed.connect(self.find)
        self.files = QListWidget()
        self.files.itemDoubleClicked.connect(self.open_entry)
        for widget in (self.query, self.where, self.files):
            box.addWidget(widget)
        self.row(box, ("Shares", self.browse), ("Up", self.up), ("Search", self.find))
        self.location = None
        self.browse()

        page, box = self.page(self.pages, "Settings")
        settings_title = QLabel("Startup & background behaviour")
        settings_title.setObjectName("CardValue")
        box.addWidget(settings_title)
        settings_description = QLabel(
            "ChanduLAN can start automatically when you sign in, launch the server in the background, "
            "and remain available from the notification-area tray. Closing the dashboard hides it; "
            "use Exit from the tray menu to stop the server completely.")
        settings_description.setWordWrap(True)
        settings_description.setObjectName("Subtitle")
        box.addWidget(settings_description)
        self.startup = QCheckBox("Start ChanduLAN automatically when I sign in to Windows")
        was_enabled = self.startup_enabled()
        self.startup.setChecked(was_enabled)
        self.startup.toggled.connect(self.set_startup)
        box.addWidget(self.startup)
        box.addStretch(1)
        self.navigation.setCurrentRow(0)
        if not was_enabled:
            # Per-user HKCU Run registration; no administrator rights required.
            self.set_startup(True)
            self.startup.setChecked(True)
        self.setCentralWidget(root)

        icon_file = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)) / "assets" / "chandulan.ico"
        icon = QIcon(str(icon_file)) if icon_file.exists() else self.style().standardIcon(QStyle.SP_DriveNetIcon)
        self.setWindowIcon(icon)
        self.tray = QSystemTrayIcon(icon, self)
        menu = QMenu(self)
        for text, action in (("Open", self.showNormal), ("Start server", self.start),
                             ("Stop server", self.stop), ("Exit", self.exit)):
            menu.addAction(text, action)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self.tray_activated)
        self.tray.show()

        for interval, action in ((1000, self.refresh), (5000, self.check_network)):
            timer = QTimer(self)
            timer.timeout.connect(action)
            timer.start(interval)
        self.load_shares()
        self.scan()
        self.refresh()

    def tray_activated(self, reason):
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self.showNormal()
            self.raise_()
            self.activateWindow()

    # helpers
    def row(self, layout, *items):
        line = QHBoxLayout()
        for item in items:
            if isinstance(item, tuple):
                button = QPushButton(item[0])
                button.clicked.connect(lambda _=False, f=item[1]: f())
                item = button
            line.addWidget(item)
        layout.addLayout(line)

    def page(self, stack, title):
        page = QWidget()
        stack.addWidget(page)
        self.navigation.addItem(title)
        box = QVBoxLayout(page)
        box.setContentsMargins(20, 18, 20, 18)
        box.setSpacing(14)
        return page, box

    def table(self, layout, headers):
        table = QTableWidget(0, len(headers))
        table.setHorizontalHeaderLabels(headers)
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setSelectionBehavior(QAbstractItemView.SelectRows)
        table.setAlternatingRowColors(True)
        table.verticalHeader().setVisible(False)
        table.horizontalHeader().setStretchLastSection(True)
        table.setShowGrid(False)
        layout.addWidget(table)
        return table

    def fill(self, table, rows):
        table.setRowCount(len(rows))
        for r, values in enumerate(rows):
            for c, value in enumerate(values):
                table.setItem(r, c, QTableWidgetItem(str(value)))

    def background(self, work, callback):
        def run():
            try:
                result = work()
            except Exception as error:  # reported on the GUI thread
                log.exception("Background task failed")
                result = error
            self.done.emit(callback, result)
        threading.Thread(target=run, daemon=True).start()

    def warn(self, text):
        QMessageBox.warning(self, "Chandu LAN", str(text))

    # server
    def server_task(self, work):
        if self.busy:
            return
        self.busy = True

        def finished(result):
            self.busy = False
            if isinstance(result, Exception):
                if not getattr(self, "auto_start_mode", False):
                    self.warn(result)
                else:
                    log.warning("Automatic server start/reconnect failed: %s", result)
            self.refresh()
        self.background(work, finished)

    def start(self):
        if not self.config.data["password"] and not self.set_password():
            return
        self.config.data["port"] = self.port.value()
        self.config.save()
        self.server_task(self.controller.start)

    def stop(self):
        self.server_task(self.controller.stop)

    def check_network(self):
        if self.busy:
            return
        if self.controller.server:
            self.server_task(self.controller.refresh_network)
        elif getattr(self, "auto_start_mode", False) and self.config.data.get("password"):
            # Retry after Wi-Fi/adapter startup failures; never requires user action.
            self.server_task(self.controller.start)

    def set_password(self):
        text, ok = QInputDialog.getText(
            self, "Password", "New password (all devices must pair again):", QLineEdit.Password)
        if not (ok and text):
            return False
        self.config.data["password"] = hash_password(text)
        self.config.data["tokens"].clear()
        self.config.save()
        return True

    # folders
    def load_shares(self):
        self.shares.blockSignals(True)
        self.shares.clear()
        for sid, share in self.config.data["shares"].items():
            label = str(share.get("name") or "").strip()
            if not label:
                root = Path(share.get("path") or "")
                label = f"{root.drive.rstrip(':\\\\').upper()} Drive" if root.drive else (root.name or str(root))
            item = QListWidgetItem(f"{label}  ({share['path']})", self.shares)
            item.setData(Qt.UserRole, sid)
            item.setCheckState(Qt.Checked if share.get("enabled", True) else Qt.Unchecked)
        self.shares.blockSignals(False)

    def add_share(self, folder):
        try:
            path = Path(folder)
            # Path.name is empty for a Windows drive root such as D:\\.
            label = path.name or (f"{path.drive.rstrip(':\\\\').upper()} Drive" if path.drive else str(path))
            self.config.set_enabled(self.config.share(label, folder), True)
        except (OSError, ValueError) as error:
            self.warn(error)
        self.load_shares()

    def add_custom(self):
        folder = QFileDialog.getExistingDirectory(self, "Share a folder")
        if folder:
            self.add_share(folder)

    def remove_share(self):
        if item := self.shares.currentItem():
            self.config.unshare(item.data(Qt.UserRole))
            self.load_shares()

    def node(self, parent, name, path):
        item = QTreeWidgetItem(parent, [name, path])
        item.setData(0, Qt.UserRole, path)
        item.setChildIndicatorPolicy(QTreeWidgetItem.ShowIndicator)

    def scan(self):
        def show(drives):
            self.tree.clear()
            if isinstance(drives, Exception):
                return self.warn(drives)
            system = os.environ.get("SystemDrive", "C:")[0].upper()
            for drive in drives:
                top = QTreeWidgetItem(self.tree, [drive["id"] + ":", drive["error"] or ""])
                if drive["id"] != system and drive["ready"]:
                    top.setData(0, Qt.UserRole, drive["id"] + ":\\")
                for folder in drive["folders"]:
                    self.node(top, folder["name"], folder["path"])
        self.background(top_level_folders, show)

    def expand(self, item):
        path = item.data(0, Qt.UserRole)
        if path and not item.childCount():
            listing = subfolders(path)
            for folder in listing["folders"]:
                self.node(item, folder["name"], folder["path"])
            if listing["error"]:
                item.setText(1, listing["error"])

    def share_selected(self):
        item = self.tree.currentItem()
        if item and item.data(0, Qt.UserRole):
            selected_path = item.data(0, Qt.UserRole)
            path = Path(selected_path)
            if path == Path(path.anchor):
                answer = QMessageBox.question(
                    self, "Share entire drive?",
                    f"This will make accessible files and folders on {selected_path} available to paired devices on your private Wi-Fi.\n\nContinue?",
                    QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
                if answer != QMessageBox.Yes:
                    return
            self.add_share(selected_path)

    # browsing
    def entry(self, text, sid, rel):
        QListWidgetItem(text, self.files).setData(Qt.UserRole, (sid, rel))

    def browse(self, location=None):
        self.files.clear()
        self.location = location
        self.where.setText("Shared folders")
        if not location:
            for sid, share in self.config.enabled().items():
                self.entry(share["name"], sid, "")
            return
        try:
            folder = self.config.resolve(*location)
            self.where.setText(str(folder))
            for child in sorted(folder.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())):
                if is_link(child) or is_protected(child):
                    continue
                self.entry(child.name + ("/" if child.is_dir() else ""), location[0],
                           (Path(location[1]) / child.name).as_posix())
        except OSError as error:
            self.warn(error)

    def up(self):
        if self.location and self.location[1] not in ("", "."):
            self.browse((self.location[0], Path(self.location[1]).parent.as_posix()))
        else:
            self.browse()

    def open_entry(self, item):
        sid, rel = item.data(Qt.UserRole)
        try:
            target = self.config.resolve(sid, rel)
            if target.is_dir():
                self.browse((sid, rel))
            else:
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(target)))
        except OSError as error:
            self.warn(error)

    def find(self):
        text = self.query.text().strip().lower()
        if not text:
            return
        def work():
            found, deadline = [], monotonic() + 5
            for sid, share in self.config.enabled().items():
                for base, dirs, names in os.walk(share["path"]):
                    for name in dirs + names:
                        if text in name.lower():
                            found.append((sid, (Path(base) / name).relative_to(share["path"]).as_posix()))
                    dirs[:] = [d for d in dirs if not is_link(os.path.join(base, d))
                               and not is_protected(os.path.join(base, d))]
                    if len(found) >= 200 or monotonic() > deadline:
                        return found[:200]
            return found
        def show(found):
            if isinstance(found, Exception):
                return self.warn(found)
            self.files.clear()
            self.location = None
            self.where.setText(f"{len(found)} results")
            for sid, rel in found:
                self.entry(rel, sid, rel)
        self.background(work, show)

    # monitoring
    def refresh(self):
        server = self.controller.server
        running = bool(server and server.started and self.controller.thread.is_alive())
        port = self.config.data["port"]
        self.port.setEnabled(not running)
        self.status.setText(
            f"Server status: {'RUNNING' if running else 'STOPPED'}\n"
            f"IP address: {lan_ip()}    Port: {port}\n"
            f"Server URL: {self.controller.url if running else '-'}")
        monitor = getattr(server.config.app.state, "monitor", None) if running else None
        seen = dict(monitor.devices) if monitor else {}
        rows = []
        for paired in self.config.paired_devices():
            live = next((v for k, v in seen.items() if k.startswith(paired["id"])), {})
            last = live.get("last_seen")
            from time import strftime, localtime
            rows.append([paired["id"], paired["name"], live.get("ip", "-"), live.get("activity", "-"),
                         self.format_bytes(live.get("bytes", 0)), strftime("%H:%M:%S", localtime(last)) if last else "-"])
        selected = self.devices.currentRow()
        self.fill(self.devices, rows)
        if selected >= 0:
            self.devices.selectRow(selected)
        keys = ("file", "ip", "direction", "total", "sent", "speed", "percent", "status")
        if monitor:
            self.fill(self.transfers, [[
                t.get("file", ""), t.get("ip", "-"), t.get("direction", ""),
                self.format_bytes(t.get("total", 0)), self.format_bytes(t.get("sent", 0)),
                self.format_bytes(t.get("speed", 0)) + "/s", t.get("percent", 0), t.get("status", "")
            ] for t in list(monitor.transfers.values())])
        self.refresh_history()

    def refresh_history(self):
        query = self.history_search.text().strip() if hasattr(self, "history_search") else ""
        period = self.history_period.currentData() if hasattr(self, "history_period") else "all"
        rows = self.history_store.history(limit=500, search=query, period=period)
        stats_period = self.overview_period.currentData() if hasattr(self, "overview_period") else period
        stats = self.history_store.stats(period=stats_period)
        if hasattr(self, "overview_values"):
            self.overview_values["total"].setText(f"{stats['total']:,}")
            self.overview_values["bytes"].setText(self.format_bytes(stats["bytes"]))
            self.overview_values["completed"].setText(f"{stats['completed']:,}")
            self.overview_values["failed"].setText(f"{stats['failed']:,}")
            self.overview_detail.setText(
                f"Downloads: {self.format_bytes(stats['download_bytes'])}   ·   "
                f"Uploads: {self.format_bytes(stats['upload_bytes'])}   ·   "
                f"Average completed speed: {self.format_bytes(stats['avg_speed'])}/s")
            self.fill(self.daily_table, [[d["day"], d["transfers"], self.format_bytes(d["bytes"]), d["completed"]]
                                         for d in stats["daily"]])
        self.fill(self.history_table, [[r.get("file", ""), r.get("device", ""), r.get("direction", ""),
            self.format_bytes(r.get("total", 0)), self.format_bytes(r.get("transferred", 0)),
            __import__("time").strftime("%Y-%m-%d %H:%M:%S", __import__("time").localtime(r["started"])) if r.get("started") else "-",
            f"{r.get('duration', 0):.1f}s", r.get("status", "")] for r in rows])

    @staticmethod
    def format_bytes(value):
        value = float(value or 0)
        for unit in ("B", "KB", "MB", "GB", "TB"):
            if value < 1024 or unit == "TB":
                if unit == "B":
                    return f"{int(value)} B"
                rendered = f"{value:.2f}".rstrip("0").rstrip(".")
                return f"{rendered} {unit}"
            value /= 1024

    def revoke(self):
        row = self.devices.currentRow()
        if row >= 0:
            self.config.revoke(self.devices.item(row, 0).text())
            self.refresh()

    # startup and tray
    def startup_enabled(self):
        if os.name != "nt":
            return False
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
                return bool(winreg.QueryValueEx(key, "ChanduLAN")[0])
        except OSError:
            return False

    def set_startup(self, on):
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
                if on:
                    winreg.SetValueEx(key, "ChanduLAN", 0, winreg.REG_SZ, startup_command())
                else:
                    winreg.DeleteValue(key, "ChanduLAN")
        except OSError as error:
            self.warn(error)

    def closeEvent(self, event):
        if self.quitting or not QSystemTrayIcon.isSystemTrayAvailable():
            self.controller.stop()
            QApplication.quit()
        else:
            event.ignore()
            self.hide()

    def exit(self):
        self.quitting = True
        self.controller.stop()
        QApplication.quit()


if __name__ == "__main__":
    setup_logging()
    app = QApplication(sys.argv)
    app.setApplicationName("ChanduLAN")
    app.setOrganizationName("ChanduLAN")
    app.setQuitOnLastWindowClosed(False)
    window = Window()
    if "--startup" in sys.argv:
        window.auto_start_mode = True
        if window.config.data["password"]:
            QTimer.singleShot(800, window.start)
        else:
            # First launch needs the user to create the LAN password once.
            window.show()
            QTimer.singleShot(600, window.start)
    else:
        window.show()
    sys.exit(app.exec())
