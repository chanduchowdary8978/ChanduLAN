# ChanduLAN — Roadmap

## Current design baseline

Windows host with PySide6 GUI, FastAPI API, SQLite configuration/history, explicit directory shares, password pairing, bearer-token access, mDNS advertisement, transfer tracking and an Android client with discovery, browsing, downloads and media playback.

## Engineering priorities

1. Resolve and document the existing test_zip_and_persistence failure.
2. Build and install the Android APK on a real Android device; validate discovery and background transfer behaviour.
3. Test share/path boundaries with junctions, symlinks, UNC paths, inaccessible folders and concurrent filesystem changes.
4. Exercise authentication rate limiting, token revocation, server restart and multi-device scenarios.
5. Validate firewall rules and Windows Service installation/recovery on supported Windows versions.
6. Improve transfer retry/resume behaviour and interrupted-transfer recovery.
7. Expand Android compatibility testing for codecs, storage permissions and background restrictions.
8. Add reproducible end-to-end test automation across Windows and Android.

These are proposed improvements, not completed functionality.
