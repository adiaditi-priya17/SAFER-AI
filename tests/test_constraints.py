"""
Tests for Layer 3 multi-objective routing constraint enforcement and weight normalization.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any
import pytest

from safer_ai.layer1_input import TransactionRequest
from safer_ai.layer3_routing import Route, enumerate_routes, optimise_route
from safer_ai.utils import normalize_weights


def test_cost_constraint_enforced(
    base_tx: TransactionRequest,
    config: dict[str, Any],
    default_weights: tuple[float, float, float],
    default_thresholds: dict[str, float],
    default_flags: dict[str, bool],
) -> None:
    """Routes with C(r) > c_max must be marked infeasible and have rejection reasons documented."""
    routes = enumerate_routes(base_tx, config)
    if not routes:
        pytest.skip("No routes available for test")

    # Create a synthetic route that violates the cost constraint
    expensive_route = replace(routes[0], route_id="expensive_test_route", C=base_tx.c_max + 100.0)
    result = optimise_route(
        [expensive_route],
        base_tx,
        default_weights,
        {**default_thresholds, "c_max": base_tx.c_max, "t_max": base_tx.t_max},
        {**default_flags, "disable_fallback": True},
    )

    assert expensive_route.C > base_tx.c_max, "Route cost should exceed c_max"
    assert expensive_route.route_id in result.rejection_reasons, "Rejection reason must be recorded"
    reasons = result.rejection_reasons[expensive_route.route_id]
    assert any("cost" in r.lower() or "c_max" in r.lower() for r in reasons), (
        f"Expected cost rejection reason, got {reasons}"
    )
    # With disable_fallback=True, the infeasible route must not be chosen as best_route
    assert result.best_route is None


def test_latency_constraint_enforced(
    base_tx: TransactionRequest,
    config: dict[str, Any],
    default_weights: tuple[float, float, float],
    default_thresholds: dict[str, float],
    default_flags: dict[str, bool],
) -> None:
    """Routes with L(r) > t_max must be marked infeasible and have rejection reasons documented."""
    routes = enumerate_routes(base_tx, config)
    if not routes:
        pytest.skip("No routes available for test")

    slow_route = replace(routes[0], route_id="slow_test_route", L=base_tx.t_max + 10000.0)
    result = optimise_route(
        [slow_route],
        base_tx,
        default_weights,
        {**default_thresholds, "c_max": base_tx.c_max, "t_max": base_tx.t_max},
        {**default_flags, "disable_fallback": True},
    )

    assert slow_route.L > base_tx.t_max, "Route latency should exceed t_max"
    assert slow_route.route_id in result.rejection_reasons, "Latency rejection must be recorded"
    reasons = result.rejection_reasons[slow_route.route_id]
    assert any("latency" in r.lower() or "t_max" in r.lower() for r in reasons), (
        f"Expected latency rejection reason, got {reasons}"
    )
    assert result.best_route is None


def test_failure_rate_constraint_enforced(
    base_tx: TransactionRequest,
    config: dict[str, Any],
    default_weights: tuple[float, float, float],
    default_thresholds: dict[str, float],
    default_flags: dict[str, bool],
) -> None:
    """Routes with F(r) > 0.50 must be marked infeasible due to excessive failure rate."""
    routes = enumerate_routes(base_tx, config)
    if not routes:
        pytest.skip("No routes available for test")

    unreliable_route = replace(routes[0], route_id="unreliable_test_route", F=0.55)
    result = optimise_route(
        [unreliable_route],
        base_tx,
        default_weights,
        {**default_thresholds, "c_max": base_tx.c_max, "t_max": base_tx.t_max},
        {**default_flags, "disable_fallback": True},
    )

    assert unreliable_route.route_id in result.rejection_reasons, "Failure rate rejection must be logged"
    reasons = result.rejection_reasons[unreliable_route.route_id]
    assert any("failure" in r.lower() for r in reasons)
    assert result.best_route is None


def test_weight_sum_constraint(default_weights: tuple[float, float, float]) -> None:
    """Weights must sum to 1.0 after normalization."""
    w1, w2, w3 = normalize_weights(0.5, 0.3, 0.2)
    assert abs(w1 + w2 + w3 - 1.0) < 1e-9


def test_weight_normalization_arbitrary() -> None:
    """Arbitrary positive weights are normalized proportionally to sum to 1.0."""
    w1, w2, w3 = normalize_weights(3.0, 1.0, 1.0)
    assert abs(w1 + w2 + w3 - 1.0) < 1e-9
    assert abs(w1 - 0.6) < 1e-9
    assert abs(w2 - 0.2) < 1e-9
    assert abs(w3 - 0.2) < 1e-9


def test_weight_normalization_zero_sum() -> None:
    """Zero or non-positive weights fall back gracefully to equal distribution (1/3, 1/3, 1/3)."""
    w1, w2, w3 = normalize_weights(0.0, 0.0, 0.0)
    assert abs(w1 - 1.0 / 3.0) < 1e-9
    assert abs(w2 - 1.0 / 3.0) < 1e-9
    assert abs(w3 - 1.0 / 3.0) < 1e-9


@pytest.mark.parametrize(
    "raw_weights, expected",
    [
        ((1.0, 1.0, 1.0), (1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0)),
        ((10.0, 0.0, 0.0), (1.0, 0.0, 0.0)),
        ((2.0, 3.0, 5.0), (0.2, 0.3, 0.5)),
        ((-1.0, -2.0, 0.0), (1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0)),
    ],
)
def test_weight_normalization_parameterized(
    raw_weights: tuple[float, float, float], expected: tuple[float, float, float]
) -> None:
    """Parameterized verification that various weight combinations normalize properly."""
    norm = normalize_weights(*raw_weights)
    assert abs(sum(norm) - 1.0) < 1e-9
    for n_val, exp_val in zip(norm, expected):
        assert abs(n_val - exp_val) < 1e-9
