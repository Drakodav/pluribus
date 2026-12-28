"""Condensor (Apple Mac Mini M4) node orchestrators for OrbStack Ubuntu VM and macOS host."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from nodes.base import BaseNodeRunner
from services.base import BaseService


class CondensorRunner(BaseNodeRunner):
    """Coolify ARM64 compute worker running inside an OrbStack Ubuntu VM on the Mac Mini M4."""

    name = "condensor-mini-m4"
    role = "compute-worker"
    hardware = "apple-mac-mini-m4-orbstack-vm"
    headless = True

    @property
    def ssh_user(self) -> str:
        """SSH user for the Condensor Ubuntu VM."""
        from context import AppContext

        return AppContext().get_required_env("NODE_CONDENSOR_MINI_M4_SSH_USER")

    @property
    def ssh_port(self) -> int:
        """SSH port for the Condensor Ubuntu VM."""
        from context import AppContext

        return int(AppContext().get_required_env("NODE_CONDENSOR_MINI_M4_SSH_PORT"))

    @property
    def ssh_bastion(self) -> str:
        """SSH bastion gateway for the Condensor Ubuntu VM."""
        from context import AppContext

        return AppContext().get_required_env("NODE_CONDENSOR_MINI_M4_SSH_BASTION")

    @property
    def backbone_ip(self) -> str:
        """WireGuard backbone mesh IP for Condensor Ubuntu VM."""
        from context import AppContext

        return AppContext().backbone_condensor_ip

    @property
    def public_key(self) -> str:
        """WireGuard public key for Condensor Ubuntu VM."""
        from context import AppContext

        return AppContext().get_required_env("NODE_CONDENSOR_MINI_M4_PUBLIC_KEY")

    def setup_host(self) -> bool:
        """Idempotently prepare storage roots, SSH daemon, and Docker prerequisites."""
        from context import AppContext

        ctx = AppContext()
        use_sudo = not ctx.runtime.is_root
        sudo_prefix = ["sudo"] if use_sudo else []

        for storage_dir in (Path("/opt/homelab"), Path("/data/coolify")):
            try:
                storage_dir.mkdir(parents=True, exist_ok=True)
            except PermissionError:
                subprocess.run(
                    [*sudo_prefix, "mkdir", "-p", str(storage_dir)], check=False
                )

        if shutil.which("systemctl"):
            subprocess.run(
                [*sudo_prefix, "systemctl", "enable", "--now", "ssh"], check=False
            )
            subprocess.run(
                [*sudo_prefix, "systemctl", "enable", "--now", "docker"], check=False
            )

        return True

    def get_services(self) -> list[BaseService]:
        """Compute worker workloads are dynamically scheduled by Coolify on macerator."""
        return []

    def up(self, service_name: str | None = None) -> dict[str, bool]:
        """Prepare host prerequisites; Coolify schedules container workloads dynamically."""
        self.setup_host()
        return {}

    def down(self, service_name: str | None = None) -> dict[str, bool]:
        """No static Compose stacks assigned; managed dynamically by Coolify."""
        return {}

    def restart(self, service_name: str | None = None) -> dict[str, bool]:
        """No static Compose stacks assigned; managed dynamically by Coolify."""
        return {}

    def destroy(self, service_name: str | None = None) -> dict[str, bool]:
        """No static Compose stacks assigned; managed dynamically by Coolify."""
        return {}

    def status(self, service_name: str | None = None) -> dict[str, Any]:
        """Inspect Docker Engine, WireGuard backbone, and host architecture status."""
        docker_state = "not_installed"
        if shutil.which("docker"):
            res = subprocess.run(
                [
                    "docker",
                    "info",
                    "--format",
                    "{{.ServerVersion}} ({{.Architecture}})",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            docker_state = (
                res.stdout.strip()
                if res.returncode == 0
                else (res.stderr.strip() or "unreachable")
            )

        wg_state = "not_installed"
        if shutil.which("wg"):
            res = subprocess.run(
                ["wg", "show", "wg0", "latest-handshakes"],
                capture_output=True,
                text=True,
                check=False,
            )
            wg_state = "active" if res.returncode == 0 else "down"

        return {
            "role": self.role,
            "docker": docker_state,
            "wireguard": wg_state,
        }


class CondensorHostRunner(BaseNodeRunner):
    """Native macOS Apple Silicon host runner for the Mac Mini M4."""

    name = "condensor-mini-m4-host"
    role = "macos-host"
    hardware = "apple-mac-mini-m4"
    headless = False

    @property
    def ssh_user(self) -> str:
        """SSH user for the native macOS host."""
        from context import AppContext

        return AppContext().get_required_env("NODE_CONDENSOR_MINI_M4_HOST_SSH_USER")

    @property
    def ssh_port(self) -> int:
        """SSH port for the native macOS host."""
        from context import AppContext

        return int(
            AppContext().get_required_env("NODE_CONDENSOR_MINI_M4_HOST_SSH_PORT")
        )

    @property
    def ssh_bastion(self) -> str:
        """SSH bastion gateway for the native macOS host."""
        from context import AppContext

        return AppContext().get_required_env("NODE_CONDENSOR_MINI_M4_HOST_SSH_BASTION")

    @property
    def backbone_ip(self) -> str:
        """WireGuard backbone mesh IP for the native macOS host."""
        from context import AppContext

        return AppContext().backbone_condensor_host_ip

    @property
    def public_key(self) -> str:
        """WireGuard public key for the native macOS host."""
        from context import AppContext

        return AppContext().get_required_env("NODE_CONDENSOR_MINI_M4_HOST_PUBLIC_KEY")

    def setup_host(self) -> bool:
        """Idempotently configure always-on macOS power management for unattended compute."""
        if sys.platform != "darwin":
            return True

        from context import AppContext

        ctx = AppContext()
        sudo_prefix = [] if ctx.runtime.is_root else ["sudo"]

        if shutil.which("pmset"):
            subprocess.run(
                [
                    *sudo_prefix,
                    "pmset",
                    "-a",
                    "sleep",
                    "0",
                    "disksleep",
                    "0",
                    "displaysleep",
                    "10",
                    "autorestart",
                    "1",
                    "womp",
                    "1",
                    "powernap",
                    "0",
                ],
                check=False,
            )

        return True

    def get_services(self) -> list[BaseService]:
        """Native macOS host runs Apple Silicon workloads (MLX/Ollama/OrbStack) rather than Compose stacks."""
        return []

    def up(self, service_name: str | None = None) -> dict[str, bool]:
        """Ensure OrbStack VM is running on the macOS host."""
        if shutil.which("orb"):
            res = subprocess.run(["orb", "start", "condensor-mini-m4"], check=False)
            return {"orbstack-vm": res.returncode == 0}
        return {}

    def down(self, service_name: str | None = None) -> dict[str, bool]:
        """Stop the OrbStack VM on the macOS host."""
        if shutil.which("orb"):
            res = subprocess.run(["orb", "stop", "condensor-mini-m4"], check=False)
            return {"orbstack-vm": res.returncode == 0}
        return {}

    def restart(self, service_name: str | None = None) -> dict[str, bool]:
        """Restart the OrbStack VM on the macOS host."""
        if shutil.which("orb"):
            res = subprocess.run(["orb", "restart", "condensor-mini-m4"], check=False)
            return {"orbstack-vm": res.returncode == 0}
        return {}

    def destroy(self, service_name: str | None = None) -> dict[str, bool]:
        """No-op safety guard; never delete the OrbStack VM automatically."""
        return {}

    def status(self, service_name: str | None = None) -> dict[str, Any]:
        """Inspect OrbStack, WireGuard, and macOS power settings."""
        orb_state = "not_installed"
        if shutil.which("orb"):
            res = subprocess.run(
                ["orb", "status"], capture_output=True, text=True, check=False
            )
            orb_state = res.stdout.strip() if res.returncode == 0 else "stopped"

        wg_state = "not_installed"
        if shutil.which("wg"):
            res = subprocess.run(
                ["wg", "show"], capture_output=True, text=True, check=False
            )
            wg_state = (
                "active" if res.returncode == 0 and res.stdout.strip() else "down"
            )

        return {
            "role": self.role,
            "orbstack": orb_state,
            "wireguard": wg_state,
        }
