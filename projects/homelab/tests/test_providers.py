"""Unit tests for WireGuard, Consul, and SSH providers."""

from models.topology import HomelabTopology
from providers.consul import ConsulClient
from providers.ssh import build_ssh_command
from providers.wireguard import (
    generate_gateway_wg_conf,
    generate_node_connect_script,
    generate_node_wg_conf,
)


def test_wireguard_conf_generation():
    """Ensure WireGuard configuration strings are cleanly formatted."""
    topo = HomelabTopology.load()

    node_conf = generate_node_wg_conf(
        "macerator", topo.nodes["macerator"], topo.gateways["aperio"], topo
    )
    assert "Address = 10.10.0.2/24" in node_conf
    assert "Endpoint = 143.47.250.74:51820" in node_conf

    gw_conf = generate_gateway_wg_conf("aperio", topo.gateways["aperio"], topo)
    assert "Address = 10.10.0.1/24" in gw_conf
    assert "AllowedIPs = 10.10.0.2/32" in gw_conf
    assert "AllowedIPs = 10.10.0.3/32" in gw_conf
    assert "AllowedIPs = 10.10.0.4/32" in gw_conf
    assert "iptables -I FORWARD 1 -i wg0 -o wg0 -j ACCEPT" in gw_conf


def test_node_connect_script_generation():
    """Ensure the generated connect script is valid bash and includes keys."""
    topo = HomelabTopology.load()

    script = generate_node_connect_script("macerator", topo)
    assert "#!/bin/bash" in script
    assert "10.10.0.2" in script
    assert "143.47.250.74" in script
    assert "systemctl restart wg-quick@wg0" in script

    macos_script = generate_node_connect_script("condensor-host", topo)
    assert "#!/bin/bash" in macos_script
    assert "10.10.0.4" in macos_script
    assert "LaunchDaemons/cc.vlmd.homelab.wireguard.plist" in macos_script


def test_consul_service_payload_builder():
    """Ensure Consul payload includes correct tags, address, port, and healthcheck."""
    topo = HomelabTopology.load()

    client = ConsulClient()
    svc = topo.services["home-assistant"]
    node = topo.nodes["macerator"]

    payload = client.build_service_payload("home-assistant", svc, "macerator", node)
    assert payload["ID"] == "home-assistant-macerator"
    assert payload["Address"] == "10.10.0.2"
    assert payload["Port"] == 8123
    assert "exposure=public" in payload["Tags"]
    assert "Check" in payload
    assert "10.10.0.2:8123/manifest.json" in payload["Check"]["HTTP"]


def test_ssh_command_builder_proxyjump():
    """Ensure SSH builder configures ProxyJump through Aperio for Macerator and Condensor."""
    topo = HomelabTopology.load()

    cmd = build_ssh_command("macerator", topo)
    assert "ssh" in cmd
    assert "-J" in cmd
    assert "ubuntu@143.47.250.74" in cmd
    assert "admin@10.10.0.2" in cmd

    condensor_cmd = build_ssh_command("condensor", topo)
    assert "-J" in condensor_cmd
    assert "ubuntu@10.10.0.3" in condensor_cmd

    host_cmd = build_ssh_command("condensor-host", topo)
    assert "-J" in host_cmd
    assert "10.10.0.4" in " ".join(host_cmd)
