# Condensor (`condensor-mini-m4`) — Apple Mac Mini M4 Compute Node

This directory manages the Apple Silicon **Mac Mini M4 (16 GB RAM, `arm64`)** satellite compute node in the Pluribus Homelab fleet.

## Architecture: Two Backbone Peers on One Physical Box

Because Coolify requires a native Linux Docker host over SSH while Apple Silicon's GPU/Unified Memory is only natively accessible from macOS, the Mac Mini M4 participates on the WireGuard Backbone (`10.10.0.0/24`) as **two complementary peers**:

| Node Name | CLI Aliases | Backbone IP | Runtime | Role |
| :--- | :--- | :---: | :--- | :--- |
| **`condensor-mini-m4`** | `condensor`, `mini` | `10.10.0.3` | OrbStack Ubuntu 24.04 (`arm64`) | Coolify remote Docker worker (private compute, builds, background workers) |
| **`condensor-mini-m4-host`** | `condensor-host`, `mini-host` | `10.10.0.4` | Native macOS (Apple Silicon M4) | Remote SSH workstation, Apple Silicon GPU / MLX / Ollama, OrbStack supervisor |

Both nodes connect outbound over WireGuard to **`aperio`** (`10.10.0.1`), which forwards `wg0 <-> wg0` traffic so **`macerator`** (`10.10.0.2`) and **`coolify.vlmd.cc`** can schedule workloads directly on `10.10.0.3`.

---

## Architecture & Compatibility Notes

- **ARM64 Containers**: `macerator` is `x86_64` (Dell i9) while `condensor-mini-m4` is `linux/arm64`. Docker images and Dockerfiles deployed to `condensor-mini-m4` via Coolify must support `arm64` (standard for official Alpine, Debian, Ubuntu, Python, Node, Go, Rust, and Postgres images).
- **Private Compute Policy**: No public wildcard domain is routed to `condensor-mini-m4` on `aperio` by default. Coolify manages this node with **Proxy: None** for builds, workers, queues, and Backbone-internal services.
- **Unattended Always-On Operation**:
  - `pmset` is configured with `sleep 0`, `disksleep 0`, `displaysleep 10`, `autorestart 1`, `womp 1`, and `powernap 0`.
  - WireGuard on macOS runs as a root `LaunchDaemon` (`/Library/LaunchDaemons/cc.vlmd.homelab.wireguard.plist`) so `10.10.0.4` reconnects automatically on boot.
  - **FileVault Note**: If macOS FileVault disk encryption is enabled, a full power outage will pause the Mac Mini at the pre-boot unlock screen until manually unlocked.

---

## Operational Commands

```bash
# SSH into the Coolify Linux VM (via aperio bastion)
just cli node ssh condensor

# SSH into the native macOS host (via aperio bastion)
just cli node ssh condensor-host

# Generate WireGuard configs or onboarding scripts
just cli mesh config condensor
just cli mesh config condensor-host
just cli node bootstrap condensor
just cli node bootstrap condensor-host

# Apply macOS always-on power profile directly on the Mac Mini
just cli host setup --node condensor-mini-m4-host

# Check OrbStack / Docker / WireGuard status
just cli node run condensor status
just cli host status --node condensor-mini-m4-host
```
