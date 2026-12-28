# Homelab Task Checklist

## Phase 1: Project Setup & Context Scaffolding (Completed in PR #14)
- [x] Issue #13: Scaffold directory layout (`gateway/`, `services/`, `nodes/macerator/`, `.agents/`)
- [x] Issue #13: Author `CONTEXT.md` with domain glossary, architecture, and roadmap
- [x] Issue #13: Document ADR 0001 (Split-Brain Hybrid Cloud)
- [x] Issue #13: Document ADR 0002 (Explicit Consul Service Registration)
- [x] Issue #13: Document ADR 0003 (Centralized Secrets & CI/CD Evolution)
- [x] Issue #13: Author `.env.example` schema covering Aperio, Backbone, and Macerator
- [x] Issue #13: Create local `justfile` with standard monorepo recipes
- [x] Issue #13: Integrate with `CONTEXT-MAP.md` and `pluribus.code-workspace`

## Phase 2: Public Gateway (`aperio` - Active in Issue #15)
- [x] Issue #15: Consolidate OCI Terraform modules (`networking`, `compute`, `prod`) in `gateway/terraform/`
- [x] Issue #15: Migrate VM provisioning scripts (`docker`, `wireguard`, `platform`, `startup.sh`, `deploy.sh`) in `gateway/vm/`
- [x] Issue #15: Update `justfile` with gateway commands (`gateway-fmt`, `gateway-lint`, `gateway-validate`, `gateway-deploy`)
- [x] Issue #15: Pass automated static verification gates (Part 1)
- [x] Issue #15: Live human operator review & deployment verification (Part 2)

## Phase 3: Primary Powerhouse (`macerator` - Active in Issue #16)
- [x] Issue #16: WireGuard client backbone checks and Consul client agent in `services/consul/`
- [x] Issue #16: Core data services (PostgreSQL 16 + pgvector, Redis) in `services/postgres/` and `services/redis/`
- [x] Issue #16: Centralized identity (Authentik SSO + forwardAuth) in `services/authentik/`
- [x] Issue #16: Media, automation & observability stacks (Immich, Home Assistant, Netdata, Cockpit, code-server) in `services/`
- [x] Issue #16: Host runner, discovery firewall, and storage scaffolding under `/opt/homelab/` in `nodes/macerator/`
- [x] Issue #16: Update `justfile` with Macerator service recipes (`services-validate`, `macerator-up`, `macerator-down`, `macerator-status`, `macerator-sync`)
- [x] Issue #16: Pass automated static verification gates (Part 1)
- [ ] Issue #16: Live human operator review & synchronization verification (Part 2)

## Phase 4: Node Onboarding & Backbone Connectivity Connector (Completed in Issue #17)
- [x] Issue #17: Design & implement Node Connector CLI/script generator (`just node-connect <node>`)
- [x] Issue #17: Apply generated connector configuration on `macerator` to restore WireGuard handshake
- [x] Issue #17: Verify WireGuard backbone handshake & ICMP ping (`10.10.0.1` <-> `10.10.0.2`)
- [x] Issue #17: Verify workstation ProxyJump SSH access through Aperio bastion
- [x] Issue #17: Conclude bash-based connector milestone and transition to Phase 5 declarative architecture

## Phase 5: Python Code-as-Configuration & Type-Safe Orchestrator (Active in Issue #18)
- [x] Issue #18: Scaffold Python project tooling with Astral `uv` (`pyproject.toml`, `ruff`, `ty`, `pytest`) adhering to `.agents/rules/python.md`
- [x] Issue #18: Implement strictly typed Pydantic models with schema validation (IPs, ports, base64 keys, domains)
- [x] Issue #18: Evolve to 100% Code-as-Configuration (remove `topology.yaml`, dynamic `HomelabTopology.build()`, `homelab export-topology`)
- [x] Issue #18: Implement centralized `AppContext` singleton with host detection (`is_macerator`, `is_aperio`, `is_local_workstation`)
- [x] Issue #18: Implement modular domain providers (WireGuard mesh, Consul API discovery, Traefik routing, Docker Runner, SSH ProxyJump)
- [x] Issue #18: Enforce Docker Compose `--env-file` passing across all compose operations
- [x] Issue #18: Transition services to OOP lifecycle classes (`BaseService`, `ComposeService`, `services/registry.py`)
- [x] Issue #18: Transition node runners to Python orchestrator (`BaseNodeRunner`, `MaceratorRunner`, `AperioNode`, `nodes/registry.py`)
- [x] Issue #18: Eliminate legacy `startup.sh` bash scripts across all services and nodes
- [x] Issue #18: Configure explicit HTTP health checks across all 8 ingress services (`auth`, `code`, `consul`, `home-assistant`, `manage`, `monitor`, `pgadmin`, `photos`)
- [x] Issue #18: Add container health checks (`pg_isready`, `redis-cli ping`) with automatic Consul TCP socket fallbacks for database/cache
- [x] Issue #18: Wire `homelab service`, `homelab node`, `homelab mesh`, `homelab consul`, and `homelab export-topology` CLI commands
- [x] Issue #18: Build thin task runner interface (`justfile`) backed by `uv run homelab <cmd>`
- [x] Issue #18: Implement comprehensive unit tests (`tests/`) and pass all quality gates (`just pre-commit`: 19/19 tests, ruff, ty, validation)
- [x] Issue #18: Commit and push changes to `origin/homelab/unified` (commit `ddead72`)
- [ ] Issue #18: Verify live synchronization and orchestration on `macerator` with human operator

## Phase 6: Multi-Server Fleet Operations Developer PaaS (Coolify) (Issue #20)
- [x] Issue #20: Relocate pgAdmin from port 80 to 5050 to free host port 80 on `macerator`
- [x] Issue #20: Deploy Coolify developer PaaS on `macerator` with PostgreSQL, Redis, and Realtime soketi engine
- [x] Issue #20: Configure Traefik wildcard ingress router on `aperio` for `*.apps.vlmd.cc` forwarding to `macerator:80`
- [x] Issue #20: Register `coolify` as first-class Python services with Consul catalog registration
- [x] Issue #20: Enable Authentik SSO (free native OIDC) integration for Coolify
- [x] Issue #20: Pass all static tests and validation gates (`ruff`, `ty`, `pytest` 33/33, `homelab validate`)
- [x] Issue #20: Live deployment verification on `macerator` and `aperio` nodes

## Phase 7: Satellite Apple Silicon Compute Node (`condensor-mini-m4`)
- [x] Define `CondensorRunner` (`10.10.0.3`, OrbStack Ubuntu ARM64) & `CondensorHostRunner` (`10.10.0.4`, native macOS M4) in `nodes/condensor-mini-m4/`
- [x] Register node runners and CLI aliases (`condensor`, `condensor-host`, `mini`, `mini-host`) in `nodes/registry.py`, `context.py`, `providers/ssh.py`, `providers/wireguard.py`
- [x] Add `wg0 <-> wg0` peer-to-peer WireGuard forwarding rules to `aperio` gateway config
- [x] Update `.env.example`, `CONTEXT.md`, `README.md`, `nodes/condensor-mini-m4/README.md`, and unit tests
- [x] Install OrbStack & `wireguard-tools` on Mac Mini M4, provision `condensor-mini-m4` Ubuntu 24.04 ARM64 VM (`docker-ce`, `sshd`, `wg0`, Coolify SSH key, OrbStack always-on config)
- [x] Sync `aperio` WireGuard peers and verify Backbone connectivity (`10.10.0.1` <-> `10.10.0.2` <-> `10.10.0.3` <-> `10.10.0.4`) and `coolify` container SSH to `10.10.0.3` and `10.10.0.1`
- [x] Activate macOS host WireGuard LaunchDaemon (`10.10.0.4`) & `pmset` always-on profile
- [x] Register & validate `condensor-mini-m4` (`10.10.0.3`, `proxy_type: NONE`) and `aperio` (`10.10.0.1`, `proxy_type: NONE`, Web Terminal enabled) in Coolify via Coolify MCP (`https://coolify.vlmd.cc/mcp`)

## Phase 8: Incremental CLI-to-Coolify Service Migration (Active)
- [x] Migrate Coolify control plane onto official self-updating `/data/coolify/source/` layout with `docker-compose.custom.yml` preserving `/opt/homelab/coolify/{db,redis}`, upgrade `4.7.5 -> 4.7.13`, convert `CoolifyService` to non-clobbering Consul bridge, and enable Auto Updates
- [x] Configure `macerator` as 24/7 headless `agy` Remote Control runner (ed25519 SSH key + `~/.ssh/config` across Backbone fleet, Coolify MCP synced, `proceed-in-sandbox` CLI settings)
- [x] Sign in to `agy` (`1.6.4`) on `macerator` and Mac Mini M4 (`condensor-mini-m4`, `condensor-mini-m4-ide`) with Remote Control active across all 3 hosts
- [x] Migrate **Authentik** (`auth.apps.vlmd.cc`) into Coolify (`homelab-core` / `production`, `g5xvcibfvnbcdl4ftlsx9mgy`) on `macerator` with dedicated PostgreSQL 16 (`pgvector/pgvector:pg16`) + Redis (`redis:7-alpine`) under `/opt/homelab/authentik/{postgres,redis}`, routed via Coolify Traefik (`*.apps.vlmd.cc`, deregistered legacy Consul `auth-macerator`), updated Embedded Outpost, Coolify OIDC, and `AIO Tooling` OIDC issuers to `https://auth.apps.vlmd.cc`, and removed `services/authentik/` from CLI orchestration
- [x] Diagnose & migrate **Immich** (`photos.apps.vlmd.cc`, `v4.0.1`) into Coolify (`homelab-core` / `production`, `pv44qfkquocyahlrmgru4t6j`) on `macerator` with official PostgreSQL 19 + VectorChord 1.5.0 (`shm_size: 512m`), Valkey 9, Quadro T2000 CUDA ML, v4 `/data` + `/cache` mounts, updated OIDC (`auth.apps.vlmd.cc` ↔ `photos.apps.vlmd.cc`), deregistered legacy Consul `photos-macerator`, and removed `services/photos/` from CLI orchestration
- [x] Migrate **Postfix Mail Relay** (`mail-relay`, `kslkwpc3ppw2bundimijit2k`) into Coolify `homelab-core`, retire legacy `shared_postgres`, `pgadmin`, and `shared_redis` (leaving `/opt/homelab/postgres` archived on disk), deregister from Consul, and remove `services/{postgres,redis,mail}/` from CLI orchestration
- [x] Migrate **Home Assistant + Matter** (`home-assistant.apps.vlmd.cc`, `wrgdtzeyiatm3ojwvnyyfdxp`) into Coolify `homelab-core` (`network_mode: host` + `/traefik/dynamic/home-assistant.yaml` proxy route, updated `.storage/http` `trusted_proxies` & OpenID URLs to `auth.apps.vlmd.cc`), hardened HA to OIDC-only (`vlad-authentik` owner, local passwords removed), deregistered legacy Consul `home-assistant-macerator`, and removed `services/home-assistant/` from CLI orchestration (only foundational `consul` & `coolify` bridges remain)
- [x] Update **Kimai** SAML and **Affine** OIDC to `https://auth.apps.vlmd.cc` and clean up retired migration backups, legacy `/opt/homelab/{postgres,pgadmin}` dirs, unused Docker volumes/images, and stale `macerator` CLI folders
- [ ] Balance ARM64 compute workloads onto `condensor-mini-m4` alongside `macerator`

## Backlog / Future Quality-of-Life
- [x] Unified remote access entry point: deployed **Nexterm** (`remote.apps.vlmd.cc`, `nexterm/aio:latest`, Coolify `homelab-core` UUID `j4t87xz8tohe5dlzgc1oozal`, `/opt/homelab/nexterm:/app/data`) behind Authentik OIDC restricted to `authentik Admins` (local password login disabled), with `tmux` across `aperio`/`macerator`/`condensor-mini-m4`, encrypted Homelab SSH identities, and pre-wired SSH + Mac Mini M4 VNC (`10.10.0.4:5900`) entries
- [ ] Optional native-speed roaming access: install **Tailscale** across Mac Air, Mac Mini, `macerator`, `aperio`, and Pixel 9a for native macOS Screen Sharing, **Termius** SSH + `tmux`, and optional **RustDesk** mobile GUI control (including reaching the Mac Air from anywhere)

## Architecture Review — Future Options (Undecided / Exploratory)
> *Notes from post-Phase 8 review. None of these are committed decisions — keep as low-pressure options to revisit whenever convenient.*

### Resilience & Risk Reduction (Highest ROI)
- [ ] **Automated off-node backups for `/opt/homelab/`**: protect Immich photos (29k+ assets), Authentik, Home Assistant, Affine, Kimai, LXB client DB, Coolify DB, and Nexterm DB against single-drive failure on `macerator` (e.g., Coolify scheduled S3 DB backups to Backblaze B2 / Cloudflare R2 + nightly `restic`/`rsync` to Mac Mini M4 external drive or B2)
- [ ] **`macerator` 24/7 laptop battery hygiene**: verify Dell BIOS battery charge limit (*Primarily AC Use* / 50–80% cap) or disconnect battery to prevent swelling under continuous AC load
- [ ] **OCI Always-Free reclamation guard (`aperio`)**: consider upgrading OCI account to Pay-As-You-Go (still \$0/mo within Always-Free limits) to avoid Oracle idle-instance reclamation
- [ ] **Break-glass recovery credentials**: verify password manager stores offline-accessible `aperio` public IP + SSH key, Coolify local root email/password, and Authentik `akadmin` recovery credentials in case Authentik or `macerator` goes down while away

### Optional Simplification / De-Cluttering
- [ ] **Retire Consul (`consul-server` + `macerator` agent)**: currently only routes `coolify.vlmd.cc` (`8000`, `6001`, `6002`); could be replaced by ~12 static Traefik labels on `aperio`, removing 2 containers and the last CLI-to-gateway Consul dependency
- [ ] **Freeze / slim down Python CLI orchestrator**: keep `nodes/aperio/` (Terraform + gateway Compose) and docs as disaster-recovery IaC; avoid investing further effort into CLI service orchestration now that all 12 workloads live in Coolify
- [ ] **Decide `condensor-mini-m4` role**: either move lightweight ARM64 workloads onto it, or intentionally leave it as dedicated local AI/MLX + backup target without forcing Coolify apps onto it
- [ ] **Gateway / Proxy topology note (`aperio` vs `macerator` Traefik)**: Coolify's built-in Traefik proxy discovers containers via each server's local Docker socket, so moving Coolify's proxy to `aperio` wouldn't auto-route containers on `macerator` without manual dynamic routes (or exposing `macerator`'s Docker socket over WireGuard). Keeping `coolify-proxy` on `macerator` behind `aperio`'s `*.apps.vlmd.cc` / `*.web.vlmd.cc` wildcard proxy remains the simplest zero-touch option unless services move onto `aperio` itself
