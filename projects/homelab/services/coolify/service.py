"""Coolify developer PaaS orchestration bridge (self-updating via /data/coolify/source)."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any

from services.compose_base import ComposeService

COOLIFY_SOURCE_DIR = Path("/data/coolify/source")


class CoolifyService(ComposeService):
    """Non-clobbering adapter for Coolify's official self-updating stack in /data/coolify/source.

    Coolify manages its own image versions and Auto Updates via `/data/coolify/source/upgrade.sh`.
    This adapter keeps `/opt/homelab/coolify/{db,redis}` wired via `docker-compose.custom.yml`,
    never overwrites a running auto-updated instance during `homelab host up`, and maintains
    Consul + Aperio Traefik registration for `coolify.vlmd.cc` (UI, `/app`, and `/terminal/ws`).
    """

    name = "coolify"
    consul_name = "coolify"
    role = "developer-paas"
    upstream_port = 8000
    exposure = "public"
    subdomain = "coolify"
    health_path = "/"

    @property
    def custom_override_src(self) -> Path:
        """Version-controlled docker-compose.custom.yml shipped in this repo."""
        return self.service_dir / "docker-compose.custom.yml"

    def _build_source_compose_cmd(self, *subcommand: str) -> list[str]:
        """Build docker compose command targeting Coolify's official /data/coolify/source stack."""
        from providers.docker import needs_sudo_for_docker

        cmd: list[str] = []
        if needs_sudo_for_docker():
            cmd.append("sudo")
        cmd.extend(["docker", "compose"])

        env_file = COOLIFY_SOURCE_DIR / ".env"
        if env_file.exists():
            cmd.extend(["--env-file", str(env_file)])

        for filename in (
            "docker-compose.yml",
            "docker-compose.prod.yml",
            "docker-compose.custom.yml",
        ):
            path = COOLIFY_SOURCE_DIR / filename
            if path.exists():
                cmd.extend(["-f", str(path)])

        cmd.extend(subcommand)
        return cmd

    def _is_coolify_running(self) -> bool:
        """Return True if the `coolify` container is currently running."""
        from providers.docker import needs_sudo_for_docker

        cmd = ["sudo", "docker"] if needs_sudo_for_docker() else ["docker"]
        cmd.extend(["inspect", "-f", "{{.State.Running}}", "coolify"])
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        return res.returncode == 0 and res.stdout.strip().lower() == "true"

    def pre_up(self) -> None:
        """Ensure persistent storage roots exist and sync docker-compose.custom.yml if present."""
        self.ensure_dir("/opt/homelab/coolify/db", uid=70, gid=70)
        self.ensure_dir("/opt/homelab/coolify/redis", uid=999, gid=999)
        self.ensure_dir("/opt/homelab/coolify/backups", uid=9999, gid=0)

        if COOLIFY_SOURCE_DIR.exists() and self.custom_override_src.exists():
            dest = COOLIFY_SOURCE_DIR / "docker-compose.custom.yml"
            try:
                shutil.copy2(self.custom_override_src, dest)
            except PermissionError:
                subprocess.run(
                    ["sudo", "cp", str(self.custom_override_src), str(dest)],
                    check=False,
                )

    def up(self) -> bool:
        """Start Coolify from /data/coolify/source only if not already running; always sync Consul."""
        self.pre_up()

        if self._is_coolify_running():
            self.post_up()
            return True

        if not (COOLIFY_SOURCE_DIR / "docker-compose.yml").exists():
            return False

        cmd = self._build_source_compose_cmd("up", "-d")
        res = subprocess.run(cmd, check=False)
        if res.returncode == 0:
            self.post_up()
            return True
        return False

    def down(self) -> bool:
        """Stop Coolify containers managed under /data/coolify/source."""
        if not (COOLIFY_SOURCE_DIR / "docker-compose.yml").exists():
            return True
        cmd = self._build_source_compose_cmd("down")
        res = subprocess.run(cmd, check=False)
        if res.returncode == 0:
            self.post_down()
            return True
        return False

    def restart(self) -> bool:
        """Restart Coolify containers managed under /data/coolify/source."""
        if not (COOLIFY_SOURCE_DIR / "docker-compose.yml").exists():
            return False
        cmd = self._build_source_compose_cmd("restart")
        res = subprocess.run(cmd, check=False)
        if res.returncode == 0:
            self.post_up()
            return True
        return False

    def destroy(self) -> bool:
        """Stop Coolify containers (preserves /opt/homelab/coolify/{db,redis} and /data/coolify)."""
        return self.down()

    def status(self) -> dict[str, Any]:
        """Inspect container status for the /data/coolify/source stack."""
        if not (COOLIFY_SOURCE_DIR / "docker-compose.yml").exists():
            return {"status": "source_not_initialized"}
        cmd = self._build_source_compose_cmd("ps", "--format", "{{.Name}}: {{.Status}}")
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if res.returncode != 0:
            return {"status": "error", "stderr": res.stderr.strip()}
        lines = [line.strip() for line in res.stdout.splitlines() if line.strip()]
        if not lines:
            return {"status": "stopped"}
        statuses: dict[str, str] = {}
        for line in lines:
            if ":" in line:
                k, v = line.split(":", 1)
                statuses[k.strip()] = v.strip()
        return statuses

    def get_traefik_tags(self, domain: str) -> list[str]:
        """Generate Traefik tags for Coolify UI, Soketi/Reverb real-time, and terminal WebSockets."""
        tags = super().get_traefik_tags(domain)
        if not tags or not self.subdomain:
            return tags

        svc_name = self.registered_name
        subdomain = self.subdomain

        # Explicitly link base router to base service
        tags.append(f"traefik.http.routers.{svc_name}.service={svc_name}")

        # Real-time WebSockets (/app -> Reverb/Soketi on port 6001)
        tags.extend(
            [
                f"traefik.http.routers.{svc_name}-realtime.rule=Host(`{subdomain}.{domain}`) && PathPrefix(`/app`)",
                f"traefik.http.routers.{svc_name}-realtime.entrypoints=websecure",
                f"traefik.http.routers.{svc_name}-realtime.tls.certresolver=myresolver",
                f"traefik.http.routers.{svc_name}-realtime.priority=100",
                f"traefik.http.routers.{svc_name}-realtime.service={svc_name}-realtime",
                f"traefik.http.services.{svc_name}-realtime.loadbalancer.server.port=6001",
            ]
        )

        # Web Terminal WebSockets (/terminal/ws -> Terminal server on port 6002)
        tags.extend(
            [
                f"traefik.http.routers.{svc_name}-terminal.rule=Host(`{subdomain}.{domain}`) && PathPrefix(`/terminal/ws`)",
                f"traefik.http.routers.{svc_name}-terminal.entrypoints=websecure",
                f"traefik.http.routers.{svc_name}-terminal.tls.certresolver=myresolver",
                f"traefik.http.routers.{svc_name}-terminal.priority=100",
                f"traefik.http.routers.{svc_name}-terminal.service={svc_name}-terminal",
                f"traefik.http.services.{svc_name}-terminal.loadbalancer.server.port=6002",
            ]
        )
        return tags
