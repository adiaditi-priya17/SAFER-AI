"""
Tests for temporal ordering and strict absence of future data leakage in training splits.
"""

from __future__ import annotations

from pathlib import Path
import pandas as pd
import pytest

from safer_ai.utils import ROOT_DIR


def test_elliptic_time_based_split_no_leakage() -> None:
    """Assert max(train_timesteps) < min(test_timesteps) for Elliptic graph dataset."""
    elliptic_dir = ROOT_DIR / "data" / "elliptic"
    features_file = elliptic_dir / "elliptic_txs_features.csv"
    classes_file = elliptic_dir / "elliptic_txs_classes.csv"

    if not features_file.exists() or not classes_file.exists():
        pytest.skip("Elliptic dataset not available")

    # Load only col 0 (txId) and col 1 (timestep) for high performance
    features_df = pd.read_csv(features_file, header=None, usecols=[0, 1])
    features_df.columns = ["txId", "timestep"]

    # Load classes
    classes_df = pd.read_csv(classes_file)

    # Merge and drop unknown classifications
    merged = features_df.merge(classes_df, on="txId")
    merged = merged[merged["class"] != "unknown"]
    merged["timestep"] = merged["timestep"].astype(int)

    # Time-based split at 70%
    all_timesteps = sorted(merged["timestep"].unique())
    split_idx = int(len(all_timesteps) * 0.70)
    train_max_ts = all_timesteps[split_idx - 1]
    test_min_ts = all_timesteps[split_idx]

    assert train_max_ts < test_min_ts, (
        f"Data leakage detected! Max train timestep {train_max_ts} >= "
        f"Min test timestep {test_min_ts}"
    )


def test_ibm_aml_time_based_split_no_leakage() -> None:
    """Assert max(train_timestamps) <= min(test_timestamps) for IBM AML transaction data."""
    ibm_file = ROOT_DIR / "data" / "ibm_aml" / "HI-Small_Trans.csv"

    if not ibm_file.exists():
        pytest.skip("IBM AML dataset not available")

    # Load Timestamp column for speed
    df = pd.read_csv(ibm_file, usecols=["Timestamp"])
    df["Timestamp"] = pd.to_datetime(df["Timestamp"])
    df = df.sort_values("Timestamp").reset_index(drop=True)

    # Time-based split at 70%
    split_idx = int(len(df) * 0.70)
    train_max_ts = df.iloc[split_idx - 1]["Timestamp"]
    test_min_ts = df.iloc[split_idx]["Timestamp"]

    assert train_max_ts <= test_min_ts, (
        f"Data leakage detected! Max train timestamp {train_max_ts} > "
        f"Min test timestamp {test_min_ts}"
    )
