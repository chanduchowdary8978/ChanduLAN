import argparse, getpass, os, time
from pathlib import Path
from backend.controller import ServerController
from backend.core import Config, known_folders
from backend.server import hash_password
from backend.discovery import top_level_folders
from backend.logs import setup_logging

a = argparse.ArgumentParser()
a.add_argument("--share", action="append", default=[], help="folder to share")
a.add_argument("--port", type=int)
a.add_argument("--list-folders", action="store_true")
a.add_argument("--list-devices", action="store_true")
a.add_argument("--revoke", metavar="ID", help="remove a paired device (stop the server first)")
args = a.parse_args()
setup_logging()
config = Config(Path(os.getenv("APPDATA", Path.home())) / "ChanduLAN" / "config.db")
if args.list_folders:
    for drive in top_level_folders():
        print(drive["id"], drive["error"] or "")
        for folder in drive["folders"]:
            print("   ", folder["path"])
    raise SystemExit
if args.list_devices:
    print(*config.paired_devices(), sep="\n")
    raise SystemExit
if args.revoke:
    raise SystemExit("Removed" if config.revoke(args.revoke) else "No such device")
if not config.data["password"]:
    password = getpass.getpass("Set a password: ")
    if not password:
        raise SystemExit("Password required")
    config.data["password"] = hash_password(password)
    for name, folder in known_folders().items():
        if input(f"Share {name} ({folder})? [y/N] ").lower() == "y":
            config.share(name, folder)
config.data["port"] = args.port or config.data["port"]
config.save()
for folder in args.share:
    if str(Path(folder).resolve()) not in [v["path"] for v in config.data["shares"].values()]:
        config.share(Path(folder).name, folder)
server = ServerController(config)
server.start()
print("Running at", server.url, "- Ctrl+C to stop")
try:
    while server.thread.is_alive():
        time.sleep(1)
except KeyboardInterrupt:
    server.stop()
