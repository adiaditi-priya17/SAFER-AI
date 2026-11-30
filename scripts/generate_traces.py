"""
Synthetic trace data generator for SAFER-AI settlement simulation.

Generates realistic execution traces for configured blockchain networks and cross-chain
bridges based on empirical latency and fee distribution parameters from config/chains.yaml.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
from pathlib import Path
import random
from typing import Any

import numpy as np
import pandas as pd

from safer_ai.utils import ROOT_DIR, SYNTHETIC_TRACE_LABEL, load_config, set_seed


def _sample_truncated_normal(
    mean: float,
    std: float,
    min_val: float,
    size: int,
    max_val: float | None = None,
) -> np.ndarray:
    """
    Sample from a normal distribution truncated below by min_val and optionally above.
    """
    samples = np.random.normal(loc=mean, scale=std, size=size)
    samples = np.maximum(samples, min_val)
    if max_val is not None:
        samples = np.minimum(samples, max_val)
    return samples


def generate_chain_traces(
    chain_id: str,
    chain_cfg: dict[str, Any],
    n_rows: int = 2000,
    base_time: datetime | None = None,
) -> pd.DataFrame:
    """
    Generate synthetic on-chain execution trace records for a single network.

    Args:
        chain_id: Network identifier (e.g., 'ethereum_l1', 'solana').
        chain_cfg: Dictionary with fee, latency, and failure distributions.
        n_rows: Number of records to generate (default 2000).
        base_time: Starting reference timestamp.

    Returns:
        DataFrame of simulated transaction traces.
    """
    if base_time is None:
        base_time = datetime.now(timezone.utc) - timedelta(days=7)

    gas_cfg = chain_cfg.get("base_gas_fee_usd", {})
    gas_mean = float(gas_cfg.get("mean", 1.0))
    gas_std = float(gas_cfg.get("std", 0.5))
    gas_min = float(gas_cfg.get("min", 0.01))

    lat_cfg = chain_cfg.get("confirmation_latency_s", {})
    lat_mean = float(lat_cfg.get("mean", 30.0))
    lat_std = float(lat_cfg.get("std", 10.0))
    lat_min = float(lat_cfg.get("min", 0.5))

    fail_rate = float(chain_cfg.get("failure_rate", 0.005))

    gas_fees = _sample_truncated_normal(gas_mean, gas_std, gas_min, n_rows)
    latencies = _sample_truncated_normal(lat_mean, lat_std, lat_min, n_rows)
    successes = (np.random.random(n_rows) >= fail_rate).astype(int)

    # Deterministic timestamps spanning past 7 days
    step_seconds = (7 * 86400) / n_rows
    timestamps = [
        (base_time + timedelta(seconds=i * step_seconds)).isoformat()
        for i in range(n_rows)
    ]

    tx_hashes = [
        "0x" + hashlib.sha256(f"{chain_id}_{i}_{timestamps[i]}".encode("utf-8")).hexdigest()
        for i in range(n_rows)
    ]

    df = pd.DataFrame(
        {
            "timestamp": timestamps,
            "tx_hash": tx_hashes,
            "gas_fee_usd": np.round(gas_fees, 4),
            "confirmation_latency_s": np.round(latencies, 2),
            "success": successes,
            "bridge_fee_usd": 0.0,
            "bridge_latency_s": 0.0,
            "bridge_success": 1,
            "source": SYNTHETIC_TRACE_LABEL,
        }
    )
    return df


def generate_bridge_traces(
    bridge_id: str,
    bridge_cfg: dict[str, Any],
    chain_cfg: dict[str, Any],
    n_rows: int = 2000,
    base_time: datetime | None = None,
) -> pd.DataFrame:
    """
    Generate synthetic bridge execution records connecting two networks.
    """
    if base_time is None:
        base_time = datetime.now(timezone.utc) - timedelta(days=7)

    b_fee_cfg = bridge_cfg.get("fee_usd", {})
    b_fee_mean = float(b_fee_cfg.get("mean", 2.0))
    b_fee_std = float(b_fee_cfg.get("std", 0.5))

    b_lat_cfg = bridge_cfg.get("latency_s", {})
    b_lat_mean = float(b_lat_cfg.get("mean", 600.0))
    b_lat_std = float(b_lat_cfg.get("std", 150.0))

    b_fail_rate = float(bridge_cfg.get("failure_rate", 0.01))

    # Base chain stats
    gas_cfg = chain_cfg.get("base_gas_fee_usd", {})
    gas_mean = float(gas_cfg.get("mean", 1.0))
    gas_std = float(gas_cfg.get("std", 0.5))
    gas_min = float(gas_cfg.get("min", 0.01))

    lat_cfg = chain_cfg.get("confirmation_latency_s", {})
    lat_mean = float(lat_cfg.get("mean", 30.0))
    lat_std = float(lat_cfg.get("std", 10.0))
    lat_min = float(lat_cfg.get("min", 0.5))

    chain_fail_rate = float(chain_cfg.get("failure_rate", 0.005))

    gas_fees = _sample_truncated_normal(gas_mean, gas_std, gas_min, n_rows)
    latencies = _sample_truncated_normal(lat_mean, lat_std, lat_min, n_rows)
    successes = (np.random.random(n_rows) >= chain_fail_rate).astype(int)

    b_fees = _sample_truncated_normal(b_fee_mean, b_fee_std, 0.05, n_rows)
    b_latencies = _sample_truncated_normal(b_lat_mean, b_lat_std, 1.0, n_rows)
    b_successes = (np.random.random(n_rows) >= b_fail_rate).astype(int)

    step_seconds = (7 * 86400) / n_rows
    timestamps = [
        (base_time + timedelta(seconds=i * step_seconds)).isoformat()
        for i in range(n_rows)
    ]

    tx_hashes = [
        "0x" + hashlib.sha256(f"{bridge_id}_{i}_{timestamps[i]}".encode("utf-8")).hexdigest()
        for i in range(n_rows)
    ]

    df = pd.DataFrame(
        {
            "timestamp": timestamps,
            "tx_hash": tx_hashes,
            "gas_fee_usd": np.round(gas_fees, 4),
            "confirmation_latency_s": np.round(latencies, 2),
            "success": successes,
            "bridge_fee_usd": np.round(b_fees, 4),
            "bridge_latency_s": np.round(b_latencies, 2),
            "bridge_success": b_successes,
            "source": SYNTHETIC_TRACE_LABEL,
        }
    )
    return df


def main() -> None:
    print("[INFO] GENERATING SYNTHETIC TRACES...")

    # Load configuration
    chains_cfg = load_config("config/chains.yaml")
    try:
        ml_cfg = load_config("config/ml.yaml")
        seed = int(ml_cfg.get("model", {}).get("seed", 42))
    except Exception:
        seed = 42

    set_seed(seed)
    random.seed(seed)
    np.random.seed(seed)

    out_dir = ROOT_DIR / "data" / "traces"
    out_dir.mkdir(parents=True, exist_ok=True)

    chains = chains_cfg.get("chains", {})
    bridges = chains_cfg.get("bridges", {})

    # 1. Generate direct chain traces
    for chain_id, c_data in chains.items():
        if not c_data.get("enabled", True):
            continue
        df_chain = generate_chain_traces(chain_id, c_data, n_rows=2000)
        target_file = out_dir / f"{chain_id}.csv"
        df_chain.to_csv(target_file, index=False)
        print(f"  [Chain] Saved {len(df_chain)} synthetic traces -> {target_file.name}")

    # 2. Generate bridge traces
    for bridge_id, b_data in bridges.items():
        from_chain = b_data.get("from_chain", "ethereum_l1")
        chain_data = chains.get(from_chain, {})
        df_bridge = generate_bridge_traces(bridge_id, b_data, chain_data, n_rows=2000)

        # Save both as <bridge_id>_bridge.csv and <bridge_id>.csv for resolution compatibility
        b_target1 = out_dir / f"{bridge_id}_bridge.csv"
        df_bridge.to_csv(b_target1, index=False)

        # Also support short bridge id (e.g., ETH_ARB_bridge.csv)
        short_id = b_data.get("id")
        if short_id:
            b_target2 = out_dir / f"{short_id}_bridge.csv"
            df_bridge.to_csv(b_target2, index=False)

        print(f"  [Bridge] Saved {len(df_bridge)} synthetic traces -> {b_target1.name}")

    print("[DONE] All synthetic traces successfully generated in data/traces/")


if __name__ == "__main__":
    main()
