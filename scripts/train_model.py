"""
Command-line interface to train the SAFER-AI risk classification model.

Usage:
    python scripts/train_model.py [--config config/ml.yaml] [--seed 42] [--max-rows 50000]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from safer_ai.models.trainer import train_model
from safer_ai.utils import ROOT_DIR, load_config, set_seed


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Train SAFER-AI machine learning risk scoring model."
    )
    parser.add_argument(
        "--config",
        type=str,
        default="config/ml.yaml",
        help="Path to ML configuration YAML file (default: config/ml.yaml)",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Random seed for reproducibility (overrides value in config)",
    )
    parser.add_argument(
        "--max-rows",
        type=int,
        default=None,
        help="Maximum dataset rows to process for rapid development / smoke testing",
    )

    args = parser.parse_args()

    print("=" * 70)
    print("🧠 SAFER-AI: Machine Learning Risk Model Training")
    print("=" * 70)
    print(f"Loading configuration from: {args.config}")

    try:
        config = load_config(args.config)
    except Exception as exc:
        print(f"❌ Error loading config from {args.config}: {exc}", file=sys.stderr)
        sys.exit(1)

    if args.seed is not None:
        config.setdefault("model", {})["seed"] = args.seed
        print(f"Overriding random seed: {args.seed}")

    if args.max_rows is not None:
        config.setdefault("data", {})["max_rows"] = args.max_rows
        print(f"Overriding max rows per dataset: {args.max_rows}")

    print("\nStarting data ingestion and time-based feature engineering...")
    try:
        metrics = train_model(config)
    except FileNotFoundError as exc:
        print(f"\n❌ DATASET NOT FOUND ERROR:\n{exc}", file=sys.stderr)
        sys.exit(1)
    except Exception as exc:
        print(f"\n❌ UNEXPECTED TRAINING ERROR: {exc}", file=sys.stderr)
        sys.exit(1)

    print("\n" + "=" * 70)
    print("📊 MODEL EVALUATION RESULTS (Held-Out Test Set)")
    print("=" * 70)
    print(f"  Precision:           {metrics.get('precision', 0.0):.4f}")
    print(f"  Recall:              {metrics.get('recall', 0.0):.4f}")
    print(f"  F1 Score:            {metrics.get('f1', 0.0):.4f}")
    print(f"  PR-AUC:              {metrics.get('pr_auc', 0.0):.4f}")
    print(f"  False Positive Rate: {metrics.get('fpr', 0.0):.4f}")
    print(f"  Test Samples:        {metrics.get('n_test', 0):,}")
    print(f"  Illicit Test Cases:  {metrics.get('n_positive_test', 0):,}")
    print("=" * 70)

    out_cfg = config.get("output", {})
    model_path = ROOT_DIR / out_cfg.get("model_path", "models/risk_model.pkl")
    scaler_path = ROOT_DIR / out_cfg.get("scaler_path", "models/feature_scaler.pkl")
    feature_names_path = ROOT_DIR / out_cfg.get("feature_names_path", "models/feature_names.json")
    metrics_path = ROOT_DIR / out_cfg.get("metrics_path", "models/training_metrics.json")

    print("\nSaved Artifacts:")
    for label, p in [
        ("Model", model_path),
        ("Scaler", scaler_path),
        ("Feature Names", feature_names_path),
        ("Metrics JSON", metrics_path),
    ]:
        status = "✅ Confirmed" if p.is_file() else "❌ Missing"
        print(f"  {status} {label}: {p}")

    print("\n🎉 Training pipeline completed successfully.")


if __name__ == "__main__":
    main()
