"""Registry for locating and instantiating Homelab node runners."""

from __future__ import annotations

import importlib
from pathlib import Path

from nodes.aperio.node import AperioNode
from nodes.base import BaseNodeRunner
from nodes.macerator.runner import MaceratorRunner


def _load_condensor_module() -> object:
    return importlib.import_module("nodes.condensor-mini-m4.runner")


_condensor_mod = _load_condensor_module()
CondensorRunner: type[BaseNodeRunner] = getattr(_condensor_mod, "CondensorRunner")
CondensorHostRunner: type[BaseNodeRunner] = getattr(
    _condensor_mod, "CondensorHostRunner"
)

NODE_RUNNERS: dict[str, type[BaseNodeRunner]] = {
    "aperio": AperioNode,
    "macerator": MaceratorRunner,
    "condensor-mini-m4": CondensorRunner,
    "condensor-mini-m4-host": CondensorHostRunner,
}

NODE_ALIASES: dict[str, str] = {
    "condensor": "condensor-mini-m4",
    "mini": "condensor-mini-m4",
    "condensor-host": "condensor-mini-m4-host",
    "mini-host": "condensor-mini-m4-host",
}


def resolve_node_name(name: str) -> str:
    """Resolve a node alias to its canonical registered name."""
    return NODE_ALIASES.get(name, name)


def _node_dir_name(canonical_name: str) -> str:
    """Map canonical node name to its folder under nodes/."""
    if canonical_name == "condensor-mini-m4-host":
        return "condensor-mini-m4"
    return canonical_name


def get_default_project_root() -> Path:
    """Return the root path of the projects/homelab directory."""
    return Path(__file__).resolve().parent.parent


def get_node_runner(name: str, project_root: Path | None = None) -> BaseNodeRunner:
    """Instantiate and return a node runner by node name or alias."""
    root = project_root or get_default_project_root()
    canonical_name = resolve_node_name(name)
    runner_cls = NODE_RUNNERS.get(canonical_name)
    if not runner_cls:
        valid_nodes = ", ".join(sorted(NODE_RUNNERS.keys()))
        raise ValueError(
            f"No runner implemented for node '{name}'. Available node runners: {valid_nodes}"
        )

    node_dir = root / "nodes" / _node_dir_name(canonical_name)
    return runner_cls(node_dir=node_dir, project_root=root)


def get_all_nodes(project_root: Path | None = None) -> dict[str, BaseNodeRunner]:
    """Instantiate and return all registered node runners keyed by node name."""
    root = project_root or get_default_project_root()
    return {
        name: cls(node_dir=root / "nodes" / _node_dir_name(name), project_root=root)
        for name, cls in NODE_RUNNERS.items()
    }
