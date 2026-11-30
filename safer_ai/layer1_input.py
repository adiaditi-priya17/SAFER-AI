"""
Layer 1: Ingestion, ISO 20022 message validation, and feature engineering.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import logging
import math
from typing import Any, Optional
import uuid

import dateutil.parser
import pandas as pd

from safer_ai.utils import load_config

logger = logging.getLogger(__name__)


@dataclass
class TransactionRequest:
    """
    Standardized cross-border payment instruction mapped from ISO 20022 pacs.008.

    Attributes:
        tx_id: Unique transaction reference.
        sender_id: Identifier of the sending customer / institution.
        receiver_id: Identifier of the receiving customer / institution.
        sender_jurisdiction: ISO 3166-1 alpha-2 country code of sender.
        receiver_jurisdiction: ISO 3166-1 alpha-2 country code of receiver.
        amount: Principal amount in USD equivalent.
        currency: Source fiat currency code (ISO 4217, e.g. 'USD', 'EUR').
        t_max: Maximum acceptable settlement latency in seconds.
        c_max: Maximum acceptable transaction cost in USD.
        originator_name: Full legal name of ordering customer.
        originator_address: Registered physical or billing address of originator.
        beneficiary_name: Full legal name of beneficiary customer.
        beneficiary_address: Registered physical address of beneficiary.
        purpose: Business justification or payment description.
        timestamp: Creation time of payment instruction (UTC).
        lei: Optional Legal Entity Identifier (ISO 17442) of sending institution.
    """

    tx_id: str
    sender_id: str
    receiver_id: str
    sender_jurisdiction: str
    receiver_jurisdiction: str
    amount: float
    currency: str
    t_max: float
    c_max: float
    originator_name: str
    originator_address: str
    beneficiary_name: str
    beneficiary_address: str
    purpose: str
    timestamp: datetime
    lei: str = field(default="")


def validate_iso20022(tx_dict: dict[str, Any]) -> TransactionRequest:
    """
    Validate incoming payment dictionary against ISO 20022 constraints and instantiate TransactionRequest.

    Required fields:
        sender_id, receiver_id, sender_jurisdiction, receiver_jurisdiction,
        amount, currency, t_max, c_max, originator_name, beneficiary_name, purpose.

    Args:
        tx_dict: Dictionary containing raw message attributes.

    Returns:
        Validated TransactionRequest instance.

    Raises:
        ValueError: If any required attribute is missing or violates domain constraints.
    """
    required_fields = [
        "sender_id",
        "receiver_id",
        "sender_jurisdiction",
        "receiver_jurisdiction",
        "amount",
        "currency",
        "t_max",
        "c_max",
        "originator_name",
        "beneficiary_name",
        "purpose",
    ]

    missing = [f for f in required_fields if f not in tx_dict or tx_dict[f] is None]
    if missing:
        raise ValueError(f"Missing required ISO 20022 payment fields: {', '.join(missing)}")

    # Parse and validate amount
    try:
        amount = float(tx_dict["amount"])
    except (TypeError, ValueError):
        raise ValueError(f"Amount must be a valid number, got {tx_dict['amount']}")
    if amount <= 0:
        raise ValueError(f"Amount must be strictly positive (> 0), got {amount}")

    # Parse and validate constraints
    try:
        t_max = float(tx_dict["t_max"])
    except (TypeError, ValueError):
        raise ValueError(f"t_max must be a valid number, got {tx_dict['t_max']}")
    if t_max <= 0:
        raise ValueError(f"Max latency t_max must be strictly positive (> 0), got {t_max}")

    try:
        c_max = float(tx_dict["c_max"])
    except (TypeError, ValueError):
        raise ValueError(f"c_max must be a valid number, got {tx_dict['c_max']}")
    if c_max <= 0:
        raise ValueError(f"Max cost c_max must be strictly positive (> 0), got {c_max}")

    # Jurisdictions: must be 2-letter alphabetic strings
    sender_jur = str(tx_dict["sender_jurisdiction"]).strip().upper()
    receiver_jur = str(tx_dict["receiver_jurisdiction"]).strip().upper()

    if len(sender_jur) != 2 or not sender_jur.isalpha():
        raise ValueError(f"sender_jurisdiction must be a 2-letter ISO code, got '{sender_jur}'")
    if len(receiver_jur) != 2 or not receiver_jur.isalpha():
        raise ValueError(f"receiver_jurisdiction must be a 2-letter ISO code, got '{receiver_jur}'")

    # Transaction ID: generate if missing or empty
    raw_tx_id = tx_dict.get("tx_id")
    tx_id = str(raw_tx_id).strip() if raw_tx_id else f"tx_{uuid.uuid4().hex[:12]}"

    # Timestamp: parse or default to UTC now
    raw_ts = tx_dict.get("timestamp")
    if raw_ts is None:
        ts = datetime.now(timezone.utc)
    elif isinstance(raw_ts, datetime):
        ts = raw_ts if raw_ts.tzinfo else raw_ts.replace(tzinfo=timezone.utc)
    elif isinstance(raw_ts, str):
        try:
            parsed_dt = dateutil.parser.isoparse(raw_ts)
            ts = parsed_dt if parsed_dt.tzinfo else parsed_dt.replace(tzinfo=timezone.utc)
        except Exception:
            raise ValueError(f"Invalid timestamp format: '{raw_ts}'")
    else:
        ts = datetime.now(timezone.utc)

    lei = str(tx_dict.get("lei", "")).strip()

    return TransactionRequest(
        tx_id=tx_id,
        sender_id=str(tx_dict["sender_id"]).strip(),
        receiver_id=str(tx_dict["receiver_id"]).strip(),
        sender_jurisdiction=sender_jur,
        receiver_jurisdiction=receiver_jur,
        amount=amount,
        currency=str(tx_dict["currency"]).strip().upper(),
        t_max=t_max,
        c_max=c_max,
        originator_name=str(tx_dict["originator_name"]).strip(),
        originator_address=str(tx_dict.get("originator_address", "")).strip(),
        beneficiary_name=str(tx_dict["beneficiary_name"]).strip(),
        beneficiary_address=str(tx_dict.get("beneficiary_address", "")).strip(),
        purpose=str(tx_dict["purpose"]).strip(),
        timestamp=ts,
        lei=lei,
    )


def _lookup_corridor_risk(
    sender: str, receiver: str, corridors_cfg: Optional[dict[str, Any]] = None
) -> float:
    """
    Look up the base risk score for a country pair from corridors.yaml.
    """
    if corridors_cfg is None:
        try:
            corridors_cfg = load_config("config/corridors.yaml")
        except Exception:
            corridors_cfg = {}

    corridors = corridors_cfg.get("corridors", {})

    sender_block = corridors.get(sender)
    if isinstance(sender_block, dict):
        if receiver in sender_block and "risk_score" in sender_block[receiver]:
            return float(sender_block[receiver]["risk_score"])
        if "default" in sender_block and "risk_score" in sender_block["default"]:
            return float(sender_block["default"]["risk_score"])

    default_block = corridors.get("default", {})
    if isinstance(default_block, dict) and "default" in default_block:
        return float(default_block["default"].get("risk_score", 0.30))

    return 0.30


def build_features(
    tx: TransactionRequest,
    history_df: Optional[pd.DataFrame] = None,
    corridors_cfg: Optional[dict[str, Any]] = None,
) -> dict[str, float]:
    """
    Extract engineered feature vector for ML risk scoring and anomaly detection.

    Args:
        tx: Validated payment instruction.
        history_df: Optional past transactions DataFrame for velocity calculations.
        corridors_cfg: Pre-loaded corridors configuration dict.

    Returns:
        Dictionary of numeric feature key-value pairs.
    """
    amount = float(tx.amount)
    log_amount = float(math.log1p(max(0.0, amount)))
    is_high_value = 1.0 if amount > 10000.0 else 0.0
    is_very_high_value = 1.0 if amount > 100000.0 else 0.0
    is_structuring = 1.0 if (8000.0 <= amount <= 9999.0) else 0.0
    amount_to_cmax_ratio = float(amount / tx.c_max) if tx.c_max > 0 else 0.0
    urgency = float(1.0 / max(tx.t_max, 1.0))
    corridor_risk = _lookup_corridor_risk(
        tx.sender_jurisdiction, tx.receiver_jurisdiction, corridors_cfg
    )
    is_cross_border = 1.0 if (tx.sender_jurisdiction != tx.receiver_jurisdiction) else 0.0

    # Account velocity from history
    velocity_1h = 0.0
    velocity_24h = 0.0

    if history_df is not None and not history_df.empty:
        if "sender_id" in history_df.columns and "timestamp" in history_df.columns:
            try:
                sender_txs = history_df[history_df["sender_id"] == tx.sender_id]
                if not sender_txs.empty:
                    sender_ts = pd.to_datetime(sender_txs["timestamp"], utc=True)
                    ref_ts = pd.to_datetime(tx.timestamp, utc=True)
                    diff_hours = (ref_ts - sender_ts).dt.total_seconds() / 3600.0
                    velocity_1h = float(((diff_hours >= 0.0) & (diff_hours <= 1.0)).sum())
                    velocity_24h = float(((diff_hours >= 0.0) & (diff_hours <= 24.0)).sum())
            except Exception as exc:
                logger.debug("Failed computing velocity features: %s", exc)

    is_new_account = 1.0 if (velocity_24h == 0.0) else 0.0
    currency_encoded = float(abs(hash(tx.currency)) % 20)

    return {
        "amount_usd": amount,
        "log_amount": log_amount,
        "is_high_value": is_high_value,
        "is_very_high_value": is_very_high_value,
        "is_structuring": is_structuring,
        "amount_to_cmax_ratio": amount_to_cmax_ratio,
        "urgency": urgency,
        "corridor_risk": corridor_risk,
        "is_cross_border": is_cross_border,
        "account_velocity_1h": velocity_1h,
        "account_velocity_24h": velocity_24h,
        "is_new_account": is_new_account,
        "currency_encoded": currency_encoded,
    }
