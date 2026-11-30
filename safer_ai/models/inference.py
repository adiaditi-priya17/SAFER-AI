"""
Inference module for real-time risk scoring and ML prediction.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Optional

import joblib
import numpy as np

from safer_ai.utils import ROOT_DIR

logger = logging.getLogger(__name__)


def model_exists(model_path: str | Path) -> bool:
    """
    Check if a model artifact exists on disk.

    Args:
        model_path: Absolute or ROOT_DIR-relative path.

    Returns:
        True if the file exists, False otherwise.
    """
    p = Path(model_path)
    if not p.is_absolute():
        p = ROOT_DIR / p
    return p.is_file()


def load_model(model_path: str | Path) -> Any:
    """
    Deserialize and load a scikit-learn or XGBoost model artifact using joblib.

    Args:
        model_path: File path to the persisted model.

    Returns:
        Deserialized model estimator.

    Raises:
        FileNotFoundError: If the model file is not found.
    """
    p = Path(model_path)
    if not p.is_absolute():
        p = ROOT_DIR / p

    if not p.is_file():
        raise FileNotFoundError(f"Trained model artifact not found at {p}")

    logger.debug("Loading model from %s", p)
    return joblib.load(p)


def predict_risk(
    model: Any,
    scaler: Optional[Any],
    feature_names: list[str],
    features: dict[str, float],
) -> float:
    """
    Calculate risk probability rho in [0.0, 1.0] for a given feature dictionary.

    Extracts features in exact feature_names order, imputes 0.0 for any missing values,
    applies the scaler if present, and invokes predict_proba.

    Args:
        model: Trained estimator with predict_proba or decision_function.
        scaler: Fitted scaler (e.g. StandardScaler) or None.
        feature_names: Ordered list of feature names expected by the model.
        features: Key-value dictionary of numeric features.

    Returns:
        Predicted probability of illicit/fraudulent transaction (class 1).
    """
    if model is None:
        logger.warning("No model available for inference, returning default risk score 0.50")
        return 0.50

    if not feature_names:
        # If feature names not specified, take sorted features dict keys
        feature_names = sorted(features.keys())

    # Build 2D feature matrix [1, n_features]
    vector = [float(features.get(name, 0.0)) for name in feature_names]
    x_mat = np.array([vector], dtype=np.float32)

    # Scale if scaler is available
    if scaler is not None:
        try:
            x_mat = scaler.transform(x_mat)
        except Exception as exc:
            logger.warning("Scaler transformation failed, proceeding with unscaled data: %s", exc)

    # Predict positive class probability
    try:
        if hasattr(model, "predict_proba"):
            probs = model.predict_proba(x_mat)
            if probs.ndim == 2 and probs.shape[1] >= 2:
                prob = float(probs[0, 1])
            else:
                prob = float(probs[0, 0])
        elif hasattr(model, "decision_function"):
            score = float(model.decision_function(x_mat)[0])
            # Sigmoid mapping for margin
            prob = float(1.0 / (1.0 + np.exp(-score)))
        else:
            pred = float(model.predict(x_mat)[0])
            prob = max(0.0, min(1.0, pred))

        return round(float(np.clip(prob, 0.0, 1.0)), 4)
    except Exception as exc:
        logger.error("Error during model inference: %s", exc)
        return 0.50
