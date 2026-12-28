"""SSH ProxyJump and file synchronization transport module."""

from __future__ import annotations

import subprocess
from pathlib import Path

from context import AppContext
from models.topology import HomelabTopology
from nodes.registry import resolve_node_name


def build_ssh_command(
    target_name: str,
    topology: HomelabTopology,
    remote_command: str | None = None,
    identity_file: str | None = None,
) -> list[str]:
    """Build the argument list for an SSH connection with automatic ProxyJump."""
    cmd = [
        "ssh",
        "-o",
        "StrictHostKeyChecking=no",
        "-o",
        "ControlMaster=auto",
        "-o",
        "ControlPersist=10m",
        "-o",
        "ControlPath=~/.ssh/cm-%C",
    ]

    key_str = identity_file or AppContext().get_required_env("NODE_APERIO_SSH_KEY")
    key_path = Path(key_str).expanduser()
    if key_path.exists():
        cmd.extend(["-i", str(key_path)])

    canonical_target = resolve_node_name(target_name)
    if canonical_target in topology.gateways:
        gw = topology.gateways[canonical_target]
        target_host = f"{gw.ssh.user}@{gw.public_ip}"
        if gw.ssh.port != 22:
            cmd.extend(["-p", str(gw.ssh.port)])
        cmd.append(target_host)

    elif canonical_target in topology.nodes:
        node = topology.nodes[canonical_target]
        if node.ssh.bastion:
            bastion_gw = topology.gateways[node.ssh.bastion]
            bastion_spec = f"{bastion_gw.ssh.user}@{bastion_gw.public_ip}"
            if bastion_gw.ssh.port != 22:
                bastion_spec += f":{bastion_gw.ssh.port}"
            cmd.extend(["-J", bastion_spec])

        target_host = f"{node.ssh.user}@{node.backbone_ip}"
        if node.ssh.port != 22:
            cmd.extend(["-p", str(node.ssh.port)])
        cmd.append(target_host)
    else:
        raise ValueError(f"Unknown target host '{target_name}'.")

    if remote_command:
        cmd.append(remote_command)

    return cmd


def build_rsync_command(
    source_dir: Path | str,
    target_name: str,
    target_dest: str,
    topology: HomelabTopology,
    identity_file: str | None = None,
) -> list[str]:
    """Build rsync command line for syncing files through the bastion to target host."""
    source_dir = str(source_dir)
    if not source_dir.endswith("/"):
        source_dir += "/"

    key_str = identity_file or AppContext().get_required_env("NODE_APERIO_SSH_KEY")
    ssh_opts = [
        "ssh",
        "-o",
        "StrictHostKeyChecking=no",
        "-o",
        "ControlMaster=auto",
        "-o",
        "ControlPersist=10m",
        "-o",
        "ControlPath=~/.ssh/cm-%C",
    ]
    key_path = Path(key_str).expanduser()
    if key_path.exists():
        cmd_i = ["-i", str(key_path)]
        ssh_opts.extend(cmd_i)

    canonical_target = resolve_node_name(target_name)
    if canonical_target in topology.nodes:
        node = topology.nodes[canonical_target]
        if node.ssh.bastion:
            bastion_gw = topology.gateways[node.ssh.bastion]
            ssh_opts.extend(["-J", f"{bastion_gw.ssh.user}@{bastion_gw.public_ip}"])
        dest_spec = f"{node.ssh.user}@{node.backbone_ip}:{target_dest}"
    elif canonical_target in topology.gateways:
        gw = topology.gateways[canonical_target]
        dest_spec = f"{gw.ssh.user}@{gw.public_ip}:{target_dest}"
    else:
        raise ValueError(f"Unknown target host '{target_name}'.")

    rsync_cmd = [
        "rsync",
        "-avz",
        "--delete",
        "--exclude=.git",
        "--exclude=.agents/temp",
        "--exclude=.venv",
        "--exclude=__pycache__",
        "--exclude=.pytest_cache",
        "--exclude=.ruff_cache",
        "--exclude=letsencrypt",
        "--exclude=traefik-logs",
        "--exclude=*.log",
        "-e",
        " ".join(ssh_opts),
        source_dir,
        dest_spec,
    ]
    return rsync_cmd


def run_ssh_command(
    target_name: str,
    topology: HomelabTopology,
    remote_command: str,
    timeout: float = 30.0,
) -> subprocess.CompletedProcess[str]:
    """Execute a command on the remote host via SSH and return output."""
    cmd = build_ssh_command(target_name, topology, remote_command)
    return subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
