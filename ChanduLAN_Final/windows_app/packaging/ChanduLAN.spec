# PyInstaller one-file Windows desktop build.
import os
from PyInstaller.utils.hooks import collect_submodules, collect_data_files

root = os.path.abspath(os.path.join(SPECPATH, ".."))
assets = os.path.join(root, "assets")
icon = os.path.join(assets, "chandulan.ico")

hidden = []
for package in ("uvicorn", "zeroconf", "fastapi", "starlette", "backend"):
    hidden += collect_submodules(package)

datas = collect_data_files("zeroconf")
datas += [(icon, "assets")]

a = Analysis(
    [os.path.join(root, "gui.py")],
    pathex=[root],
    binaries=[],
    datas=datas,
    hiddenimports=hidden,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["pytest", "tkinter"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="ChanduLAN",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=icon,
)
