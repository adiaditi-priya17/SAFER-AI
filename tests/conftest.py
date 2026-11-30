"""
Shared pytest fixtures for the SAFER-AI simulation test suite.
"""

from __future__ import annotations

from typing import Any
import pytest

from safer_ai.audit_log import AuditLog
from safer_ai.layer1_input import TransactionRequest, validate_iso20022
from safer_ai.utils import load_config


@pytest.fixture
def base_tx() -> TransactionRequest:
    """A valid, clean transaction for baseline tests."""
    return validate_iso20022({
        "sender_id": "TEST_SENDER_001",
        "receiver_id": "TEST_RECEIVER_001",
        "sender_jurisdiction": "US",
        "receiver_jurisdiction": "GB",
        "amount": 1000.0,
        "currency": "USD",
        "t_max": 3600.0,
        "c_max": 50.0,
        "originator_name": "Alice Test",
        "originator_address": "123 Test St, NY",
        "beneficiary_name": "Bob Test",
        "beneficiary_address": "456 Test Rd, London",
        "purpose": "remittance",
    })


@pytest.fixture
def sanctioned_tx() -> TransactionRequest:
    """Transaction with a sanctioned sender name and identifier."""
    return validate_iso20022({
        "sender_id": "Acme Darknet Corp",
        "receiver_id": "TEST_RECEIVER_001",
        "sender_jurisdiction": "US",
        "receiver_jurisdiction": "GB",
        "amount": 1000.0,
        "currency": "USD",
        "t_max": 3600.0,
        "c_max": 50.0,
        "originator_name": "Acme Darknet Corp",
        "originator_address": "123 Test St, NY",
        "beneficiary_name": "Bob Test",
        "beneficiary_address": "456 Test Rd, London",
        "purpose": "remittance",
    })


@pytest.fixture
def structuring_tx() -> TransactionRequest:
    """Transaction in structuring amount range (just below CTR threshold)."""
    return validate_iso20022({
        "sender_id": "TEST_SENDER_001",
        "receiver_id": "TEST_RECEIVER_001",
        "sender_jurisdiction": "US",
        "receiver_jurisdiction": "GB",
        "amount": 9500.0,
        "currency": "USD",
        "t_max": 3600.0,
        "c_max": 50.0,
        "originator_name": "Alice Test",
        "originator_address": "123 Test St, NY",
        "beneficiary_name": "Bob Test",
        "beneficiary_address": "456 Test Rd, London",
        "purpose": "remittance",
    })


@pytest.fixture
def config() -> dict[str, Any]:
    """Load all standard YAML config files into a single dictionary."""
    return {
        "chains": load_config("config/chains.yaml"),
        "corridors": load_config("config/corridors.yaml"),
        "fees": load_config("config/fees.yaml"),
        "thresholds": load_config("config/thresholds.yaml"),
        "ml": load_config("config/ml.yaml"),
    }


@pytest.fixture
def tmp_audit_log(tmp_path) -> AuditLog:
    """Create a temporary AuditLog backed by an isolated jsonl file in tmp_path."""
    return AuditLog(str(tmp_path / "test_audit.jsonl"))


@pytest.fixture
def default_weights() -> tuple[float, float, float]:
    """Uniform routing weights (1/3, 1/3, 1/3)."""
    return (1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0)


@pytest.fixture
def default_thresholds() -> dict[str, float]:
    """Standard auto-approve and reject thresholds."""
    return {"tau_a": 0.30, "tau_r": 0.70}


@pytest.fixture
def default_flags() -> dict[str, bool]:
    """Default feature flags for optimization and risk assessment."""
    return {
        "disable_fallback": False,
        "disable_risk_gate": False,
        "disable_fraud": False,
    }
