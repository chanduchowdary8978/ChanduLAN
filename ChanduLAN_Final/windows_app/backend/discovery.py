"""Local-only folder discovery for the GUI. Never exposed through the API."""
import os
from pathlib import Path


def protected_roots():
    names = ("SystemRoot", "ProgramFiles", "ProgramFiles(x86)", "ProgramData")
    roots = [os.environ[n] for n in names if os.name == "nt" and n in os.environ]
    if os.name == "nt" and "APPDATA" in os.environ:
        roots.append(str(Path(os.environ["APPDATA"]).parent))  # whole AppData
    return [Path(r).resolve() for r in roots]


def is_protected(path, include_parents=False):
    path = Path(path)
    # Block common system/application directories even when they live on a
    # secondary drive that the user intentionally shares at its root.
    protected_names = {
        "windows", "program files", "program files (x86)", "programdata",
        "appdata", "$recycle.bin", "system volume information"
    }
    if any(part.casefold() in protected_names for part in path.parts):
        return True
    return any(path.is_relative_to(r) or (include_parents and r.is_relative_to(path))
               for r in protected_roots())


def is_link(path):
    return os.path.islink(path) or os.path.isjunction(path)


def subfolders(folder):
    """One level only, for lazy tree expansion."""
    found = []
    try:
        with os.scandir(folder) as entries:
            for e in entries:
                try:
                    if not e.is_dir(follow_symlinks=False) or is_link(e.path) or is_protected(e.path):
                        continue
                    # 0x2 hidden, 0x4 system
                    if getattr(e.stat(follow_symlinks=False), "st_file_attributes", 0) & 0x6:
                        continue
                    found.append({"name": e.name, "path": e.path})
                except OSError:
                    continue
    except OSError as error:
        return {"accessible": False, "error": error.strerror, "folders": []}
    return {"accessible": True, "error": None,
            "folders": sorted(found, key=lambda f: f["name"].lower())}


def top_level_folders():
    from . import core
    system = os.environ.get("SystemDrive", "C:")[0].upper()
    result = []
    for drive in core.drives():
        if drive["id"] == system:  # system drive: personal folders only
            listing = {"accessible": True, "error": None,
                       "folders": [{"name": n, "path": p} for n, p in core.known_folders().items()]}
        elif drive["ready"]:
            listing = subfolders(drive["id"] + ":\\")
        else:
            listing = {"accessible": False, "error": "Drive not ready", "folders": []}
        result.append({**drive, **listing})
    return result
