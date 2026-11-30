
"""
Layer 3: I calculate transaction risk using machine learning,
detect fraud using predefined rules, and make a payment decision.

My possible decisions are:
1. auto_approve
2. manual_review
3. reject
"""

# I use this import to support modern Python type annotations.
from __future__ import annotations

# I use csv to read flagged wallets and identifiers from CSV files.
import csv

# I use dataclass to create a class for storing the final risk assessment.
# field helps me define default values for class attributes.
from dataclasses import dataclass, field

# I use json to read feature names stored in a JSON file.
import json

# I use logging to record warnings and information about model operations.
import logging

# I use Path to work with file and directory paths.
from pathlib import Path

# I use Any for flexible data types and Optional for values that can be None.
from typing import Any, Optional

# I use pandas to filter and analyze transaction history.
import pandas as pd

# I import TransactionRequest to receive standardized transaction data from Layer 1.
from safer_ai.layer1_input import TransactionRequest

# I import Route because a transaction may have a selected payment route.
from safer_ai.layer3_routing import Route

# I import functions that help me load the ML model,
# check whether the model exists, and predict transaction risk.
from safer_ai.models.inference import load_model, model_exists, predict_risk

# I import ROOT_DIR to locate project files.
# I import load_config to read settings from YAML files.
from safer_ai.utils import ROOT_DIR, load_config


# I create a logger to record messages from this module.
logger = logging.getLogger(__name__)


@dataclass
class RiskAssessment:
    """
    I use this class to store the final risk assessment of a transaction.

    It contains the risk score, final decision, fraud information,
    and the most important features used by the ML model.
    """

    # I store the ML risk score, called rho.
    # The expected range is from 0.0 (low risk) to 1.0 (high risk).
    rho: float

    # I store the final payment decision:
    # auto_approve, manual_review, or reject.
    decision: str

    # I store whether my rule-based fraud detector found suspicious activity.
    fraud_flag: bool

    # I store the explanations for detected fraud patterns.
    # I use an empty list if no fraud reasons are found.
    fraud_reasons: list[str] = field(default_factory=list)

    # I store the most important features contributing to the ML prediction.
    # I use an empty dictionary if feature importance is unavailable.
    feature_importance: dict[str, float] = field(default_factory=dict)


class RiskScorer:
    """
    I use this class to manage the machine learning risk model.

    It loads the trained model, feature scaler, and feature names.
    It then uses them to predict the risk score rho.
    """

    def __init__(
        self,
        # I allow the developer to provide a custom model file path.
        model_path: Optional[str | Path] = None,

        # I allow the developer to provide a custom scaler file path.
        scaler_path: Optional[str | Path] = None,

        # I allow the developer to provide a custom feature names file path.
        feature_names_path: Optional[str | Path] = None,
    ) -> None:
        """
        I initialize the risk scorer and load the ML files if available.
        """

        # I start with an empty configuration dictionary.
        ml_cfg = {}

        try:
            # I load the machine learning settings from config/ml.yaml.
            ml_cfg = load_config("config/ml.yaml")
        except Exception:
            # I continue with an empty configuration if loading fails.
            pass

        # I get the output settings from the ML configuration.
        out_cfg = ml_cfg.get("output", {})

        # I select the model path provided by the developer.
        # If no custom path exists, I use the configured or default path.
        m_path = model_path or out_cfg.get("model_path", "models/risk_model.pkl")

        # I select the feature scaler path.
        s_path = scaler_path or out_cfg.get("scaler_path", "models/feature_scaler.pkl")

        # I select the feature names JSON path.
        f_path = feature_names_path or out_cfg.get("feature_names_path", "models/feature_names.json")

        # I initialize the ML model as None because it has not been loaded yet.
        self._model = None

        # I initialize the feature scaler as None.
        self._scaler = None

        # I create an empty list to store the model's expected feature names.
        self._feature_names: list[str] = []

        # I use this variable to remember whether I have already shown
        # the warning about using the fallback risk score.
        self._fallback_warned: bool = False

        # I check whether the trained ML model file exists.
        if model_exists(m_path):
            try:
                # I load the trained model into memory.
                self._model = load_model(m_path)

                # I record that the model was loaded successfully.
                logger.info("RiskScorer successfully loaded model from %s", m_path)

            except Exception as exc:
                # I record a warning if the model cannot be loaded.
                logger.warning("Could not load risk model from %s: %s", m_path, exc)

        # I load the scaler only when a custom or configured scaler path exists.
        if scaler_path or out_cfg.get("scaler_path"):

            # I convert the scaler path into a Path object.
            sp = Path(s_path)

            # I convert a relative path into an absolute project path.
            if not sp.is_absolute():
                sp = ROOT_DIR / sp

            # I check whether the scaler file exists.
            if sp.is_file():
                try:
                    # I load the trained feature scaler.
                    self._scaler = load_model(sp)

                except Exception as exc:
                    # I record a warning if the scaler cannot be loaded.
                    logger.warning("Could not load scaler from %s: %s", sp, exc)

        # I convert the feature names path into a Path object.
        fp = Path(f_path)

        # I convert a relative feature names path into an absolute path.
        if not fp.is_absolute():
            fp = ROOT_DIR / fp

        # I check whether the feature names JSON file exists.
        if fp.is_file():
            try:
                # I open the JSON file in read mode.
                with open(fp, "r", encoding="utf-8") as f:

                    # I load the feature names into my list.
                    self._feature_names = json.load(f)

            except Exception as exc:
                # I record a warning if the feature names cannot be loaded.
                logger.warning("Could not load feature names from %s: %s", fp, exc)

    def predict(self, features: dict[str, float]) -> float:
        """
        I use this method to predict the transaction's risk score rho.

        If the ML model is unavailable, I return a default score of 0.50.
        """

        # I check whether the trained ML model was successfully loaded.
        if self._model is None:

            # I show the fallback warning only once.
            if not self._fallback_warned:
                logger.warning("No ML risk model loaded; defaulting rho to 0.50")

                # I remember that the warning has already been displayed.
                self._fallback_warned = True

            # I return a medium risk score when the model is unavailable.
            return 0.50

        # I pass the model, scaler, expected feature names,
        # and transaction features to the prediction function.
        return predict_risk(self._model, self._scaler, self._feature_names, features)

    def get_feature_importance(self) -> dict[str, float]:
        """
        I use this method to find which features contribute most
        to the ML model's risk prediction.
        """

        # I return an empty dictionary if the model was not loaded.
        if self._model is None:
            return {}

        # I try to read feature_importances_ from the trained model.
        # Not every type of ML model provides this attribute.
        importances = getattr(self._model, "feature_importances_", None)

        # I continue only if feature importance values and feature names exist.
        if importances is not None and self._feature_names:
            try:
                # I connect each feature name with its importance value.
                pairs = zip(self._feature_names, importances)

                # I sort the features from highest importance to lowest.
                sorted_pairs = sorted(pairs, key=lambda x: float(x[1]), reverse=True)

                # I return only the top 10 features.
                # I round each importance value to four decimal places.
                return {name: round(float(imp), 4) for name, imp in sorted_pairs[:10]}

            except Exception:
                # I return an empty dictionary if importance processing fails.
                return {}

        # I return an empty dictionary if importance information is unavailable.
        return {}


class FraudDetector:
    """
    I use this class to detect suspicious transactions using fixed rules.

    Unlike the ML model, these rules check specific conditions,
    such as unusual transaction amounts and unusually frequent payments.
    """

    def __init__(self, ml_cfg: Optional[dict[str, Any]] = None) -> None:
        """
        I initialize the fraud detection rules using ml.yaml.
        """

        # I load the ML configuration if the developer did not provide one.
        if ml_cfg is None:
            try:
                ml_cfg = load_config("config/ml.yaml")
            except Exception:
                # I use an empty dictionary if the configuration cannot be loaded.
                ml_cfg = {}

        # I read the fraud_rules section if it exists as a dictionary.
        # Otherwise, I use the main configuration dictionary.
        rules = ml_cfg.get("fraud_rules") if isinstance(ml_cfg.get("fraud_rules"), dict) else ml_cfg

        # I set the minimum transaction amount for the structuring rule.
        # The default value is $8,000.
        self.structuring_low = float(rules.get("structuring_low_usd", 8000.0))

        # I set the maximum transaction amount for the structuring rule.
        # The default value is $9,999.
        self.structuring_high = float(rules.get("structuring_high_usd", 9999.0))

        # I set the time window used to detect unusually frequent transactions.
        self.velocity_window_hours = float(rules.get("velocity_window_hours", 1.0))

        # I set the maximum allowed transaction count within the time window.
        self.velocity_max_count = int(rules.get("velocity_max_count", 3))

        # I create a set to store suspicious wallet addresses and entity IDs.
        # I use a set to make membership checks efficient.
        self._flagged_wallets: set[str] = set()

        # I load flagged wallets and identifiers from the configured CSV file.
        self._load_flagged_wallets(rules.get("flagged_wallets_file"))

    def _load_flagged_wallets(self, file_path: Optional[str]) -> None:
        """
        I load wallet addresses and entity IDs that should be flagged.
        """

        # I create the path to the configured file.
        # If no custom file is provided, I use sanctions.csv.
        target = ROOT_DIR / (file_path or "data/compliance/sanctions.csv")

        # I stop if the file does not exist.
        if not target.is_file():
            return

        try:
            # I open the CSV file for reading.
            with open(target, "r", encoding="utf-8") as f:

                # I read each CSV row as a dictionary.
                reader = csv.DictReader(f)

                # I process every record in the file.
                for row in reader:

                    # I read wallet addresses and split them using |.
                    wallets = row.get("wallet_addresses", "").split("|")

                    # I process each wallet address separately.
                    for w in wallets:

                        # I remove spaces and convert the wallet to lowercase.
                        w_clean = w.strip().lower()

                        # I store the wallet only if it is not empty.
                        if w_clean:
                            self._flagged_wallets.add(w_clean)

                    # I read the entity ID and clean it.
                    eid = row.get("entity_id", "").strip().lower()

                    # I store the entity ID if it is available.
                    if eid:
                        self._flagged_wallets.add(eid)

        except Exception as exc:
            # I record a warning if the flagged wallet file cannot be read.
            logger.warning("Could not read flagged wallets: %s", exc)

    def check(
        self,
        # I receive the transaction that I want to check for fraud.
        tx: TransactionRequest,

        # I optionally receive historical transactions for velocity analysis.
        history_df: Optional[pd.DataFrame] = None,
    ) -> tuple[bool, list[str]]:
        """
        I check a transaction for suspicious patterns.

        I look for:
        1. Possible structuring.
        2. Unusually frequent transactions.
        3. High-value payments with no recent history.
        4. Known suspicious wallet addresses or identifiers.

        I return whether fraud rules were triggered and the reasons.
        """

        # I create an empty list to store all detected fraud reasons.
        flags: list[str] = []

        # ---------------------------------------------------------
        # 1. STRUCTURING CHECK
        # ---------------------------------------------------------

        # I check whether the transaction amount falls inside
        # the configured structuring range.
        if self.structuring_low <= tx.amount <= self.structuring_high:

            # I record a warning when the amount falls inside that range.
            flags.append(
                f"Structuring detected: amount ${tx.amount:,.2f} sits in CTR avoidance band "
                f"[${self.structuring_low:,.0f}, ${self.structuring_high:,.0f}]"
            )

        # ---------------------------------------------------------
        # 2. TRANSACTION VELOCITY CHECK
        # ---------------------------------------------------------

        # I initially set the one-hour transaction count to zero.
        v_1h = 0

        # I initially set the 24-hour transaction count to zero.
        v_24h = 0

        # I calculate velocity only if transaction history is available.
        if history_df is not None and not history_df.empty:

            # I check that the history table has the required columns.
            if "sender_id" in history_df.columns and "timestamp" in history_df.columns:

                # I select historical transactions belonging to this sender.
                sender_txs = history_df[history_df["sender_id"] == tx.sender_id]

                # I continue only if the sender has historical transactions.
                if not sender_txs.empty:

                    # I convert historical timestamps into UTC datetime values.
                    ts = pd.to_datetime(sender_txs["timestamp"], utc=True)

                    # I convert the current transaction timestamp into UTC.
                    ref_ts = pd.to_datetime(tx.timestamp, utc=True)

                    # I calculate how many hours before the current transaction
                    # each historical transaction occurred.
                    diff_h = (ref_ts - ts).dt.total_seconds() / 3600.0

                    # I count transactions within the configured time window.
                    v_1h = int(((diff_h >= 0.0) & (diff_h <= self.velocity_window_hours)).sum())

                    # I count transactions within the previous 24 hours.
                    v_24h = int(((diff_h >= 0.0) & (diff_h <= 24.0)).sum())

        # I check whether the sender exceeded the allowed transaction count.
        if v_1h > self.velocity_max_count:

            # I record a warning when too many transactions were submitted.
            flags.append(
                f"Velocity burst: sender {tx.sender_id} submitted {v_1h} transactions in 1h "
                f"(threshold: {self.velocity_max_count})"
            )

        # ---------------------------------------------------------
        # 3. NEW ACCOUNT / HIGH-VALUE CHECK
        # ---------------------------------------------------------

        # I flag a high-value transaction if no transactions
        # from this sender appear in the previous 24 hours.
        if v_24h == 0 and tx.amount > 5000.0:

            # I record the suspicious high-value transaction.
            flags.append(
                f"New account high-value anomaly: ${tx.amount:,.2f} transfer with zero history in last 24h"
            )

        # ---------------------------------------------------------
        # 4. FLAGGED WALLET / IDENTIFIER CHECK
        # ---------------------------------------------------------

        # I check both the sender ID and receiver ID against my flagged set.
        for test_id in (tx.sender_id, tx.receiver_id):

            # I convert the ID to lowercase and check whether it is flagged.
            if test_id.strip().lower() in self._flagged_wallets:

                # I record a warning when a known flagged identifier is found.
                flags.append(f"Flagged wallet address or identifier match: {test_id}")

        # I return True if at least one fraud rule was triggered.
        # I also return the list explaining which rules were triggered.
        return len(flags) > 0, flags


def assess_risk(
    # I receive the validated transaction from Layer 1.
    tx: TransactionRequest,

    # I receive the selected payment route, if one exists.
    route: Optional[Route],

    # I receive the numerical features created by the feature engineering stage.
    features: dict[str, float],

    # I receive the ML risk scorer that predicts rho.
    scorer: RiskScorer,

    # I receive the rule-based fraud detector.
    detector: FraudDetector,

    # I receive the approval and rejection thresholds.
    thresholds: dict[str, Any],

    # I receive system flags that can enable or disable certain checks.
    flags: dict[str, Any],
) -> RiskAssessment:
    """
    I calculate the final risk score and choose the payment decision.

    My decisions are:
    - auto_approve: Low risk and no fraud rule triggered.
    - manual_review: Medium risk or a fraud rule triggered.
    - reject: Risk score is above the rejection threshold.
    """

    # ---------------------------------------------------------
    # 1. MACHINE LEARNING RISK PREDICTION
    # ---------------------------------------------------------

    # I check whether the ML risk gate has been disabled.
    if flags.get("disable_risk_gate"):

        # I use a risk score of zero when this gate is disabled.
        rho = 0.0

    else:

        # I ask the ML model to predict the transaction's risk score.
        # I convert the returned value into a floating-point number.
        rho = float(scorer.predict(features))

    # ---------------------------------------------------------
    # 2. RULE-BASED FRAUD DETECTION
    # ---------------------------------------------------------

    # I check whether rule-based fraud detection has been disabled.
    if flags.get("disable_fraud"):

        # I mark fraud as not detected and use an empty reasons list.
        fraud_flag, fraud_reasons = False, []

    else:

        # I run the fraud detector against the transaction.
        # The current code passes None instead of historical transaction data.
        fraud_flag, fraud_reasons = detector.check(tx, None)

    # ---------------------------------------------------------
    # 3. RISK THRESHOLD SETTINGS
    # ---------------------------------------------------------

    # I read the automatic approval threshold.
    # I use 0.30 if no threshold is configured.
    tau_a = float(thresholds.get("tau_a", 0.30))

    # I read the rejection threshold.
    # I use 0.70 if no threshold is configured.
    tau_r = float(thresholds.get("tau_r", 0.70))

    # ---------------------------------------------------------
    # 4. FINAL PAYMENT DECISION
    # ---------------------------------------------------------

    # I check the rejection condition first.
    # A risk score above tau_r results in rejection.
    if rho > tau_r:
        decision = "reject"

    # If rejection does not apply, I check for fraud or medium risk.
    # Either condition sends the transaction for manual review.
    elif fraud_flag or rho > tau_a:
        decision = "manual_review"

    # I approve automatically if neither rejection nor manual review applies.
    else:
        decision = "auto_approve"

    # ---------------------------------------------------------
    # 5. RETURN FINAL RISK ASSESSMENT
    # ---------------------------------------------------------

    # I create and return the complete risk assessment object.
    return RiskAssessment(

        # I store the risk score rounded to four decimal places.
        rho=round(rho, 4),

        # I store the final decision.
        decision=decision,

        # I store whether any fraud rule was triggered.
        fraud_flag=fraud_flag,

        # I store explanations for the detected fraud patterns.
        fraud_reasons=fraud_reasons,

        # I store the most important features from the ML model.
        feature_importance=scorer.get_feature_importance(),
    )
