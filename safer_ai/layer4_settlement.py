"""
Layer 4: Atomic settlement simulation, pre-settlement checks, and feedback loop recording.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import json
import logging
from pathlib import Path
import random
import time
from typing import Any, Optional

from safer_ai.audit_log import AuditLog
from safer_ai.layer1_input import TransactionRequest
from safer_ai.layer3_risk import RiskAssessment
from safer_ai.layer3_routing import Route
from safer_ai.utils import ROOT_DIR

logger = logging.getLogger(__name__)


@dataclass
class SettlementResult:
    """
    Final output of the Layer 4 simulated execution pipeline.

    Attributes:
        success: True if the payment reached on-chain finality.
        tx_hash: Simulated cryptographic transaction digest.
        settlement_time_s: Local execution wall-clock time for the simulation.
        actual_cost_usd: Realized settlement cost in USD.
        actual_latency_s: Realized network confirmation latency in seconds.
        verification_steps: Verification status of individual settlement pre-checks.
        error: Descriptive error message if settlement failed.
    """

    success: bool
    tx_hash: str
    settlement_time_s: float
    actual_cost_usd: float
    actual_latency_s: float
    verification_steps: dict[str, bool] = field(default_factory=dict)
    error: Optional[str] = None


def pre_settlement_eval(tx: TransactionRequest, route: Route) -> dict[str, bool]:
    """
    Validate preconditions for settlement before initiating execution.

    Preconditions:
        - Sender account balance solvency (simulated: always True)
        - Cryptographic ECDSA signature verification (simulated: always True)
        - Pool liquidity availability (capped at $1,000,000 USD equivalent)

    Args:
        tx: Transaction instruction.
        route: Chosen execution path.

    Returns:
        Dictionary containing boolean checks and overall 'all_checks_passed'.
    """
    balance_ok = True
    signature_ok = True
    liquidity_ok = tx.amount <= 1_000_000.0

    all_checks_passed = balance_ok and signature_ok and liquidity_ok

    return {
        "balance_ok": balance_ok,
        "signature_ok": signature_ok,
        "liquidity_ok": liquidity_ok,
        "all_checks_passed": all_checks_passed,
    }


def _update_feedback_stats(
    chain: str,
    actual_cost: float,
    actual_latency: float,
    success: bool,
    tx_id: str,
) -> None:
    """
    Record transaction settlement telemetry into data/traces/feedback_stats.json.
    """
    stats_file = ROOT_DIR / "data" / "traces" / "feedback_stats.json"
    stats_file.parent.mkdir(parents=True, exist_ok=True)

    feedback: dict[str, Any] = {}
    if stats_file.is_file():
        try:
            with open(stats_file, "r", encoding="utf-8") as f:
                feedback = json.load(f)
        except Exception as exc:
            logger.warning("Could not read feedback_stats.json: %s", exc)
            feedback = {}

    chain_stats = feedback.setdefault(
        chain,
        {
            "total_settled": 0,
            "total_failed": 0,
            "total_cost_usd": 0.0,
            "total_latency_s": 0.0,
            "recent_records": [],
        },
    )

    if success:
        chain_stats["total_settled"] += 1
        chain_stats["total_cost_usd"] = round(chain_stats["total_cost_usd"] + actual_cost, 4)
        chain_stats["total_latency_s"] = round(chain_stats["total_latency_s"] + actual_latency, 2)
    else:
        chain_stats["total_failed"] += 1

    recent = chain_stats.setdefault("recent_records", [])
    recent.append(
        {
            "tx_id": tx_id,
            "cost_usd": round(actual_cost, 4),
            "latency_s": round(actual_latency, 2),
            "success": success,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )
    # Maintain sliding window of 100 entries
    if len(recent) > 100:
        chain_stats["recent_records"] = recent[-100:]

    try:
        with open(stats_file, "w", encoding="utf-8") as f:
            json.dump(feedback, f, indent=2)
    except Exception as exc:
        logger.warning("Failed updating feedback_stats.json: %s", exc)


def settle(
    tx: TransactionRequest,
    route: Route,
    audit_log: AuditLog,
    risk_assessment: RiskAssessment,
) -> SettlementResult:
    """
    Execute atomic simulated cross-border settlement.

    Steps:
        1. Run pre-settlement checks (balance, signature, liquidity).
        2. Generate simulated transaction hash and compute noisy actual metrics.
        3. Record final status in the verifiable audit log.
        4. Update continuous feedback stats for chain performance.

    Args:
        tx: Transaction instruction.
        route: Optimal route chosen by Layer 3.
        audit_log: AuditLog instance for immutable chaining.
        risk_assessment: RiskAssessment outcome.

    Returns:
        SettlementResult with success flag, hash, and metrics.
    """
    start_sim = time.perf_counter()

    # 1. Pre-settlement check
    pre_eval = pre_settlement_eval(tx, route)
    if not pre_eval.get("all_checks_passed"):
        elapsed = time.perf_counter() - start_sim
        err_msg = "Pre-settlement evaluation failed: liquidity limit exceeded ($1,000,000 USD cap)"
        audit_log.append(
            tx_id=tx.tx_id,
            decision="failed",
            route_id=route.route_id,
            metadata={
                "error": err_msg,
                "amount": tx.amount,
                "route_id": route.route_id,
                "verification_steps": pre_eval,
            },
        )
        _update_feedback_stats(route.chain, 0.0, 0.0, False, tx.tx_id)
        return SettlementResult(
            success=False,
            tx_hash="",
            settlement_time_s=round(elapsed, 4),
            actual_cost_usd=0.0,
            actual_latency_s=0.0,
            verification_steps=pre_eval,
            error=err_msg,
        )

    # 2. Simulated settlement calculation
    # SHA-256 simulated transaction hash
    hash_seed = f"{tx.tx_id}_{tx.timestamp.isoformat()}_{route.route_id}_{random.random()}"
    simulated_tx_hash = "0x" + hashlib.sha256(hash_seed.encode("utf-8")).hexdigest()

    # Add small stochastic noise: Cost ±5%, Latency ±10%
    cost_noise = random.uniform(-0.05, 0.05)
    lat_noise = random.uniform(-0.10, 0.10)

    actual_cost = max(0.01, route.C * (1.0 + cost_noise))
    actual_latency = max(0.2, route.L * (1.0 + lat_noise))
    elapsed_sim = time.perf_counter() - start_sim

    # 3. Write immutable audit log record
    metadata = {
        "route_id": route.route_id,
        "chain": route.chain,
        "stablecoin": route.stablecoin,
        "bridge": route.bridge,
        "actual_cost_usd": round(actual_cost, 4),
        "actual_latency_s": round(actual_latency, 2),
        "rho": risk_assessment.rho,
        "risk_decision": risk_assessment.decision,
        "sender_jurisdiction": tx.sender_jurisdiction,
        "receiver_jurisdiction": tx.receiver_jurisdiction,
        "amount_usd": tx.amount,
    }
    audit_log.append(
        tx_id=tx.tx_id,
        decision="settled",
        route_id=route.route_id,
        metadata=metadata,
    )

    # 4. Continuous feedback loop update
    _update_feedback_stats(route.chain, actual_cost, actual_latency, True, tx.tx_id)

    return SettlementResult(
        success=True,
        tx_hash=simulated_tx_hash,
        settlement_time_s=round(elapsed_sim, 4),
        actual_cost_usd=round(actual_cost, 4),
        actual_latency_s=round(actual_latency, 2),
        verification_steps=pre_eval,
        error=None,
    )
