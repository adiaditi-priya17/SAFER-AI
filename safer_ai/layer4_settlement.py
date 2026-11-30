
"""
Layer 4: Atomic settlement simulation, pre-settlement checks,
and feedback loop recording.

I use this layer to simulate transaction execution, verify
pre-settlement conditions, record the transaction in the audit log,
and update blockchain performance statistics.
"""

# I enable postponed evaluation of type annotations.
from __future__ import annotations

# I use dataclass to create classes that store structured data.
# field helps me define default values for class attributes.
from dataclasses import dataclass, field

# I import datetime to work with dates and timestamps.
# timezone helps me generate timezone-aware timestamps.
from datetime import datetime, timezone

# I import hashlib to generate cryptographic hashes using SHA-256.
import hashlib

# I use json to read and write feedback statistics in JSON format.
import json

# I use logging to record warnings and errors.
import logging

# I use Path to construct file and folder paths.
from pathlib import Path

# I use random to generate random values for simulation.
import random

# I use time to measure how long the local simulation takes.
import time

# I import Any and Optional for type hints.
from typing import Any, Optional

# I import AuditLog from the audit logging module.
# This is responsible for recording transaction decisions and metadata.
from safer_ai.audit_log import AuditLog

# I import TransactionRequest from Layer 1.
# It contains the transaction information.
from safer_ai.layer1_input import TransactionRequest

# I import RiskAssessment from the risk assessment module.
# It contains the transaction's risk score and decision.
from safer_ai.layer3_risk import RiskAssessment

# I import Route from the routing module.
# It describes the blockchain route selected by Layer 3.
from safer_ai.layer3_routing import Route

# I import ROOT_DIR to locate files relative to the project directory.
from safer_ai.utils import ROOT_DIR

# I create a logger for this module.
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# SETTLEMENT RESULT DATA CLASS
# ---------------------------------------------------------------------------

@dataclass
class SettlementResult:
    """
    I use this class to store the final result of simulated settlement.

    It tells me whether settlement succeeded, the generated transaction
    hash, the cost, the latency, and the results of pre-settlement checks.
    """

    # I store True if the simulated payment successfully completed.
    # I store False if settlement failed.
    success: bool

    # I store the simulated SHA-256 transaction hash.
    tx_hash: str

    # I store the local time taken to execute the simulation, in seconds.
    settlement_time_s: float

    # I store the simulated actual settlement cost in USD.
    actual_cost_usd: float

    # I store the simulated actual network latency in seconds.
    actual_latency_s: float

    # I store the result of each pre-settlement verification.
    # The default is an empty dictionary.
    verification_steps: dict[str, bool] = field(default_factory=dict)

    # I store an error message when settlement fails.
    # None means no error was recorded.
    error: Optional[str] = None


# ---------------------------------------------------------------------------
# PRE-SETTLEMENT EVALUATION
# ---------------------------------------------------------------------------

def pre_settlement_eval(
    tx: TransactionRequest,
    route: Route
) -> dict[str, bool]:
    """
    I check the basic conditions that must be satisfied before
    the transaction enters the simulated settlement process.

    The three checks are:

    1. Sender balance solvency.
    2. Cryptographic signature verification.
    3. Pool liquidity availability.

    Note: Balance and signature checks are simulated as always True.
    Liquidity is checked against a fixed $1,000,000 limit.
    """

    # I simulate the sender balance check.
    # The original code always treats the balance check as successful.
    balance_ok = True

    # I simulate ECDSA digital signature verification.
    # The original code always treats the signature check as successful.
    signature_ok = True

    # I check whether the transaction amount is within the
    # simulated liquidity limit of $1,000,000.
    liquidity_ok = tx.amount <= 1_000_000.0

    # I combine all three checks.
    # This becomes True only when every individual check is True.
    all_checks_passed = (
        balance_ok and signature_ok and liquidity_ok
    )

    # I return every individual check and the overall result.
    return {
        "balance_ok": balance_ok,
        "signature_ok": signature_ok,
        "liquidity_ok": liquidity_ok,
        "all_checks_passed": all_checks_passed,
    }


# ---------------------------------------------------------------------------
# UPDATE FEEDBACK STATISTICS
# ---------------------------------------------------------------------------

def _update_feedback_stats(
    chain: str,
    actual_cost: float,
    actual_latency: float,
    success: bool,
    tx_id: str,
) -> None:
    """
    I record settlement performance information in:

        data/traces/feedback_stats.json

    I maintain statistics for each blockchain, including:
        - Total successful settlements.
        - Total failed settlements.
        - Total settlement cost.
        - Total settlement latency.
        - The 100 most recent transaction records.
    """

    # I construct the path to the feedback statistics JSON file.
    stats_file = (
        ROOT_DIR / "data" / "traces" / "feedback_stats.json"
    )

    # I create the parent folders if they do not already exist.
    # exist_ok=True prevents an error if the folders already exist.
    stats_file.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    # I initialize an empty dictionary for feedback statistics.
    feedback: dict[str, Any] = {}

    # I check whether the JSON statistics file already exists.
    if stats_file.is_file():

        try:
            # I open the file in read mode.
            # utf-8 specifies the text encoding.
            with open(
                stats_file,
                "r",
                encoding="utf-8"
            ) as f:

                # I convert the JSON content into a Python dictionary.
                feedback = json.load(f)

        except Exception as exc:

            # I record a warning if the file cannot be read.
            logger.warning(
                "Could not read feedback_stats.json: %s",
                exc
            )

            # I start with an empty dictionary if reading fails.
            feedback = {}

    # I get the statistics for the current blockchain.
    #
    # If this blockchain does not have an entry yet,
    # I create one using these default values.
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

    # I check whether the transaction was successful.
    if success:

        # I increase the successful settlement count by one.
        chain_stats["total_settled"] += 1

        # I add the actual transaction cost to the cumulative cost.
        # I round the result to four decimal places.
        chain_stats["total_cost_usd"] = round(
            chain_stats["total_cost_usd"] + actual_cost,
            4
        )

        # I add the actual latency to the cumulative latency.
        # I round the result to two decimal places.
        chain_stats["total_latency_s"] = round(
            chain_stats["total_latency_s"] + actual_latency,
            2
        )

    else:

        # I increase the failed settlement count.
        chain_stats["total_failed"] += 1

    # I get the list of recent transaction records.
    # If the list does not exist, I create an empty one.
    recent = chain_stats.setdefault(
        "recent_records",
        []
    )

    # I append a new record for the current transaction.
    recent.append(
        {
            # I store the transaction's unique identifier.
            "tx_id": tx_id,

            # I store the actual cost rounded to four decimal places.
            "cost_usd": round(actual_cost, 4),

            # I store the actual latency rounded to two decimal places.
            "latency_s": round(actual_latency, 2),

            # I store whether the transaction succeeded.
            "success": success,

            # I store the current UTC timestamp in ISO 8601 format.
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )

    # I maintain a sliding window of at most 100 recent records.
    if len(recent) > 100:

        # I keep only the latest 100 records.
        chain_stats["recent_records"] = recent[-100:]

    try:
        # I open the JSON file in write mode.
        with open(
            stats_file,
            "w",
            encoding="utf-8"
        ) as f:

            # I convert the Python dictionary into formatted JSON.
            # indent=2 makes the file easier for humans to read.
            json.dump(
                feedback,
                f,
                indent=2
            )

    except Exception as exc:

        # I log a warning if the updated statistics cannot be saved.
        logger.warning(
            "Failed updating feedback_stats.json: %s",
            exc
        )


# ---------------------------------------------------------------------------
# MAIN SETTLEMENT FUNCTION
# ---------------------------------------------------------------------------

def settle(
    tx: TransactionRequest,
    route: Route,
    audit_log: AuditLog,
    risk_assessment: RiskAssessment,
) -> SettlementResult:
    """
    I execute the simulated settlement process.

    My workflow contains four main steps:

    1. Perform pre-settlement checks.
    2. Generate a simulated transaction hash and actual metrics.
    3. Record the settlement result in the audit log.
    4. Update blockchain feedback statistics.

    I return a SettlementResult containing the final outcome.
    """

    # I start measuring the local execution time.
    # perf_counter() provides a high-resolution performance timer.
    start_sim = time.perf_counter()

    # -----------------------------------------------------------------------
    # STEP 1: PRE-SETTLEMENT CHECKS
    # -----------------------------------------------------------------------

    # I check the transaction's balance, signature, and liquidity conditions.
    pre_eval = pre_settlement_eval(tx, route)

    # I check whether all pre-settlement checks passed.
    if not pre_eval.get("all_checks_passed"):

        # I calculate how long the failed simulation took.
        elapsed = time.perf_counter() - start_sim

        # I create a descriptive error message.
        # In this implementation, the expected failure is the
        # $1,000,000 liquidity limit.
        err_msg = (
            "Pre-settlement evaluation failed: "
            "liquidity limit exceeded ($1,000,000 USD cap)"
        )

        # I record the failed transaction in the audit log.
        audit_log.append(
            tx_id=tx.tx_id,

            # I record the final decision as failed.
            decision="failed",

            # I record the selected route identifier.
            route_id=route.route_id,

            # I store useful information about the failure.
            metadata={
                "error": err_msg,
                "amount": tx.amount,
                "route_id": route.route_id,
                "verification_steps": pre_eval,
            },
        )

        # I update feedback statistics.
        # The transaction failed, so I record zero realized cost
        # and zero realized latency.
        _update_feedback_stats(
            route.chain,
            0.0,
            0.0,
            False,
            tx.tx_id
        )

        # I return a failed SettlementResult.
        return SettlementResult(
            success=False,

            # I use an empty string because no transaction hash
            # was generated for this failed pre-settlement attempt.
            tx_hash="",

            # I return the local execution time.
            settlement_time_s=round(elapsed, 4),

            # I record zero actual cost.
            actual_cost_usd=0.0,

            # I record zero actual network latency.
            actual_latency_s=0.0,

            # I include the results of the pre-settlement checks.
            verification_steps=pre_eval,

            # I include the reason for failure.
            error=err_msg,
        )

    # -----------------------------------------------------------------------
    # STEP 2: SIMULATED SETTLEMENT CALCULATION
    # -----------------------------------------------------------------------

    # I construct a string containing transaction details.
    #
    # I include:
    # - Transaction ID.
    # - Transaction timestamp.
    # - Selected route ID.
    # - A random number.
    #
    # The random number makes each simulation hash different.
    hash_seed = (
        f"{tx.tx_id}_"
        f"{tx.timestamp.isoformat()}_"
        f"{route.route_id}_"
        f"{random.random()}"
    )

    # I encode the string into UTF-8 bytes.
    # I then calculate its SHA-256 cryptographic digest.
    # Finally, I add the 0x prefix commonly used for hexadecimal hashes.
    simulated_tx_hash = (
        "0x"
        + hashlib.sha256(
            hash_seed.encode("utf-8")
        ).hexdigest()
    )

    # I generate random cost variation between -5% and +5%.
    # This simulates small differences between estimated and actual cost.
    cost_noise = random.uniform(-0.05, 0.05)

    # I generate random latency variation between -10% and +10%.
    # This simulates network timing variation.
    lat_noise = random.uniform(-0.10, 0.10)

    # I calculate the simulated actual cost.
    #
    # Example:
    # Estimated cost = $10
    # Cost variation = +5%
    # Actual cost = $10.50
    #
    # max(0.01, ...) prevents the simulated cost from becoming
    # zero or negative.
    actual_cost = max(
        0.01,
        route.C * (1.0 + cost_noise)
    )

    # I calculate the simulated actual network latency.
    #
    # max(0.2, ...) prevents the simulated latency from
    # becoming zero or negative.
    actual_latency = max(
        0.2,
        route.L * (1.0 + lat_noise)
    )

    # I calculate how much local processing time has elapsed.
    # This is not the simulated network confirmation latency.
    elapsed_sim = time.perf_counter() - start_sim

    # -----------------------------------------------------------------------
    # STEP 3: WRITE AUDIT LOG RECORD
    # -----------------------------------------------------------------------

    # I prepare metadata describing the completed settlement.
    metadata = {

        # I record which route was selected.
        "route_id": route.route_id,

        # I record the blockchain used.
        "chain": route.chain,

        # I record the stablecoin used.
        "stablecoin": route.stablecoin,

        # I record the bridge, or None for a direct route.
        "bridge": route.bridge,

        # I record the simulated actual settlement cost.
        "actual_cost_usd": round(actual_cost, 4),

        # I record the simulated actual network latency.
        "actual_latency_s": round(actual_latency, 2),

        # I record the risk score calculated by the risk module.
        "rho": risk_assessment.rho,

        # I record the risk module's decision.
        "risk_decision": risk_assessment.decision,

        # I record the sender's jurisdiction.
        "sender_jurisdiction": tx.sender_jurisdiction,

        # I record the receiver's jurisdiction.
        "receiver_jurisdiction": tx.receiver_jurisdiction,

        # I record the transaction amount.
        "amount_usd": tx.amount,
    }

    # I append the successful settlement record to the audit log.
    audit_log.append(
        tx_id=tx.tx_id,

        # I record the transaction decision as settled.
        decision="settled",

        # I associate the audit record with the selected route.
        route_id=route.route_id,

        # I attach the settlement metadata.
        metadata=metadata,
    )

    # -----------------------------------------------------------------------
    # STEP 4: UPDATE CONTINUOUS FEEDBACK STATISTICS
    # -----------------------------------------------------------------------

    # I update the blockchain's feedback statistics.
    # I record actual simulated cost, latency, success, and transaction ID.
    _update_feedback_stats(
        route.chain,
        actual_cost,
        actual_latency,
        True,
        tx.tx_id
    )

    # -----------------------------------------------------------------------
    # FINAL RESULT
    # -----------------------------------------------------------------------

    # I return the successful settlement result.
    return SettlementResult(
        success=True,

        # I return the generated simulated transaction hash.
        tx_hash=simulated_tx_hash,

        # I return local simulation execution time.
        settlement_time_s=round(elapsed_sim, 4),

        # I return the simulated actual cost.
        actual_cost_usd=round(actual_cost, 4),

        # I return the simulated actual network latency.
        actual_latency_s=round(actual_latency, 2),

        # I return the individual pre-settlement verification results.
        verification_steps=pre_eval,

        # I set the error to None because the simulation succeeded.
        error=None,
    )
