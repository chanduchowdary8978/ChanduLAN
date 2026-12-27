# ChanduLAN — Development Guide

## Windows host requirements

- Windows 10/11.
- Python 3.10+ recommended for the current source environment.
- Python dependencies from ChanduLAN_Final/windows_app/requirements.txt:
  FastAPI, Uvicorn, httpx, zeroconf, PySide6 and PyInstaller.
- Optional Windows Service installation requires the pywin32 service components and elevated PowerShell.

## Run the Windows application

From ChanduLAN_Final/windows_app:

    python -m pip install -r requirements.txt
    python main.py

The desktop GUI configures the server, password and shared directories. Configuration is stored under the user's APPDATA ChanduLAN directory.

## Android build

Requirements:
- JDK 17.
- Android SDK configured for Gradle.
- Bundled Gradle wrapper.

From ChanduLAN_Final:

    Set-ExecutionPolicy -Scope Process Bypass
    .\BUILD_ANDROID_APK.ps1

The script builds the app-debug APK and copies it to the destination documented in the script and README_FINAL.md. Confirm that destination exists on the machine before running.

## Windows installation and firewall

Review and run Install-ChanduLAN-Windows.ps1 for desktop installation. Allow-ChanduLAN-Firewall.ps1 configures the private-network firewall rule. Use only on a trusted private network and review the exact rule before applying it.

## Windows service mode

The optional windows_app/windows_service.py host is installed through the service scripts. Configure a server password in the desktop app before starting the service. The service stores configuration and logs in ProgramData locations specified by its settings.

## Project layout

- windows_app/backend: server, config, path security, discovery, transfer monitoring and ZIP streaming.
- windows_app/tests: API, full-flow and security tests.
- android_app/app/src/main: Kotlin Android UI, NSD discovery, API, downloads, transfer service and player.

Preserve existing APPDATA configuration when updating the application.
