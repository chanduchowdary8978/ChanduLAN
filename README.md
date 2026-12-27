# ChanduLAN — Human-Designed LAN File Sharing, AI-Assisted Implementation

**A Windows-to-Android local-network file-sharing system with device pairing, directory access, transfers, media streaming and transfer history.**

> **Engineering approach:** The project owner directed the product requirements, system architecture, Windows/Android responsibilities, API and interaction flows, feature behaviour and iterative refinement. AI coding tools generated the source code under that direction. This is human-directed system design with AI-assisted implementation—not a claim of manually authored source code.

## Product concept

ChanduLAN is designed as a two-sided system: a Windows host exposes explicitly shared directories through an authenticated local-network API, while an Android client discovers the host, pairs with it and browses, downloads, opens or streams files.

The source tree contains a Windows desktop application/backend and an Android client. The consolidated project description is in ChanduLAN_Final/README_FINAL.md.

## System architecture

    Windows desktop GUI
       |  share/configure/start
       v
    FastAPI + Uvicorn server
       |-- authenticated REST API
       |-- SQLite config and transfer history
       |-- mDNS advertisement
       |-- file/ZIP streaming
       |
       +<---- local Wi-Fi / LAN ----> Android client
                                      |-- NSD discovery
                                      |-- password pairing
                                      |-- directory browser
                                      |-- downloads / player

## Designed capabilities

- Explicitly choose folders to share; system and application directories are blocked.
- Password-based pairing and bearer-token authentication.
- Discover nearby ChanduLAN servers using mDNS/DNS-SD.
- Browse shares, drives and nested directories.
- Search shared filenames and request paginated/sorted listings.
- Download individual files or ZIP folders.
- Stream supported media to the Android player.
- Track transfer progress, completion/interruption, history and aggregate statistics.
- Android download manager with pause/resume/cancel controls.
- Windows desktop GUI and optional Windows service host.
- Human-readable byte-size formatting across transfer and dashboard views.

## Technology

Windows: Python, PySide6, FastAPI, Uvicorn, SQLite, httpx and zeroconf. Android: Kotlin, Jetpack Compose, Android Network Service Discovery, HTTP client logic and Media3 playback. See docs/ARCHITECTURE.md.

## Source layout

The consolidated application is under ChanduLAN_Final/:
- windows_app/: desktop GUI, API backend, configuration, discovery, monitoring, logs, ZIP streaming, service host and tests.
- android_app/: Android client, discovery, API, downloads, transfer service and media player.
- PowerShell scripts: Windows installation, firewall setup and Android APK build.

## Build and verification

Windows backend dependencies are listed in ChanduLAN_Final/windows_app/requirements.txt. Android build uses the bundled Gradle wrapper and requires JDK 17 and Android SDK. See docs/DEVELOPMENT.md and docs/TESTING.md.

The project source notes record 10 Windows tests passing and one existing failing test; the Android Gradle build was not run in the packaging environment. Do not treat all platform paths as fully verified.

## Documentation

- docs/ARCHITECTURE.md
- docs/IMPLEMENTATION.md
- docs/AI_ASSISTED_DEVELOPMENT.md
- docs/DEVELOPMENT.md
- docs/TESTING.md
- docs/ROADMAP.md
- ChanduLAN_Final/README_FINAL.md

## Project positioning

**Human-designed cross-device workflows · AI-assisted Windows, API and Android implementation.**
