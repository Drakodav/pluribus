"""Abstract Base Class for Homelab node runners."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import TYPE_CHECKING, Any

from services.base import BaseService

if TYPE_CHECKING:
    from providers.display import DisplayStatus


class BaseNodeRunner(ABC):
    """Abstract orchestrator for node provisioning, host setup, and service dispatch."""

    name: str
    role: str
    hardware: str | None = None
    headless: bool = False
    provider: str | None = None
    public_ip: str | None = None
    backbone_ip: str = "10.10.0.1"
    public_key: str = ""
    ssh_user: str = "admin"
    ssh_port: int = 22
    ssh_bastion: str | None = None

    def __init__(self, node_dir: Path, project_root: Path | None = None) -> None:
        self.node_dir = node_dir
        self.project_root = project_root or node_dir.parent.parent

    @abstractmethod
    def setup_host(self) -> bool:
        """Configure host-level prerequisites, directories, and firewall."""
        ...

    @abstractmethod
    def get_services(self) -> list[BaseService]:
        """Return ordered list of services assigned to this node."""
        ...

    def build(self, service_name: str | None = None) -> dict[str, bool]:
        """Build custom service images for assigned services. Default is no-op."""
        return {}

    @abstractmethod
    def up(self, service_name: str | None = None) -> dict[str, bool]:
        """Idempotently prepare host and start assigned services in dependency order."""
        ...

    @abstractmethod
    def down(self, service_name: str | None = None) -> dict[str, bool]:
        """Gracefully stop assigned services."""
        ...

    @abstractmethod
    def restart(self, service_name: str | None = None) -> dict[str, bool]:
        """Restart assigned services."""
        ...

    @abstractmethod
    def destroy(self, service_name: str | None = None) -> dict[str, bool]:
        """Tear down services and purge ephemeral resources."""
        ...

    @abstractmethod
    def status(self, service_name: str | None = None) -> dict[str, Any]:
        """Query runtime status of node host prerequisites and assigned services."""
        ...

    def disable_gui(self) -> DisplayStatus:
        """Switch this node into headless mode (override on nodes with local displays)."""
        raise NotImplementedError(
            f"GUI/display management is not supported on node '{self.name}'."
        )

    def enable_gui(self) -> DisplayStatus:
        """Restore graphical desktop mode (override on nodes with local displays)."""
        raise NotImplementedError(
            f"GUI/display management is not supported on node '{self.name}'."
        )

    def gui_status(self) -> DisplayStatus:
        """Inspect GUI/headless display configuration (override on nodes with local displays)."""
        raise NotImplementedError(
            f"GUI/display management is not supported on node '{self.name}'."
        )
