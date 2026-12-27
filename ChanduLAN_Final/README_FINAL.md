# ChanduLAN — Windows Host + Android Client

**Human-Designed System · AI-Assisted Implementation**

ChanduLAN is a local-network file-sharing system designed around a Windows host and an Android client. The project owner directed the product concept, system structure, feature requirements, user flows, API responsibilities, security expectations and iterative refinement. AI coding tools generated the source code under that direction.

## System components

- windows_app/: Windows desktop GUI, FastAPI backend, local-network discovery, shared-folder configuration, transfer tracking/history and packaging.
- android_app/: Android client, nearby-server discovery, pairing, directory browsing, downloads, transfer controls and media playback.
- Install-ChanduLAN-Windows.ps1: Windows desktop installation.
- Allow-ChanduLAN-Firewall.ps1: private-network firewall rule setup.
- BUILD_ANDROID_APK.ps1: Android APK build.

## Main user flow

1. Start the Windows host and configure a server password.
2. Select the directories to share.
3. The server advertises itself on the local network using mDNS.
4. The Android app discovers the server or accepts a manually entered address.
5. The user pairs with the server using the password and receives a bearer token.
6. The client browses shared folders and downloads, opens or streams selected files.
7. Transfer status and history are tracked by the host.

## File sizes and playback

The Android and Windows interfaces use a common human-readable byte-size convention. Media playback uses the authenticated API stream endpoint; playback depends on Android codec and container support. MP4 with H.264/AAC is the safer compatibility target described by the project.

## Build Android APK

From this directory, run:

    Set-ExecutionPolicy -Scope Process Bypass
    .\BUILD_ANDROID_APK.ps1

Requires JDK 17 and a configured Android SDK. The script uses the bundled Gradle wrapper.

## Windows installation

Run Install-ChanduLAN-Windows.ps1. An elevated PowerShell session may be required. Preserve existing %APPDATA%\ChanduLAN configuration.

## Verification boundary

The source record reports Python syntax checks passed; Windows tests: 10 passed and one existing failure in test_zip_and_persistence; Android Gradle build was not run in the packaging environment because Android SDK was unavailable. Runtime verification must be performed on the intended Windows and Android devices.

See the repository-level docs/ directory for the full architecture, implementation, AI-assisted development, setup and test documentation.
