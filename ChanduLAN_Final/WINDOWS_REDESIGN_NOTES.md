# ChanduLAN Windows Desktop Redesign

## Included
- Reorganized desktop UI with a left navigation rail and separate Overview, Drives & Folders, Devices, Transfers, Transfer History, and Browse pages.
- Dashboard metric cards and daily transfer activity, with Today / 7-day / 30-day / All-time statistics.
- Direct drive-root sharing for non-system drives (for example D:\ and E:\), with an explicit confirmation before sharing an entire drive.
- Whole-system-drive sharing remains disabled. Protected Windows/application/AppData locations and symlink/junction escapes remain blocked.
- Automatic current-user startup through HKCU Run. The app starts hidden in the tray and starts the server; transient startup/network failures are retried quietly.
- Standalone PyInstaller build setup so normal use does not require Python to be installed or invoked.
- Start Menu shortcut named ChanduLAN.
- Custom ChanduLAN icon for the executable, window, and tray.
- Optional one-time Private-network Windows Firewall rules.

## Permissions and security boundaries
- Building the EXE requires Python and internet access once to install build dependencies. The resulting installed EXE does not require a Python installation at runtime.
- HKCU startup registration does not require administrator rights.
- The optional firewall script requires administrator approval once. It limits inbound access to the local subnet and Private network profile.
- ChanduLAN does not bypass NTFS permissions. It can share only files the Windows account running the app can read. If a removable drive or directory is ACL-protected, Windows permissions still apply.
- Sharing a whole drive exposes its accessible contents to paired devices on the private LAN. The app asks for confirmation before adding a drive root.
- The existing Windows service should remain stopped/Manual if using the desktop auto-start host; do not run both on the same port.

## Build and install on Windows
Run `Install-ChanduLAN-Windows.ps1` from a normal PowerShell session. It creates an isolated build environment, builds `ChanduLAN.exe`, installs it under `%LOCALAPPDATA%\Programs\ChanduLAN`, creates the Start Menu shortcut, and enables per-user auto-start.

Then, if firewall access is needed, run `Allow-ChanduLAN-Firewall.ps1` once from an elevated PowerShell session. The user must be connected to a trusted Wi-Fi network whose Windows network profile is Private.

## Data compatibility
The app continues to use `%APPDATA%\ChanduLAN\config.db`; existing paired devices, password, shares, and transfer history are preserved.

## Validation status
Source syntax was checked in the authoring environment. A Windows EXE build and Windows runtime/network tests have not been performed here; build them on the target Windows laptop with the included script.

## Current transfer-direction limitation
The current Windows API records server-to-device downloads/streams/ZIP transfers. There is no Android-to-Windows upload endpoint in this source snapshot, so upload totals are displayed as zero until upload support is added. The dashboard does not fabricate upload activity.
