"""
Model training and evaluation pipeline for SAFER-AI risk scoring.

Supports Elliptic Bitcoin Dataset and IBM AML HI-Small transactions.
Implements time-based splits to prevent future data leakage.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Optional

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import auc, confusion_matrix, f1_score, precision_recall_curve, precision_score, recall_score
from sklearn.preprocessing import StandardScaler

from safer_ai.utils import ROOT_DIR, load_config, set_seed

logger = logging.getLogger(__name__)


def evaluate_model(
    model: Any,
    X_test: np.ndarray | pd.DataFrame,
    y_test: np.ndarray | pd.Series,
    scaler: Optional[Any] = None,
) -> dict[str, Any]:
    """
    Evaluate trained classifier on held-out test data.

    Args:
        model: Trained model with predict_proba or decision_function.
        X_test: Feature matrix of shape (n_samples, n_features).
        y_test: Ground-truth binary target labels (0=licit, 1=illicit).
        scaler: Optional fitted StandardScaler.

    Returns:
        Dictionary of performance metrics: precision, recall, pr_auc, fpr, f1,
        n_test, n_positive_test.
    """
    if scaler is not None:
        try:
            X_eval = scaler.transform(X_test)
        except Exception:
            X_eval = np.array(X_test)
    else:
        X_eval = np.array(X_test)

    y_true = np.array(y_test, dtype=int)

    # Inference probabilities
    if hasattr(model, "predict_proba"):
        probs = model.predict_proba(X_eval)
        if probs.ndim == 2 and probs.shape[1] >= 2:
            p1 = probs[:, 1]
        else:
            p1 = probs[:, 0]
    elif hasattr(model, "decision_function"):
        scores = model.decision_function(X_eval)
        p1 = 1.0 / (1.0 + np.exp(-scores))
    else:
        p1 = np.clip(model.predict(X_eval), 0.0, 1.0)

    y_pred = (p1 >= 0.50).astype(int)

    prec = float(precision_score(y_true, y_pred, zero_division=0))
    rec = float(recall_score(y_true, y_pred, zero_division=0))
    f1_val = float(f1_score(y_true, y_pred, zero_division=0))

    prec_curve, rec_curve, _ = precision_recall_curve(y_true, p1)
    pr_auc_val = float(auc(rec_curve, prec_curve))

    cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
    tn, fp, fn, tp = cm.ravel()
    fpr_val = float(fp / (fp + tn)) if (fp + tn) > 0 else 0.0

    return {
        "precision": round(prec, 4),
        "recall": round(rec, 4),
        "f1": round(f1_val, 4),
        "pr_auc": round(pr_auc_val, 4),
        "fpr": round(fpr_val, 4),
        "n_test": int(len(y_true)),
        "n_positive_test": int(y_true.sum()),
    }


def _load_elliptic_data(
    elliptic_dir: Path,
    train_fraction: float,
    max_rows: Optional[int] = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Load and process Elliptic transaction data using a time-based train/test split.
    """
    classes_path = elliptic_dir / "elliptic_txs_classes.csv"
    features_path = elliptic_dir / "elliptic_txs_features.csv"

    if not classes_path.is_file() or not features_path.is_file():
        raise FileNotFoundError(
            f"Elliptic dataset missing at {elliptic_dir}. "
            "Please ensure elliptic_txs_classes.csv and elliptic_txs_features.csv are present."
        )

    logger.info("Loading Elliptic classes from %s", classes_path)
    df_classes = pd.read_csv(classes_path)
    # class=1 -> illicit (1), class=2 -> licit (0), "unknown" -> drop
    df_classes = df_classes[df_classes["class"].isin(["1", "2", 1, 2])].copy()
    df_classes["label"] = df_classes["class"].astype(str).map({"1": 1, "2": 0})
    df_classes["txId"] = df_classes["txId"].astype(str)

    logger.info("Loading Elliptic features from %s", features_path)
    # col 0: txId, col 1: timestep, cols 2-167: local & aggregate features
    df_features = pd.read_csv(features_path, header=None, nrows=max_rows)
    df_features[0] = df_features[0].astype(str)
    df_features.rename(columns={0: "txId", 1: "timestep"}, inplace=True)

    # Inner join on txId
    merged = pd.merge(df_classes, df_features, on="txId", how="inner")
    if merged.empty:
        raise ValueError("Merged Elliptic dataset is empty after filtering unknown labels")

    # Sort deterministically by timestep
    merged.sort_values(by="timestep", inplace=True)

    # Feature mapping: standard schema + raw local features
    # Local feature 0 (col 2) approximates normalized transaction size
    feat_cols = [c for c in range(2, 168) if c in merged.columns]
    feature_rename = {c: f"f{c-2}" for c in feat_cols}
    merged.rename(columns=feature_rename, inplace=True)

    # Engineered common features
    col2_val = merged["f0"] if "f0" in merged.columns else 0.0
    merged["log_amount"] = np.abs(col2_val)
    merged["amount_usd"] = np.expm1(np.abs(col2_val))
    merged["is_high_value"] = (col2_val > 1.0).astype(float)
    merged["is_very_high_value"] = (col2_val > 2.0).astype(float)
    merged["is_structuring"] = 0.0
    merged["amount_to_cmax_ratio"] = 1.0
    merged["urgency"] = 0.5
    merged["corridor_risk"] = 0.1
    merged["is_cross_border"] = 0.5
    merged["account_velocity_1h"] = 0.0
    merged["account_velocity_24h"] = 0.0
    merged["is_new_account"] = 0.0
    merged["currency_encoded"] = 0.0

    # Time-based split on unique timesteps
    unique_timesteps = sorted(merged["timestep"].unique())
    n_train_timesteps = max(1, int(len(unique_timesteps) * train_fraction))
    train_timesteps = set(unique_timesteps[:n_train_timesteps])
    test_timesteps = set(unique_timesteps[n_train_timesteps:])

    if test_timesteps:
        assert max(train_timesteps) < min(test_timesteps), "Time-based split invariant violated"

    train_df = merged[merged["timestep"].isin(train_timesteps)].copy()
    test_df = merged[merged["timestep"].isin(test_timesteps)].copy()

    # Drop administrative columns
    drop_cols = ["txId", "class", "timestep"]
    train_df.drop(columns=[c for c in drop_cols if c in train_df.columns], inplace=True)
    test_df.drop(columns=[c for c in drop_cols if c in test_df.columns], inplace=True)

    return train_df, test_df


def _load_ibm_aml_data(
    ibm_dir: Path,
    train_fraction: float,
    max_rows: Optional[int] = 100000,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Load and process IBM AML HI-Small transaction data using time-based split.
    """
    csv_path = ibm_dir / "HI-Small_Trans.csv"
    if not csv_path.is_file():
        raise FileNotFoundError(
            f"IBM AML dataset missing at {csv_path}. Please place HI-Small_Trans.csv in {ibm_dir}."
        )

    logger.info("Loading IBM AML HI-Small from %s (max_rows: %s)", csv_path, max_rows)
    df = pd.read_csv(csv_path, nrows=max_rows)
    if "Is Laundering" not in df.columns:
        raise ValueError("Missing 'Is Laundering' column in IBM AML dataset")

    # Time sorting
    if "Timestamp" in df.columns:
        df["dt"] = pd.to_datetime(df["Timestamp"], errors="coerce")
        df.sort_values(by="dt", inplace=True)
        df.drop(columns=["dt", "Timestamp"], inplace=True)

    df["label"] = df["Is Laundering"].astype(int)

    # Feature engineering
    paid = pd.to_numeric(df["Amount Paid"], errors="coerce").fillna(0.0)
    received = pd.to_numeric(df["Amount Received"], errors="coerce").fillna(0.0)

    df["amount_usd"] = paid
    df["log_amount"] = np.log1p(np.maximum(0.0, paid))
    df["is_high_value"] = (paid > 10000.0).astype(float)
    df["is_very_high_value"] = (paid > 100000.0).astype(float)
    df["is_structuring"] = ((paid >= 8000.0) & (paid <= 9999.0)).astype(float)
    df["amount_to_cmax_ratio"] = 1.0
    df["urgency"] = 0.5
    df["corridor_risk"] = 0.1
    df["is_cross_border"] = (df["From Bank"] != df["To Bank"]).astype(float)
    df["account_velocity_1h"] = 0.0
    df["account_velocity_24h"] = 0.0
    df["is_new_account"] = 0.0
    df["currency_encoded"] = df["Payment Currency"].astype(str).apply(lambda c: float(abs(hash(c)) % 20))

    # Additional dataset-specific features
    df["log_amount_paid"] = np.log1p(np.maximum(0.0, paid))
    df["log_amount_received"] = np.log1p(np.maximum(0.0, received))
    df["amount_ratio"] = np.where(paid > 0, received / np.maximum(paid, 1e-4), 1.0)
    df["format_encoded"] = pd.factorize(df["Payment Format"])[0].astype(float)
    df["from_bank_hash"] = df["From Bank"].astype(str).apply(lambda b: float(abs(hash(b)) % 1000))
    df["to_bank_hash"] = df["To Bank"].astype(str).apply(lambda b: float(abs(hash(b)) % 1000))
    df["is_cross_bank"] = df["is_cross_border"]

    # Remove raw categorical columns
    cols_to_remove = [
        "From Bank",
        "Account",
        "To Bank",
        "Account.1",
        "Amount Received",
        "Receiving Currency",
        "Amount Paid",
        "Payment Currency",
        "Payment Format",
        "Is Laundering",
    ]
    df.drop(columns=[c for c in cols_to_remove if c in df.columns], inplace=True)

    # Time-based split: first train_fraction rows to train, remainder to test
    n_train = max(1, int(len(df) * train_fraction))
    train_df = df.iloc[:n_train].copy()
    test_df = df.iloc[n_train:].copy()

    return train_df, test_df


def train_model(config: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    """
    Train machine learning risk classification model according to configuration.

    Args:
        config: Configuration dictionary or None to load default config/ml.yaml.

    Returns:
        Evaluation metrics dictionary.

    Raises:
        FileNotFoundError: If neither Elliptic nor IBM AML datasets can be located.
    """
    if config is None:
        config = load_config("config/ml.yaml")

    model_cfg = config.get("model", {})
    data_cfg = config.get("data", {})
    out_cfg = config.get("output", {})

    seed = int(model_cfg.get("seed", 42))
    set_seed(seed)

    train_frac = float(data_cfg.get("train_fraction", 0.70))
    max_rows = data_cfg.get("max_rows", 100000)

    train_sets: list[pd.DataFrame] = []
    test_sets: list[pd.DataFrame] = []

    # 1. Load Elliptic if available
    elliptic_path = ROOT_DIR / data_cfg.get("elliptic_dir", "data/elliptic")
    if elliptic_path.is_dir() and (elliptic_path / "elliptic_txs_classes.csv").is_file():
        try:
            e_train, e_test = _load_elliptic_data(elliptic_path, train_frac, max_rows=max_rows)
            train_sets.append(e_train)
            test_sets.append(e_test)
            logger.info("Loaded Elliptic: train=%d, test=%d", len(e_train), len(e_test))
        except Exception as exc:
            logger.warning("Could not load Elliptic dataset: %s", exc)

    # 2. Load IBM AML if available
    ibm_path = ROOT_DIR / data_cfg.get("ibm_aml_dir", "data/ibm_aml")
    if ibm_path.is_dir() and (ibm_path / "HI-Small_Trans.csv").is_file():
        try:
            i_train, i_test = _load_ibm_aml_data(ibm_path, train_frac, max_rows=max_rows)
            train_sets.append(i_train)
            test_sets.append(i_test)
            logger.info("Loaded IBM AML: train=%d, test=%d", len(i_train), len(i_test))
        except Exception as exc:
            logger.warning("Could not load IBM AML dataset: %s", exc)

    if not train_sets:
        raise FileNotFoundError(
            "Neither Elliptic nor IBM AML datasets were found on disk. "
            "Please ensure files are downloaded into data/elliptic or data/ibm_aml."
        )

    # Concatenate and harmonize feature columns
    train_full = pd.concat(train_sets, ignore_index=True).fillna(0.0)
    test_full = pd.concat(test_sets, ignore_index=True).fillna(0.0)

    # Align columns between train and test
    all_features = sorted([c for c in train_full.columns if c != "label"])
    for col in all_features:
        if col not in test_full.columns:
            test_full[col] = 0.0

    X_train = train_full[all_features].values
    y_train = train_full["label"].values.astype(int)

    X_test = test_full[all_features].values
    y_test = test_full["label"].values.astype(int)

    logger.info("Total dataset: train samples=%d, test samples=%d, features=%d", len(X_train), len(X_test), len(all_features))

    # Fit feature scaler
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)

    # Initialize model
    model_type = model_cfg.get("type", "xgboost").lower()
    estimator: Any = None

    if model_type == "lightgbm":
        try:
            import lightgbm as lgb
            estimator = lgb.LGBMClassifier(
                n_estimators=int(model_cfg.get("n_estimators", 300)),
                max_depth=int(model_cfg.get("max_depth", 6)),
                learning_rate=float(model_cfg.get("learning_rate", 0.05)),
                subsample=float(model_cfg.get("subsample", 0.8)),
                colsample_bytree=float(model_cfg.get("colsample_bytree", 0.8)),
                scale_pos_weight=float(model_cfg.get("scale_pos_weight", 15.0)),
                random_state=seed,
                n_jobs=-1,
            )
        except ImportError:
            logger.warning("LightGBM not installed, falling back to XGBoost")
            model_type = "xgboost"

    if estimator is None and model_type == "xgboost":
        try:
            import xgboost as xgb
            estimator = xgb.XGBClassifier(
                n_estimators=int(model_cfg.get("n_estimators", 300)),
                max_depth=int(model_cfg.get("max_depth", 6)),
                learning_rate=float(model_cfg.get("learning_rate", 0.05)),
                subsample=float(model_cfg.get("subsample", 0.8)),
                colsample_bytree=float(model_cfg.get("colsample_bytree", 0.8)),
                min_child_weight=float(model_cfg.get("min_child_weight", 5)),
                gamma=float(model_cfg.get("gamma", 0.1)),
                reg_alpha=float(model_cfg.get("reg_alpha", 0.1)),
                reg_lambda=float(model_cfg.get("reg_lambda", 1.0)),
                scale_pos_weight=float(model_cfg.get("scale_pos_weight", 15.0)),
                random_state=seed,
                n_jobs=-1,
                eval_metric="aucpr",
            )
        except ImportError:
            logger.warning("XGBoost not installed, falling back to HistGradientBoostingClassifier")
            from sklearn.ensemble import HistGradientBoostingClassifier
            estimator = HistGradientBoostingClassifier(random_state=seed)

    logger.info("Training %s estimator...", model_type)
    estimator.fit(X_train_scaled, y_train)

    # Evaluate
    metrics = evaluate_model(estimator, X_test, y_test, scaler=scaler)
    logger.info("Evaluation metrics: %s", metrics)

    # Save artifacts
    model_path = ROOT_DIR / out_cfg.get("model_path", "models/risk_model.pkl")
    scaler_path = ROOT_DIR / out_cfg.get("scaler_path", "models/feature_scaler.pkl")
    feature_names_path = ROOT_DIR / out_cfg.get("feature_names_path", "models/feature_names.json")
    metrics_path = ROOT_DIR / out_cfg.get("metrics_path", "models/training_metrics.json")

    model_path.parent.mkdir(parents=True, exist_ok=True)
    scaler_path.parent.mkdir(parents=True, exist_ok=True)
    feature_names_path.parent.mkdir(parents=True, exist_ok=True)
    metrics_path.parent.mkdir(parents=True, exist_ok=True)

    joblib.dump(estimator, model_path)
    joblib.dump(scaler, scaler_path)
    with open(feature_names_path, "w", encoding="utf-8") as f:
        json.dump(all_features, f, indent=2)
    with open(metrics_path, "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)

    logger.info("Model artifacts successfully saved to %s", model_path)
    return metrics
