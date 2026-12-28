"""Unit tests for declarative Homelab models and schema validation."""

import pytest
from pydantic import ValidationError

from models.topology import HomelabTopology


def test_load_production_topology():
    """Verify that HomelabTopology builds cleanly from Python code and passes all checks."""
    topo = HomelabTopology.build()

    assert topo.domain == "vlmd.cc"
    assert "aperio" in topo.gateways
    assert "macerator" in topo.nodes
    assert len(topo.services) >= 8

    aperio = topo.gateways["aperio"]
    assert str(aperio.backbone_ip) == "10.10.0.1"
    assert str(aperio.public_ip) == "143.47.250.74"

    macerator = topo.nodes["macerator"]
    assert str(macerator.backbone_ip) == "10.10.0.2"
    assert macerator.headless is True
    assert macerator.ssh.user == "admin"
    assert macerator.ssh.bastion == "aperio"

    condensor = topo.nodes["condensor-mini-m4"]
    assert str(condensor.backbone_ip) == "10.10.0.3"
    assert condensor.role == "compute-worker"
    assert condensor.headless is True
    assert condensor.ssh.bastion == "aperio"

    condensor_host = topo.nodes["condensor-mini-m4-host"]
    assert str(condensor_host.backbone_ip) == "10.10.0.4"
    assert condensor_host.role == "macos-host"
    assert condensor_host.ssh.bastion == "aperio"


def test_topology_export_yaml_and_dict():
    """Verify that HomelabTopology can be exported to valid YAML and dict representations."""
    topo = HomelabTopology.build()
    yaml_str = topo.to_yaml()
    assert "vlmd.cc" in yaml_str
    assert "macerator" in yaml_str
    assert "aperio" in yaml_str

    d = topo.to_dict()
    assert d["domain"] == "vlmd.cc"
    assert "gateways" in d
    assert "nodes" in d
    assert "services" in d


def test_invalid_wireguard_key_length():
    """Ensure that invalid key length triggers a ValidationError."""
    raw = {
        "domain": "example.com",
        "gateways": {
            "gw": {
                "public_ip": "1.2.3.4",
                "backbone_ip": "10.10.0.1",
                "public_key": "tooshort=",
            }
        },
    }
    with pytest.raises(ValidationError) as exc:
        HomelabTopology.model_validate(raw)
    assert "WireGuard public key must be exactly 44 characters" in str(exc.value)


def test_backbone_ip_collision():
    """Ensure that two nodes sharing the same backbone IP fails validation."""
    raw = {
        "domain": "example.com",
        "gateways": {
            "gw": {
                "public_ip": "1.2.3.4",
                "backbone_ip": "10.10.0.1",
                "public_key": "pYy7pFu8OG4R3OLgKkw58RmhXxlsQwLER1OEtX2JRTQ=",
            }
        },
        "nodes": {
            "node1": {
                "backbone_ip": "10.10.0.1",  # Collision!
                "public_key": "9sDaXK7HWMJCDvdwOfskPuutpS7oQXjkvoB+EJ2BnXt=",
            }
        },
    }
    with pytest.raises(ValidationError) as exc:
        HomelabTopology.model_validate(raw)
    assert "Backbone IP collision" in str(exc.value)


def test_undeclared_service_reference():
    """Ensure that assigning an undeclared service to a node raises validation error."""
    raw = {
        "domain": "example.com",
        "gateways": {
            "gw": {
                "public_ip": "1.2.3.4",
                "backbone_ip": "10.10.0.1",
                "public_key": "pYy7pFu8OG4R3OLgKkw58RmhXxlsQwLER1OEtX2JRTQ=",
            }
        },
        "nodes": {
            "node1": {
                "backbone_ip": "10.10.0.2",
                "public_key": "9sDaXK7HWMJCDvdwOfskPuutpS7oQXjkvoB+EJ2BnXt=",
                "services": ["non_existent_service"],
            }
        },
    }
    with pytest.raises(ValidationError) as exc:
        HomelabTopology.model_validate(raw)
    assert "references undeclared service" in str(exc.value)
