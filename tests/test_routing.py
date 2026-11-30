"""
Tests for Layer 3 route enumeration, optimization, fallback policies, and failure rate formulas.
"""

from __future__ import annotations

import copy
from typing import Any
import pandas as pd
import pytest

from safer_ai.audit_log import AuditLog
from safer_ai.layer1_input import TransactionRequest, validate_iso20022
from safer_ai.layer3_routing import (
    Route,
    RouteOptResult,
    compute_F,
    enumerate_routes,
    optimise_route,
)


def test_empty_route_set_goes_to_exception_handling(
    tmp_audit_log: AuditLog, default_flags: dict[str, bool], config: dict[str, Any]
) -> None:
    """When R(x) is empty, exception handling path is triggered and best_route is None."""
    # Create an isolated corridor configuration where on_ramp and off_ramp are empty
    isolated_config = copy.deepcopy(config)
    isolated_config["corridors"]["corridors"]["KP"] = {
        "IR": {"on_ramp": [], "off_ramp": [], "risk_score": 1.00}
    }

    tx = validate_iso20022({
        "sender_id": "TEST_SENDER_KP",
        "receiver_id": "TEST_RECEIVER_KP",
        "sender_jurisdiction": "KP",
        "receiver_jurisdiction": "IR",
        "amount": 100.0,
        "currency": "USD",
        "t_max": 3600.0,
        "c_max": 50.0,
        "originator_name": "Test Sender",
        "originator_address": "Pyongyang St",
        "beneficiary_name": "Test Receiver",
        "beneficiary_address": "Tehran Rd",
        "purpose": "test",
    })

    routes = enumerate_routes(tx, isolated_config)
    assert len(routes) == 0, f"Expected 0 routes for closed corridor, got {len(routes)}"

    result = optimise_route(
        routes,
        tx,
        (1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0),
        {"tau_a": 0.30, "tau_r": 0.70, "c_max": tx.c_max, "t_max": tx.t_max},
        default_flags,
    )
    assert result.best_route is None, "Empty route set cannot have a best route"
    assert result.exception_msg is not None, "Exception message must explain empty route set"
    assert len(result.all_routes) == 0


def test_fallback_route_selected_when_no_feasible(
    config: dict[str, Any], default_flags: dict[str, bool]
) -> None:
    """When no route meets constraints, fallback picks the best available route."""
    tx = validate_iso20022({
        "sender_id": "TX_TIGHT",
        "receiver_id": "TX_TIGHT_R",
        "sender_jurisdiction": "US",
        "receiver_jurisdiction": "GB",
        "amount": 1000.0,
        "currency": "USD",
        "t_max": 1.0,    # 1 second - impossible for on-chain confirmation
        "c_max": 0.001,  # $0.001 - impossible for gas + on/off ramp fees
        "originator_name": "Alice Strict",
        "originator_address": "123 Wall St, NY",
        "beneficiary_name": "Bob Strict",
        "beneficiary_address": "456 City Rd, London",
        "purpose": "test",
    })

    routes = enumerate_routes(tx, config)
    if not routes:
        pytest.skip("No routes enumerated for US -> GB")

    flags_with_fallback = {**default_flags, "disable_fallback": False}
    result = optimise_route(
        routes,
        tx,
        (1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0),
        {"tau_a": 0.30, "tau_r": 0.70, "c_max": tx.c_max, "t_max": tx.t_max},
        flags_with_fallback,
    )

    assert result.best_route is not None, "Fallback should select the least-penalized route"
    assert "fallback" in (result.exception_msg or "").lower(), (
        f"Expected fallback mention in exception_msg, got '{result.exception_msg}'"
    )
    # Ensure rejection reasons were documented for the selected route
    assert result.best_route.route_id in result.rejection_reasons


def test_fallback_disabled_returns_none_when_no_feasible(config: dict[str, Any]) -> None:
    """With disable_fallback=True and no feasible routes, best_route must be None."""
    tx = validate_iso20022({
        "sender_id": "TX_TIGHT_NOFALLBACK",
        "receiver_id": "TX_TIGHT_R2",
        "sender_jurisdiction": "US",
        "receiver_jurisdiction": "GB",
        "amount": 1000.0,
        "currency": "USD",
        "t_max": 1.0,
        "c_max": 0.001,
        "originator_name": "Alice Strict",
        "originator_address": "123 Wall St, NY",
        "beneficiary_name": "Bob Strict",
        "beneficiary_address": "456 City Rd, London",
        "purpose": "test",
    })

    flags_no_fallback = {
        "disable_fallback": True,
        "disable_risk_gate": False,
        "disable_fraud": False,
    }
    routes = enumerate_routes(tx, config)
    if not routes:
        pytest.skip("No routes enumerated")

    result = optimise_route(
        routes,
        tx,
        (1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0),
        {"tau_a": 0.30, "tau_r": 0.70, "c_max": tx.c_max, "t_max": tx.t_max},
        flags_no_fallback,
    )

    all_infeasible = all(r.C > tx.c_max or r.L > tx.t_max for r in routes)
    if all_infeasible:
        assert result.best_route is None, (
            "With fallback disabled, best_route must be None when all routes are infeasible"
        )
        assert "disabled" in (result.exception_msg or "").lower()


def test_failure_rate_formula(config: dict[str, Any]) -> None:
    """F(r) = 1 - prod(1 - F_i) for multi-hop routes. Multi-hop has higher failure than single hop."""
    chains_cfg = config["chains"]
    eth_failure = float(chains_cfg["chains"]["ethereum_l1"]["failure_rate"])  # 0.005
    arb_failure = float(chains_cfg["chains"]["arbitrum"]["failure_rate"])      # 0.003
    bridge_failure = float(chains_cfg["bridges"]["ethereum_arbitrum"]["failure_rate"])  # 0.010

    dummy_trace = pd.DataFrame({"gas_fee_usd": [3.5], "confirmation_latency_s": [30.0]})

    # Single-hop failure rate
    f_single = compute_F("ethereum_l1", None, dummy_trace, chains_cfg)
    assert abs(f_single - eth_failure) < 1e-4, (
        f"Single hop failure {f_single} should match chain config {eth_failure}"
    )

    # Multi-hop failure rate through bridge: hops are ethereum_l1 -> bridge -> arbitrum
    f_bridged = compute_F("arbitrum", "ethereum_arbitrum", dummy_trace, chains_cfg)
    expected_two_hop = 1.0 - (1.0 - eth_failure) * (1.0 - arb_failure) * (1.0 - bridge_failure)

    assert abs(f_bridged - expected_two_hop) < 1e-4, (
        f"Bridged route failure {f_bridged} should match calculated {expected_two_hop}"
    )
    assert f_bridged > f_single, "Two hops + bridge must strictly exceed single hop failure rate"
    assert f_bridged > arb_failure, "Bridged failure must exceed destination chain failure rate"


def test_enumerate_routes_includes_direct_and_bridged(
    base_tx: TransactionRequest, config: dict[str, Any]
) -> None:
    """Standard US -> GB corridor should enumerate both direct routes and bridged routes."""
    routes = enumerate_routes(base_tx, config)
    assert len(routes) > 0, "Routes must be enumerated for US -> GB"

    direct_routes = [r for r in routes if r.bridge is None]
    bridged_routes = [r for r in routes if r.bridge is not None]

    assert len(direct_routes) > 0, "Must have direct routes available"
    assert len(bridged_routes) > 0, "Must have bridged routes available"

    for r in routes:
        assert r.C > 0.0, "Cost must be positive"
        assert r.L > 0.0, "Latency must be positive"
        assert 0.0 <= r.F <= 1.0, "Failure probability must be in [0, 1]"
