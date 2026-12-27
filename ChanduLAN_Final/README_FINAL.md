# ChanduLAN — Final Consolidated Source

This is the consolidated source tree for ChanduLAN.

## Contents
- `windows_app/` — Windows desktop GUI, LAN server, API, discovery, transfer/history UI, tests and packaging.
- `android_app/` — Android client, Compose UI, server discovery/reconnection, transfer manager and Media3 player.
- `Install-ChanduLAN-Windows.ps1` — Windows desktop installer.
- `Allow-ChanduLAN-Firewall.ps1` — Private-network firewall rule setup.
- `BUILD_ANDROID_APK.ps1` — builds the Android APK and copies it to the OneDrive Desktop location requested.

## Consistent file-size display
Every byte-size value shown in the Android and Windows interfaces uses one human-readable convention: bytes below 1 KB are shown as `B`; larger values use `KB`, `MB`, `GB`, `TB`, or `PB`, with up to two decimal places and unnecessary trailing zeroes removed. Examples: `205.6 KB`, `100 MB`, `1.24 GB`. This applies to file listings, transfer progress, transfer history, device totals, dashboard totals, and transfer speeds (`/s`).

## Movie and audio playback
Media files are opened with the Android Media3 player using the authenticated `/api/v1/stream` endpoint. The Windows backend uses `FileResponse` for the stream endpoint; supported Starlette versions implement HTTP byte-range responses, which allow ExoPlayer to request portions of a file and seek without downloading the entire movie first.

Playback support still depends on the Android device's hardware/software codecs and the media container/codec combination. MP4 with H.264/AAC is the safest compatibility target; some MKV/AVI files may contain codecs Android cannot decode.

## Build Android APK
Run PowerShell from this folder:
```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\BUILD_ANDROID_APK.ps1
```
The script uses the bundled Gradle wrapper, requires JDK 17 and a configured Android SDK, builds `app-debug.apk`, and copies it to:
`C:\Users\kasth\OneDrive\Desktop\ChanduLAN.apk`

## Windows installation
Run `Install-ChanduLAN-Windows.ps1` from an elevated PowerShell session if required by Windows. The existing `%APPDATA%\ChanduLAN` configuration is user data and should be preserved.

## Verification notes
- Python source syntax check passed.
- Windows tests: 10 passed; 1 existing test (`test_zip_and_persistence`) failed because it expected a `ValueError` that the current implementation did not raise. This was not silently changed as part of the display-formatting update.
- Android Gradle build was not run in this packaging environment because an Android SDK is not installed here. Run `BUILD_ANDROID_APK.ps1` on the Windows development machine to compile and produce the APK.
- The final APK is therefore not embedded in this source ZIP; the build script writes it to the exact OneDrive Desktop path above.
