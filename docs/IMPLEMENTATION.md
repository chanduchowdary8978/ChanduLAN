# ChanduLAN — Feature and Implementation Map

## 1. Shared-folder configuration

The Windows GUI offers known folders and drive/folder discovery. Config persists shares and enabled state in SQLite. The share function requires an existing directory, blocks the system drive root and protected system/application locations, and returns a stable share ID for an already registered path.

## 2. Safe path resolution

The API accepts a share ID and relative path. Config.resolve rejects drive-anchored paths, colon and NUL characters, resolves the target and checks that it remains inside the enabled share root. Protected locations and path escapes are denied. Discovery helpers reject links/junctions when walking directories.

## 3. Server lifecycle and discovery

ServerController binds the FastAPI application through Uvicorn on the LAN address and configured port. It advertises a ChanduLAN DNS-SD service using Zeroconf. If mDNS registration fails, the HTTP server remains available. A network-refresh method can rebind when the LAN IP changes.

## 4. Password pairing and API authorization

The login route applies PBKDF2-HMAC-SHA256 with a random salt and 200,000 iterations to verify the configured password. It limits repeated failures by source IP, issues a random URL-safe bearer token and stores a SHA-256 token lookup key. Protected endpoints validate the bearer token.

The middleware rejects public source IPs. The token itself is not stored as the database lookup key.

## 5. Browse and search

The API returns enabled shares, drives with enabled shares, directory listings, file metadata and search results. Listings support offset/limit and sort modes. Search walks enabled roots with a time budget and can mark a truncated response.

## 6. Download, stream and ZIP

- Download returns a FileResponse for a file.
- Stream returns an inline FileResponse for media playback.
- ZIP uses ZipResponse and zip_chunks to stream folder archives.

The Android app opens or plays files and downloads files/folders through its API and Downloads components. Media playback uses the stream endpoint and depends on Android codec support.

## 7. Transfer tracking and history

Tracking middleware observes authenticated transfer responses, records bytes, speed, duration and completion/interruption state, and writes history to SQLite. Monitor provides owner-filtered history and aggregate statistics by period.

## 8. Android discovery and reconnection

ServerDiscovery uses Android NSD to discover _chandulan._tcp. services. It resolves host, port and server ID, ignores stale callbacks using a generation counter, and retries discovery with exponential backoff up to the configured cap.

## 9. Android API and transfer UX

Api constructs versioned API URLs, sends bearer tokens and maps authentication/rate-limit/HTTP errors to user-facing failures. TransferService keeps the process active while downloads run and exposes pause-all, resume-all and cancel-all notification actions. Downloads performs the actual file writes.

## 10. Windows desktop/service modes

The PySide6 GUI configures sharing, password and server lifecycle, and displays transfer/dashboard information. windows_service.py hosts the backend as a Windows service, retries transient start/network failures and shuts down the HTTP/mDNS controller cleanly.

## 11. Display and playback behaviour

ByteFormat.kt and the Windows display helpers format byte counts for listings, progress, history, totals and speed. The Android Media3 player consumes the authenticated stream route; supported containers/codecs depend on the Android device.

## 12. Known boundaries

- Android build was not run in the packaging environment.
- One Windows test failure is recorded in README_FINAL.md.
- Media support is codec-dependent.
- Public internet exposure is intentionally rejected by the API middleware.
- Windows firewall, service and background execution behaviour require device-level validation.
