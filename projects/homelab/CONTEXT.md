---
name: homelab
alias: homelab
description: Split-brain hybrid cloud infrastructure combining an Oracle Cloud VPS gateway (aperio) with an on-premises powerhouse compute/storage node (macerator).
stack: terraform docker bash wireguard consul traefik
---

# Homelab (De-Google Split-Brain Hybrid Cloud)

A private, self-hosted infrastructure platform engineered for privacy, data sovereignty, and zero cloud computing cost. The architecture implements a **Split-Brain Hybrid Cloud** pattern separating public ingress routing from on-premises heavy compute and persistent storage.

```
                      ┌─────────────────────────────────────────┐
                      │             Public Gateway              │
                      │               ("aperio")                │
                      │      Oracle Cloud Always-Free VPS       │
                      │  - Traefik (HTTPS, SSL, Edge Router)    │
                      │  - Consul Server (Catalog Discovery)    │
                      │  - WireGuard Hub (wg0 <-> wg0 forward)  │
                      └────────────────────┬────────────────────┘
                                           │
                                   Encrypted Backbone
                                 (WireGuard 10.10.0.0/24)
              ┌────────────────────────────┼────────────────────────────┐
              │                            │                            │
              ▼                            ▼                            ▼
┌──────────────────────────┐ ┌──────────────────────────┐ ┌──────────────────────────┐
│    Primary Powerhouse    │ │   Coolify ARM64 Worker   │ │    Native macOS Host     │
│      ("macerator")       │ │  ("condensor-mini-m4")   │ │ ("condensor-mini-m4-host")│
│   i9 / 32GB • 10.10.0.2  │ │ OrbStack VM • 10.10.0.3  │ │ Mac Mini M4 • 10.10.0.4  │
│  - PostgreSQL + pgvector │ │  - ARM64 Docker Engine   │ │  - Apple Silicon GPU     │
│  - Redis / Authentik     │ │  - Coolify Remote Server │ │  - MLX / Ollama / SSH    │
│  - Immich / HA / Mail    │ │  - Private Compute/Build │ │  - pmset Always-On       │
│  - Coolify Control Plane │ │  - /data/coolify         │ │  - OrbStack Supervisor   │
│  - Consul Client Agent   │ │                          │ │                          │
└──────────────────────────┘ └──────────────────────────┘ └──────────────────────────┘
```

---

## Language & Glossary (Latin Distiller Theme)

**aperio**:
The public edge gateway node hosted on an Oracle Cloud "Always Free" VPS (`10.10.0.1`). Originating from Latin _aperire_ ("to open", the root of _aperitif_), it opens the connection from the public internet, terminates SSL/TLS via Let's Encrypt, and routes requests across the WireGuard tunnel.
_Avoid_: cloud node, vps, proxy server.

**macerator**:
The primary on-premises powerhouse node (`10.10.0.2`) running headless (`multi-user.target`, console/backlight blanking, lid-close ignore; reversible via `homelab host gui enable`) on bare-metal hardware (Dell Inspiron i9, 32GB RAM) in the local home environment. Named after the botanical steeping process (_maceratio_), it handles heavy extraction, relational databases, vector calculations, and bulk persistent media storage.
_Avoid_: local laptop, server, powerhouse box.

**condensor-mini-m4** (aliases: `condensor`, `mini`) & **condensor-mini-m4-host** (aliases: `condensor-host`, `mini-host`):
The satellite Apple Silicon **Mac Mini M4** (16GB RAM, `arm64`) compute node. Named after the distillation condenser, it joins the WireGuard Backbone as two complementary peers: `condensor-mini-m4` (`10.10.0.3`, an OrbStack Ubuntu 24.04 ARM64 VM acting as a private Coolify remote Docker worker) and `condensor-mini-m4-host` (`10.10.0.4`, native macOS for remote SSH and Apple Silicon GPU/MLX/Ollama workloads with always-on `pmset` power settings).
_Avoid_: mac server, mini vm.

**Backbone**:
The private, persistent WireGuard encrypted overlay network (`10.10.0.0/24`) connecting `aperio` and `macerator` into a single secure local subnet, eliminating the need to expose private home ports or dynamic DNS directly to the public internet.
_Avoid_: VPN tunnel, connection, intranet.

**Consul Catalog Registration**:
The explicit mechanism by which local services on `macerator` declare their presence to Traefik on `aperio`. Services are registered with tags defining routing rules and middleware using the Consul HTTP API/CLI via local startup hooks.
_Avoid_: automated registrator, service mesh.

**Unified Storage Convention**:
The standardized root directory (`/opt/homelab/`) on `macerator` housing all persistent databases, configuration files, and photo media libraries (e.g. `/opt/homelab/immich/`, `/opt/homelab/postgres/`).
_Avoid_: app data, docker volumes root, storage path.

**Modular Startup Pattern**:
The orchestration convention where every service stack maintains an isolated directory containing its `docker-compose.yml` and self-contained `startup.sh`, which can be booted independently or orchestrated sequentially by node runners.
_Avoid_: monolithic compose, master script.

**Forward Auth**:
The security boundary implemented on `aperio` where Traefik delegates incoming requests for internal dashboards (Consul UI, Traefik Dashboard) to Authentik running on `macerator` before allowing traffic through.
_Avoid_: basic auth, gateway security.

---

## Architecture Principles

1. **Decoupled Machine Topologies & Symmetrical Nodes**:
   - `models/`, `providers/`, `workflows/`, `cli/`: Type-safe Python orchestration engine powered by Pydantic and Typer.
   - `nodes/`: Houses symmetrical node assets (`nodes/aperio/` for gateway Terraform IaC and VM platform; `nodes/macerator/` for compute powerhouse host specs).
   - `services/`: Houses portable, modular Docker Compose stacks agnostic of host hardware.
   - `topology.yaml`: Single declarative blueprint defining the mesh, gateways, compute nodes, and service exposure policies.
2. **Zero Cloud Infrastructure Cost**: Strictly constrained to Oracle Cloud's "Always Free" tier.
3. **Data Sovereignty**: High-capacity data (photos, databases, home telemetry) never leaves physical local storage.
4. **Resilient Portability**: New nodes (e.g. future satellite laptops, NAS, or low-power servers) can be added to `nodes/` and connected to the Backbone without altering existing service definitions.

---

## Project Roadmap & Checklist

### Phase 1: Skeleton & Context Distillation (Current)

- [x] Issue #13: Establish decoupled directory structure (`gateway/`, `services/`, `nodes/macerator/`)
- [x] Issue #13: Document domain glossary and Latin Distiller machine naming in `CONTEXT.md`
- [x] Issue #13: Record architectural decisions (`docs/adr/0001`, `0002`, `0003`)
- [x] Issue #13: Define comprehensive `.env.example` schema covering Gateway, Backbone, and Services
- [x] Issue #13: Wire project into Pluribus monorepo (`CONTEXT-MAP.md`, `pluribus.code-workspace`, local `justfile`)

### Phase 2: Public Gateway (`aperio` - Issue #15)

- [x] OCI Terraform Infrastructure: Clean, modular VCN, compute, and security lists
- [x] Idempotent VM Provisioning: Automated installation of Docker, WireGuard server, Traefik, and Consul server
- [x] Ingress & SSL: Traefik dynamic routing and Let's Encrypt automated certificate management
- [x] Remote Deployment: Streamlined `deploy.sh` script to sync and apply gateway configuration

### Phase 3: Core Powerhouse (`macerator` - Issue #16)

- [x] WireGuard client endpoint checks and local Consul client agent connectivity (`services/consul/`)
- [x] Shared data foundation: PostgreSQL (custom Alpine + pgvector) and Redis (`services/postgres/`, `services/redis/`)
- [x] Centralized identity: Authentik SSO and Traefik forwardAuth middleware (`services/authentik/`)
- [x] Media & Applications: Immich photo management stack, Home Assistant, Mail Relay, Coolify (`services/`)
- [x] Storage scaffolding, discovery firewalls, and orchestrator under `/opt/homelab/` (`nodes/macerator/`)

### Phase 4: Node Onboarding & Backbone Connectivity Connector (Issue #17)

- [x] Automated Node Connector CLI & script generator (`just node-connect <node>`)
- [x] WireGuard handshake restoration on `macerator` (`10.10.0.1` <-> `10.10.0.2`)
- [x] Live cross-node reachability and workstation ProxyJump SSH verification
- [x] Conclusion of bash-based connector milestone in favor of type-safe declarative architecture

### Phase 5: Python Declarative Configuration & Type-Safe Orchestrator (Issue #18)

- [x] Declarative topology blueprint with strictly typed Pydantic models (HomelabTopology.build())
- [x] AppContext thread-safe singleton with dynamic runtime detection and secret resolution
- [x] Modular Python service & node lifecycles eliminating legacy bash scripts
- [x] Mandatory Consul catalog registration with unauthenticated HTTP/TCP health checks
- [x] Typer CLI (`homelab`) and thin justfile interface with 100% test coverage

### Phase 6: Multi-Server Fleet Operations & Developer PaaS (Issue #20)

- [x] Relocate pgAdmin from port 80 to port 5050 to free host port 80 on `macerator`
- [x] Deploy Coolify developer PaaS on `macerator` for automated Git builds and preview environments
- [x] Configure two-tier ingress on `aperio` Traefik with wildcard proxy for `*.apps.vlmd.cc`
- [x] Coolify as first-class Python services with Consul catalog registration
- [x] Manual verification of Authentik OIDC authentication, Sentinel telemetry sync

### Phase 7: Satellite Apple Silicon Compute Node (`condensor-mini-m4`) & Unified Coolify Control Plane

- [x] Register `condensor-mini-m4` (`10.10.0.3`, OrbStack Ubuntu ARM64 VM) and `condensor-mini-m4-host` (`10.10.0.4`, native macOS M4) in declarative topology with CLI aliases
- [x] Enable peer-to-peer `wg0 <-> wg0` WireGuard Backbone forwarding on `aperio`
- [x] Provision OrbStack Ubuntu VM (`docker-ce`, `sshd`, `wg0`) with `start_at_login=true`, `pause_in_sleep=false`, and Coolify SSH authorization
- [x] Sync `aperio` WireGuard peers and verify Backbone mesh connectivity (`10.10.0.1` <-> `10.10.0.2` <-> `10.10.0.3` <-> `10.10.0.4`)
- [x] Activate macOS host WireGuard LaunchDaemon (`10.10.0.4`) & always-on `pmset` power profile
- [x] Onboard `condensor-mini-m4` (`10.10.0.3`, `proxy_type: NONE`) and `aperio` (`10.10.0.1`, `proxy_type: NONE`, Web Terminal + Sentinel) into Coolify (`coolify.vlmd.cc`) via Coolify MCP

### Phase 8: Incremental CLI-to-Coolify Service Migration (Active)

> **Operational Direction**: Reduce day-to-day CLI administration by using Coolify (`coolify.vlmd.cc`) as the single web control plane for managing, monitoring, and opening web terminals across the entire fleet (`aperio`, `macerator`, `condensor-mini-m4`).

- [x] Migrate Coolify itself off the competing CLI Compose stack onto Coolify's official self-updating `/data/coolify/source/` layout (`docker-compose.custom.yml` preserving `/opt/homelab/coolify/{db,redis}`), upgrade to `4.7.13`, and enable Auto Updates
- [x] Configure `macerator` and Mac Mini M4 (`condensor-mini-m4`, `condensor-mini-m4-ide`) as 24/7 Antigravity CLI (`agy` `1.6.4`) Remote Control runners with passwordless Backbone SSH (`~/.ssh/id_ed25519_homelab` + `~/.ssh/config`) across `aperio`, `macerator`, and `condensor-mini-m4`, plus synced Coolify MCP config (`~/.gemini/config/mcp_config.json`)
- [x] Migrate **Authentik** (`auth.apps.vlmd.cc`) from CLI Compose into Coolify (`homelab-core` / `production`, UUID `g5xvcibfvnbcdl4ftlsx9mgy`) on `macerator` with dedicated PostgreSQL 16 (`pgvector/pgvector:pg16`) and Redis (`redis:7-alpine`) under `/opt/homelab/authentik/{postgres,redis}`, routed via Coolify Traefik (`*.apps.vlmd.cc`, retired legacy Consul `auth-macerator`), updated Embedded Outpost, Coolify OIDC, and `AIO Tooling` OIDC issuers to `https://auth.apps.vlmd.cc`, and retired `services/authentik/` from CLI orchestration
- [x] Diagnose & migrate **Immich** (`photos.apps.vlmd.cc`, `v4.0.1`) into Coolify (`homelab-core` / `production`, UUID `pv44qfkquocyahlrmgru4t6j`) on `macerator` with official PostgreSQL 19 + VectorChord 1.5.0 (`shm_size: 512m`, fixing HNSW shared-memory crash), Valkey 9, Quadro T2000 CUDA ML, `/data` + `/cache` v4 mounts (`/opt/homelab/immich/`), updated OIDC (`auth.apps.vlmd.cc` ↔ `photos.apps.vlmd.cc`), deregistered legacy Consul `photos-macerator`, and retired `services/photos/` from CLI orchestration
- [x] Migrate **Postfix Mail Relay** (`mail-relay`, `boky/postfix:v5.1.0-alpine`, ports `25`/`587`, `/opt/homelab/mail/spool`) into Coolify (`homelab-core` / `production`, UUID `kslkwpc3ppw2bundimijit2k`), retire legacy `shared_postgres`, `pgadmin`, and `shared_redis` (cold archive kept under `/opt/homelab/postgres`), deregister from Consul, and remove `services/{postgres,redis,mail}/` from CLI orchestration
- [x] Migrate **Home Assistant + Matter** (`home-assistant.apps.vlmd.cc`, `network_mode: host`) into Coolify (`homelab-core` / `production`, UUID `wrgdtzeyiatm3ojwvnyyfdxp`) via `coolify-proxy` dynamic route (`/traefik/dynamic/home-assistant.yaml`), updated `.storage/http` `trusted_proxies`, `.storage/core.config_entries` OpenID URLs (`https://auth.apps.vlmd.cc`), and Authentik redirect URIs, hardened Home Assistant to OIDC-only (`vlad-authentik` promoted to owner, legacy local `vlad` deleted, local passwords cleared), deregistered legacy Consul `home-assistant-macerator`, and removed `services/home-assistant/` from CLI orchestration (only foundational `consul` + `coolify` bridges remain in `services/`)
- [x] Update collaboration apps (**Kimai** SAML `local.yaml`, **Affine** `app_configs` OIDC) to `https://auth.apps.vlmd.cc` and purge retired `/opt/homelab/{backups,postgres,pgadmin}` directories, dangling Docker volumes/images, and stale CLI service folders on `macerator`
- [x] Deploy **Nexterm** (`remote.apps.vlmd.cc`, `nexterm/aio:latest`, Coolify `homelab-core` UUID `j4t87xz8tohe5dlzgc1oozal`, `/opt/homelab/nexterm:/app/data`) with Authentik OIDC restricted to `authentik Admins` (local password login disabled), `tmux` installed across `aperio`/`macerator`/`condensor-mini-m4`, encrypted Homelab SSH identities, and pre-configured SSH + Mac Mini M4 VNC (`10.10.0.4:5900`) targets
- [ ] Schedule suitable ARM64 workloads/workers onto `condensor-mini-m4` to balance compute across the Mac Mini M4 and `macerator`

