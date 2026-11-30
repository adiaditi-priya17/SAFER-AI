
"""
Layer 1: I receive payment data, validate it, and prepare useful features for ML risk scoring.
"""

# I use this import to support modern Python type hints.
from __future__ import annotations

# I use dataclass to create a class that can store transaction details easily.
# field helps me define default values for class attributes.
from dataclasses import dataclass, field

# I use datetime to work with dates and times.
# timezone helps me store timestamps in UTC.
from datetime import datetime, timezone

# I use logging to record messages and errors while the program runs.
import logging

# I use math for mathematical operations such as logarithms.
import math

# I use Any when a value can have different data types.
# Optional means a value can also be None.
from typing import Any, Optional

# I use uuid to generate unique transaction IDs when one is not provided.
import uuid

# I use dateutil to convert timestamp strings into Python datetime objects.
import dateutil.parser

# I use pandas to work with transaction history stored in tables.
import pandas as pd

# I import load_config to read settings from YAML configuration files.
from safer_ai.utils import load_config


# I create a logger so I can record useful information and errors.
logger = logging.getLogger(__name__)


@dataclass
class TransactionRequest:
    """
    I use this class to store payment information in a standard format.

    It contains sender details, receiver details, payment amount,
    currency, time limits, cost limits, and other payment information.
    """

    # I store the unique ID of the transaction.
    tx_id: str

    # I store the ID of the person or institution sending the money.
    sender_id: str

    # I store the ID of the person or institution receiving the money.
    receiver_id: str

    # I store the sender's country code, such as IN for India.
    sender_jurisdiction: str

    # I store the receiver's country code, such as US for the United States.
    receiver_jurisdiction: str

    # I store the transaction amount in USD equivalent.
    amount: float

    # I store the original currency code, such as USD or EUR.
    currency: str

    # I store the maximum acceptable settlement time in seconds.
    t_max: float

    # I store the maximum acceptable transaction cost in USD.
    c_max: float

    # I store the full legal name of the person or organization sending money.
    originator_name: str

    # I store the sender's registered address.
    originator_address: str

    # I store the full legal name of the person or organization receiving money.
    beneficiary_name: str

    # I store the receiver's registered address.
    beneficiary_address: str

    # I store the reason or purpose for making the payment.
    purpose: str

    # I store the date and time when the payment instruction was created.
    timestamp: datetime

    # I store the sender institution's LEI if one is available.
    # I use an empty string as the default when no LEI is provided.
    lei: str = field(default="")


def validate_iso20022(tx_dict: dict[str, Any]) -> TransactionRequest:
    """
    I use this function to validate incoming payment information.

    I check whether required fields are present, verify important values,
    convert data into the correct formats, and create a TransactionRequest.
    """

    # I list all the fields that must be present in a payment request.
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

    # I find fields that are missing or have a None value.
    missing = [f for f in required_fields if f not in tx_dict or tx_dict[f] is None]

    # I stop processing if any required field is missing.
    if missing:
        raise ValueError(f"Missing required ISO 20022 payment fields: {', '.join(missing)}")

    # I convert the transaction amount into a floating-point number.
    try:
        amount = float(tx_dict["amount"])
    except (TypeError, ValueError):
        # I show an error if the amount cannot be converted into a number.
        raise ValueError(f"Amount must be a valid number, got {tx_dict['amount']}")

    # I make sure the payment amount is greater than zero.
    if amount <= 0:
        raise ValueError(f"Amount must be strictly positive (> 0), got {amount}")

    # I convert the maximum settlement time into a floating-point number.
    try:
        t_max = float(tx_dict["t_max"])
    except (TypeError, ValueError):
        # I show an error if the settlement time is not a valid number.
        raise ValueError(f"t_max must be a valid number, got {tx_dict['t_max']}")

    # I make sure the maximum settlement time is positive.
    if t_max <= 0:
        raise ValueError(f"Max latency t_max must be strictly positive (> 0), got {t_max}")

    # I convert the maximum transaction cost into a floating-point number.
    try:
        c_max = float(tx_dict["c_max"])
    except (TypeError, ValueError):
        # I show an error if the maximum cost is not a valid number.
        raise ValueError(f"c_max must be a valid number, got {tx_dict['c_max']}")

    # I make sure the maximum transaction cost is positive.
    if c_max <= 0:
        raise ValueError(f"Max cost c_max must be strictly positive (> 0), got {c_max}")

    # I clean the sender's country code by removing spaces and using uppercase.
    sender_jur = str(tx_dict["sender_jurisdiction"]).strip().upper()

    # I clean the receiver's country code in the same way.
    receiver_jur = str(tx_dict["receiver_jurisdiction"]).strip().upper()

    # I check that the sender's country code contains exactly two letters.
    if len(sender_jur) != 2 or not sender_jur.isalpha():
        raise ValueError(f"sender_jurisdiction must be a 2-letter ISO code, got '{sender_jur}'")

    # I check that the receiver's country code contains exactly two letters.
    if len(receiver_jur) != 2 or not receiver_jur.isalpha():
        raise ValueError(f"receiver_jurisdiction must be a 2-letter ISO code, got '{receiver_jur}'")

    # I read the transaction ID if it was provided.
    raw_tx_id = tx_dict.get("tx_id")

    # I use the provided ID, or generate a new ID if it is missing or empty.
    tx_id = str(raw_tx_id).strip() if raw_tx_id else f"tx_{uuid.uuid4().hex[:12]}"

    # I read the transaction timestamp from the incoming payment data.
    raw_ts = tx_dict.get("timestamp")

    # I use the current UTC time if no timestamp was provided.
    if raw_ts is None:
        ts = datetime.now(timezone.utc)

    # I use the existing datetime value if the timestamp is already a datetime object.
    elif isinstance(raw_ts, datetime):

        # I attach UTC timezone information if the datetime has no timezone.
        ts = raw_ts if raw_ts.tzinfo else raw_ts.replace(tzinfo=timezone.utc)

    # I check whether the timestamp was provided as a string.
    elif isinstance(raw_ts, str):
        try:
            # I convert the timestamp string into a datetime object.
            parsed_dt = dateutil.parser.isoparse(raw_ts)

            # I attach UTC if the parsed timestamp does not contain timezone information.
            ts = parsed_dt if parsed_dt.tzinfo else parsed_dt.replace(tzinfo=timezone.utc)

        except Exception:
            # I stop processing if the timestamp string cannot be parsed.
            raise ValueError(f"Invalid timestamp format: '{raw_ts}'")

    else:
        # I use the current UTC time if the timestamp has an unsupported data type.
        ts = datetime.now(timezone.utc)

    # I read the LEI and remove any unnecessary spaces.
    lei = str(tx_dict.get("lei", "")).strip()

    # I create and return a standardized transaction object.
    return TransactionRequest(

        # I store the transaction ID.
        tx_id=tx_id,

        # I store the sender ID after converting it to a string and removing spaces.
        sender_id=str(tx_dict["sender_id"]).strip(),

        # I store the receiver ID after cleaning it.
        receiver_id=str(tx_dict["receiver_id"]).strip(),

        # I store the cleaned sender country code.
        sender_jurisdiction=sender_jur,

        # I store the cleaned receiver country code.
        receiver_jurisdiction=receiver_jur,

        # I store the validated payment amount.
        amount=amount,

        # I store the currency code in uppercase.
        currency=str(tx_dict["currency"]).strip().upper(),

        # I store the validated maximum settlement time.
        t_max=t_max,

        # I store the validated maximum transaction cost.
        c_max=c_max,

        # I store the sender's name after removing extra spaces.
        originator_name=str(tx_dict["originator_name"]).strip(),

        # I store the sender's address, or an empty string if it is missing.
        originator_address=str(tx_dict.get("originator_address", "")).strip(),

        # I store the receiver's name after removing extra spaces.
        beneficiary_name=str(tx_dict["beneficiary_name"]).strip(),

        # I store the receiver's address, or an empty string if it is missing.
        beneficiary_address=str(tx_dict.get("beneficiary_address", "")).strip(),

        # I store the payment purpose after removing extra spaces.
        purpose=str(tx_dict["purpose"]).strip(),

        # I store the validated transaction timestamp.
        timestamp=ts,

        # I store the LEI if it was provided.
        lei=lei,
    )


def _lookup_corridor_risk(
    sender: str, receiver: str, corridors_cfg: Optional[dict[str, Any]] = None
) -> float:
    """
    I use this function to find the base risk score for a sender-receiver country pair.

    I read the country-pair risk from corridors.yaml.
    """

    # I load the corridor configuration if it was not passed to this function.
    if corridors_cfg is None:
        try:
            corridors_cfg = load_config("config/corridors.yaml")

        except Exception:
            # I use an empty configuration if the YAML file cannot be loaded.
            corridors_cfg = {}

    # I get the complete corridor information from the configuration.
    corridors = corridors_cfg.get("corridors", {})

    # I find the risk settings for the sender's country.
    sender_block = corridors.get(sender)

    # I check whether the sender's country has its own configuration.
    if isinstance(sender_block, dict):

        # I return the specific risk score for this sender-receiver country pair.
        if receiver in sender_block and "risk_score" in sender_block[receiver]:
            return float(sender_block[receiver]["risk_score"])

        # I return the sender country's default risk if no specific pair is configured.
        if "default" in sender_block and "risk_score" in sender_block["default"]:
            return float(sender_block["default"]["risk_score"])

    # I check whether the configuration contains a global default risk.
    default_block = corridors.get("default", {})

    # I return the global default risk when it is available.
    if isinstance(default_block, dict) and "default" in default_block:
        return float(default_block["default"].get("risk_score", 0.30))

    # I use 0.30 as the final fallback risk score.
    return 0.30


def build_features(
    tx: TransactionRequest,
    history_df: Optional[pd.DataFrame] = None,
    corridors_cfg: Optional[dict[str, Any]] = None,
) -> dict[str, float]:
    """
    I use this function to convert transaction information into numerical features.

    These features can be used by a machine learning model to identify
    risky payments and unusual transaction patterns.
    """

    # I convert the transaction amount into a floating-point number.
    amount = float(tx.amount)

    # I calculate the natural logarithm of the amount to reduce the effect of very large values.
    log_amount = float(math.log1p(max(0.0, amount)))

    # I mark the transaction as high-value if its amount is greater than $10,000.
    is_high_value = 1.0 if amount > 10000.0 else 0.0

    # I mark the transaction as very high-value if its amount is greater than $100,000.
    is_very_high_value = 1.0 if amount > 100000.0 else 0.0

    # I flag amounts between $8,000 and $9,999 as possible structuring patterns.
    is_structuring = 1.0 if (8000.0 <= amount <= 9999.0) else 0.0

    # I calculate how large the payment is compared with its maximum allowed cost.
    amount_to_cmax_ratio = float(amount / tx.c_max) if tx.c_max > 0 else 0.0

    # I calculate urgency using the inverse of the maximum settlement time.
    # A smaller allowed settlement time produces a higher urgency value.
    urgency = float(1.0 / max(tx.t_max, 1.0))

    # I look up the base risk score for the sender and receiver countries.
    corridor_risk = _lookup_corridor_risk(
        tx.sender_jurisdiction, tx.receiver_jurisdiction, corridors_cfg
    )

    # I mark the transaction as cross-border if the sender and receiver countries differ.
    is_cross_border = 1.0 if (tx.sender_jurisdiction != tx.receiver_jurisdiction) else 0.0

    # I start both transaction velocity counters at zero.
    velocity_1h = 0.0
    velocity_24h = 0.0

    # I calculate transaction velocity only when transaction history is available.
    if history_df is not None and not history_df.empty:

        # I check that the history table contains the sender ID and timestamp columns.
        if "sender_id" in history_df.columns and "timestamp" in history_df.columns:
            try:
                # I select only historical transactions belonging to this sender.
                sender_txs = history_df[history_df["sender_id"] == tx.sender_id]

                # I continue only if I found previous transactions for this sender.
                if not sender_txs.empty:

                    # I convert historical timestamps into UTC datetime values.
                    sender_ts = pd.to_datetime(sender_txs["timestamp"], utc=True)

                    # I convert the current transaction timestamp into UTC.
                    ref_ts = pd.to_datetime(tx.timestamp, utc=True)

                    # I calculate how many hours before the current transaction each old transaction occurred.
                    diff_hours = (ref_ts - sender_ts).dt.total_seconds() / 3600.0

                    # I count this sender's transactions from the previous hour.
                    velocity_1h = float(((diff_hours >= 0.0) & (diff_hours <= 1.0)).sum())

                    # I count this sender's transactions from the previous 24 hours.
                    velocity_24h = float(((diff_hours >= 0.0) & (diff_hours <= 24.0)).sum())

            except Exception as exc:
                # I record a debug message if transaction velocity cannot be calculated.
                logger.debug("Failed computing velocity features: %s", exc)

    # I mark the account as new when no transaction was found in the previous 24 hours.
    is_new_account = 1.0 if (velocity_24h == 0.0) else 0.0

    # I convert the currency into a numeric value using its hash.
    currency_encoded = float(abs(hash(tx.currency)) % 20)

    # I return all calculated features as a dictionary of numeric values.
    return {
        # I store the original transaction amount.
        "amount_usd": amount,

        # I store the logarithm of the transaction amount.
        "log_amount": log_amount,

        # I store whether the payment is above $10,000.
        "is_high_value": is_high_value,

        # I store whether the payment is above $100,000.
        "is_very_high_value": is_very_high_value,

        # I store whether the amount falls in the configured structuring range.
        "is_structuring": is_structuring,

        # I store the ratio between the payment amount and maximum allowed cost.
        "amount_to_cmax_ratio": amount_to_cmax_ratio,

        # I store the urgency score.
        "urgency": urgency,

        # I store the risk score for the country pair.
        "corridor_risk": corridor_risk,

        # I store whether the payment crosses country borders.
        "is_cross_border": is_cross_border,

        # I store the sender's transaction count in the previous hour.
        "account_velocity_1h": velocity_1h,

        # I store the sender's transaction count in the previous 24 hours.
        "account_velocity_24h": velocity_24h,

        # I store whether the sender has no transactions in the previous 24 hours.
        "is_new_account": is_new_account,

        # I store the numeric currency encoding.
        "currency_encoded": currency_encoded,
    }
