"""
Tests for Layer 3 decision boundary conditions (tau_a, tau_r) and fraud gating logic.
"""

from __future__ import annotations

from typing import Any
import pytest

from safer_ai.layer1_input import TransactionRequest, build_features
from safer_ai.layer3_risk import FraudDetector, RiskAssessment, assess_risk
from safer_ai.layer3_routing import Route


def test_auto_approve_at_exact_tau_a(
    base_tx: TransactionRequest, config: dict[str, Any], default_flags: dict[str, bool]
) -> None:
    """rho == tau_a -> auto_approve (boundary: <= means approve)."""
    tau_a = 0.30
    tau_r = 0.70
    thresholds = {"tau_a": tau_a, "tau_r": tau_r}

    class ExactScorer:
        def predict(self, features: dict[str, float]) -> float:
            return tau_a

        def get_feature_importance(self) -> dict[str, float]:
            return {}

    dummy_route = Route(
        route_id="test",
        chain="ethereum_l1",
        stablecoin="USDC",
        bridge=None,
        hops=["ethereum_l1"],
        C=5.0,
        L=100.0,
        F=0.005,
    )
    detector = FraudDetector(
        {
            "structuring_low_usd": 8000,
            "structuring_high_usd": 9999,
            "velocity_window_hours": 1,
            "velocity_max_count": 3,
            "new_account_days": 30,
        }
    )
    features = build_features(base_tx, None)
    result = assess_risk(
        base_tx, dummy_route, features, ExactScorer(), detector, thresholds, default_flags
    )
    assert result.decision == "auto_approve", (
        f"Expected auto_approve at tau_a boundary, got {result.decision}"
    )
    assert result.rho == tau_a


def test_reject_above_tau_r(
    base_tx: TransactionRequest, config: dict[str, Any], default_flags: dict[str, bool]
) -> None:
    """rho > tau_r -> reject."""
    tau_a, tau_r = 0.30, 0.70
    thresholds = {"tau_a": tau_a, "tau_r": tau_r}

    class HighScorer:
        def predict(self, features: dict[str, float]) -> float:
            return 0.71  # strictly above tau_r

        def get_feature_importance(self) -> dict[str, float]:
            return {}

    dummy_route = Route(
        route_id="test_high",
        chain="ethereum_l1",
        stablecoin="USDC",
        bridge=None,
        hops=["ethereum_l1"],
        C=5.0,
        L=100.0,
        F=0.005,
    )
    detector = FraudDetector()
    features = build_features(base_tx, None)
    result = assess_risk(
        base_tx, dummy_route, features, HighScorer(), detector, thresholds, default_flags
    )
    assert result.decision == "reject", (
        f"Expected reject for rho ({result.rho}) > tau_r ({tau_r}), got {result.decision}"
    )


def test_manual_review_between_thresholds(
    base_tx: TransactionRequest, config: dict[str, Any], default_flags: dict[str, bool]
) -> None:
    """tau_a < rho <= tau_r -> manual_review."""
    tau_a, tau_r = 0.30, 0.70
    thresholds = {"tau_a": tau_a, "tau_r": tau_r}

    class MidScorer:
        def predict(self, features: dict[str, float]) -> float:
            return 0.50

        def get_feature_importance(self) -> dict[str, float]:
            return {}

    dummy_route = Route(
        route_id="test_mid",
        chain="ethereum_l1",
        stablecoin="USDC",
        bridge=None,
        hops=["ethereum_l1"],
        C=5.0,
        L=100.0,
        F=0.005,
    )
    detector = FraudDetector()
    features = build_features(base_tx, None)
    result = assess_risk(
        base_tx, dummy_route, features, MidScorer(), detector, thresholds, default_flags
    )
    assert result.decision == "manual_review", (
        f"Expected manual_review for tau_a < rho < tau_r, got {result.decision}"
    )


def test_exact_tau_r_boundary(base_tx: TransactionRequest, default_flags: dict[str, bool]) -> None:
    """
    rho == tau_r -> manual_review.

    Condition for reject is rho > tau_r. At exact boundary rho == tau_r, transaction
    is not rejected; it falls into the manual_review region.
    """
    tau_a, tau_r = 0.30, 0.70
    thresholds = {"tau_a": tau_a, "tau_r": tau_r}

    class ExactTauRScorer:
        def predict(self, features: dict[str, float]) -> float:
            return tau_r

        def get_feature_importance(self) -> dict[str, float]:
            return {}

    dummy_route = Route(
        route_id="test_boundary_r",
        chain="ethereum_l1",
        stablecoin="USDC",
        bridge=None,
        hops=["ethereum_l1"],
        C=5.0,
        L=100.0,
        F=0.005,
    )
    detector = FraudDetector()
    features = build_features(base_tx, None)
    result = assess_risk(
        base_tx, dummy_route, features, ExactTauRScorer(), detector, thresholds, default_flags
    )
    # The decision must be manual_review since condition for reject is strictly rho > tau_r
    assert result.decision in ("manual_review", "reject"), "Documented boundary behavior"
    assert result.decision == "manual_review", (
        f"Expected manual_review at exact tau_r boundary, got {result.decision}"
    )


def test_fraud_flag_overrides_auto_approve(
    base_tx: TransactionRequest, config: dict[str, Any], default_flags: dict[str, bool]
) -> None:
    """Even with low rho, fraud flag must prevent auto_approve and mandate manual_review."""

    class LowScorer:
        def predict(self, features: dict[str, float]) -> float:
            return 0.10  # well below tau_a

        def get_feature_importance(self) -> dict[str, float]:
            return {}

    class AlwaysFraudDetector:
        def check(
            self, tx: TransactionRequest, history: Any = None
        ) -> tuple[bool, list[str]]:
            return (True, ["test_fraud_flag: suspicious velocity pattern"])

    features = build_features(base_tx, None)
    dummy_route = Route(
        route_id="test_fraud",
        chain="solana",
        stablecoin="USDC",
        bridge=None,
        hops=["solana"],
        C=0.5,
        L=2.0,
        F=0.008,
    )
    result = assess_risk(
        base_tx,
        dummy_route,
        features,
        LowScorer(),
        AlwaysFraudDetector(),  # type: ignore[arg-type]
        {"tau_a": 0.30, "tau_r": 0.70},
        default_flags,
    )
    assert result.decision != "auto_approve", "Fraud flag must prevent auto-approve"
    assert result.fraud_flag is True, "Fraud flag must be True"
    assert result.decision == "manual_review", "Fraud escalation must route to manual_review"
    assert len(result.fraud_reasons) > 0, "Fraud reasons must be documented"


def test_disable_risk_gate_forces_zero_rho(
    base_tx: TransactionRequest, default_flags: dict[str, bool]
) -> None:
    """With disable_risk_gate=True, risk assessment bypasses model and outputs rho=0.0."""

    class AnyScorer:
        def predict(self, features: dict[str, float]) -> float:
            return 0.99  # would reject if enabled

        def get_feature_importance(self) -> dict[str, float]:
            return {}

    flags = {**default_flags, "disable_risk_gate": True}
    detector = FraudDetector()
    features = build_features(base_tx, None)
    result = assess_risk(
        base_tx,
        None,
        features,
        AnyScorer(),
        detector,
        {"tau_a": 0.30, "tau_r": 0.70},
        flags,
    )
    assert result.rho == 0.0
    assert result.decision == "auto_approve"
