# Macerator Powerhouse Node Orchestration

This directory contains the host bootstrap, display/power management, and service orchestration runner for the on-premises powerhouse node (**`macerator`** — Dell Inspiron i9, 32GB RAM).

## Architecture & Responsibilities

- **Host Environment**: Bare-metal Ubuntu/Kubuntu Linux running headless (`multi-user.target`), Docker Engine, and WireGuard client (`wg0` on `10.10.0.2/24`).
- **Encrypted Backbone**: Connects to the public gateway (`aperio` on `10.10.0.1`) over WireGuard.
- **Service Mesh**: Joins the `aperio` Consul cluster via the local `consul-client` agent.
- **Persistent Storage**: All bulk persistent application data is mapped under `/opt/homelab/`.
- **Declarative Runner**: [`runner.py`](runner.py) (`MaceratorRunner`) prepares `/opt/homelab/`, configures mDNS/SSDP discovery firewall rules, enforces headless display/power settings, and orchestrates assigned Docker Compose stacks in dependency order.

---

## Headless Mode & Display Management

Because `macerator` runs on laptop hardware as an always-on headless server, `MaceratorRunner` declares `headless = True`. Running `homelab host setup` or `homelab node deploy macerator` idempotently applies true headless mode via [`providers/display.py`](../../providers/display.py):

1. **Disables the GUI login manager**: Sets the systemd default target to `multi-user.target` and stops `display-manager.service` (`sddm.service`), freeing RAM and GPU memory.
2. **Auto-blanks the console on boot**: Appends `consoleblank=60` to `GRUB_CMDLINE_LINUX_DEFAULT` in `/etc/default/grub` and runs `update-grub` (only when modified).
3. **Ignores physical lid-close events**: Installs `/etc/systemd/logind.conf.d/99-homelab-headless.conf` with `HandleLidSwitch=ignore`, `HandleLidSwitchExternalPower=ignore`, and `HandleLidSwitchDocked=ignore` so closing the laptop lid does not suspend `macerator`.
4. **Blanks the panel immediately**: Forces console blanking on `/dev/tty1` via `setterm` and powers off laptop backlights under `/sys/class/backlight/*` (`brightness=0`, `bl_power=4`).

> **Note**: Routine `homelab host up` calls only ensure storage and firewall prerequisites and do **not** override a temporarily re-enabled GUI session.

### Quick Commands (Check, Disable, or Revert to GUI)

From your workstation (`projects/homelab/`):

```bash
# Check current GUI/headless, GRUB, lid-switch, and backlight status
just macerator-gui

# Enforce headless mode (disable GUI, blank display, ignore lid close)
just macerator-gui disable

# Revert to full graphical desktop (restore graphical.target, SDDM, backlight, and default lid behavior)
just macerator-gui enable
```

Directly on `macerator`:

```bash
# Check status
just host-gui
# or: uv run homelab host gui status

# Disable GUI (headless mode)
just host-gui disable
# or: uv run homelab host gui disable

# Re-enable GUI (revert to desktop)
just host-gui enable
# or: uv run homelab host gui enable
```

### Permanently Reverting to GUI Across Deploys

`just macerator-gui enable` restores the desktop immediately and survives reboots. If you want future `homelab node deploy macerator` or `homelab host setup` runs to keep the GUI enabled permanently, set `headless = False` on `MaceratorRunner` in [`runner.py`](runner.py).

---

## Service Lifecycle Usage

From your workstation (`projects/homelab/`):

```bash
# End-to-end deploy (sync -> host setup -> services up -> status)
just cli node deploy macerator

# Run host lifecycle commands remotely over SSH
just cli node run macerator status
just cli node run macerator up --svc postgres
just cli node run macerator restart --svc photos
```

Directly on `macerator`:

```bash
uv run homelab host setup
uv run homelab host up
uv run homelab host up --svc postgres
uv run homelab host status
```
