"""Unit tests for air-gap quarantine enforcement and AST import boundary linter."""

import os
from pathlib import Path
import socket
import pytest
from dharanex.core.airgap import AirGapViolationError, verify_import_boundaries
from tests.fixtures.airgap import enforce_air_gap  # noqa: F401


def test_airgap_fixture_blocks_socket_connect(enforce_air_gap):  # noqa: F811
    """Any attempt to call socket.socket.connect raises AirGapViolationError per D-09."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        with pytest.raises(AirGapViolationError, match="socket.connect"):
            s.connect(("93.184.216.34", 80))
    finally:
        s.close()

    with pytest.raises(AirGapViolationError, match="socket.create_connection"):
        socket.create_connection(("example.com", 443))


def test_airgap_fixture_blocks_dns_lookup(enforce_air_gap):  # noqa: F811
    """Calling socket.getaddrinfo or socket.gethostbyname raises AirGapViolationError per D-09."""
    with pytest.raises(AirGapViolationError, match="getaddrinfo"):
        socket.getaddrinfo("sci.gov.in", 443)

    with pytest.raises(AirGapViolationError, match="gethostbyname"):
        socket.gethostbyname("indiacode.nic.in")


def test_airgap_fixture_sets_offline_env_vars(enforce_air_gap):  # noqa: F811
    """Verifies HF_HUB_OFFLINE=1, TRANSFORMERS_OFFLINE=1, and DO_NOT_TRACK=1 are set."""
    assert os.environ.get("HF_HUB_OFFLINE") == "1"
    assert os.environ.get("TRANSFORMERS_OFFLINE") == "1"
    assert os.environ.get("DO_NOT_TRACK") == "1"


def test_import_boundary_linter():
    """Scans AST of all non-collector modules in src/dharanex/ and asserts zero prohibited imports per D-08."""
    package_root = Path(__file__).resolve().parents[2] / "src" / "dharanex"
    violations = verify_import_boundaries(package_root)
    assert violations == [], f"Air-gap import boundary violations found: {violations}"
