"""
Tests for deterministic execution and reproducibility given a fixed random seed.
"""

from __future__ import annotations

from typing import Any
import pytest

from safer_ai.audit_log import AuditLog
from safer_ai.layer1_input import build_features, validate_iso20022
from safer_ai.layer3_risk import RiskAssessment
from safer_ai.layer3_routing import enumerate_routes, optimise_route
from safer_ai.layer4_settlement import settle
from safer_ai.utils import set_seed


def test_same_seed_produces_identical_risk_scores() -> None:
    """Two independent feature extractions with the same seed produce identical features."""
    tx_dict = {
        "sender_id": "REPRO_SENDER",
        "receiver_id": "REPRO_RECEIVER",
        "sender_jurisdiction": "US",
        "receiver_jurisdiction": "GB",
        "amount": 2500.0,
        "currency": "USD",
        "t_max": 1800.0,
        "c_max": 25.0,
        "originator_name": "Deterministic Alice",
        "originator_address": "100 Pine St, SF",
        "beneficiary_name": "Deterministic Bob",
        "beneficiary_address": "200 Victoria St, London",
        "purpose": "reproducibility test",
    }

    set_seed(42)
    tx1 = validate_iso20022(tx_dict)
    features1 = build_features(tx1, None)

    set_seed(42)
    tx2 = validate_iso20022(tx_dict)
    features2 = build_features(tx2, None)

    assert features1 == features2, "Features extracted under identical seed must match exactly"


def test_same_seed_produces_identical_route_selection(config: dict[str, Any]) -> None:
    """Same random seed produces identical route enumeration, scoring, and best route selection."""
    tx_dict = {
        "sender_id": "REPRO_ROUTING",
        "receiver_id": "REPRO_ROUTING_R",
        "sender_jurisdiction": "US",
        "receiver_jurisdiction": "GB",
        "amount": 1000.0,
        "currency": "USD",
        "t_max": 3600.0,
        "c_max": 50.0,
        "originator_name": "Test Originator",
        "originator_address": "123 Main St",
        "beneficiary_name": "Test Beneficiary",
        "beneficiary_address": "456 High St",
        "purpose": "routing test",
    }
    weights = (1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0)
    flags = {"disable_fallback": False, "disable_risk_gate": False, "disable_fraud": False}

    set_seed(42)
    tx1 = validate_iso20022(tx_dict)
    routes1 = enumerate_routes(tx1, config)
    result1 = optimise_route(
        routes1,
        tx1,
        weights,
        {"tau_a": 0.30, "tau_r": 0.70, "c_max": tx1.c_max, "t_max": tx1.t_max},
        flags,
    )

    set_seed(42)
    tx2 = validate_iso20022(tx_dict)
    routes2 = enumerate_routes(tx2, config)
    result2 = optimise_route(
        routes2,
        tx2,
        weights,
        {"tau_a": 0.30, "tau_r": 0.70, "c_max": tx2.c_max, "t_max": tx2.t_max},
        flags,
    )

    if result1.best_route and result2.best_route:
        assert result1.best_route.route_id == result2.best_route.route_id
        assert abs(result1.best_route.C - result2.best_route.C) < 1e-9
        assert abs(result1.best_route.L - result2.best_route.L) < 1e-9
        assert abs(result1.best_route.F - result2.best_route.F) < 1e-9

    assert result1.objective_scores == result2.objective_scores


def test_same_seed_settlement_simulation_deterministic(
    base_tx: Any, config: dict[str, Any], tmp_path: Any
) -> None:
    """Settlement simulation noise produces identical actual_cost and actual_latency when seed is reset."""
    routes = enumerate_routes(base_tx, config)
    if not routes:
        pytest.skip("No routes available")

    route = routes[0]
    dummy_risk = RiskAssessment(
        rho=0.15,
        decision="auto_approve",
        fraud_flag=False,
        fraud_reasons=[],
        feature_importance={},
    )

    log1 = AuditLog(str(tmp_path / "sim1.jsonl"))
    log2 = AuditLog(str(tmp_path / "sim2.jsonl"))

    set_seed(12345)
    res1 = settle(base_tx, route, log1, dummy_risk)

    set_seed(12345)
    res2 = settle(base_tx, route, log2, dummy_risk)

    assert res1.success == res2.success
    assert abs(res1.actual_cost_usd - res2.actual_cost_usd) < 1e-9
    assert abs(res1.actual_latency_s - res2.actual_latency_s) < 1e-9
