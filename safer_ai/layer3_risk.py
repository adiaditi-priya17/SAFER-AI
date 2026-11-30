"""
Layer 3: Risk assessment, ML scoring (rho), rule-based fraud detection, and policy gating.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
import json
import logging
from pathlib import Path
from typing import Any, Optional

import pandas as pd

from safer_ai.layer1_input import TransactionRequest
from safer_ai.layer3_routing import Route
from safer_ai.models.inference import load_model, model_exists, predict_risk
from safer_ai.utils import ROOT_DIR, load_config

logger = logging.getLogger(__name__)


@dataclass
class RiskAssessment:
    """
    Comprehensive risk evaluation and policy decision.

    Attributes:
        rho: Continuous risk score in [0.0, 1.0].
        decision: Operational decision ('auto_approve', 'manual_review', 'reject').
        fraud_flag: True if rule-based fraud patterns or structuring are detected.
        fraud_reasons: List of reasons trigger the fraud flag.
        feature_importance: Top contributing features to the ML risk score.
    """

    rho: float
    decision: str
    fraud_flag: bool
    fraud_reasons: list[str] = field(default_factory=list)
    feature_importance: dict[str, float] = field(default_factory=dict)


class RiskScorer:
    """
    Wrapper for ML risk inference model and feature scaler.
    """

    def __init__(
        self,
        model_path: Optional[str | Path] = None,
        scaler_path: Optional[str | Path] = None,
        feature_names_path: Optional[str | Path] = None,
    ) -> None:
        """
        Initialize the risk scorer, loading artifacts if available.
        """
        ml_cfg = {}
        try:
            ml_cfg = load_config("config/ml.yaml")
        except Exception:
            pass

        out_cfg = ml_cfg.get("output", {})
        m_path = model_path or out_cfg.get("model_path", "models/risk_model.pkl")
        s_path = scaler_path or out_cfg.get("scaler_path", "models/feature_scaler.pkl")
        f_path = feature_names_path or out_cfg.get("feature_names_path", "models/feature_names.json")

        self._model = None
        self._scaler = None
        self._feature_names: list[str] = []
        self._fallback_warned: bool = False

        if model_exists(m_path):
            try:
                self._model = load_model(m_path)
                logger.info("RiskScorer successfully loaded model from %s", m_path)
            except Exception as exc:
                logger.warning("Could not load risk model from %s: %s", m_path, exc)

        if scaler_path or out_cfg.get("scaler_path"):
            sp = Path(s_path)
            if not sp.is_absolute():
                sp = ROOT_DIR / sp
            if sp.is_file():
                try:
                    self._scaler = load_model(sp)
                except Exception as exc:
                    logger.warning("Could not load scaler from %s: %s", sp, exc)

        fp = Path(f_path)
        if not fp.is_absolute():
            fp = ROOT_DIR / fp
        if fp.is_file():
            try:
                with open(fp, "r", encoding="utf-8") as f:
                    self._feature_names = json.load(f)
            except Exception as exc:
                logger.warning("Could not load feature names from %s: %s", fp, exc)

    def predict(self, features: dict[str, float]) -> float:
        """
        Predict risk score rho.

        Returns 0.50 with a warning if model artifact is not loaded.
        """
        if self._model is None:
            if not self._fallback_warned:
                logger.warning("No ML risk model loaded; defaulting rho to 0.50")
                self._fallback_warned = True
            return 0.50
        return predict_risk(self._model, self._scaler, self._feature_names, features)

    def get_feature_importance(self) -> dict[str, float]:
        """
        Retrieve feature importances if the underlying model provides them.
        """
        if self._model is None:
            return {}

        importances = getattr(self._model, "feature_importances_", None)
        if importances is not None and self._feature_names:
            try:
                pairs = zip(self._feature_names, importances)
                sorted_pairs = sorted(pairs, key=lambda x: float(x[1]), reverse=True)
                return {name: round(float(imp), 4) for name, imp in sorted_pairs[:10]}
            except Exception:
                return {}
        return {}


class FraudDetector:
    """
    Deterministic rule-based fraud and anomaly detection engine.
    """

    def __init__(self, ml_cfg: Optional[dict[str, Any]] = None) -> None:
        """
        Initialize fraud rules from ml.yaml config.
        """
        if ml_cfg is None:
            try:
                ml_cfg = load_config("config/ml.yaml")
            except Exception:
                ml_cfg = {}

        rules = ml_cfg.get("fraud_rules") if isinstance(ml_cfg.get("fraud_rules"), dict) else ml_cfg
        self.structuring_low = float(rules.get("structuring_low_usd", 8000.0))
        self.structuring_high = float(rules.get("structuring_high_usd", 9999.0))
        self.velocity_window_hours = float(rules.get("velocity_window_hours", 1.0))
        self.velocity_max_count = int(rules.get("velocity_max_count", 3))

        # Lightweight cache of flagged wallets from sanctions
        self._flagged_wallets: set[str] = set()
        self._load_flagged_wallets(rules.get("flagged_wallets_file"))

    def _load_flagged_wallets(self, file_path: Optional[str]) -> None:
        target = ROOT_DIR / (file_path or "data/compliance/sanctions.csv")
        if not target.is_file():
            return
        try:
            with open(target, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    wallets = row.get("wallet_addresses", "").split("|")
                    for w in wallets:
                        w_clean = w.strip().lower()
                        if w_clean:
                            self._flagged_wallets.add(w_clean)
                    eid = row.get("entity_id", "").strip().lower()
                    if eid:
                        self._flagged_wallets.add(eid)
        except Exception as exc:
            logger.warning("Could not read flagged wallets: %s", exc)

    def check(
        self,
        tx: TransactionRequest,
        history_df: Optional[pd.DataFrame] = None,
    ) -> tuple[bool, list[str]]:
        """
        Evaluate payment for structuring, velocity spikes, new account high value, and known bad wallets.

        Args:
            tx: Payment instruction.
            history_df: Transaction history for velocity evaluation.

        Returns:
            Tuple of (fraud_detected: bool, reasons: list[str]).
        """
        flags: list[str] = []

        # 1. Structuring pattern: just-below CTR reporting threshold ($8,000 - $9,999)
        if self.structuring_low <= tx.amount <= self.structuring_high:
            flags.append(
                f"Structuring detected: amount ${tx.amount:,.2f} sits in CTR avoidance band "
                f"[${self.structuring_low:,.0f}, ${self.structuring_high:,.0f}]"
            )

        # 2. Velocity spike check (1-hour window)
        v_1h = 0
        v_24h = 0
        if history_df is not None and not history_df.empty:
            if "sender_id" in history_df.columns and "timestamp" in history_df.columns:
                sender_txs = history_df[history_df["sender_id"] == tx.sender_id]
                if not sender_txs.empty:
                    ts = pd.to_datetime(sender_txs["timestamp"], utc=True)
                    ref_ts = pd.to_datetime(tx.timestamp, utc=True)
                    diff_h = (ref_ts - ts).dt.total_seconds() / 3600.0
                    v_1h = int(((diff_h >= 0.0) & (diff_h <= self.velocity_window_hours)).sum())
                    v_24h = int(((diff_h >= 0.0) & (diff_h <= 24.0)).sum())

        if v_1h > self.velocity_max_count:
            flags.append(
                f"Velocity burst: sender {tx.sender_id} submitted {v_1h} transactions in 1h "
                f"(threshold: {self.velocity_max_count})"
            )

        # 3. New account high-value transfer (> $5,000 with 0 past transactions)
        if v_24h == 0 and tx.amount > 5000.0:
            flags.append(
                f"New account high-value anomaly: ${tx.amount:,.2f} transfer with zero history in last 24h"
            )

        # 4. Lightweight check for sanctioned wallet or identifier
        for test_id in (tx.sender_id, tx.receiver_id):
            if test_id.strip().lower() in self._flagged_wallets:
                flags.append(f"Flagged wallet address or identifier match: {test_id}")

        return len(flags) > 0, flags


def assess_risk(
    tx: TransactionRequest,
    route: Optional[Route],
    features: dict[str, float],
    scorer: RiskScorer,
    detector: FraudDetector,
    thresholds: dict[str, Any],
    flags: dict[str, Any],
) -> RiskAssessment:
    """
    Compute risk score rho and determine operational policy decision.

    Decisions:
        - auto_approve: rho <= tau_a AND not fraud_flag
        - manual_review: tau_a < rho <= tau_r OR fraud_flag
        - reject: rho > tau_r

    Args:
        tx: TransactionRequest instruction.
        route: Selected candidate Route (or None).
        features: Engineered feature vector.
        scorer: RiskScorer instance.
        detector: FraudDetector instance.
        thresholds: Decision thresholds (tau_a, tau_r).
        flags: System flags ('disable_risk_gate', 'disable_fraud', etc.).

    Returns:
        RiskAssessment containing rho, decision, fraud findings, and importance.
    """
    # 1. Base ML risk prediction
    if flags.get("disable_risk_gate"):
        rho = 0.0
    else:
        rho = float(scorer.predict(features))

    # 2. Rule-based fraud detection
    if flags.get("disable_fraud"):
        fraud_flag, fraud_reasons = False, []
    else:
        fraud_flag, fraud_reasons = detector.check(tx, None)

    # 3. Threshold policy evaluation
    tau_a = float(thresholds.get("tau_a", 0.30))
    tau_r = float(thresholds.get("tau_r", 0.70))

    # Decision order: reject > manual_review > auto_approve
    if rho > tau_r:
        decision = "reject"
    elif fraud_flag or rho > tau_a:
        decision = "manual_review"
    else:
        decision = "auto_approve"

    return RiskAssessment(
        rho=round(rho, 4),
        decision=decision,
        fraud_flag=fraud_flag,
        fraud_reasons=fraud_reasons,
        feature_importance=scorer.get_feature_importance(),
    )
