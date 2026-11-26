# NetworksProject-Cloud: Distributed Video Streaming & Custom Protocol Suite

An end-to-end distributed **MPEG-DASH** video streaming platform built from scratch in Python using raw sockets (`SOCK_STREAM` and `SOCK_DGRAM`), with zero high-level networking frameworks. 

The system implements custom **HTTP/1.1**, **Reliable UDP (RUDP)**, **Recursive DNS**, and **DHCP** protocols from the ground up. It is deployed on **AWS EC2** and publicly accessible via `snirmovies.duckdns.org` through both standard web browsers and a custom **PyQt6** desktop client.

---

## System Architecture

```mermaid
flowchart TB
    subgraph Client ["Client Machine (Windows / Linux)"]
        GUI["PyQt6 Desktop GUI<br/>(QWebEngineView)"]
        Proxy["Local HTTP Proxy<br/>(127.0.0.1:8000)"]
        GUI <-->|"Local HTTP"| Proxy
    end

    subgraph Cloud ["AWS EC2 Instance (snirmovies.duckdns.org | 13.61.107.100)"]
        DNS["dns.py (UDP :53)<br/>RFC 1035 Recursive Resolver"]
        Server["server.py<br/>TCP :80 (HTTP) & UDP :8080 (RUDP)"]
    end

    GoogleDNS["Google Public DNS<br/>(8.8.8.8)"]

    Proxy -->|"1. Resolve Domain (UDP :53)"| DNS
    DNS <-->|"Cache Miss Forwarding"| GoogleDNS
    Proxy <-->|"2. Video Stream (Live Switch: TCP :80 / RUDP :8080)"| Server
```

---

## Key Features & Engineering Highlights

### 1. Custom Reliable UDP Protocol (`RUDP/`)
Built directly over raw UDP sockets to guarantee ordered, reliable data delivery over an unreliable transport layer:
* **Connection Lifecycle:** Implements a 3-way handshake (`SYN`, `SYN-ACK`, `ACK`) for session setup and a `FIN` / `FIN-ACK` sequence for clean teardown.
* **Sliding Window & Congestion Control:** Uses cumulative ACKs with a dynamic window starting at `window_size = 4`, growing exponentially during **Slow Start** up to `ssthresh = 16`, and transitioning to linear **Congestion Avoidance** thereafter.
* **Packet Loss Recovery & Reordering:** Detects dropped packets via timeout (`RTO = 0.3s`), halves `ssthresh`, resets the window, and retransmits unacknowledged segments. Out-of-order packets are buffered (`req_buff`) and reassembled once missing sequences arrive.
* **Adaptive Payload Segmentation:** Dynamically scales segment sizes using the formula $1200 \times (1 - p)^4$ based on the active packet loss probability $p$.

### 2. Dual-Transport Media & Web Server (`server.py` & `Controller/`)
* **Concurrent TCP & RUDP Listeners:** Serves standard web browsers over **TCP (Port 80)** alongside custom RUDP clients over **UDP (Port 8080)**.
* **MPEG-DASH & HTTP/1.1 Streaming:** Parses HTTP headers manually and handles `HTTP 206 Partial Content` (`Range` requests) through MVC-style controllers (`Home`, `Watch`, `Media`, `Js`, `Css`) to support smooth video playback and seeking.
* **Real-Time Loss Simulation:** Exposes an internal control route (`POST /loss_probability/<value>`) allowing the client UI to dynamically adjust server-side packet loss rates during live demos.

### 3. Recursive DNS Resolver (`dns.py`)
* **RFC 1035 Binary Protocol:** Manually packs and unpacks binary DNS headers, question sections, and `A` resource records over UDP Port 53.
* **Thread-Safe TTL Caching:** Caches resolved domains in memory with background expiration cleanup (`3600s` TTL) and recursively forwards cache misses to Google Public DNS (`8.8.8.8`).

### 4. PyQt6 Client & Transparent Local Proxy (`Client/`)
* **Local Proxy Pattern:** Because `QWebEngineView` natively communicates via HTTP over TCP, `Client_logic.py` runs a multi-threaded local HTTP proxy (`127.0.0.1:8000`) that intercepts browser traffic and tunnels it seamlessly over either TCP or RUDP.
* **Cloud & LAN Modes:** Defaults to cloud DNS resolution (`13.61.107.100`), with optional fallback to local network discovery via a custom **DHCP** client (`Client_DHCP.py`).

---

## Cloud Infrastructure (AWS EC2)

* **Compute & Networking:** Hosted on an Ubuntu Linux EC2 instance bound to a static **Elastic IP** (`13.61.107.100`) and mapped to the public domain `snirmovies.duckdns.org` via **DuckDNS**.
* **Security Groups:** Inbound firewall rules restricted strictly to TCP `80` (HTTP), UDP `8080` (RUDP), UDP `53` (DNS), and TCP `22` (SSH).
* **Zero-Touch Startup:** Configured via `@reboot` `crontab` jobs so both `dns.py` and `server.py` start automatically whenever the instance boots.

---

## Project Structure

```text
NetworksProject-Cloud/
├── Client/
│   ├── Client_GUI.py       # PyQt6 desktop interface with live TCP/RUDP toggle & loss slider
│   ├── Client_logic.py     # Local HTTP proxy (127.0.0.1:8000) and transport router
│   ├── client_TCP.py       # Raw TCP socket client
│   ├── client_rudp.py      # Custom RUDP client implementation
│   ├── client_dns.py       # RFC 1035 DNS query client
│   └── Client_DHCP.py      # Custom DHCP discovery client for local LAN mode
├── Controller/             # MVC request handlers (Home, Watch, Media, Js, Css)
├── Model/                  # HTML templates, stylesheets, JS player logic, and media assets
├── RUDP/
│   └── rudp_protocol.py    # Binary RUDP packet serialization and header definitions
├── dns.py                  # Multi-threaded recursive DNS server with TTL cache
└── server.py               # Dual-stack HTTP/1.1 & RUDP streaming server
```

---

## Quick Start

### 1. Run the Desktop Client (Connects to AWS Cloud by default)
```bash
pip install PyQt6 PyQt6-WebEngine
python -m Client.Client_GUI
```

### 2. Run in Local LAN Mode (with DHCP discovery)
```bash
python -m Client.Client_GUI --dns_ip ""
```

### 3. Self-Host the Servers Locally
```bash
# Terminal 1: Start the Recursive DNS Server
sudo python3 dns.py --host 0.0.0.0

# Terminal 2: Start the HTTP & RUDP Streaming Server
sudo python3 server.py --host 0.0.0.0 --dns 127.0.0.1
```