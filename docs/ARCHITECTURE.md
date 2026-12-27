# ChanduLAN — System Architecture

## 1. System goal

ChanduLAN connects a Windows machine that owns shared folders to an Android device on the same local network. The Windows side owns directory access and transfer serving; Android discovers, authenticates and consumes the API.

## 2. Component topology

    Windows desktop GUI
       | configuration / lifecycle
       v
    Config + ServerController
       |                    |
       v                    v
    FastAPI / Uvicorn      Zeroconf mDNS
       |
       +-- authenticated REST endpoints
       +-- path/share validation
       +-- file and ZIP streaming
       +-- transfer tracking middleware
       |
       v
    SQLite configuration + transfer history

    Android app
       |-- Android NSD discovery (_chandulan._tcp.)
       |-- password login / bearer token
       |-- API client
       |-- directory and search UI
       |-- download manager / foreground transfer service
       |-- Media3 player for supported media

## 3. Windows components

| Module | Responsibility |
|---|---|
| windows_app/gui.py | PySide6 desktop interface, share selection, server controls and dashboard |
| backend/core.py | Config persistence, share registration, safe path resolution, drive and known-folder discovery |
| backend/discovery.py | Local folder discovery and protected-directory/link checks |
| backend/controller.py | Uvicorn server lifecycle, LAN bind and mDNS advertisement |
| backend/server.py | FastAPI routes, password pairing, bearer-token authorization, listing/search/download/stream/ZIP |
| backend/monitor.py | Device activity, transfer progress and SQLite history/statistics |
| backend/zipstream.py | Streaming ZIP response support |
| windows_service.py | Optional Windows Service host with retry/network refresh behaviour |

## 4. Discovery and connection flow

1. The Windows server binds to its LAN address and configured port.
2. ServerController advertises a DNS-SD service of type _chandulan._tcp.local. with app, API version and server identity metadata.
3. Android ServerDiscovery uses Android NSD to find and resolve the service.
4. The user chooses a discovered server or enters an address manually.
5. Android sends the server password to the login endpoint with a device name.
6. The server validates the password, creates a random bearer token and stores only its SHA-256-derived lookup key.
7. Subsequent API calls send the bearer token in the Authorization header.

Discovery is a convenience mechanism, not authentication. The API independently authenticates requests.

## 5. Share and path security

The Windows Config object persists enabled shares. It blocks the Windows system drive root and protected system/application folders. Requested relative paths are checked for drive anchors, colon and NUL characters, canonicalized, constrained to the selected share root and checked against protected locations. Link/junction traversal is rejected by discovery helpers.

The API exposes only enabled shares. The drives and directories endpoints reveal only drives that contain enabled shares.

## 6. API surface

The current API includes:
- health and login;
- device unpairing and device status;
- shared directories, drives and directories within drives;
- server information and status;
- active transfers and transfer history;
- statistics and search;
- paginated/sorted file listing;
- file download and inline stream;
- streamed ZIP creation.

Protected endpoints use bearer-token authentication. Transfer middleware rejects public source IPs and tracks transfer progress and outcomes.

## 7. Persistence and monitoring

Config and paired-device state are stored in SQLite key/value records. Transfer history is stored in a separate SQLite table with owner, device, file, direction, size, speed, timestamps, duration and status. Queries support filtering by owner, file search and period. Active transfer/device state is maintained in memory.

## 8. Android client responsibilities

The Android client discovers hosts, connects through the API client, maintains authentication state, browses shares and nested paths, searches, downloads files/folders and streams supported media. A foreground TransferService exposes batch pause/resume/cancel controls through a persistent notification. Downloads are managed separately by the Downloads component.

## 9. Design decisions and trade-offs

- Host-owned shares avoid copying data into a separate server store.
- Explicit sharing and canonical path checks constrain filesystem exposure.
- mDNS removes the need to manually type LAN IPs in the common case, while manual connection remains available.
- Bearer tokens avoid resending the server password on every request.
- Streaming and ZIP chunking reduce the need to buffer entire files in memory.
- SQLite keeps configuration and transfer history local to the host.
- Media playback compatibility depends on Android codecs and containers.

## 10. Limits

This is a local-network application, not a public internet file-hosting service. The middleware rejects public client IPs. Firewall configuration, Wi-Fi isolation, VPNs, Windows service permissions and Android background limits affect behaviour. Review the security and privacy behaviour before exposing a host to an untrusted network.
