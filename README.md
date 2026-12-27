# ChanduLAN — Human-Designed Windows ↔ Android File-Sharing System

**I designed the cross-device architecture, host/client responsibilities, API contracts, discovery and pairing flows, file-access boundaries and transfer experience. AI coding tools generated the implementation under my direction.**

ChanduLAN is a local-network file-sharing system with a Windows host and an Android client. The design goal is to let an Android device discover a Windows machine on the same LAN, authenticate, browse explicitly shared directories and download or stream selected content without requiring a cloud account or an external file-hosting service.

## What I designed

I decomposed the product into two cooperating applications with clear ownership:

- **Windows host:** owns the shared folders, server configuration, authentication, API, transfer tracking, local persistence and LAN advertisement.
- **Android client:** discovers hosts, pairs with the selected server, browses shared content, downloads files/folders and streams supported media.
- **Shared contract:** versioned HTTP API, explicit authentication, stable share identifiers and predictable transfer responses.

The user-facing workflows include folder sharing, server startup, nearby-host discovery, password pairing, directory navigation, search, file and ZIP download, media streaming, transfer progress, pause/resume/cancel and transfer history.

## System architecture

```text
                 WINDOWS HOST
        +---------------------------+
        | PySide6 Desktop GUI       |
        | Share configuration       |
        | Server lifecycle          |
        +-------------+-------------+
                      |
                      v
        +---------------------------+
        | FastAPI + Uvicorn         |
        | Authenticated REST API    |
        | Path/share validation     |
        | File / ZIP streaming      |
        +-------------+-------------+
                      |
            +---------+----------+
            |                    |
            v                    v
       SQLite state         Zeroconf mDNS
       transfer history     service advert
            |                    |
            +---------+----------+
                      |
               Local Wi-Fi / LAN
                      |
                      v
                 ANDROID CLIENT
        +---------------------------+
        | NSD service discovery     |
        | Password pairing          |
        | Bearer-token API client    |
        | Directory browser         |
        | Downloads / transfer UX   |
        | Media3 playback            |
        +---------------------------+
```

## End-to-end connection and transfer flow

1. The Windows user configures the server password and selects the directories to share.
2. The host starts the FastAPI service on its LAN interface and advertises a DNS-SD service through mDNS.
3. Android uses Network Service Discovery (NSD) to find the host, or the user can enter an address manually.
4. The client sends the password and device name to the login endpoint.
5. The server validates the password, issues a random bearer token and stores a derived token lookup value.
6. Authenticated API calls browse enabled shares and request file, stream or ZIP responses.
7. Transfer middleware records progress and outcome; history and aggregate statistics are stored locally.

## Engineering decisions and why they matter

### 1. Windows owns the files; Android is a client
I chose a host/client split instead of copying files into a separate server-managed storage area. This keeps the Windows machine as the source of truth and makes the Android app a consumer of explicitly shared content.

### 2. Explicit shares and canonical path containment
The API does not accept arbitrary filesystem paths. Requests are resolved relative to enabled share IDs, canonicalized and checked to remain inside the configured share root. Protected system/application directories and link/junction traversal are treated as security boundaries.

### 3. Discovery is separate from authentication
mDNS/NSD helps devices find the server on a local network, but discovery is not proof of identity. Password pairing and bearer-token authorization are separate steps. This prevents the convenience mechanism from becoming the security mechanism.

### 4. Password is exchanged once; API uses bearer tokens
After successful pairing, the client uses a random token rather than resending the server password for every request. The server stores a derived lookup value rather than the raw token.

### 5. Stream files instead of buffering whole transfers
File and ZIP endpoints stream responses. This avoids making memory consumption proportional to the size of a large file or folder archive. Android manages downloads separately from media playback.

### 6. Transfer observability is part of the product
I included transfer progress, completion/interruption status, history and aggregate statistics as first-class system behaviour, rather than treating download as a one-off HTTP request.

### 7. Platform responsibilities stay explicit
Windows uses Python, PySide6, FastAPI, SQLite and Zeroconf. Android uses Kotlin, Compose, NSD and Media3. This lets each side use the platform's own lifecycle and networking facilities.

## Implementation structure

| Area | Responsibility |
|---|---|
| `windows_app/backend/server.py` | API routes, authentication, listing, download, stream and ZIP |
| `windows_app/backend/core.py` | Share configuration, persistence and safe path resolution |
| `windows_app/backend/controller.py` | Uvicorn lifecycle and mDNS advertisement |
| `windows_app/backend/monitor.py` | Transfer tracking, history and statistics |
| `windows_app/backend/zipstream.py` | Streaming ZIP response |
| `windows_app/gui.py` | Windows desktop control surface |
| `windows_app/windows_service.py` | Optional Windows service host |
| `android_app/` | Android discovery, API client, browser, downloads, transfer service and media player |

## Technology choices

**Windows:** Python, FastAPI, Uvicorn, PySide6, SQLite, httpx and Zeroconf.

**Android:** Kotlin, Jetpack Compose, Android NSD, HTTP client logic and Media3.

## AI-assisted implementation

I directed the product concept, cross-platform architecture, API responsibilities, discovery and pairing flows, security boundaries, transfer behaviour and platform-specific requirements. AI coding tools generated the Python and Kotlin implementation from those specifications. I refined the system through source review and test feedback. I do not claim to have manually authored every line.

## Build and development

Windows backend dependencies are in `ChanduLAN_Final/windows_app/requirements.txt`. Android build uses the bundled Gradle wrapper and requires JDK 17 and Android SDK. See [Development](docs/DEVELOPMENT.md).

## Verification and known issues

The source README records Python syntax validation, 10 Windows tests passing and one existing failure in `test_zip_and_persistence`. The Android Gradle build was not run in the packaging environment because Android SDK was unavailable. Device-level discovery, transfer, playback, firewall and Windows service behaviour still require target-device validation. See [Testing](docs/TESTING.md).

## Detailed engineering notes

- [System architecture](docs/ARCHITECTURE.md)
- [Feature implementation map](docs/IMPLEMENTATION.md)
- [AI-assisted development and my contribution](docs/AI_ASSISTED_DEVELOPMENT.md)
- [Development guide](docs/DEVELOPMENT.md)
- [Testing and verification](docs/TESTING.md)

**Portfolio theme: I design cross-platform products as complete systems—from discovery and API contracts to security and transfer workflows—with AI-assisted implementation.**
